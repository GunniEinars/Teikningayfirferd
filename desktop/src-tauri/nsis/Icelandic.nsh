; Icelandic (íslenzk) translations for the NSIS messages that the Tauri
; bundler adds on top of the standard NSIS language file.
;
; Tauri 2 ships no Icelandic `.nsh`, so this file supplies the few custom
; `LangString`s it needs. It is referenced from
; `tauri.installer.conf.json` -> `bundle.windows.nsis.customLanguageFiles`,
; and the standard NSIS "Icelandic" language (Contrib\Language files\
; Icelandic.nlf) provides the built-in pages (Velkomin / Setja upp / Ljúka).
;
; The `LANG_ICELANDIC` constant and the `$0`/`$1`/`$R4` register references are
; defined/owned by NSIS and are preserved verbatim. `{{product_name}}`,
; `${PRODUCTNAME}` and `${VERSION}` are rendered by the Tauri bundler.

LangString addOrReinstall ${LANG_ICELANDIC} "Bæta við / enduruppsetja íhluti"
LangString alreadyInstalled ${LANG_ICELANDIC} "Þegar uppsett"
LangString alreadyInstalledLong ${LANG_ICELANDIC} "${PRODUCTNAME} ${VERSION} er þegar uppsett á þessari tölvu. Veldu aðgerðina sem þú vilt gera og ýttu á Næsta til að halda áfram."
LangString appRunning ${LANG_ICELANDIC} "{{product_name}} er í gangi! Lokaðu forritinu og reyndu svo aftur."
LangString appRunningOkKill ${LANG_ICELANDIC} "{{product_name}} er í gangi!$\nÝttu á Í lagi til að loka því"
LangString chooseMaintenanceOption ${LANG_ICELANDIC} "Veldu viðhaldsaðgerðina sem á að framkvæma."
LangString choowHowToInstall ${LANG_ICELANDIC} "Veldu hvernig þú vilt setja upp ${PRODUCTNAME}."
LangString createDesktop ${LANG_ICELANDIC} "Búa til flýtileið á skjáborði"
LangString dontUninstall ${LANG_ICELANDIC} "Ekki fjarlægja"
LangString dontUninstallDowngrade ${LANG_ICELANDIC} "Ekki fjarlægja (afturför án fjarlægingar er óheimil í þessum uppsetningarpakka)"
LangString failedToKillApp ${LANG_ICELANDIC} "Mistókst að loka {{product_name}}. Lokaðu forritinu og reyndu svo aftur"
LangString installingWebview2 ${LANG_ICELANDIC} "Set upp WebView2..."
LangString newerVersionInstalled ${LANG_ICELANDIC} "Nýrri útgáfa af ${PRODUCTNAME} er þegar uppsett! Ekki er mælt með að setja upp eldri útgáfu. Ef þú vilt samt setja upp þessa eldri útgáfu er betra að fjarlægja núverandi útgáfu fyrst. Veldu aðgerðina sem þú vilt gera og ýttu á Næsta til að halda áfram."
LangString older ${LANG_ICELANDIC} "eldri"
LangString olderOrUnknownVersionInstalled ${LANG_ICELANDIC} "Útgáfa $R4 af ${PRODUCTNAME} er uppsett á kerfinu. Mælt er með að fjarlægja núverandi útgáfu áður en ný er sett upp. Veldu aðgerðina sem þú vilt gera og ýttu á Næsta til að halda áfram."
LangString silentDowngrades ${LANG_ICELANDIC} "Afturför er óheimil í þessum uppsetningarpakka; ekki er hægt að halda áfram með þegjandi uppsetningu, notaðu uppsetningarforritið með viðmóti í staðinn.$\n"
LangString unableToUninstall ${LANG_ICELANDIC} "Mistókst að fjarlægja!"
LangString uninstallApp ${LANG_ICELANDIC} "Fjarlægja ${PRODUCTNAME}"
LangString uninstallBeforeInstalling ${LANG_ICELANDIC} "Fjarlægja fyrir uppsetningu"
LangString unknown ${LANG_ICELANDIC} "óþekkt"
LangString webview2AbortError ${LANG_ICELANDIC} "Mistókst að setja upp WebView2! Forritið getur ekki keyrt án þess. Reyndu að endurræsa uppsetningarforritið."
LangString webview2DownloadError ${LANG_ICELANDIC} "Villa: Niðurhal á WebView2 mistókst - $0"
LangString webview2DownloadSuccess ${LANG_ICELANDIC} "WebView2-sækjum var hlaðið niður"
LangString webview2Downloading ${LANG_ICELANDIC} "Hleð niður WebView2-sækjum..."
LangString webview2InstallError ${LANG_ICELANDIC} "Villa: Uppsetning WebView2 mistókst með villukóða $1"
LangString webview2InstallSuccess ${LANG_ICELANDIC} "WebView2 var sett upp"
LangString deleteAppData ${LANG_ICELANDIC} "Eyða gögnum forritsins"
