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
Var DesktopShortcutCheckbox
Var DonationQrControl
Var DonationQrHandle
Var DonationLink
Var DonationHeading
Var DonationHeadingText
Var DonationHeadingFont
Var DonationBody
Var DonationBodyText
Var DonationBodyFont
Var DonationLinkFont
Var DonationFooter
Var DonationFooterText
Var AppLanguageCombo
Var AppLanguageCode
Var DesktopShortcutLabelText
Page custom AppLanguagePageShow AppLanguagePageLeave
Page custom DonationPageShow DonationPageLeave
!define MUI_PAGE_HEADER_TEXT "GPL-3.0-or-later"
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
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "Hindi"
!insertmacro MUI_LANGUAGE "Spanish"
!insertmacro MUI_LANGUAGE "Arabic"
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_LANGUAGE "PortugueseBR"
!insertmacro MUI_LANGUAGE "Indonesian"
!include "installer-localization.nsh"

Function .onInit
  StrCpy $AppLanguageCode "it"
  InitPluginsDir
  File /oname=$PLUGINSDIR\paypal-support-qr.bmp "${QR_IMAGE}"
  File /oname=$PLUGINSDIR\vc_redist.x64.exe "${VC_REDIST_FILE}"
  File /oname=$PLUGINSDIR\RegistrationHelper.exe "${STAGE_DIR}\_internal\shell_preview\RegistrationHelper.exe"
FunctionEnd

Function AppLanguagePageShow
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}
  ${NSD_CreateLabel} 8u 8u 299u 20u "$(APP_LANG_PAGE_PROMPT)"
  Pop $1
  ${NSD_CreateDropList} 8u 33u 180u 122u ""
  Pop $AppLanguageCombo
  ${NSD_CB_AddString} $AppLanguageCombo "Italiano"
  ${NSD_CB_AddString} $AppLanguageCombo "English"
  ${NSD_CB_AddString} $AppLanguageCombo "简体中文"
  ${NSD_CB_AddString} $AppLanguageCombo "हिन्दी"
  ${NSD_CB_AddString} $AppLanguageCombo "Español"
  ${NSD_CB_AddString} $AppLanguageCombo "العربية"
  ${NSD_CB_AddString} $AppLanguageCombo "Français"
  ${NSD_CB_AddString} $AppLanguageCombo "বাংলা"
  ${NSD_CB_AddString} $AppLanguageCombo "Português (Brasil)"
  ${NSD_CB_AddString} $AppLanguageCombo "Bahasa Indonesia"
  ${NSD_CB_AddString} $AppLanguageCombo "اردو"
  ${NSD_CB_SelectStringExact} $AppLanguageCombo "Italiano"
  nsDialogs::Show
FunctionEnd

Function AppLanguagePageLeave
  ${NSD_GetText} $AppLanguageCombo $0
  StrCmp $0 "English" app_language_en
  StrCmp $0 "简体中文" app_language_zh
  StrCmp $0 "हिन्दी" app_language_hi
  StrCmp $0 "Español" app_language_es
  StrCmp $0 "العربية" app_language_ar
  StrCmp $0 "Français" app_language_fr
  StrCmp $0 "বাংলা" app_language_bn
  StrCmp $0 "Português (Brasil)" app_language_pt
  StrCmp $0 "Bahasa Indonesia" app_language_id
  StrCmp $0 "اردو" app_language_ur
  StrCpy $AppLanguageCode "it"
  StrCpy $LANGUAGE ${LANG_Italian}
  Goto app_language_done
app_language_en:
  StrCpy $AppLanguageCode "en"
  StrCpy $LANGUAGE ${LANG_English}
  Goto app_language_done
app_language_zh:
  StrCpy $AppLanguageCode "zh-CN"
  StrCpy $LANGUAGE ${LANG_SimpChinese}
  Goto app_language_done
app_language_hi:
  StrCpy $AppLanguageCode "hi"
  StrCpy $LANGUAGE ${LANG_Hindi}
  Goto app_language_done
app_language_es:
  StrCpy $AppLanguageCode "es"
  StrCpy $LANGUAGE ${LANG_Spanish}
  Goto app_language_done
app_language_ar:
  StrCpy $AppLanguageCode "ar"
  StrCpy $LANGUAGE ${LANG_Arabic}
  Goto app_language_done
app_language_fr:
  StrCpy $AppLanguageCode "fr"
  StrCpy $LANGUAGE ${LANG_French}
  Goto app_language_done
app_language_bn:
  StrCpy $AppLanguageCode "bn"
  StrCpy $LANGUAGE ${LANG_English}
  Goto app_language_done
app_language_pt:
  StrCpy $AppLanguageCode "pt-BR"
  StrCpy $LANGUAGE ${LANG_PortugueseBR}
  Goto app_language_done
app_language_id:
  StrCpy $AppLanguageCode "id"
  StrCpy $LANGUAGE ${LANG_Indonesian}
  Goto app_language_done
app_language_ur:
  StrCpy $AppLanguageCode "ur"
  StrCpy $LANGUAGE ${LANG_English}
app_language_done:
FunctionEnd

Function DonationPageShow
  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  Call LoadLocalizedInstallerText

  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}|${SS_NOTIFY}" 0x0 8u 5u 299u 20u "$DonationHeadingText"
  Pop $DonationHeading
  CreateFont $DonationHeadingFont "Segoe UI" 11 700
  SendMessage $DonationHeading ${WM_SETFONT} $DonationHeadingFont 1
  SetCtlColors $DonationHeading "800080" "transparent"

  StrCmp $AppLanguageCode "ar" donation_body_rtl
  StrCmp $AppLanguageCode "ur" donation_body_rtl
  ${NSD_CreateLabel} 8u 28u 164u 108u "$DonationBodyText"
  Goto donation_body_created
donation_body_rtl:
  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_RIGHT}" 0x0 8u 28u 164u 108u "$DonationBodyText"
donation_body_created:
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

  nsDialogs::CreateControl STATIC "${DEFAULT_STYLES}|${SS_CENTER}" 0x0 8u 127u 299u 12u "$DonationFooterText"
  Pop $DonationFooter
  SendMessage $DonationFooter ${WM_SETFONT} $DonationBodyFont 1
  SetCtlColors $DonationFooter "1E5AA8" "transparent"

  nsDialogs::Show
FunctionEnd

Function DonationLinkClicked
  ExecShell "open" "https://paypal.me/6Sh6in6"
FunctionEnd

Function LoadLocalizedInstallerText
  StrCpy $DonationHeadingText "$(DONATION_HEADING)"
  StrCpy $DonationBodyText "$(DONATION_BODY)"
  StrCpy $DonationFooterText "$(DONATION_FOOTER)"
  StrCpy $DesktopShortcutLabelText "$(DESKTOP_SHORTCUT_LABEL)"
  StrCmp $AppLanguageCode "bn" installer_text_bn
  StrCmp $AppLanguageCode "ur" installer_text_ur
  Return
installer_text_bn:
  StrCpy $DonationHeadingText "প্রোগ্রামটি বিনামূল্যে ও ওপেন সোর্স। কফি, দুর্ভাগ্যবশত, নয়।"
  StrCpy $DonationBodyText "AutomAzioneHC আপনার$\r$\nকয়েকটি ক্লিক বাঁচালে বা$\r$\nমাউস ধর্মঘট করলে সাহায্য করলে,$\r$\nআপনি উন্নয়ন ও রক্ষণাবেক্ষণে$\r$\nসহায়তা করতে পারেন। অল্প অর্থও$\r$\nপার্থক্য গড়ে।$\r$\n$\r$\nঅনুদান ঐচ্ছিক: অনুদান ছাড়াই$\r$\nচালিয়ে যেতে Next চাপুন।$\r$\nকোনো পেওয়াল বা সাইবারপাঙ্ক$\r$\nজবরদস্তি নেই।"
  StrCpy $DonationFooterText "সহযোগিতার জন্য ধন্যবাদ, প্রোগ্রামটি উপভোগ করুন।"
  StrCpy $DesktopShortcutLabelText "ডেস্কটপ শর্টকাট তৈরি করুন"
  Return
installer_text_ur:
  StrCpy $DonationHeadingText "یہ پروگرام مفت اور اوپن سورس ہے۔ افسوس، کافی نہیں۔"
  StrCpy $DonationBodyText "اگر AutomAzioneHC آپ کے$\r$\nچند کلکس بچاتا ہے یا ماؤس کی$\r$\nہڑتال کے دوران مدد دیتا ہے، تو$\r$\nآپ اس کی ترقی اور دیکھ بھال میں$\r$\nتعاون کر سکتے ہیں۔ تھوڑی سی$\r$\nرقم بھی فرق ڈالتی ہے۔$\r$\n$\r$\nعطیہ اختیاری ہے: بغیر عطیہ$\r$\nجاری رکھنے کے لیے اگلا دبائیں۔$\r$\nنہ کوئی پے وال، نہ سائبرپنک$\r$\nبھتہ۔"
  StrCpy $DonationFooterText "تعاون کا شکریہ، پروگرام سے لطف اٹھائیں۔"
  StrCpy $DesktopShortcutLabelText "ڈیسک ٹاپ شارٹ کٹ بنائیں"
  Return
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
  Call LoadLocalizedInstallerText
  ${NSD_CreateCheckbox} 120u 110u 195u 12u "$DesktopShortcutLabelText"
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

  CreateDirectory "$LOCALAPPDATA\AutomAzioneHC\config"
  IfFileExists "$LOCALAPPDATA\AutomAzioneHC\config\language.json" app_language_preference_exists
  FileOpen $0 "$LOCALAPPDATA\AutomAzioneHC\config\language.json" "w"
  FileWrite $0 `{"language":"$AppLanguageCode"}`
  FileClose $0
app_language_preference_exists:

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
