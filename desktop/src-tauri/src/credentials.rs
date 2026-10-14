//! Secure, per-Windows-user storage of the DeepSeek API key.
//!
//! ## Why this module exists
//!
//! The AI connection needs an API credential. It must never appear in
//! `settings.json`, in SQLite, in the frontend, in logs, in command-line
//! arguments or in user-visible errors. The normal path is therefore a
//! **user-scoped DPAPI** blob stored on disk: Windows encrypts it with a key
//! derived from the *current user's* logon credentials, so another Windows user
//! (or an administrator without that user's profile keys) cannot decrypt it,
//! and no administrator privilege is required to create or read it.
//!
//! DPAPI is called through a direct `crypt32.dll` declaration instead of a
//! wrapper crate. This keeps the Windows GNU (`x86_64-pc-windows-gnu`) target
//! dependency-free and avoids pulling in MSVC or a large bindings crate.
//!
//! ## Precedence
//!
//! 1. A key saved through the Stillingar UI (secure, per-user) — **preferred**.
//! 2. `DEEPSEEK_API_KEY` in the process environment — a documented development
//!    fallback only.
//! 3. None.
//!
//! A stored key always wins over the environment. The resolved value is handed
//! to the analysis process through its *environment* (never argv), and is never
//! returned by any settings-read command.

use std::fs;
use std::path::{Path, PathBuf};

use serde::Serialize;

use crate::error::{AppError, AppResult};

/// Environment variable carrying the documented development fallback.
pub const DEEPSEEK_KEY_ENV: &str = "DEEPSEEK_API_KEY";

/// File name (inside the credential directory) holding the DPAPI blob.
const CREDENTIAL_FILE: &str = "deepseek_api_key.dpapi";

/// Application-specific DPAPI entropy. Binding the ciphertext to this value
/// means the blob can only be unprotected by code that knows it, on top of the
/// per-user key, so a copied blob is not usable by an unrelated program.
#[cfg(windows)]
const ENTROPY: &[u8] = b"is.bimreview.teikningar.deepseek.credential.v1";

/// Shortest value ever treated as a real credential. Keeps a placeholder such
/// as "test" from being decrypted/redacted across the whole UI.
const MIN_SECRET_LEN: usize = 6;

/// Where the credential used for the next analysis would come from.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum CredentialSource {
    /// A per-user DPAPI-protected key saved through the settings UI.
    Stored,
    /// The `DEEPSEEK_API_KEY` environment variable (development fallback).
    Env,
    /// No credential is configured.
    None,
}

impl CredentialSource {
    /// Strict precedence: stored > environment > none.
    pub fn resolve(stored: bool, env: bool) -> CredentialSource {
        if stored {
            CredentialSource::Stored
        } else if env {
            CredentialSource::Env
        } else {
            CredentialSource::None
        }
    }

    pub fn as_is(self) -> &'static str {
        match self {
            CredentialSource::Stored => "vistaður lykill",
            CredentialSource::Env => "umhverfisbreyta (þróun)",
            CredentialSource::None => "enginn lykill",
        }
    }
}

/// The resolved credential and where it came from. The value is only ever held
/// transiently in memory and passed to the child process environment.
pub struct ResolvedCredential {
    pub source: CredentialSource,
    pub value: Option<String>,
}

/// Redact `secret` (when known) and any generic `sk-…`/Bearer token shape from
/// `text`. Used on every diagnostic/error string that could echo a credential.
pub fn redact_secret(text: &str, secret: &str) -> String {
    let mut out = text.to_string();
    if secret.len() >= MIN_SECRET_LEN {
        out = out.replace(secret, "[REDACTED]");
    }
    crate::paths::redact(&out)
}

/// Read the process-environment fallback, if present and non-empty.
pub fn env_api_key() -> Option<String> {
    std::env::var(DEEPSEEK_KEY_ENV)
        .ok()
        .filter(|v| v.trim().len() >= MIN_SECRET_LEN)
}

/// A credential value that never prints itself. Wrapping the resolved secret in
/// this type means no derived `Debug`/`Display` on a struct that carries it can
/// accidentally write the key to a log.
#[derive(Clone, Default)]
pub struct SecretString(Option<String>);

impl SecretString {
    pub fn new(value: Option<String>) -> Self {
        Self(value.filter(|v| !v.trim().is_empty()))
    }

    pub fn is_some(&self) -> bool {
        self.0.as_deref().map(|v| !v.is_empty()).unwrap_or(false)
    }

    /// Access the plaintext. Callers must only pass it to a child process
    /// environment or a request header -- never format it into text.
    pub fn expose(&self) -> Option<&str> {
        self.0.as_deref()
    }
}

impl std::fmt::Debug for SecretString {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(if self.is_some() {
            "SecretString([REDACTED])"
        } else {
            "SecretString(None)"
        })
    }
}

/// Per-user DPAPI credential store rooted at the canonical app directory.
pub struct CredentialStore {
    path: PathBuf,
}

impl CredentialStore {
    pub fn new(app_data_dir: &Path) -> AppResult<Self> {
        let dir = app_data_dir.join("credentials");
        fs::create_dir_all(&dir)?;
        Ok(Self {
            path: dir.join(CREDENTIAL_FILE),
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// True when a stored blob exists (regardless of whether it can be read).
    pub fn has_stored(&self) -> bool {
        self.path.is_file()
    }

    /// Save (or replace) the credential. The plaintext is never written; only
    /// the DPAPI-protected bytes touch the disk.
    pub fn save(&self, key: &str) -> AppResult<()> {
        let key = key.trim();
        if key.len() < MIN_SECRET_LEN {
            return Err(AppError::Credential(
                "API-lykillinn er of stuttur. Athugaðu að hann sé rétt afritaður.".into(),
            ));
        }
        let blob = dpapi::protect(key.as_bytes())
            .map_err(|e| AppError::Credential(format!("Gat ekki vistað lykil örugglega: {e}")))?;
        // Atomic replace so an interrupted write cannot corrupt a working key.
        let tmp = self.path.with_extension("tmp");
        fs::write(&tmp, &blob)?;
        if self.path.exists() {
            let _ = fs::remove_file(&self.path);
        }
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    /// Read and decrypt the stored credential, or `None` if nothing is stored.
    ///
    /// A present-but-undecryptable blob is an error (not a silent fallback):
    /// this distinguishes "no key" from "your saved key cannot be read" and
    /// fails closed rather than silently using a weaker source.
    pub fn load(&self) -> AppResult<Option<String>> {
        if !self.path.is_file() {
            return Ok(None);
        }
        let blob = fs::read(&self.path)?;
        if blob.is_empty() {
            return Ok(None);
        }
        let plain = dpapi::unprotect(&blob).map_err(|e| {
            AppError::Credential(format!(
                "Vistaði lykillinn er ekki læsilegur fyrir þennan Windows-notanda: {e}"
            ))
        })?;
        let text = String::from_utf8(plain)
            .map_err(|_| AppError::Credential("Vistaði lykillinn er ekki gildur texti.".into()))?;
        Ok(Some(text))
    }

    /// Delete the stored credential. Returns true if something was removed.
    pub fn delete(&self) -> AppResult<bool> {
        if self.path.exists() {
            fs::remove_file(&self.path)?;
            Ok(true)
        } else {
            Ok(false)
        }
    }

    /// Resolve the credential according to precedence, decrypting the stored
    /// blob only when present. Does not inspect the environment value beyond
    /// presence.
    pub fn resolve(&self) -> AppResult<ResolvedCredential> {
        let stored = self.has_stored();
        let env = env_api_key().is_some();
        let source = CredentialSource::resolve(stored, env);
        let value = match source {
            CredentialSource::Stored => self.load()?,
            CredentialSource::Env => env_api_key(),
            CredentialSource::None => None,
        };
        Ok(ResolvedCredential { source, value })
    }
}

// ---------------------------------------------------------------------------
// DPAPI (Windows) — direct crypt32 bindings, no wrapper crate.
// ---------------------------------------------------------------------------

#[cfg(windows)]
mod dpapi {
    use std::ffi::c_void;
    use std::ptr;

    use super::ENTROPY;

    #[repr(C)]
    struct DataBlob {
        cb_data: u32,
        pb_data: *mut u8,
    }

    #[link(name = "crypt32")]
    extern "system" {
        fn CryptProtectData(
            data_in: *const DataBlob,
            data_descr: *const u16,
            entropy: *const DataBlob,
            reserved: *mut c_void,
            prompt: *mut c_void,
            flags: u32,
            data_out: *mut DataBlob,
        ) -> i32;

        fn CryptUnprotectData(
            data_in: *const DataBlob,
            descr_out: *mut *mut u16,
            entropy: *const DataBlob,
            reserved: *mut c_void,
            prompt: *mut c_void,
            flags: u32,
            data_out: *mut DataBlob,
        ) -> i32;
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn LocalFree(mem: *mut c_void) -> *mut c_void;
    }

    fn entropy_blob() -> DataBlob {
        DataBlob {
            cb_data: ENTROPY.len() as u32,
            pb_data: ENTROPY.as_ptr() as *mut u8,
        }
    }

    /// Protect `plain` with the current user's DPAPI key.
    pub fn protect(plain: &[u8]) -> Result<Vec<u8>, String> {
        let input = DataBlob {
            cb_data: plain.len() as u32,
            pb_data: plain.as_ptr() as *mut u8,
        };
        let entropy = entropy_blob();
        let mut out = DataBlob {
            cb_data: 0,
            pb_data: ptr::null_mut(),
        };
        // flags = 0 -> user scope (no CRYPTPROTECT_LOCAL_MACHINE), no prompt.
        let ok = unsafe {
            CryptProtectData(
                &input,
                ptr::null(),
                &entropy,
                ptr::null_mut(),
                ptr::null_mut(),
                0,
                &mut out,
            )
        };
        if ok == 0 {
            return Err("CryptProtectData mistókst".to_string());
        }
        let result = unsafe { std::slice::from_raw_parts(out.pb_data, out.cb_data as usize).to_vec() };
        unsafe {
            LocalFree(out.pb_data as *mut c_void);
        }
        Ok(result)
    }

    /// Unprotect a blob created by [`protect`] on this machine/user.
    pub fn unprotect(blob: &[u8]) -> Result<Vec<u8>, String> {
        let input = DataBlob {
            cb_data: blob.len() as u32,
            pb_data: blob.as_ptr() as *mut u8,
        };
        let entropy = entropy_blob();
        let mut out = DataBlob {
            cb_data: 0,
            pb_data: ptr::null_mut(),
        };
        let ok = unsafe {
            CryptUnprotectData(
                &input,
                ptr::null_mut(),
                &entropy,
                ptr::null_mut(),
                ptr::null_mut(),
                0,
                &mut out,
            )
        };
        if ok == 0 {
            return Err("CryptUnprotectData mistókst (rangur notandi eða skemmd gögn)".to_string());
        }
        let result = unsafe { std::slice::from_raw_parts(out.pb_data, out.cb_data as usize).to_vec() };
        unsafe {
            LocalFree(out.pb_data as *mut c_void);
        }
        Ok(result)
    }
}

#[cfg(not(windows))]
mod dpapi {
    pub fn protect(_plain: &[u8]) -> Result<Vec<u8>, String> {
        Err("örugg geymsla lykla er aðeins studd á Windows".to_string())
    }
    pub fn unprotect(_blob: &[u8]) -> Result<Vec<u8>, String> {
        Err("örugg geymsla lykla er aðeins studd á Windows".to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn precedence_stored_wins_over_env() {
        assert_eq!(CredentialSource::resolve(true, true), CredentialSource::Stored);
        assert_eq!(CredentialSource::resolve(true, false), CredentialSource::Stored);
        assert_eq!(CredentialSource::resolve(false, true), CredentialSource::Env);
        assert_eq!(CredentialSource::resolve(false, false), CredentialSource::None);
    }

    #[test]
    fn redact_secret_removes_known_and_shaped_tokens() {
        let secret = "sk-0123456789abcdef0123456789abcdef";
        let text = format!("provider said: Bearer {secret} is invalid");
        let out = redact_secret(&text, secret);
        assert!(!out.contains(secret));
        assert!(!out.to_lowercase().contains("bearer sk-"));
    }

    #[test]
    fn short_values_are_not_treated_as_secrets() {
        // A one-letter value must not be able to redact unrelated text.
        let out = redact_secret("value is a and b", "a");
        assert_eq!(out, "value is a and b");
    }

    #[cfg(windows)]
    #[test]
    fn dpapi_roundtrip_and_wrong_blob_fails() {
        let secret = b"sk-test-roundtrip-value-1234567890";
        let blob = dpapi::protect(secret).expect("protect");
        assert_ne!(&blob[..], &secret[..]);
        let plain = dpapi::unprotect(&blob).expect("unprotect");
        assert_eq!(plain, secret);
        // A truncated blob must fail to unprotect (never silently return data).
        assert!(dpapi::unprotect(&blob[..blob.len() / 2]).is_err());
    }

    #[cfg(windows)]
    #[test]
    fn store_save_load_delete_roundtrip() {
        let dir = std::env::temp_dir().join(format!("bim-cred-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let store = CredentialStore::new(&dir).expect("store");
        assert!(!store.has_stored());
        store.save("sk-store-roundtrip-abcdefghij").expect("save");
        assert!(store.has_stored());
        let loaded = store.load().expect("load").expect("some");
        assert_eq!(loaded, "sk-store-roundtrip-abcdefghij");
        assert!(store.delete().expect("delete"));
        assert!(!store.has_stored());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
