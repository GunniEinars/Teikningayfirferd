use serde::Serialize;
use serde_json::json;

/// Application-level error surfaced to the Icelandic frontend.
///
/// Every error carries a user-facing Icelandic `message`. An unexpected backend
/// (engine/Python) exception additionally carries a technical `detail` that is
/// only shown in the developer diagnostics view. Credentials are redacted before
/// any detail is created.
#[derive(Debug, thiserror::Error)]
pub enum AppError {
    #[error("{0}")]
    Message(String),

    /// An error whose user-facing text is not the raw technical string.
    #[error("{message}")]
    Detailed {
        message: String,
        detail: Option<String>,
    },

    #[error("Python-túlkur fannst ekki. Stilltu slóð í Stillingum eða settu BIM_PYTHON.")]
    PythonNotFound,

    #[error("Verkefni fannst ekki: {0}")]
    ProjectNotFound(String),

    #[error("Ógilt verkefni: {0}")]
    InvalidProject(String),

    #[error("Ógild slóð: {0}")]
    InvalidPath(String),

    #[error("Skrá er ekki aðgengileg: {0}")]
    FileUnavailable(String),

    /// A credential-storage / AI-settings problem. The message is always
    /// Icelandic and never contains the secret itself.
    #[error("{0}")]
    Credential(String),

    /// A truthful, expected refusal from the human-review workflow (validation,
    /// not-found or a stale/concurrent update). The message is already Icelandic
    /// and is shown as-is rather than masked as an unexpected engine fault.
    #[error("{0}")]
    Review(String),

    #[error("Villa við skráaaðgang: {0}")]
    Io(#[from] std::io::Error),

    #[error("Villa í gögnum: {0}")]
    Json(#[from] serde_json::Error),
}

impl AppError {
    /// The Icelandic, user-facing message.
    pub fn user_message(&self) -> String {
        match self {
            AppError::Detailed { message, .. } => message.clone(),
            other => other.to_string(),
        }
    }

    /// The technical detail, if any (already redacted).
    pub fn detail(&self) -> Option<String> {
        match self {
            AppError::Detailed { detail, .. } => detail.clone(),
            AppError::Io(err) => Some(crate::paths::redact(&err.to_string())),
            AppError::Json(err) => Some(crate::paths::redact(&err.to_string())),
            _ => None,
        }
    }
}

/// A bridge/engine error. If the message looks like a raw Python exception it is
/// replaced with a generic Icelandic message and the original is kept as the
/// technical detail; otherwise the (already meaningful) message is shown as-is.
pub fn from_backend(raw: String) -> AppError {
    let redacted = crate::paths::redact(&raw);
    if looks_like_python_exception(&redacted) {
        AppError::Detailed {
            message: "Óvænt villa kom upp í greiningarvélinni.".to_string(),
            detail: Some(redacted),
        }
    } else {
        AppError::Message(redacted)
    }
}

fn looks_like_python_exception(text: &str) -> bool {
    if text.contains("Traceback (most recent call last)") {
        return true;
    }
    // A class-name prefix such as "TypeError: ...", "ValueError: ...",
    // "sqlite3.OperationalError: ...".
    let head = text.split(':').next().unwrap_or("");
    let head = head.rsplit('.').next().unwrap_or(head).trim();
    head.ends_with("Error") || head.ends_with("Exception")
}

impl Serialize for AppError {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: serde::Serializer,
    {
        match self.detail() {
            Some(detail) => json!({ "message": self.user_message(), "detail": detail })
                .serialize(serializer),
            None => serializer.serialize_str(&self.user_message()),
        }
    }
}

pub type AppResult<T> = Result<T, AppError>;
