use std::path::PathBuf;

fn main() {
    // Export the exact compile target so the running app can prove (at runtime,
    // via the diagnostics command) that it was built for the Windows GNU triple.
    let target = std::env::var("TARGET").unwrap_or_else(|_| "unknown".into());
    println!("cargo:rustc-env=BUILD_TARGET={target}");
    let host = std::env::var("HOST").unwrap_or_else(|_| "unknown".into());
    println!("cargo:rustc-env=BUILD_HOST={host}");

    // Distribution variant, selected at build time by the release build script.
    //
    //   * "portable"  (default) — the development checkout and the portable ZIP.
    //                   Mutable state lives under `%USERPROFILE%\.teikningayfirferd`.
    //   * "installed" — the NSIS-installed release desktop application. Mutable
    //                   state lives under `%LOCALAPPDATA%\Teikningayfirferd`, which
    //                   is distinct from both the portable root and the install
    //                   directory, so the two distributions can never overwrite
    //                   each other's databases or settings.
    //   * "installed-dev" — the isolated DEV *qualification* application, built
    //                   only by the qualification packaging channel
    //                   (`tauri.qualification.conf.json` enables the
    //                   `dev-qualification` feature). Mutable state lives under
    //                   `%LOCALAPPDATA%\Teikningayfirferd-DEV`, distinct from
    //                   every other distribution's root, install directory and
    //                   WebView2 profile.
    //   * "installed-pilot" — the isolated technical-drafter PILOT application,
    //                   built only by the pilot packaging channel
    //                   (`tauri.pilot.conf.json` enables the
    //                   `pilot-qualification` feature). Mutable state lives under
    //                   `%LOCALAPPDATA%\Teikningayfirferd-PILOT`, with its own
    //                   install directory, identifier and WebView2 profile.
    //
    // The value is embedded as a compile-time constant (`paths::DISTRIBUTION`)
    // so it is visible in diagnostics and cannot be spoofed by a runtime env var.
    //
    // The Cargo features are authoritative, so the packaging configuration alone
    // selects the variant; `dev-qualification` takes precedence over `installed`
    // (the qualification config enables both). `BIM_DISTRIBUTION` remains a
    // documented override for direct `cargo`/`tauri` invocations.
    let distribution = if std::env::var_os("CARGO_FEATURE_PILOT_QUALIFICATION").is_some() {
        "installed-pilot"
    } else if std::env::var_os("CARGO_FEATURE_DEV_QUALIFICATION").is_some() {
        "installed-dev"
    } else if std::env::var_os("CARGO_FEATURE_INSTALLED").is_some() {
        "installed"
    } else {
        match std::env::var("BIM_DISTRIBUTION").as_deref() {
            Ok("installed") => "installed",
            Ok("installed-dev") => "installed-dev",
            Ok("installed-pilot") => "installed-pilot",
            _ => "portable",
        }
    };
    println!("cargo:rustc-env=BIM_DISTRIBUTION={distribution}");
    println!("cargo:rerun-if-env-changed=BIM_DISTRIBUTION");

    // The GNU resource compiler (x86_64-w64-mingw32-windres), like the GNU linker,
    // receives paths through the ANSI code page and cannot open files whose names
    // contain non-ASCII bytes. This project folder contains Icelandic characters
    // ("Yfirferð ..."), so the icon referenced by the generated .rc would be
    // unreadable. Stage the icon onto the ASCII build path and point tauri-build
    // at the staged copy.
    let manifest_dir = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    let out_dir = PathBuf::from(std::env::var("OUT_DIR").unwrap());
    let staged_icon = out_dir.join("app-icon.ico");
    let src_icon = manifest_dir.join("icons").join("icon.ico");
    if src_icon.exists() {
        if let Err(err) = std::fs::copy(&src_icon, &staged_icon) {
            println!("cargo:warning=could not stage icon: {err}");
        }
    }
    println!("cargo:rerun-if-changed=icons/icon.ico");

    let windows = tauri_build::WindowsAttributes::new().window_icon_path(&staged_icon);
    let attributes = tauri_build::Attributes::new().windows_attributes(windows);
    tauri_build::try_build(attributes).expect("tauri-build failed");

    // Ensure *test* binaries also embed the Common-Controls v6 side-by-side
    // manifest that tauri-build generates for the application binary.
    //
    // Why: `tauri-plugin-dialog` -> `rfd` statically imports
    // `comctl32.dll!TaskDialogIndirect`, which only the v6 common controls
    // (activated by a `Microsoft.Windows.Common-Controls` 6.0.0.0 manifest)
    // export. tauri-build adds the manifest resource only via
    // `cargo:rustc-link-arg-bins`, so an un-manifested console test binary
    // binds the legacy `comctl32.dll` v5 and fails at load with
    // STATUS_ENTRYPOINT_NOT_FOUND (0xC0000139) before a single test runs.
    // Linking the same resource archive into test targets fixes the GNU
    // test-runtime failure without MSVC and without disabling any tests.
    //
    // Two scoped directives, so the application binary is never linked twice:
    //   * `rustc-link-search` lets the `#[cfg(test)]` `#[link]` anchor in
    //     `lib.rs` find the archive for the *lib unit-test* binary.
    //   * `rustc-link-arg-tests` covers integration tests and benches.
    // tauri-build keeps ownership of the application binary via `--bins`.
    // Linking the archive into every target instead would make the GNU linker
    // report `.rsrc merge failure` (duplicate manifest/icon).
    #[cfg(windows)]
    {
        let out_dir = PathBuf::from(std::env::var("OUT_DIR").unwrap());
        let resource = out_dir.join("libresource.a");
        if resource.exists() {
            println!("cargo:rustc-link-search=native={}", out_dir.display());
            println!("cargo:rustc-link-arg-tests={}", resource.display());
        } else {
            println!(
                "cargo:warning=test manifest resource not found at {}; \
                 cargo test may fail with STATUS_ENTRYPOINT_NOT_FOUND",
                resource.display()
            );
        }
    }
}
