//! One parser for the Rust <-> Python bridge envelope.
//!
//! Historically four call sites interpreted the same JSON envelope with four
//! different rules. That is a correctness risk: a multi-line or malformed reply
//! could be read as success by one path and failure by another. This module owns
//! the single interpretation used by both the synchronous bridge and the job
//! runner, and validates the protocol version at the boundary so a stale engine
//! is refused instead of failing later with a confusing error.

use serde_json::Value;

/// Protocol major version this shell speaks. The engine emits
/// `BRIDGE_VERSION` on every envelope; a different major version is refused.
pub const SUPPORTED_BRIDGE_MAJOR: u32 = 1;

/// A parsed bridge envelope. `data` is the successful payload; `root` retains the
/// whole object for root-level flags such as `paused`.
#[derive(Debug, Clone)]
pub struct BridgeEnvelope {
    pub ok: bool,
    pub bridge_version: Option<String>,
    pub error: Option<String>,
    pub error_kind: Option<String>,
    pub data: Value,
    pub root: Value,
}

impl BridgeEnvelope {
    /// Parse a complete stdout document. Any trailing non-JSON text is an error;
    /// the bridge's stdout discipline guarantees exactly one JSON document.
    pub fn parse_document(stdout: &str) -> Result<Self, String> {
        let trimmed = stdout.trim();
        if trimmed.is_empty() {
            return Err("engin svör frá brúnni".to_string());
        }
        let value: Value =
            serde_json::from_str(trimmed).map_err(|e| format!("ógilt JSON frá brúnni: {e}"))?;
        if !value.is_object() {
            return Err("svarið frá brúnni er ekki JSON-hlutur".to_string());
        }
        Ok(Self::from_value(value))
    }

    /// Parse the last non-empty JSON line. Used by the job runner, which drains
    /// stdout line-wise and must tolerate a progress line before the envelope.
    pub fn parse_last_line(stdout: &str) -> Option<Self> {
        for line in stdout.lines().rev() {
            let trimmed = line.trim();
            if trimmed.is_empty() {
                continue;
            }
            if let Ok(value) = serde_json::from_str::<Value>(trimmed) {
                if value.is_object() {
                    return Some(Self::from_value(value));
                }
            }
        }
        None
    }

    pub fn from_value(value: Value) -> Self {
        let ok = value.get("ok").and_then(|v| v.as_bool()).unwrap_or(false);
        let bridge_version = value
            .get("bridge_version")
            .and_then(|v| v.as_str())
            .map(str::to_string);
        let error = value
            .get("error")
            .and_then(|v| v.as_str())
            .map(str::to_string);
        let error_kind = value
            .get("error_kind")
            .and_then(|v| v.as_str())
            .map(str::to_string);
        let data = value.get("data").cloned().unwrap_or(Value::Null);
        Self {
            ok,
            bridge_version,
            error,
            error_kind,
            data,
            root: value,
        }
    }

    /// Refuse an engine built for an incompatible bridge protocol.
    ///
    /// A missing version is also refused: every current engine envelope carries
    /// one, so its absence means the executable is not the engine this shell was
    /// built against. Failing closed at the boundary is safer than interpreting
    /// an unknown protocol.
    pub fn validate_version(&self) -> Result<(), String> {
        let raw = self
            .bridge_version
            .as_deref()
            .ok_or_else(|| "svar frá brúnni inniheldur ekki bridge_version".to_string())?;
        let major = raw
            .split('.')
            .next()
            .and_then(|part| part.trim().parse::<u32>().ok())
            .ok_or_else(|| format!("ógild bridge_version: {raw}"))?;
        if major != SUPPORTED_BRIDGE_MAJOR {
            return Err(format!(
                "brúin talar protocol {raw}, en forritið styður aðeins {SUPPORTED_BRIDGE_MAJOR}.x"
            ));
        }
        Ok(())
    }

    /// True when the engine reports a durable cooperative Pause.
    pub fn paused(&self) -> bool {
        if self.root.get("paused").and_then(|v| v.as_bool()) == Some(true) {
            return true;
        }
        match self.data.as_object() {
            Some(data) => {
                data.get("paused").and_then(|v| v.as_bool()) == Some(true)
                    || data.get("status").and_then(|v| v.as_str()) == Some("paused")
            }
            None => false,
        }
    }

    /// True when an engineering (V2) pass reports an honest partial result.
    ///
    /// A V1 envelope has no `analysis_mode`, so it is never classified as a V2
    /// partial; its completeness is judged by the persisted `visual-status`.
    pub fn partial_v2(&self) -> bool {
        let data = if let Some(data) = self.data.as_object() {
            data
        } else if let Some(data) = self.root.as_object() {
            data
        } else {
            return false;
        };
        if data.get("analysis_mode").and_then(|v| v.as_str()).is_none() {
            return false;
        }
        let complete = data.get("engineering_complete").and_then(|v| v.as_bool());
        let partial = data.get("partial_coverage").and_then(|v| v.as_bool());
        complete == Some(false) || partial == Some(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_a_valid_envelope_and_version() {
        let env = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "data": {"x": 1}}"#,
        )
        .expect("valid");
        assert!(env.ok);
        assert_eq!(env.data["x"], 1);
        assert!(env.validate_version().is_ok());
    }

    #[test]
    fn refuses_a_different_major_version() {
        let env = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "2.0.0", "data": {}}"#,
        )
        .expect("valid JSON");
        let err = env.validate_version().expect_err("major mismatch");
        assert!(err.contains("2.0.0"));
    }

    #[test]
    fn refuses_a_missing_version() {
        let env =
            BridgeEnvelope::parse_document(r#"{"ok": true, "data": {}}"#).expect("valid JSON");
        assert!(env.validate_version().is_err());
    }

    #[test]
    fn parses_last_line_of_a_multi_line_reply() {
        let env = BridgeEnvelope::parse_last_line(
            "progress 1\nprogress 2\n{\"ok\": true, \"bridge_version\": \"1.0.0\", \"data\": {}}\n",
        )
        .expect("last line");
        assert!(env.ok);
    }

    #[test]
    fn paused_is_recognised_at_root_and_in_data() {
        let env = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "paused": true, "data": {}}"#,
        )
        .expect("valid");
        assert!(env.paused());
        let env = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "data": {"paused": true}}"#,
        )
        .expect("valid");
        assert!(env.paused());
        let env = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "data": {"status": "completed", "paused": false}}"#,
        )
        .expect("valid");
        assert!(!env.paused());
    }

    #[test]
    fn v2_partial_is_recognised_only_with_an_analysis_mode() {
        let partial = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "data": {"analysis_mode": "v2_engineering", "engineering_complete": false, "partial_coverage": true}}"#,
        )
        .expect("valid");
        assert!(partial.partial_v2());
        let v1 = BridgeEnvelope::parse_document(
            r#"{"ok": true, "bridge_version": "1.0.0", "data": {"status": "completed"}}"#,
        )
        .expect("valid");
        assert!(!v1.partial_v2());
    }

    #[test]
    fn malformed_or_empty_output_is_refused() {
        assert!(BridgeEnvelope::parse_document("").is_err());
        assert!(BridgeEnvelope::parse_document("not json").is_err());
        assert!(BridgeEnvelope::parse_document("[1,2,3]").is_err());
    }
}
