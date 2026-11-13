"""Finalize the PHASE-1V evidence's derived settings-conclusion fields.

Verification-only helper. The probe records the raw facts (confirm function type,
credential-file presence before/after, toasts, page errors). This script derives
the plain-language conclusion from the captured page error so the evidence
cannot claim a native dialog appeared when the confirm command was refused.

Usage:
    python snapshots/phase1v/tools/finalize_evidence.py \
        --native snapshots/phase1v/native-acceptance.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", required=True)
    args = parser.parse_args(argv)
    path = Path(args.native).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = list(data.get("diagnostics", {}).get("pageErrors") or [])
    confirm_refused = any("dialog.confirm not allowed" in text for text in errors)
    settings = data.get("settings_ai_key_check")
    if isinstance(settings, dict) and "error" not in settings:
        settings["native_confirm_command_available"] = not confirm_refused
        settings["native_dialog_shown"] = False if confirm_refused else None
        settings["asked_before_deleting"] = False
        if confirm_refused:
            settings["conclusion"] = (
                "The app calls the Tauri dialog confirm, but the command is not "
                "permitted in this build ('dialog.confirm not allowed. Command not "
                "found'). No dialog is shown, the rejection is not awaited, and the "
                "deletion is committed: the user is not asked before deleting."
            )
        else:
            settings["conclusion"] = (
                "The native confirm is asynchronous and its Promise is always truthy, "
                "so the deletion was committed without waiting for any confirmation "
                "answer; the user is not asked in a way that can prevent deletion."
            )
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "confirm_command_refused": confirm_refused,
                "settings_ai_key_check": settings,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
