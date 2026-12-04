!insertmacro LANGFILE "Bengali" "Bengali" "বাংলা" "Bangla"

!ifdef MUI_LICENSEPAGE
  ${LangFileString} MUI_TEXT_LICENSE_TITLE "লাইসেন্স চুক্তি"
  ${LangFileString} MUI_TEXT_LICENSE_SUBTITLE "ইনস্টল করার আগে AutomAzioneHC-এর লাইসেন্সের শর্তাবলি পড়ুন।"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM "চুক্তির শর্তে সম্মত হলে চালিয়ে যেতে ‘আমি সম্মত’ চাপুন। ইনস্টল করতে সম্মতি আবশ্যক।"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM_CHECKBOX "চুক্তির শর্তে সম্মত হলে নিচের বাক্সে টিক দিন। ইনস্টল করতে সম্মতি আবশ্যক। $_CLICK"
  ${LangFileString} MUI_INNERTEXT_LICENSE_BOTTOM_RADIOBUTTONS "চুক্তির শর্তে সম্মত হলে নিচের প্রথম বিকল্পটি বেছে নিন। ইনস্টল করতে সম্মতি আবশ্যক। $_CLICK"
  ${LangFileString} MUI_INNERTEXT_LICENSE_TOP "লাইসেন্সের বাকি অংশ দেখতে Page Down চাপুন।"
!endif

!ifdef MUI_UNLICENSEPAGE
  ${LangFileString} MUI_UNTEXT_LICENSE_TITLE "লাইসেন্স চুক্তি"
  ${LangFileString} MUI_UNTEXT_LICENSE_SUBTITLE "আনইনস্টল করার আগে AutomAzioneHC-এর লাইসেন্সের শর্তাবলি পড়ুন।"
  ${LangFileString} MUI_UNINNERTEXT_LICENSE_BOTTOM "চুক্তির শর্তে সম্মত হলে চালিয়ে যেতে ‘আমি সম্মত’ চাপুন। আনইনস্টল করতে সম্মতি আবশ্যক।"
!endif

!ifdef MUI_DIRECTORYPAGE
  ${LangFileString} MUI_TEXT_DIRECTORY_TITLE "ইনস্টলের অবস্থান বেছে নিন"
  ${LangFileString} MUI_TEXT_DIRECTORY_SUBTITLE "AutomAzioneHC যে ফোল্ডারে ইনস্টল হবে সেটি বেছে নিন।"
!endif

!ifdef MUI_UNDIRECTORYPAGE
  ${LangFileString} MUI_UNTEXT_DIRECTORY_TITLE "আনইনস্টলের অবস্থান বেছে নিন"
  ${LangFileString} MUI_UNTEXT_DIRECTORY_SUBTITLE "যে ফোল্ডার থেকে AutomAzioneHC সরানো হবে সেটি বেছে নিন।"
!endif

!ifdef MUI_INSTFILESPAGE
  ${LangFileString} MUI_TEXT_INSTALLING_TITLE "ইনস্টল হচ্ছে"
  ${LangFileString} MUI_TEXT_INSTALLING_SUBTITLE "AutomAzioneHC ইনস্টল হওয়া পর্যন্ত অপেক্ষা করুন।"
  ${LangFileString} MUI_TEXT_FINISH_TITLE "ইনস্টল সম্পন্ন"
  ${LangFileString} MUI_TEXT_FINISH_SUBTITLE "ইনস্টল সফলভাবে সম্পন্ন হয়েছে।"
  ${LangFileString} MUI_TEXT_ABORT_TITLE "ইনস্টল বাতিল হয়েছে"
  ${LangFileString} MUI_TEXT_ABORT_SUBTITLE "ইনস্টল সম্পন্ন হয়নি।"
  ${LangFileString} MUI_TEXT_FINISH_INFO_REBOOT "AutomAzioneHC-এর ইনস্টল সম্পন্ন করতে কম্পিউটার পুনরায় চালু করতে হবে। এখন কি পুনরায় চালু করবেন?"
  ${LangFileString} MUI_TEXT_FINISH_REBOOTNOW "এখনই পুনরায় চালু করুন"
  ${LangFileString} MUI_TEXT_FINISH_REBOOTLATER "পরে নিজে পুনরায় চালু করব"
  ${LangFileString} MUI_TEXT_FINISH_SHOWREADME "Readme দেখান"
!endif

!ifdef MUI_UNINSTFILESPAGE
  ${LangFileString} MUI_UNTEXT_UNINSTALLING_TITLE "আনইনস্টল হচ্ছে"
  ${LangFileString} MUI_UNTEXT_UNINSTALLING_SUBTITLE "AutomAzioneHC সরানো পর্যন্ত অপেক্ষা করুন।"
  ${LangFileString} MUI_UNTEXT_FINISH_TITLE "আনইনস্টল সম্পন্ন"
  ${LangFileString} MUI_UNTEXT_FINISH_SUBTITLE "আনইনস্টল সফলভাবে সম্পন্ন হয়েছে।"
  ${LangFileString} MUI_UNTEXT_ABORT_TITLE "আনইনস্টল বাতিল হয়েছে"
  ${LangFileString} MUI_UNTEXT_ABORT_SUBTITLE "আনইনস্টল সম্পন্ন হয়নি।"
!endif

!ifdef MUI_FINISHPAGE
  ${LangFileString} MUI_TEXT_FINISH_INFO_TITLE "AutomAzioneHC ইনস্টল সম্পন্ন"
  ${LangFileString} MUI_TEXT_FINISH_INFO_TEXT "AutomAzioneHC আপনার কম্পিউটারে ইনস্টল হয়েছে।$\r$\n$\r$\nবন্ধ করতে শেষ চাপুন।"

  ${LangFileString} MUI_TEXT_FINISH_RUN "AutomAzioneHC চালু করুন"
  ${LangFileString} MUI_BUTTONTEXT_FINISH "&শেষ"
!endif

!ifdef MUI_UNFINISHPAGE
  ${LangFileString} MUI_UNTEXT_FINISH_INFO_TITLE "AutomAzioneHC আনইনস্টল সম্পন্ন"
  ${LangFileString} MUI_UNTEXT_FINISH_INFO_TEXT "AutomAzioneHC আপনার কম্পিউটার থেকে সরানো হয়েছে।$\r$\n$\r$\nবন্ধ করতে শেষ চাপুন।"

!endif

!ifdef MUI_UNCONFIRMPAGE
  ${LangFileString} MUI_UNTEXT_CONFIRM_TITLE "AutomAzioneHC আনইনস্টল করুন"
  ${LangFileString} MUI_UNTEXT_CONFIRM_SUBTITLE "আপনার কম্পিউটার থেকে AutomAzioneHC সরান।"
!endif

!ifdef MUI_ABORTWARNING
  ${LangFileString} MUI_TEXT_ABORTWARNING "আপনি কি AutomAzioneHC ইনস্টলেশন থেকে বের হতে চান?"
!endif

!ifdef MUI_UNABORTWARNING
  ${LangFileString} MUI_UNTEXT_ABORTWARNING "আপনি কি AutomAzioneHC আনইনস্টল থেকে বের হতে চান?"
!endif
