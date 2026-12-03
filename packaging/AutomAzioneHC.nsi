# -*- coding: utf-8 -*-
Unicode true
RequestExecutionLevel user
SetCompressor /SOLID zlib

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "nsDialogs.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "0.1.0"
!endif
!ifndef STAGE_DIR
  !error "Pass STAGE_DIR when compiling the installer."
!endif
!ifndef SETUP_OUT
  !define SETUP_OUT "AutomAzioneHC-Setup.exe"
!endif
!ifndef INSTALL_MANIFEST
  !error "Pass INSTALL_MANIFEST when compiling the installer."
!endif
!ifndef QR_IMAGE
  !error "Pass QR_IMAGE with the PayPal QR bitmap when compiling the installer."
!endif
!ifndef VC_REDIST_FILE
  !error "Pass VC_REDIST_FILE with the official Microsoft Visual C++ x64 redistributable."
!endif
!include "${INSTALL_MANIFEST}"

Name "AutomAzioneHC ${APP_VERSION}"
OutFile "${SETUP_OUT}"
InstallDir "$LOCALAPPDATA\Programs\AutomAzioneHC"
InstallDirRegKey HKCU "Software\AutomAzioneHC\Install" "InstallPath"
ShowInstDetails show
ShowUnInstDetails show

!define MUI_ABORTWARNING
!define MUI_ICON "${STAGE_DIR}\_internal\assets\automazionehc.ico"
!define MUI_UNICON "${STAGE_DIR}\_internal\assets\automazionehc.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\AutomAzioneHC.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Avvia AutomAzioneHC"
Var DesktopShortcutCheckbox
Var DonationQrControl
Var DonationQrHandle
Var DonationLink
Var DonationHeading
Var DonationHeadingFont
Var DonationBody
Var DonationBodyFont
Var DonationLinkFont
Var DonationFooter
Page custom DonationPageShow DonationPageLeave
!define MUI_PAGE_HEADER_TEXT "Licenza GPL-3.0-or-later"
!define MUI_PAGE_HEADER_SUBTEXT "Leggi la licenza del programma. Per proseguire devi accettarne i termini."
!insertmacro MUI_PAGE_LICENSE "${STAGE_DIR}\_internal\LICENSE"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirectoryPageLeave
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_SHOW FinishPageShow
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE FinishPageLeave
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Italian"

Function .onInit
  InitPluginsDir
  File /oname=$PLUGINSDIR\paypal-support-qr.bmp "${QR_IMAGE}"
  File /oname=$PLUGINSDIR\vc_redist.x64.exe "${VC_REDIST_FILE}"
  File /oname=$PLUGINSDIR\RegistrationHelper.exe "${STAGE_DIR}\_internal\shell_preview\RegistrationHelper.exe"
FunctionEnd

Function DonationPageShow
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 8u 5u 299u 20u "Il programma è gratis e open source. Il caffè, purtroppo, no."
  Pop $DonationHeading
  CreateFont $DonationHeadingFont "Segoe UI" 11 700
  SendMessage $DonationHeading ${WM_SETFONT} $DonationHeadingFont 1
  SetCtlColors $DonationHeading "800080" "transparent"

  ${NSD_CreateLabel} 8u 28u 164u 108u "Se AutomAzioneHC ti evita$\r$\nqualche clic o il mouse in sciopero,$\r$\npuoi sostenere sviluppo e$\r$\nmanutenzione.$\r$\nAnche 2 spicci fanno la differenza.$\r$\n$\r$\nÈ facoltativo: premi Avanti$\r$\nper continuare senza donare.$\r$\nNiente paywall, niente ricatto$\r$\ncyberpunk."
  Pop $DonationBody
  CreateFont $DonationBodyFont "Segoe UI" 9 700
  SendMessage $DonationBody ${WM_SETFONT} $DonationBodyFont 1
  SetCtlColors $DonationBody "1E5AA8" "transparent"

  ${NSD_CreateBitmap} 182u 14u 92u 96u ""
  Pop $DonationQrControl
  ${NSD_SetStretchedBitmap} $DonationQrControl "$PLUGINSDIR\paypal-support-qr.bmp" $DonationQrHandle

  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 174u 108u 110u 12u "paypal.me/6Sh6in6"
  Pop $DonationLink
  CreateFont $DonationLinkFont "Segoe UI" 9 700 /UNDERLINE
  SendMessage $DonationLink ${WM_SETFONT} $DonationLinkFont 1
  SetCtlColors $DonationLink "1E5AA8" "transparent"
  ${NSD_OnClick} $DonationLink DonationLinkClicked

  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}" 0x0 8u 127u 299u 12u "Grazie per la collaborazione e goditi il programma."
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

Function DirectoryPageLeave
  ReadRegStr $1 HKCU "Software\AutomAzioneHC\Install" "InstallPath"
  StrCmp $1 "" directory_path_accepted
  GetFullPathName $1 "$1"
  GetFullPathName $2 "$INSTDIR"
  StrCmp $1 $2 directory_path_accepted
  MessageBox MB_ICONEXCLAMATION|MB_OK "AutomAzioneHC è già installato in:$\r$\n$1$\r$\nPer aggiornare questa installazione, scegli la stessa cartella. Per spostarla, disinstalla prima la versione esistente."
  Abort
directory_path_accepted:
FunctionEnd

Function FinishPageShow
  ${NSD_CreateCheckbox} 120u 110u 195u 12u "Crea un collegamento sul Desktop"
  Pop $DesktopShortcutCheckbox
  ClearErrors
  ReadRegDWORD $0 HKCU "Software\AutomAzioneHC\Install" "DesktopShortcut"
  ${If} ${Errors}
    ${NSD_Check} $DesktopShortcutCheckbox
  ${ElseIf} $0 == 1
    ${NSD_Check} $DesktopShortcutCheckbox
  ${Else}
    ${NSD_Uncheck} $DesktopShortcutCheckbox
  ${EndIf}
FunctionEnd

Function FinishPageLeave
  ${NSD_GetState} $DesktopShortcutCheckbox $0
  ${If} $0 == ${BST_CHECKED}
    CreateShortcut "$DESKTOP\AutomAzioneHC.lnk" "$INSTDIR\AutomAzioneHC.exe" "" "$INSTDIR\_internal\assets\automazionehc.ico"
    WriteRegDWORD HKCU "Software\AutomAzioneHC\Install" "DesktopShortcut" 1
  ${Else}
    Delete "$DESKTOP\AutomAzioneHC.lnk"
    WriteRegDWORD HKCU "Software\AutomAzioneHC\Install" "DesktopShortcut" 0
  ${EndIf}
FunctionEnd

Function un.onInit
  ReadRegStr $0 HKCU "Software\AutomAzioneHC\Install" "InstallPath"
  StrCmp $0 "" un_invalid_install_path
  GetFullPathName $0 "$0"
  GetFullPathName $1 "$INSTDIR"
  StrCmp $0 "$1" un_valid_install_path
un_invalid_install_path:
  MessageBox MB_ICONSTOP|MB_OK "Percorso installazione non valido o non riconosciuto. Per sicurezza non è stato rimosso alcun file."
  Abort
un_valid_install_path:
  StrCpy $INSTDIR $0
FunctionEnd

Section "AutomAzioneHC"
  SetShellVarContext current
  SetRegView 64

  ExecWait '"$PLUGINSDIR\RegistrationHelper.exe" /install-vc-runtime "$PLUGINSDIR\vc_redist.x64.exe"' $0
  ${If} $0 != 0
    MessageBox MB_ICONSTOP "Installazione del prerequisito Visual C++ non riuscita (codice $0). L'app non è stata installata. Se la richiesta UAC è stata annullata, riesegui l'installer e approva il componente Microsoft necessario."
    Abort
  ${EndIf}

  SetOutPath "$INSTDIR"
  File /r "${STAGE_DIR}\*"

  ExecWait '"$INSTDIR\_internal\shell_preview\RegistrationHelper.exe" /install "$INSTDIR"' $0
  ${If} $0 != 0
    SetOutPath "$TEMP"
    Delete "$INSTDIR\Uninstall.exe"
    !insertmacro RemovePackagedFiles
    Delete "$SMPROGRAMS\AutomAzioneHC\AutomAzioneHC.lnk"
    Delete "$SMPROGRAMS\AutomAzioneHC\Disinstalla AutomAzioneHC.lnk"
    RMDir "$SMPROGRAMS\AutomAzioneHC"
    MessageBox MB_ICONSTOP "Impossibile registrare AutomAzioneHC per questo utente. Nessuna associazione predefinita è stata modificata. Codice: $0"
    Abort
  ${EndIf}

  WriteRegStr HKCU "Software\AutomAzioneHC\Install" "InstallPath" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "DisplayName" "AutomAzioneHC"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "Publisher" "AutomAzioneHC"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC" "NoRepair" 1
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  CreateDirectory "$SMPROGRAMS\AutomAzioneHC"
  CreateShortcut "$SMPROGRAMS\AutomAzioneHC\AutomAzioneHC.lnk" "$INSTDIR\AutomAzioneHC.exe" "" "$INSTDIR\_internal\assets\automazionehc.ico"
  CreateShortcut "$SMPROGRAMS\AutomAzioneHC\Disinstalla AutomAzioneHC.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  SetOutPath "$TEMP"
  ExecWait '"$INSTDIR\_internal\shell_preview\RegistrationHelper.exe" /uninstall "$INSTDIR"' $0
  ${If} $0 == 1
    MessageBox MB_ICONSTOP "Non è stato possibile ripristinare in sicurezza le registrazioni Windows. I file non sono stati rimossi. Codice: $0"
    Abort
  ${ElseIf} $0 == 2
    MessageBox MB_ICONEXCLAMATION "Alcuni valori Windows erano stati modificati dopo l'installazione e sono stati lasciati intatti. Il backup è conservato in %LOCALAPPDATA%\AutomAzioneHC."
  ${EndIf}

  ReadRegStr $1 HKCU "Software\AutomAzioneHC\Install" "InstallPath"
  ReadRegDWORD $2 HKCU "Software\AutomAzioneHC\Install" "DesktopShortcut"
  ${If} $1 == $INSTDIR
    DeleteRegKey HKCU "Software\AutomAzioneHC\Install"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AutomAzioneHC"
  ${EndIf}
  Delete "$SMPROGRAMS\AutomAzioneHC\AutomAzioneHC.lnk"
  Delete "$SMPROGRAMS\AutomAzioneHC\Disinstalla AutomAzioneHC.lnk"
  ${If} $2 == 1
    Delete "$DESKTOP\AutomAzioneHC.lnk"
  ${EndIf}
  RMDir "$SMPROGRAMS\AutomAzioneHC"
  Delete "$INSTDIR\Uninstall.exe"
  !insertmacro RemovePackagedFiles
SectionEnd
