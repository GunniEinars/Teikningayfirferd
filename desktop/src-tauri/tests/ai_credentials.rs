//! Regression tests for the Windows user-scoped credential handling and the
//! redaction of secrets from diagnostics.
//!
//! These run as an integration-test target, which also causes the build script
//! to link the Common-Controls v6 manifest resource into test binaries (see
//! `build.rs`). Without that manifest a GNU test binary loads `comctl32.dll`
//! v5 and dies at process start with `STATUS_ENTRYPOINT_NOT_FOUND`.

use bim_teikningar_lib::credentials::{redact_secret, CredentialSource};

#[test]
fn redaction_removes_a_known_secret_value() {
    let secret = "sk-abcdef0123456789abcdef0123456789";
    let text = format!("HTTP 401: Authorization: Bearer {secret} rejected");
    let redacted = redact_secret(&text, secret);
    assert!(!redacted.contains(secret), "secret leaked: {redacted}");
    assert!(redacted.contains("401"));
}

#[test]
fn redaction_removes_bearer_token_shapes_without_knowing_the_value() {
    let text = "failed: Bearer sk-zyxwvutsrqponmlkjihgfedcba9876";
    let redacted = redact_secret(text, "unrelated-value");
    assert!(!redacted.contains("sk-zyxwvutsrqponmlkjihgfedcba9876"));
}

#[test]
fn credential_source_precedence_is_stored_over_environment() {
    // Stored (secure, per-user) must win over the development environment
    // fallback; the environment is used only when nothing is stored.
    assert_eq!(
        CredentialSource::resolve(/* stored */ true, /* env */ true),
        CredentialSource::Stored
    );
    assert_eq!(
        CredentialSource::resolve(true, false),
        CredentialSource::Stored
    );
    assert_eq!(
        CredentialSource::resolve(false, true),
        CredentialSource::Env
    );
    assert_eq!(
        CredentialSource::resolve(false, false),
        CredentialSource::None
    );
}
