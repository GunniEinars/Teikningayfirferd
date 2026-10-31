; WP7-R R4 - engine upgrade hygiene.
;
; The frozen analysis engine is application-owned: every file under
; "$INSTDIR\engine" is written by this installer. A previous release's engine
; files are not overwritten when a file disappears from the new payload, so an
; in-place upgrade could leave an old module/DLL as an executable part of the
; new engine.
;
; Removing the application-owned engine directory immediately before the new
; payload is copied makes the installed engine exactly the new staged tree.
; Project databases, drawings, settings and review history live under
; %LOCALAPPDATA% (and the DEV/qualification data root), never under $INSTDIR,
; so user data is not touched.
;
; Recovery: if installation is interrupted after this removal, the installed
; engine is absent and the application fails closed until the installer is run
; again. Re-running the same or a newer installer restores a complete engine.
!macro NSIS_HOOK_PREINSTALL
  StrCmp "$INSTDIR" "" engine_upgrade_no_installdir
    RMDir /r "$INSTDIR\engine"
  engine_upgrade_no_installdir:
!macroend
