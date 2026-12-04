!insertmacro LANGFILE "Urdu" "Urdu" "اردو" "Urdu"

!ifdef MUI_LICENSEPAGE
  ${LangFileString} MUI_TEXT_LICENSE_TITLE "لائسنس کا معاہدہ"
  ${LangFileString} MUI_TEXT_LICENSE_SUBTITLE "انسٹال کرنے سے پہلے AutomAzioneHC کے لائسنس کی شرائط پڑھیں۔"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM "اگر آپ معاہدے کی شرائط سے متفق ہیں تو جاری رکھنے کے لیے ’متفق ہوں‘ پر کلک کریں۔ انسٹال کرنے کے لیے آپ کی رضامندی ضروری ہے۔"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM_CHECKBOX "اگر آپ شرائط سے متفق ہیں تو نیچے والے خانے پر نشان لگائیں۔ انسٹال کے لیے رضامندی ضروری ہے۔ $_CLICK"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM_RADIOBUTTONS "اگر آپ شرائط سے متفق ہیں تو نیچے پہلا اختیار منتخب کریں۔ انسٹال کے لیے رضامندی ضروری ہے۔ $_CLICK"
  ${LangFileString} MUI_INNERTEXT_LICENSE_TOP "لائسنس کا باقی حصہ دیکھنے کے لیے Page Down دبائیں۔"
!endif

!ifdef MUI_UNLICENSEPAGE
  ${LangFileString} MUI_UNTEXT_LICENSE_TITLE "لائسنس کا معاہدہ"
  ${LangFileString} MUI_UNTEXT_LICENSE_SUBTITLE "ان انسٹال کرنے سے پہلے AutomAzioneHC کے لائسنس کی شرائط پڑھیں۔"
  ${LangFileString} MUI_UNINNERTEXT_LICENSE_BOTTOM "اگر آپ معاہدے کی شرائط سے متفق ہیں تو جاری رکھنے کے لیے ’متفق ہوں‘ پر کلک کریں۔ ان انسٹال کرنے کے لیے آپ کی رضامندی ضروری ہے۔"
!endif

!ifdef MUI_DIRECTORYPAGE
  ${LangFileString} MUI_TEXT_DIRECTORY_TITLE "انسٹالیشن کی جگہ منتخب کریں"
  ${LangFileString} MUI_TEXT_DIRECTORY_SUBTITLE "وہ فولڈر منتخب کریں جہاں AutomAzioneHC انسٹال کرنا ہے۔"
!endif

!ifdef MUI_UNDIRECTORYPAGE
  ${LangFileString} MUI_UNTEXT_DIRECTORY_TITLE "ان انسٹالیشن کی جگہ منتخب کریں"
  ${LangFileString} MUI_UNTEXT_DIRECTORY_SUBTITLE "وہ فولڈر منتخب کریں جہاں سے AutomAzioneHC ہٹانا ہے۔"
!endif

!ifdef MUI_INSTFILESPAGE
  ${LangFileString} MUI_TEXT_INSTALLING_TITLE "انسٹال ہو رہا ہے"
  ${LangFileString} MUI_TEXT_INSTALLING_SUBTITLE "AutomAzioneHC کی انسٹالیشن مکمل ہونے تک انتظار کریں۔"
  ${LangFileString} MUI_TEXT_FINISH_TITLE "انسٹالیشن مکمل"
  ${LangFileString} MUI_TEXT_FINISH_SUBTITLE "انسٹالیشن کامیابی سے مکمل ہو گئی۔"
  ${LangFileString} MUI_TEXT_ABORT_TITLE "انسٹالیشن منسوخ"
  ${LangFileString} MUI_TEXT_ABORT_SUBTITLE "انسٹالیشن مکمل نہیں ہوئی۔"
  ${LangFileString} MUI_TEXT_FINISH_INFO_REBOOT "AutomAzioneHC کی انسٹالیشن مکمل کرنے کے لیے کمپیوٹر دوبارہ شروع کرنا ہوگا۔ کیا آپ ابھی دوبارہ شروع کرنا چاہتے ہیں؟"
  ${LangFileString} MUI_TEXT_FINISH_REBOOTNOW "ابھی دوبارہ شروع کریں"
  ${LangFileString} MUI_TEXT_FINISH_REBOOTLATER "میں بعد میں خود دوبارہ شروع کروں گا"
  ${LangFileString} MUI_TEXT_FINISH_SHOWREADME "Readme دکھائیں"
!endif

!ifdef MUI_UNINSTFILESPAGE
  ${LangFileString} MUI_UNTEXT_UNINSTALLING_TITLE "ان انسٹال ہو رہا ہے"
  ${LangFileString} MUI_UNTEXT_UNINSTALLING_SUBTITLE "AutomAzioneHC کو ہٹانے تک انتظار کریں۔"
  ${LangFileString} MUI_UNTEXT_FINISH_TITLE "ان انسٹالیشن مکمل"
  ${LangFileString} MUI_UNTEXT_FINISH_SUBTITLE "ان انسٹالیشن کامیابی سے مکمل ہو گئی۔"
  ${LangFileString} MUI_UNTEXT_ABORT_TITLE "ان انسٹالیشن منسوخ"
  ${LangFileString} MUI_UNTEXT_ABORT_SUBTITLE "ان انسٹالیشن مکمل نہیں ہوئی۔"
!endif

!ifdef MUI_FINISHPAGE
  ${LangFileString} MUI_TEXT_FINISH_INFO_TITLE "AutomAzioneHC کی انسٹالیشن مکمل"
  ${LangFileString} MUI_TEXT_FINISH_INFO_TEXT "AutomAzioneHC آپ کے کمپیوٹر پر انسٹال ہو گیا ہے۔$\r$\n$\r$\nبند کرنے کے لیے ختم پر کلک کریں۔"

  ${LangFileString} MUI_TEXT_FINISH_RUN "AutomAzioneHC چلائیں"
  ${LangFileString} MUI_BUTTONTEXT_FINISH "&ختم"
!endif

!ifdef MUI_UNFINISHPAGE
  ${LangFileString} MUI_UNTEXT_FINISH_INFO_TITLE "AutomAzioneHC کی ان انسٹالیشن مکمل"
  ${LangFileString} MUI_UNTEXT_FINISH_INFO_TEXT "AutomAzioneHC آپ کے کمپیوٹر سے ہٹا دیا گیا ہے۔$\r$\n$\r$\nبند کرنے کے لیے ختم پر کلک کریں۔"

!endif

!ifdef MUI_UNCONFIRMPAGE
  ${LangFileString} MUI_UNTEXT_CONFIRM_TITLE "AutomAzioneHC ان انسٹال کریں"
  ${LangFileString} MUI_UNTEXT_CONFIRM_SUBTITLE "AutomAzioneHC کو اپنے کمپیوٹر سے ہٹائیں۔"
!endif

!ifdef MUI_ABORTWARNING
  ${LangFileString} MUI_TEXT_ABORTWARNING "کیا آپ AutomAzioneHC کی انسٹالیشن بند کرنا چاہتے ہیں؟"
!endif

!ifdef MUI_UNABORTWARNING
  ${LangFileString} MUI_UNTEXT_ABORTWARNING "کیا آپ AutomAzioneHC کی ان انسٹالیشن بند کرنا چاہتے ہیں؟"
!endif
