Unicode true
RequestExecutionLevel user
SetCompressor /SOLID zlib

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "nsDialogs.nsh"

!define NEXT_THUMB_CLSID "{89D87778-B0A6-4CF1-BC6F-303D8EBBA1A3}"
!define THUMB_HANDLER "{E357FCCD-A995-4576-B01F-234630154E96}"
!define NEXT_APP "Software\Classes\Applications\Avvia-Next.exe"
!define NEXT_PROJECT "Software\Classes\AutomAzioneHC.Next.Project"
!define NEXT_IMAGE "Software\Classes\AutomAzioneHC.Next.Image"
!define NEXT_CAPS "Software\AutomAzioneHC-Next\Capabilities"
!define NEXT_THUMB "Software\Classes\CLSID\${NEXT_THUMB_CLSID}\InprocServer32"

!macro RegisterImageType EXT
  WriteRegStr HKCU "${NEXT_APP}\SupportedTypes" "${EXT}" ""
  WriteRegStr HKCU "${NEXT_CAPS}\FileAssociations" "${EXT}" "AutomAzioneHC.Next.Image"
  WriteRegStr HKCU "Software\Classes\${EXT}\OpenWithProgids" "AutomAzioneHC.Next.Image" ""
!macroend
!macro RemoveImageType EXT
  DeleteRegValue HKCU "Software\Classes\${EXT}\OpenWithProgids" "AutomAzioneHC.Next.Image"
!macroend
!macro RegisterShell
  WriteRegStr HKCU "${NEXT_APP}" "FriendlyAppName" "AutomAzioneHC Next"
  WriteRegStr HKCU "${NEXT_APP}\DefaultIcon" "" '"$INSTDIR\Avvia-Next.exe",0'
  WriteRegStr HKCU "${NEXT_APP}" "TypeOverlay" '"$INSTDIR\Avvia-Next.exe",-1'
  WriteRegStr HKCU "${NEXT_APP}\shell\open\command" "" '"$INSTDIR\Avvia-Next.exe" "%1"'
  WriteRegStr HKCU "${NEXT_PROJECT}" "" "Progetto AutomAzioneHC Next"
  WriteRegStr HKCU "${NEXT_PROJECT}\DefaultIcon" "" '"$INSTDIR\Avvia-Next.exe",0'
  WriteRegStr HKCU "${NEXT_PROJECT}" "TypeOverlay" '"$INSTDIR\Avvia-Next.exe",-1'
  WriteRegStr HKCU "${NEXT_PROJECT}\shell\open\command" "" '"$INSTDIR\Avvia-Next.exe" "%1"'
  WriteRegStr HKCU "${NEXT_IMAGE}" "" "Immagine AutomAzioneHC Next"
  WriteRegStr HKCU "${NEXT_IMAGE}\DefaultIcon" "" '"$INSTDIR\Avvia-Next.exe",0'
  WriteRegStr HKCU "${NEXT_IMAGE}" "TypeOverlay" '"$INSTDIR\Avvia-Next.exe",-1'
  WriteRegStr HKCU "${NEXT_IMAGE}\shell\open\command" "" '"$INSTDIR\Avvia-Next.exe" "%1"'
  WriteRegStr HKCU "Software\Classes\.aahc\OpenWithProgids" "AutomAzioneHC.Next.Project" ""
  WriteRegStr HKCU "${NEXT_CAPS}" "ApplicationName" "AutomAzioneHC Next"
  WriteRegStr HKCU "${NEXT_CAPS}" "ApplicationDescription" "AutomAzioneHC Next"
  WriteRegStr HKCU "${NEXT_CAPS}\FileAssociations" ".aahc" "AutomAzioneHC.Next.Project"
  WriteRegStr HKCU "Software\RegisteredApplications" "AutomAzioneHC Next" "${NEXT_CAPS}"
  !insertmacro RegisterImageType ".png"
  !insertmacro RegisterImageType ".jpg"
  !insertmacro RegisterImageType ".jpeg"
  !insertmacro RegisterImageType ".webp"
  !insertmacro RegisterImageType ".bmp"
  !insertmacro RegisterImageType ".tif"
  !insertmacro RegisterImageType ".tiff"
  !insertmacro RegisterImageType ".gif"
  !insertmacro RegisterImageType ".ico"
  !insertmacro RegisterImageType ".avif"
  WriteRegStr HKCU "${NEXT_THUMB}" "" "$INSTDIR\shell\NextThumbnail.dll"
  WriteRegStr HKCU "${NEXT_THUMB}" "ThreadingModel" "Apartment"
  ; Keep an existing project thumbnail handler, including the stable version's.
  ReadRegStr $0 HKCR ".aahc\ShellEx\${THUMB_HANDLER}" ""
  StrCmp $0 "" 0 +2
    WriteRegStr HKCU "Software\Classes\.aahc\ShellEx\${THUMB_HANDLER}" "" "${NEXT_THUMB_CLSID}"
  ReadRegStr $0 HKCR "SystemFileAssociations\.aahc\ShellEx\${THUMB_HANDLER}" ""
  StrCmp $0 "" 0 +2
    WriteRegStr HKCU "Software\Classes\SystemFileAssociations\.aahc\ShellEx\${THUMB_HANDLER}" "" "${NEXT_THUMB_CLSID}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
!macroend
!macro UnregisterShell
  ReadRegStr $0 HKCU "Software\Classes\.aahc\ShellEx\${THUMB_HANDLER}" ""
  StrCmp $0 "${NEXT_THUMB_CLSID}" 0 +2
    DeleteRegKey HKCU "Software\Classes\.aahc\ShellEx\${THUMB_HANDLER}"
  ReadRegStr $0 HKCU "Software\Classes\SystemFileAssociations\.aahc\ShellEx\${THUMB_HANDLER}" ""
  StrCmp $0 "${NEXT_THUMB_CLSID}" 0 +2
    DeleteRegKey HKCU "Software\Classes\SystemFileAssociations\.aahc\ShellEx\${THUMB_HANDLER}"
  DeleteRegKey HKCU "Software\Classes\CLSID\${NEXT_THUMB_CLSID}"
  DeleteRegValue HKCU "Software\Classes\.aahc\OpenWithProgids" "AutomAzioneHC.Next.Project"
  !insertmacro RemoveImageType ".png"
  !insertmacro RemoveImageType ".jpg"
  !insertmacro RemoveImageType ".jpeg"
  !insertmacro RemoveImageType ".webp"
  !insertmacro RemoveImageType ".bmp"
  !insertmacro RemoveImageType ".tif"
  !insertmacro RemoveImageType ".tiff"
  !insertmacro RemoveImageType ".gif"
  !insertmacro RemoveImageType ".ico"
  !insertmacro RemoveImageType ".avif"
  DeleteRegKey HKCU "${NEXT_APP}"
  DeleteRegKey HKCU "${NEXT_PROJECT}"
  DeleteRegKey HKCU "${NEXT_IMAGE}"
  DeleteRegKey HKCU "${NEXT_CAPS}"
  DeleteRegValue HKCU "Software\RegisteredApplications" "AutomAzioneHC Next"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
!macroend

!ifndef APP_VERSION
  !error "APP_VERSION is required"
!endif
!ifndef STAGE_DIR
  !error "STAGE_DIR is required"
!endif
!ifndef SETUP_OUT
  !error "SETUP_OUT is required"
!endif
!ifndef UNINSTALL_MANIFEST
  !error "UNINSTALL_MANIFEST is required"
!endif
!ifndef VC_REDIST
  !error "VC_REDIST is required"
!endif
!ifndef ICON_FILE
  !error "ICON_FILE is required"
!endif

Name "AutomAzioneHC Next ${APP_VERSION}"
OutFile "${SETUP_OUT}"
InstallDir "$LOCALAPPDATA\Programs\AutomAzioneHC-Next"
SetOverwrite on
ShowInstDetails show
ShowUninstDetails show
VIProductVersion "0.1.0.8"
VIAddVersionKey "ProductName" "AutomAzioneHC Next"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "FileVersion" "0.1.0.8"
VIAddVersionKey "FileDescription" "AutomAzioneHC Next Setup"
VIAddVersionKey "LegalCopyright" "AutomAzioneHC contributors"

!define MUI_ICON "${ICON_FILE}"
!define MUI_UNICON "${ICON_FILE}"
!define MUI_ABORTWARNING
!define MUI_LANGDLL_WINDOWTITLE "$(INSTALLER_LANGUAGE_TITLE)"
!define MUI_LANGDLL_INFO "$(INSTALLER_LANGUAGE_INFO)"
!define MUI_LANGDLL_ALLLANGUAGES
!define MUI_LANGDLL_REGISTRY_ROOT "HKCU"
!define MUI_LANGDLL_REGISTRY_KEY "Software\AutomAzioneHC-Next\Install"
!define MUI_LANGDLL_REGISTRY_VALUENAME "Language"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Avvia-Next.exe"
Var DonationQrHandle
Var DonationLink
Var DonationHeading
Var DonationHeadingFont
Var DonationBody
Var DonationBodyFont
Var DonationLinkFont
Var DonationFooter
Var AppLanguageCode
Var DesktopShortcutCheckbox
Page custom DonationPageShow DonationPageLeave
!define MUI_PAGE_HEADER_TEXT "GPL-3.0-or-later"
!insertmacro MUI_PAGE_LICENSE "${STAGE_DIR}\LICENSE"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_SHOW FinishPageShow
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE FinishPageLeave
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "Italian"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "Hindi"
!insertmacro MUI_LANGUAGE "Spanish"
!insertmacro MUI_LANGUAGE "Arabic"
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_LANGUAGE "PortugueseBR"
!insertmacro MUI_LANGUAGE "Indonesian"
!insertmacro MUI_LANGUAGEEX "${__FILEDIR__}\languages" "Bengali"
!insertmacro MUI_LANGUAGEEX "${__FILEDIR__}\languages" "Urdu"
!include "installer-localization.nsh"

Function .onInit
  SetShellVarContext current
  SetRegView 64
  !define MUI_LANGDLL_ALWAYSSHOW
  !insertmacro MUI_LANGDLL_DISPLAY
  !undef MUI_LANGDLL_ALWAYSSHOW
  Call MapAppLanguage
  InitPluginsDir
  File /oname=$PLUGINSDIR\paypal-support-qr.bmp "${__FILEDIR__}\paypal-support-qr-padded.bmp"
FunctionEnd

Function MapAppLanguage
  StrCpy $AppLanguageCode "en"
  StrCmp $LANGUAGE ${LANG_Italian} 0 +2
    StrCpy $AppLanguageCode "it"
  StrCmp $LANGUAGE ${LANG_SimpChinese} 0 +2
    StrCpy $AppLanguageCode "zh-CN"
  StrCmp $LANGUAGE ${LANG_Hindi} 0 +2
    StrCpy $AppLanguageCode "hi"
  StrCmp $LANGUAGE ${LANG_Spanish} 0 +2
    StrCpy $AppLanguageCode "es"
  StrCmp $LANGUAGE ${LANG_Arabic} 0 +2
    StrCpy $AppLanguageCode "ar"
  StrCmp $LANGUAGE ${LANG_French} 0 +2
    StrCpy $AppLanguageCode "fr"
  StrCmp $LANGUAGE ${LANG_Bengali} 0 +2
    StrCpy $AppLanguageCode "bn"
  StrCmp $LANGUAGE ${LANG_PortugueseBR} 0 +2
    StrCpy $AppLanguageCode "pt-BR"
  StrCmp $LANGUAGE ${LANG_Indonesian} 0 +2
    StrCpy $AppLanguageCode "id"
  StrCmp $LANGUAGE ${LANG_Urdu} 0 +2
    StrCpy $AppLanguageCode "ur"
FunctionEnd

Function DonationPageShow
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}
  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 8u 5u 299u 20u "$(DONATION_HEADING)"
  Pop $DonationHeading
  CreateFont $DonationHeadingFont "Segoe UI" 11 700
  SendMessage $DonationHeading ${WM_SETFONT} $DonationHeadingFont 1
  SetCtlColors $DonationHeading "800080" "transparent"
  StrCmp $LANGUAGE ${LANG_Arabic} donation_body_rtl
  StrCmp $LANGUAGE ${LANG_Urdu} donation_body_rtl
  ${NSD_CreateLabel} 8u 28u 164u 108u "$(DONATION_BODY)"
  Goto donation_body_created
donation_body_rtl:
  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_RIGHT}" 0x0 8u 28u 164u 108u "$(DONATION_BODY)"
donation_body_created:
  Pop $DonationBody
  CreateFont $DonationBodyFont "Segoe UI" 9 700
  SendMessage $DonationBody ${WM_SETFONT} $DonationBodyFont 1
  SetCtlColors $DonationBody "1E5AA8" "transparent"
  ${NSD_CreateBitmap} 182u 14u 92u 96u ""
  Pop $0
  ${NSD_SetStretchedBitmap} $0 "$PLUGINSDIR\paypal-support-qr.bmp" $DonationQrHandle
  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 174u 108u 110u 12u "paypal.me/6Sh6in6"
  Pop $DonationLink
  CreateFont $DonationLinkFont "Segoe UI" 9 700 /UNDERLINE
  SendMessage $DonationLink ${WM_SETFONT} $DonationLinkFont 1
  SetCtlColors $DonationLink "1E5AA8" "transparent"
  ${NSD_OnClick} $DonationLink DonationLinkClicked
  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}" 0x0 8u 127u 299u 12u "$(DONATION_FOOTER)"
  Pop $DonationFooter
  SendMessage $DonationFooter ${WM_SETFONT} $DonationBodyFont 1
  SetCtlColors $DonationFooter "1E5AA8" "transparent"
  nsDialogs::Show
FunctionEnd

Function DonationLinkClicked
  ExecShell "open" "https://paypal.me/6Sh6in6"
FunctionEnd

Function DonationPageLeave
  ${NSD_FreeBitmap} $DonationQrHandle
FunctionEnd

Function FinishPageShow
  ${NSD_CreateCheckbox} 120u 110u 195u 12u "$(DESKTOP_SHORTCUT_LABEL)"
  Pop $DesktopShortcutCheckbox
  ClearErrors
  ReadRegDWORD $0 HKCU "Software\AutomAzioneHC-Next\Install" "DesktopShortcut"
  ${If} ${Errors}
    ${NSD_Check} $DesktopShortcutCheckbox
  ${ElseIf} $0 == 1
    ${NSD_Check} $DesktopShortcutCheckbox
  ${EndIf}
FunctionEnd

Function FinishPageLeave
  ${NSD_GetState} $DesktopShortcutCheckbox $0
  ${If} $0 == ${BST_CHECKED}
    CreateShortcut "$DESKTOP\AutomAzioneHC Next.lnk" "$INSTDIR\Avvia-Next.exe" "" "$INSTDIR\assets\automazionehc.ico"
    WriteRegDWORD HKCU "Software\AutomAzioneHC-Next\Install" "DesktopShortcut" 1
  ${Else}
    Delete "$DESKTOP\AutomAzioneHC Next.lnk"
    WriteRegDWORD HKCU "Software\AutomAzioneHC-Next\Install" "DesktopShortcut" 0
  ${EndIf}
FunctionEnd

Function EnsureRuntime
  SetRegView 64
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Installed"
  StrCmp $0 1 0 install_runtime
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Major"
  IntCmp $0 14 check_minor install_runtime runtime_ok
check_minor:
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Minor"
  IntCmp $0 52 runtime_ok install_runtime runtime_ok
install_runtime:
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File /oname=vc_redist.x64.exe "${VC_REDIST}"
  ClearErrors
  ExecShellWait "runas" "$PLUGINSDIR\vc_redist.x64.exe" "/install /quiet /norestart" SW_HIDE
  IfErrors runtime_failed
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Installed"
  StrCmp $0 1 0 runtime_failed
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Major"
  IntCmp $0 14 verify_minor runtime_failed runtime_ok
verify_minor:
  ReadRegDWORD $0 HKLM "SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Minor"
  IntCmp $0 52 runtime_ok runtime_failed runtime_ok
runtime_failed:
  MessageBox MB_ICONSTOP "$(VC_RUNTIME_FAILURE)"
  Abort
runtime_ok:
FunctionEnd

Section "AutomAzioneHC Next" SEC_MAIN
  SectionIn RO
  Call EnsureRuntime
  SetOutPath "$INSTDIR"
  File /r "${STAGE_DIR}\*"
  !insertmacro RegisterShell
  CreateDirectory "$LOCALAPPDATA\AutomAzioneHC-Next"
  IfFileExists "$LOCALAPPDATA\AutomAzioneHC-Next\language.json" language_saved 0
  FileOpen $0 "$LOCALAPPDATA\AutomAzioneHC-Next\language.json" w
  FileWrite $0 '{"language":"$AppLanguageCode"}'
  FileClose $0
language_saved:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\AutomAzioneHC-Next\Install" "InstallPath" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "DisplayName" "AutomAzioneHC Next"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "DisplayIcon" '"$INSTDIR\assets\automazionehc.ico",0'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "Publisher" "AutomAzioneHC"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next" "NoRepair" 1
  CreateDirectory "$SMPROGRAMS\AutomAzioneHC Next"
  CreateShortcut "$SMPROGRAMS\AutomAzioneHC Next\AutomAzioneHC Next.lnk" "$INSTDIR\Avvia-Next.exe" "" "$INSTDIR\assets\automazionehc.ico"
  CreateShortcut "$SMPROGRAMS\AutomAzioneHC Next\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  !insertmacro UnregisterShell
  Delete "$DESKTOP\AutomAzioneHC Next.lnk"
  Delete "$SMPROGRAMS\AutomAzioneHC Next\AutomAzioneHC Next.lnk"
  Delete "$SMPROGRAMS\AutomAzioneHC Next\Uninstall.lnk"
  RMDir "$SMPROGRAMS\AutomAzioneHC Next"
  !include "${UNINSTALL_MANIFEST}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC-Next"
  DeleteRegKey HKCU "Software\AutomAzioneHC-Next\Install"
SectionEnd
