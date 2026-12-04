"""Small, offline UI localization layer for AutomAzioneHC.

Italian remains the source language. Only presentation labels are translated;
document names, layer names, project data and stored command values are not.
"""
from __future__ import annotations

import json
import re
import weakref
from pathlib import Path
from typing import Any

from localization_catalog import CATALOG as _GENERATED_CATALOG, DYNAMIC_CATALOG as _DYNAMIC_CATALOG


LANGUAGES = (
    ("it", "Italiano"),
    ("en", "English"),
    ("zh-CN", "简体中文"),
    ("hi", "हिन्दी"),
    ("es", "Español"),
    ("ar", "العربية"),
    ("fr", "Français"),
    ("bn", "বাংলা"),
    ("pt-BR", "Português (Brasil)"),
    ("id", "Bahasa Indonesia"),
    ("ur", "اردو"),
)
DEFAULT_LANGUAGE = "it"
RTL_LANGUAGES = frozenset(("ar", "ur"))

# The catalog is deliberately keyed by the Italian source phrase. Unknown text
# falls back to Italian, so adding a translation never changes editor behavior.
_CORE: dict[str, dict[str, str]] = {
    "en": {
        "File": "File", "Modifica": "Edit", "Immagine": "Image",
        "Componenti esterni": "External Components", "Selezione": "Select",
        "Livelli": "Layers", "Visualizza": "View", "Guida": "Help",
        "Nuovo progetto…": "New Project…", "Apri file… · Ctrl+O": "Open File… · Ctrl+O",
        "Apri video…": "Open Video…", "Chiudi scheda · Ctrl+W": "Close Tab · Ctrl+W",
        "Salva progetto…": "Save Project…", "Esporta…": "Export…",
        "Annulla": "Undo", "Ripristina": "Redo", "Copia": "Copy",
        "Taglia": "Cut", "Incolla nuovo livello": "Paste as New Layer",
        "Incolla qui": "Paste Here", "Seleziona tutto": "Select All",
        "Inverti": "Invert", "Deseleziona": "Deselect", "Nuovo": "New",
        "Adatta": "Fit", "Colore": "Color", "Colore…": "Color…",
        "Primo piano": "Foreground", "Sfondo": "Background",
        "Griglia pixel": "Pixel Grid", "Mostra solo selezionati": "Show Selected Only",
        "Chiudi": "Close", "Salva area di lavoro…": "Save Workspace…",
        "Elimina area di lavoro…": "Delete Workspace…", "Aree di lavoro": "Workspaces",
        "Finestre e barre": "Panels and Bars", "Righelli": "Rulers",
        "Palette colori  ▾": "Color Palette  ▾", "Dona con PayPal": "Donate with PayPal",
        "Istruzioni strumenti…": "Tool Instructions…", "Comandi rapidi…": "Shortcuts…",
        "Informazioni su AutomAzioneHC…": "About AutomAzioneHC…",
        "Cerca comandi…  Ctrl+Maiusc+P": "Search Commands…  Ctrl+Shift+P",
        "Ritaglia": "Crop", "Pennello": "Brush", "Gomma": "Eraser",
        "Riempi": "Fill", "Contagocce": "Eyedropper", "Timbro clone": "Clone Stamp",
        "Marionetta": "Puppet Warp", "Naviga": "Navigate", "Sposta livello": "Move Layer",
        "Bacchetta magica 1": "Magic Wand 1", "Bacchetta magica ∞": "Magic Wand ∞",
        "Laccio 1": "Lasso 1", "Laccio ∞": "Lasso ∞",
        "SELEZIONE IA": "AI SELECTION", "ANTEPRIMA IA ATTIVA": "AI PREVIEW ACTIVE",
        "Annulla anteprima": "Cancel Preview", "Cancella sfondo IA": "Remove AI Background",
        "Mantieni selezione": "Keep Selection", "Continua dalle selezioni": "Continue from Selections",
        "Mostra solo i frame selezionati": "Show Selected Frames Only",
        "Esporta il risultato dopo l’automazione": "Export Result After Automation",
        "Riconosci soggetto": "Recognize Subject", "Lingua": "Language",
        "Le modifiche saranno applicate al prossimo avvio.": "The language change will take effect the next time you start the app.",
    },
    "es": {
        "File": "Archivo", "Modifica": "Editar", "Immagine": "Imagen",
        "Componenti esterni": "Componentes externos", "Selezione": "Selección",
        "Livelli": "Capas", "Visualizza": "Ver", "Guida": "Ayuda",
        "Nuovo progetto…": "Nuevo proyecto…", "Apri file… · Ctrl+O": "Abrir archivo… · Ctrl+O",
        "Apri video…": "Abrir vídeo…", "Chiudi scheda · Ctrl+W": "Cerrar pestaña · Ctrl+W",
        "Salva progetto…": "Guardar proyecto…", "Esporta…": "Exportar…",
        "Annulla": "Deshacer", "Ripristina": "Rehacer", "Copia": "Copiar",
        "Taglia": "Cortar", "Incolla nuovo livello": "Pegar como capa nueva",
        "Incolla qui": "Pegar aquí", "Seleziona tutto": "Seleccionar todo",
        "Inverti": "Invertir", "Deseleziona": "Deseleccionar", "Nuovo": "Nuevo",
        "Adatta": "Ajustar", "Colore": "Color", "Colore…": "Color…",
        "Primo piano": "Primer plano", "Sfondo": "Fondo", "Griglia pixel": "Cuadrícula de píxeles",
        "Mostra solo selezionati": "Mostrar solo seleccionados", "Chiudi": "Cerrar",
        "Salva area di lavoro…": "Guardar espacio de trabajo…", "Aree di lavoro": "Espacios de trabajo",
        "Finestre e barre": "Paneles y barras", "Righelli": "Reglas", "Lingua": "Idioma",
        "Pennello": "Pincel", "Gomma": "Borrador", "Riempi": "Rellenar",
        "Contagocce": "Cuentagotas", "Ritaglia": "Recortar", "Naviga": "Navegar",
        "Timbro clone": "Tampón de clonar", "Marionetta": "Deformación de posición libre",
        "SELEZIONE IA": "SELECCIÓN IA", "ANTEPRIMA IA ATTIVA": "VISTA PREVIA IA ACTIVA",
        "Annulla anteprima": "Cancelar vista previa", "Cancella sfondo IA": "Quitar fondo con IA",
        "Mantieni selezione": "Conservar selección", "Continua dalle selezioni": "Continuar desde las selecciones",
        "Mostra solo i frame selezionati": "Mostrar solo fotogramas seleccionados",
        "Esporta il risultato dopo l’automazione": "Exportar el resultado tras la automatización",
        "Le modifiche saranno applicate al prossimo avvio.": "El cambio de idioma se aplicará la próxima vez que inicies la aplicación.",
    },
    "fr": {
        "File": "Fichier", "Modifica": "Édition", "Immagine": "Image",
        "Componenti esterni": "Composants externes", "Selezione": "Sélection",
        "Livelli": "Calques", "Visualizza": "Affichage", "Guida": "Aide",
        "Nuovo progetto…": "Nouveau projet…", "Apri file… · Ctrl+O": "Ouvrir un fichier… · Ctrl+O",
        "Apri video…": "Ouvrir une vidéo…", "Chiudi scheda · Ctrl+W": "Fermer l’onglet · Ctrl+W",
        "Salva progetto…": "Enregistrer le projet…", "Esporta…": "Exporter…",
        "Annulla": "Annuler", "Ripristina": "Rétablir", "Copia": "Copier",
        "Taglia": "Couper", "Incolla nuovo livello": "Coller comme nouveau calque",
        "Incolla qui": "Coller ici", "Seleziona tutto": "Tout sélectionner",
        "Inverti": "Inverser", "Deseleziona": "Désélectionner", "Nuovo": "Nouveau",
        "Adatta": "Ajuster", "Colore": "Couleur", "Colore…": "Couleur…",
        "Primo piano": "Premier plan", "Sfondo": "Arrière-plan", "Griglia pixel": "Grille de pixels",
        "Mostra solo selezionati": "Afficher uniquement la sélection", "Chiudi": "Fermer",
        "Salva area di lavoro…": "Enregistrer l’espace de travail…", "Aree di lavoro": "Espaces de travail",
        "Finestre e barre": "Panneaux et barres", "Righelli": "Règles", "Lingua": "Langue",
        "Pennello": "Pinceau", "Gomma": "Gomme", "Riempi": "Remplir",
        "Contagocce": "Pipette", "Ritaglia": "Recadrer", "Naviga": "Naviguer",
        "Timbro clone": "Tampon de duplication", "Marionetta": "Déformation de marionnette",
        "SELEZIONE IA": "SÉLECTION IA", "ANTEPRIMA IA ATTIVA": "APERÇU IA ACTIF",
        "Annulla anteprima": "Annuler l’aperçu", "Cancella sfondo IA": "Supprimer le fond avec l’IA",
        "Mantieni selezione": "Conserver la sélection", "Continua dalle selezioni": "Continuer depuis les sélections",
        "Mostra solo i frame selezionati": "Afficher uniquement les images sélectionnées",
        "Esporta il risultato dopo l’automazione": "Exporter le résultat après l’automatisation",
        "Le modifiche saranno applicate al prossimo avvio.": "Le changement de langue prendra effet au prochain démarrage.",
    },
    "pt-BR": {
        "File": "Arquivo", "Modifica": "Editar", "Immagine": "Imagem",
        "Componenti esterni": "Componentes externos", "Selezione": "Seleção",
        "Livelli": "Camadas", "Visualizza": "Exibir", "Guida": "Ajuda",
        "Nuovo progetto…": "Novo projeto…", "Apri file… · Ctrl+O": "Abrir arquivo… · Ctrl+O",
        "Apri video…": "Abrir vídeo…", "Chiudi scheda · Ctrl+W": "Fechar aba · Ctrl+W",
        "Salva progetto…": "Salvar projeto…", "Esporta…": "Exportar…",
        "Annulla": "Desfazer", "Ripristina": "Refazer", "Copia": "Copiar",
        "Taglia": "Recortar", "Incolla nuovo livello": "Colar como nova camada",
        "Incolla qui": "Colar aqui", "Seleziona tutto": "Selecionar tudo",
        "Inverti": "Inverter", "Deseleziona": "Desmarcar seleção", "Nuovo": "Novo",
        "Adatta": "Ajustar", "Colore": "Cor", "Colore…": "Cor…",
        "Primo piano": "Primeiro plano", "Sfondo": "Plano de fundo", "Griglia pixel": "Grade de pixels",
        "Mostra solo selezionati": "Mostrar apenas selecionados", "Chiudi": "Fechar",
        "Salva area di lavoro…": "Salvar espaço de trabalho…", "Aree di lavoro": "Espaços de trabalho",
        "Finestre e barre": "Painéis e barras", "Righelli": "Réguas", "Lingua": "Idioma",
        "Pennello": "Pincel", "Gomma": "Borracha", "Riempi": "Preencher",
        "Contagocce": "Conta-gotas", "Ritaglia": "Cortar", "Naviga": "Navegar",
        "Timbro clone": "Carimbo", "Marionetta": "Deformação de marionete",
        "SELEZIONE IA": "SELEÇÃO COM IA", "ANTEPRIMA IA ATTIVA": "PRÉ-VISUALIZAÇÃO DE IA ATIVA",
        "Annulla anteprima": "Cancelar pré-visualização", "Cancella sfondo IA": "Remover fundo com IA",
        "Mantieni selezione": "Manter seleção", "Continua dalle selezioni": "Continuar das seleções",
        "Mostra solo i frame selezionati": "Mostrar apenas quadros selecionados",
        "Esporta il risultato dopo l’automazione": "Exportar resultado após a automação",
        "Le modifiche saranno applicate al prossimo avvio.": "A alteração de idioma será aplicada na próxima vez que você iniciar o app.",
    },
    "id": {
        "File": "Berkas", "Modifica": "Edit", "Immagine": "Gambar",
        "Componenti esterni": "Komponen Eksternal", "Selezione": "Seleksi",
        "Livelli": "Lapisan", "Visualizza": "Tampilan", "Guida": "Bantuan",
        "Nuovo progetto…": "Proyek Baru…", "Apri file… · Ctrl+O": "Buka Berkas… · Ctrl+O",
        "Apri video…": "Buka Video…", "Chiudi scheda · Ctrl+W": "Tutup Tab · Ctrl+W",
        "Salva progetto…": "Simpan Proyek…", "Esporta…": "Ekspor…",
        "Annulla": "Urungkan", "Ripristina": "Ulangi", "Copia": "Salin",
        "Taglia": "Potong", "Incolla nuovo livello": "Tempel sebagai Lapisan Baru",
        "Incolla qui": "Tempel di Sini", "Seleziona tutto": "Pilih Semua",
        "Inverti": "Balikkan", "Deseleziona": "Batalkan Pilihan", "Nuovo": "Baru",
        "Adatta": "Sesuaikan", "Colore": "Warna", "Colore…": "Warna…",
        "Primo piano": "Latar depan", "Sfondo": "Latar belakang", "Griglia pixel": "Kisi piksel",
        "Mostra solo selezionati": "Tampilkan yang Dipilih Saja", "Chiudi": "Tutup",
        "Salva area di lavoro…": "Simpan Ruang Kerja…", "Aree di lavoro": "Ruang Kerja",
        "Finestre e barre": "Panel dan Bilah", "Righelli": "Penggaris", "Lingua": "Bahasa",
        "Pennello": "Kuas", "Gomma": "Penghapus", "Riempi": "Isi",
        "Contagocce": "Pipet", "Ritaglia": "Pangkas", "Naviga": "Navigasi",
        "Timbro clone": "Stempel Klon", "Marionetta": "Warp Boneka",
        "SELEZIONE IA": "SELEKSI AI", "ANTEPRIMA IA ATTIVA": "PRATINJAU AI AKTIF",
        "Annulla anteprima": "Batalkan Pratinjau", "Cancella sfondo IA": "Hapus Latar dengan AI",
        "Mantieni selezione": "Pertahankan Seleksi", "Continua dalle selezioni": "Lanjutkan dari Seleksi",
        "Mostra solo i frame selezionati": "Tampilkan Hanya Frame Terpilih",
        "Esporta il risultato dopo l’automazione": "Ekspor Hasil Setelah Otomatisasi",
        "Le modifiche saranno applicate al prossimo avvio.": "Perubahan bahasa akan diterapkan saat aplikasi dibuka berikutnya.",
    },
    "zh-CN": {
        "File": "文件", "Modifica": "编辑", "Immagine": "图像",
        "Componenti esterni": "外部组件", "Selezione": "选择", "Livelli": "图层",
        "Visualizza": "视图", "Guida": "帮助", "Nuovo progetto…": "新建项目…",
        "Apri file… · Ctrl+O": "打开文件… · Ctrl+O", "Apri video…": "打开视频…",
        "Chiudi scheda · Ctrl+W": "关闭标签页 · Ctrl+W", "Salva progetto…": "保存项目…",
        "Esporta…": "导出…", "Annulla": "撤销", "Ripristina": "重做",
        "Copia": "复制", "Taglia": "剪切", "Incolla nuovo livello": "粘贴为新图层",
        "Incolla qui": "粘贴到此处", "Seleziona tutto": "全选", "Inverti": "反选",
        "Deseleziona": "取消选择", "Nuovo": "新建", "Adatta": "适应窗口",
        "Colore": "颜色", "Colore…": "颜色…", "Primo piano": "前景色",
        "Sfondo": "背景色", "Griglia pixel": "像素网格", "Mostra solo selezionati": "仅显示选中项",
        "Chiudi": "关闭", "Salva area di lavoro…": "保存工作区…", "Aree di lavoro": "工作区",
        "Finestre e barre": "面板和工具栏", "Righelli": "标尺", "Lingua": "语言",
        "Pennello": "画笔", "Gomma": "橡皮擦", "Riempi": "填充", "Contagocce": "吸管",
        "Ritaglia": "裁剪", "Naviga": "导航", "Timbro clone": "仿制图章",
        "Marionetta": "操控变形", "SELEZIONE IA": "AI 选区", "ANTEPRIMA IA ATTIVA": "AI 预览已启用",
        "Annulla anteprima": "取消预览", "Cancella sfondo IA": "AI 移除背景",
        "Mantieni selezione": "保留选区", "Continua dalle selezioni": "从选区继续",
        "Mostra solo i frame selezionati": "仅显示选中的帧",
        "Esporta il risultato dopo l’automazione": "自动处理后导出结果",
        "Le modifiche saranno applicate al prossimo avvio.": "语言更改将在下次启动应用时生效。",
    },
    "hi": {
        "File": "फ़ाइल", "Modifica": "संपादन", "Immagine": "छवि",
        "Componenti esterni": "बाहरी घटक", "Selezione": "चयन", "Livelli": "परतें",
        "Visualizza": "दृश्य", "Guida": "मदद", "Nuovo progetto…": "नई परियोजना…",
        "Apri file… · Ctrl+O": "फ़ाइल खोलें… · Ctrl+O", "Apri video…": "वीडियो खोलें…",
        "Chiudi scheda · Ctrl+W": "टैब बंद करें · Ctrl+W", "Salva progetto…": "परियोजना सहेजें…",
        "Esporta…": "निर्यात…", "Annulla": "पूर्ववत करें", "Ripristina": "फिर से करें",
        "Copia": "कॉपी करें", "Taglia": "काटें", "Incolla nuovo livello": "नई परत के रूप में चिपकाएँ",
        "Incolla qui": "यहाँ चिपकाएँ", "Seleziona tutto": "सभी चुनें", "Inverti": "उलटें",
        "Deseleziona": "चयन हटाएँ", "Nuovo": "नया", "Adatta": "फ़िट करें",
        "Colore": "रंग", "Colore…": "रंग…", "Primo piano": "अग्रभूमि",
        "Sfondo": "पृष्ठभूमि", "Griglia pixel": "पिक्सेल ग्रिड", "Mostra solo selezionati": "केवल चयनित दिखाएँ",
        "Chiudi": "बंद करें", "Salva area di lavoro…": "कार्यस्थान सहेजें…", "Aree di lavoro": "कार्यस्थान",
        "Finestre e barre": "पैनल और बार", "Righelli": "रूलर", "Lingua": "भाषा",
        "Pennello": "ब्रश", "Gomma": "मिटाने का औज़ार", "Riempi": "भरें", "Contagocce": "आईड्रॉपर",
        "Ritaglia": "क्रॉप करें", "Naviga": "नेविगेट करें", "Timbro clone": "क्लोन स्टैम्प",
        "Marionetta": "पपेट वार्प", "SELEZIONE IA": "AI चयन", "ANTEPRIMA IA ATTIVA": "AI पूर्वावलोकन सक्रिय",
        "Annulla anteprima": "पूर्वावलोकन रद्द करें", "Cancella sfondo IA": "AI से पृष्ठभूमि हटाएँ",
        "Mantieni selezione": "चयन बनाए रखें", "Continua dalle selezioni": "चयन से जारी रखें",
        "Mostra solo i frame selezionati": "केवल चुने हुए फ़्रेम दिखाएँ",
        "Esporta il risultato dopo l’automazione": "स्वचालन के बाद परिणाम निर्यात करें",
        "Le modifiche saranno applicate al prossimo avvio.": "भाषा परिवर्तन ऐप अगली बार शुरू होने पर लागू होगा।",
    },
    "ar": {
        "File": "ملف", "Modifica": "تحرير", "Immagine": "صورة",
        "Componenti esterni": "المكونات الخارجية", "Selezione": "تحديد", "Livelli": "طبقات",
        "Visualizza": "عرض", "Guida": "مساعدة", "Nuovo progetto…": "مشروع جديد…",
        "Apri file… · Ctrl+O": "فتح ملف… · Ctrl+O", "Apri video…": "فتح فيديو…",
        "Chiudi scheda · Ctrl+W": "إغلاق علامة التبويب · Ctrl+W", "Salva progetto…": "حفظ المشروع…",
        "Esporta…": "تصدير…", "Annulla": "تراجع", "Ripristina": "إعادة",
        "Copia": "نسخ", "Taglia": "قص", "Incolla nuovo livello": "لصق كطبقة جديدة",
        "Incolla qui": "لصق هنا", "Seleziona tutto": "تحديد الكل", "Inverti": "عكس التحديد",
        "Deseleziona": "إلغاء التحديد", "Nuovo": "جديد", "Adatta": "ملاءمة",
        "Colore": "اللون", "Colore…": "اللون…", "Primo piano": "المقدمة",
        "Sfondo": "الخلفية", "Griglia pixel": "شبكة البكسل", "Mostra solo selezionati": "إظهار المحدد فقط",
        "Chiudi": "إغلاق", "Salva area di lavoro…": "حفظ مساحة العمل…", "Aree di lavoro": "مساحات العمل",
        "Finestre e barre": "اللوحات والأشرطة", "Righelli": "المساطر", "Lingua": "اللغة",
        "Pennello": "فرشاة", "Gomma": "ممحاة", "Riempi": "تعبئة", "Contagocce": "قطّارة",
        "Ritaglia": "اقتصاص", "Naviga": "تنقل", "Timbro clone": "ختم النسخ", "Marionetta": "تحريك الدمية",
        "SELEZIONE IA": "تحديد بالذكاء الاصطناعي", "ANTEPRIMA IA ATTIVA": "معاينة الذكاء الاصطناعي نشطة",
        "Annulla anteprima": "إلغاء المعاينة", "Cancella sfondo IA": "إزالة الخلفية بالذكاء الاصطناعي",
        "Mantieni selezione": "الاحتفاظ بالتحديد", "Continua dalle selezioni": "المتابعة من التحديدات",
        "Mostra solo i frame selezionati": "إظهار الإطارات المحددة فقط",
        "Esporta il risultato dopo l’automazione": "تصدير النتيجة بعد التشغيل الآلي",
        "Le modifiche saranno applicate al prossimo avvio.": "سيُطبّق تغيير اللغة عند تشغيل التطبيق مرة أخرى.",
    },
    "bn": {
        "File": "ফাইল", "Modifica": "সম্পাদনা", "Immagine": "ছবি",
        "Componenti esterni": "বাহ্যিক উপাদান", "Selezione": "নির্বাচন", "Livelli": "স্তর",
        "Visualizza": "দেখুন", "Guida": "সহায়তা", "Nuovo progetto…": "নতুন প্রকল্প…",
        "Apri file… · Ctrl+O": "ফাইল খুলুন… · Ctrl+O", "Apri video…": "ভিডিও খুলুন…",
        "Chiudi scheda · Ctrl+W": "ট্যাব বন্ধ করুন · Ctrl+W", "Salva progetto…": "প্রকল্প সংরক্ষণ করুন…",
        "Esporta…": "রপ্তানি…", "Annulla": "পূর্বাবস্থায় ফিরুন", "Ripristina": "আবার করুন",
        "Copia": "কপি", "Taglia": "কাটুন", "Incolla nuovo livello": "নতুন স্তর হিসেবে পেস্ট করুন",
        "Incolla qui": "এখানে পেস্ট করুন", "Seleziona tutto": "সব নির্বাচন করুন", "Inverti": "উল্টান",
        "Deseleziona": "নির্বাচন বাতিল", "Nuovo": "নতুন", "Adatta": "মানানসই করুন",
        "Colore": "রং", "Colore…": "রং…", "Primo piano": "অগ্রভাগ", "Sfondo": "পটভূমি",
        "Griglia pixel": "পিক্সেল গ্রিড", "Mostra solo selezionati": "শুধু নির্বাচিতগুলো দেখান",
        "Chiudi": "বন্ধ করুন", "Salva area di lavoro…": "কর্মক্ষেত্র সংরক্ষণ করুন…", "Aree di lavoro": "কর্মক্ষেত্র",
        "Finestre e barre": "প্যানেল ও বার", "Righelli": "রুলার", "Lingua": "ভাষা",
        "Pennello": "তুলি", "Gomma": "রাবার", "Riempi": "ভরাট", "Contagocce": "আইড্রপার",
        "Ritaglia": "ক্রপ", "Naviga": "নেভিগেট", "Timbro clone": "ক্লোন স্ট্যাম্প", "Marionetta": "পাপেট ওয়ার্প",
        "SELEZIONE IA": "এআই নির্বাচন", "ANTEPRIMA IA ATTIVA": "এআই প্রিভিউ চালু",
        "Annulla anteprima": "প্রিভিউ বাতিল", "Cancella sfondo IA": "এআই দিয়ে পটভূমি সরান",
        "Mantieni selezione": "নির্বাচন রাখুন", "Continua dalle selezioni": "নির্বাচন থেকে চালিয়ে যান",
        "Mostra solo i frame selezionati": "শুধু নির্বাচিত ফ্রেম দেখান",
        "Esporta il risultato dopo l’automazione": "স্বয়ংক্রিয় কাজের পরে ফল রপ্তানি করুন",
        "Le modifiche saranno applicate al prossimo avvio.": "ভাষা পরিবর্তন অ্যাপ পরের বার চালু হলে কার্যকর হবে।",
    },
    "ur": {
        "File": "فائل", "Modifica": "ترمیم", "Immagine": "تصویر",
        "Componenti esterni": "بیرونی اجزا", "Selezione": "انتخاب", "Livelli": "تہیں",
        "Visualizza": "دیکھیں", "Guida": "مدد", "Nuovo progetto…": "نیا منصوبہ…",
        "Apri file… · Ctrl+O": "فائل کھولیں… · Ctrl+O", "Apri video…": "ویڈیو کھولیں…",
        "Chiudi scheda · Ctrl+W": "ٹیب بند کریں · Ctrl+W", "Salva progetto…": "منصوبہ محفوظ کریں…",
        "Esporta…": "برآمد…", "Annulla": "واپس کریں", "Ripristina": "دوبارہ کریں",
        "Copia": "کاپی", "Taglia": "کاٹیں", "Incolla nuovo livello": "نئی تہہ کے طور پر چسپاں کریں",
        "Incolla qui": "یہاں چسپاں کریں", "Seleziona tutto": "سب منتخب کریں", "Inverti": "الٹیں",
        "Deseleziona": "انتخاب ختم کریں", "Nuovo": "نیا", "Adatta": "فٹ کریں",
        "Colore": "رنگ", "Colore…": "رنگ…", "Primo piano": "پیش منظر", "Sfondo": "پس منظر",
        "Griglia pixel": "پکسل گرڈ", "Mostra solo selezionati": "صرف منتخب دکھائیں",
        "Chiudi": "بند کریں", "Salva area di lavoro…": "ورک اسپیس محفوظ کریں…", "Aree di lavoro": "ورک اسپیس",
        "Finestre e barre": "پینل اور بار", "Righelli": "حکمران", "Lingua": "زبان",
        "Pennello": "برش", "Gomma": "مٹانے والا", "Riempi": "بھریں", "Contagocce": "آئی ڈراپر",
        "Ritaglia": "کراپ", "Naviga": "نیویگیٹ", "Timbro clone": "کلون اسٹیمپ", "Marionetta": "پپیٹ وارپ",
        "SELEZIONE IA": "اے آئی انتخاب", "ANTEPRIMA IA ATTIVA": "اے آئی پیش منظر فعال",
        "Annulla anteprima": "پیش منظر منسوخ کریں", "Cancella sfondo IA": "اے آئی سے پس منظر ہٹائیں",
        "Mantieni selezione": "انتخاب برقرار رکھیں", "Continua dalle selezioni": "انتخاب سے جاری رکھیں",
        "Mostra solo i frame selezionati": "صرف منتخب فریم دکھائیں",
        "Esporta il risultato dopo l’automazione": "خودکاری کے بعد نتیجہ برآمد کریں",
        "Le modifiche saranno applicate al prossimo avvio.": "زبان کی تبدیلی ایپ کے اگلی بار شروع ہونے پر لاگو ہوگی۔",
    },
}

_ADDITIONAL_TRANSLATIONS = {
    "Strumenti": ("Tools", "Herramientas", "Outils", "Ferramentas", "Alat", "工具", "उपकरण", "الأدوات", "সরঞ্জাম", "اوزار"),
    "Tasti": ("Keys", "Teclas", "Touches", "Teclas", "Tombol", "按键", "कुंजियाँ", "المفاتيح", "কী", "کلیدیں"),
    "Lingua aggiornata.": ("Language updated.", "Idioma actualizado.", "Langue mise à jour.", "Idioma atualizado.", "Bahasa diperbarui.", "语言已更新。", "भाषा अपडेट हो गई।", "تم تحديث اللغة.", "ভাষা হালনাগাদ হয়েছে।", "زبان اپ ڈیٹ ہو گئی ہے۔"),
    "Automazioni": ("Automation", "Automatizaciones", "Automatisations", "Automações", "Otomatisasi", "自动化", "स्वचालन", "الأتمتة", "স্বয়ংক্রিয়তা", "خودکاری"),
    "Proprietà": ("Properties", "Propiedades", "Propriétés", "Propriedades", "Properti", "属性", "गुण", "الخصائص", "বৈশিষ্ট্য", "خصوصیات"),
    "Video": ("Video", "Vídeo", "Vidéo", "Vídeo", "Video", "视频", "वीडियो", "فيديو", "ভিডিও", "ویڈیو"),
    "Cartella": ("Folder", "Carpeta", "Dossier", "Pasta", "Folder", "文件夹", "फ़ोल्डर", "مجلد", "ফোল্ডার", "فولڈر"),
    "Storia": ("History", "Historial", "Historique", "Histórico", "Riwayat", "历史记录", "इतिहास", "السجل", "ইতিহাস", "تاریخ"),
    "IA": ("AI", "IA", "IA", "IA", "AI", "AI", "AI", "الذكاء الاصطناعي", "AI", "مصنوعی ذہانت"),
    "Attiva tutti": ("Enable All", "Activar todo", "Tout activer", "Ativar tudo", "Aktifkan Semua", "全部启用", "सभी चालू करें", "تفعيل الكل", "সব চালু করুন", "سب فعال کریں"),
    "Disattiva tutti": ("Disable All", "Desactivar todo", "Tout désactiver", "Desativar tudo", "Nonaktifkan Semua", "全部停用", "सभी बंद करें", "تعطيل الكل", "সব বন্ধ করুন", "سب غیر فعال کریں"),
    "Visibile": ("Visible", "Visible", "Visible", "Visível", "Terlihat", "可见", "दृश्य", "مرئي", "দৃশ্যমান", "نظر آنے والا"),
    "Nascondi": ("Hide", "Ocultar", "Masquer", "Ocultar", "Sembunyikan", "隐藏", "छिपाएँ", "إخفاء", "লুকান", "چھپائیں"),
    "Attivo": ("Active", "Activo", "Actif", "Ativo", "Aktif", "启用", "सक्रिय", "نشط", "সক্রিয়", "فعال"),
    "Continua": ("Continue", "Continuar", "Continuer", "Continuar", "Lanjutkan", "继续", "जारी रखें", "متابعة", "চালিয়ে যান", "جاری رکھیں"),
    "Interrompi": ("Stop", "Detener", "Arrêter", "Interromper", "Hentikan", "停止", "रोकें", "إيقاف", "থামান", "روکیں"),
    "Elimina": ("Delete", "Eliminar", "Supprimer", "Excluir", "Hapus", "删除", "हटाएँ", "حذف", "মুছুন", "حذف کریں"),
    "Rinomina": ("Rename", "Renombrar", "Renommer", "Renomear", "Ubah Nama", "重命名", "नाम बदलें", "إعادة تسمية", "নাম পরিবর্তন", "نام تبدیل کریں"),
    "Duplica livello/i": ("Duplicate Layer(s)", "Duplicar capa(s)", "Dupliquer le(s) calque(s)", "Duplicar camada(s)", "Duplikat Lapisan", "复制图层", "परत की प्रतिलिपि बनाएँ", "تكرار الطبقة", "স্তর অনুলিপি", "تہہ نقل کریں"),
    "Unisci livelli selezionati": ("Merge Selected Layers", "Combinar capas seleccionadas", "Fusionner les calques sélectionnés", "Mesclar camadas selecionadas", "Gabungkan Lapisan Terpilih", "合并所选图层", "चुनी हुई परतें मिलाएँ", "دمج الطبقات المحددة", "নির্বাচিত স্তর একত্র করুন", "منتخب تہیں ضم کریں"),
    "Unisci al livello sopra": ("Merge with Layer Above", "Combinar con la capa superior", "Fusionner avec le calque supérieur", "Mesclar com a camada acima", "Gabungkan dengan Lapisan di Atas", "与上方图层合并", "ऊपर वाली परत से मिलाएँ", "دمج مع الطبقة أعلاه", "উপরের স্তরের সঙ্গে মেলান", "اوپر والی تہہ کے ساتھ ضم کریں"),
    "Unisci al livello sotto": ("Merge with Layer Below", "Combinar con la capa inferior", "Fusionner avec le calque inférieur", "Mesclar com a camada abaixo", "Gabungkan dengan Lapisan di Bawah", "与下方图层合并", "नीचे वाली परत से मिलाएँ", "دمج مع الطبقة أدناه", "নিচের স্তরের সঙ্গে মেলান", "نیچے والی تہہ کے ساتھ ضم کریں"),
    "Laccio 1": ("Lasso 1", "Lazo 1", "Lasso 1", "Laço 1", "Laso 1", "套索 1", "लैसो 1", "لاسو 1", "ল্যাসো 1", "لیسو 1"),
    "Laccio ∞": ("Lasso ∞", "Lazo ∞", "Lasso ∞", "Laço ∞", "Laso ∞", "套索 ∞", "लैसो ∞", "لاسو ∞", "ল্যাসো ∞", "لیسو ∞"),
    "Bacchetta 1": ("Magic Wand 1", "Varita mágica 1", "Baguette magique 1", "Varinha mágica 1", "Tongkat Sihir 1", "魔棒 1", "मैजिक वैंड 1", "العصا السحرية 1", "ম্যাজিক ওয়ান্ড 1", "جادوئی چھڑی 1"),
    "Bacchetta ∞": ("Magic Wand ∞", "Varita mágica ∞", "Baguette magique ∞", "Varinha mágica ∞", "Tongkat Sihir ∞", "魔棒 ∞", "मैजिक वैंड ∞", "العصا السحرية ∞", "ম্যাজিক ওয়ান্ড ∞", "جادوئی چھڑی ∞"),
    "Sposta selezione": ("Move Selection", "Mover selección", "Déplacer la sélection", "Mover seleção", "Pindahkan Seleksi", "移动选区", "चयन स्थानांतरित करें", "نقل التحديد", "নির্বাচন সরান", "انتخاب منتقل کریں"),
    "Sposta pixel selezionati": ("Move Selected Pixels", "Mover píxeles seleccionados", "Déplacer les pixels sélectionnés", "Mover pixels selecionados", "Pindahkan Piksel Terpilih", "移动所选像素", "चुने हुए पिक्सेल ले जाएँ", "نقل وحدات البكسل المحددة", "নির্বাচিত পিক্সেল সরান", "منتخب پکسل منتقل کریں"),
    "Trasforma": ("Transform", "Transformar", "Transformer", "Transformar", "Transformasi", "变换", "रूपांतरित करें", "تحويل", "রূপান্তর", "تبدیل کریں"),
    "Seleziona livelli con riquadro": ("Select Layers with Rectangle", "Seleccionar capas con rectángulo", "Sélectionner les calques avec un rectangle", "Selecionar camadas com retângulo", "Pilih Lapisan dengan Kotak", "矩形选择图层", "आयत से परतें चुनें", "تحديد الطبقات بمستطيل", "আয়তক্ষেত্র দিয়ে স্তর নির্বাচন", "مستطیل سے تہیں منتخب کریں"),
    "Selezione per intensità": ("Color Intensity Selection", "Selección por intensidad", "Sélection par intensité", "Seleção por intensidade", "Seleksi Intensitas Warna", "颜色强度选择", "रंग तीव्रता चयन", "تحديد حسب شدة اللون", "রঙের তীব্রতা নির্বাচন", "رنگ کی شدت کے مطابق انتخاب"),
    "Seleziona tutto": ("Select All", "Seleccionar todo", "Tout sélectionner", "Selecionar tudo", "Pilih Semua", "全选", "सभी चुनें", "تحديد الكل", "সব নির্বাচন করুন", "سب منتخب کریں"),
    "Apri immagine…": ("Open Image…", "Abrir imagen…", "Ouvrir une image…", "Abrir imagem…", "Buka Gambar…", "打开图像…", "छवि खोलें…", "فتح صورة…", "ছবি খুলুন…", "تصویر کھولیں…"),
    "Salva": ("Save", "Guardar", "Enregistrer", "Salvar", "Simpan", "保存", "सहेजें", "حفظ", "সংরক্ষণ", "محفوظ کریں"),
    "Apri": ("Open", "Abrir", "Ouvrir", "Abrir", "Buka", "打开", "खोलें", "فتح", "খুলুন", "کھولیں"),
    "Esporta": ("Export", "Exportar", "Exporter", "Exportar", "Ekspor", "导出", "निर्यात", "تصدير", "রপ্তানি", "برآمد"),
    "Conferma": ("Confirm", "Confirmar", "Confirmer", "Confirmar", "Konfirmasi", "确认", "पुष्टि करें", "تأكيد", "নিশ্চিত করুন", "تصدیق کریں"),
    "Annulla anteprima": ("Cancel Preview", "Cancelar vista previa", "Annuler l’aperçu", "Cancelar pré-visualização", "Batalkan Pratinjau", "取消预览", "पूर्वावलोकन रद्द करें", "إلغاء المعاينة", "প্রিভিউ বাতিল", "پیش منظر منسوخ کریں"),
    "Mantieni selezione": ("Keep Selection", "Conservar selección", "Conserver la sélection", "Manter seleção", "Pertahankan Seleksi", "保留选区", "चयन बनाए रखें", "الاحتفاظ بالتحديد", "নির্বাচন রাখুন", "انتخاب برقرار رکھیں"),
    "Cancella sfondo IA": ("Remove AI Background", "Quitar fondo con IA", "Supprimer le fond avec l’IA", "Remover fundo com IA", "Hapus Latar dengan AI", "AI 移除背景", "AI से पृष्ठभूमि हटाएँ", "إزالة الخلفية بالذكاء الاصطناعي", "এআই দিয়ে পটভূমি সরান", "اے آئی سے پس منظر ہٹائیں"),
    "Riconosci soggetto": ("Recognize Subject", "Reconocer sujeto", "Reconnaître le sujet", "Reconhecer o assunto", "Kenali Subjek", "识别主体", "विषय पहचानें", "التعرف على العنصر", "বিষয় শনাক্ত করুন", "موضوع پہچانیں"),
}
_LOCALE_ORDER = ("en", "es", "fr", "pt-BR", "id", "zh-CN", "hi", "ar", "bn", "ur")
for _phrase, _translations in _ADDITIONAL_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated
# Buttons and dialog actions use "Annulla" as Cancel. The Edit menu has a
# dedicated synthetic key below for Undo, so both meanings can be localized.
for _catalog in _CORE.values():
    _catalog.pop("Annulla", None)
for _locale, _entries in _GENERATED_CATALOG.items():
    _CORE.setdefault(_locale, {}).update(_entries)

# Keep the product name as a proper noun, even though the generated catalog
# contains machine translations for the standalone string. These exact UI
# labels were missing from the release catalog or had inconsistent variants.
_RELEASE_LABEL_TRANSLATIONS = {
    "☕ Dona": ("☕ Donate", "☕ Donar", "☕ Faire un don", "☕ Doar", "☕ Donasi",
                "☕ 捐赠", "☕ दान करें", "☕ تبرع", "☕ দান করুন", "☕ عطیہ کریں"),
    "Copia livelli interi": ("Copy Full Layers", "Copiar capas completas", "Copier les calques entiers",
                              "Copiar camadas inteiras", "Salin Semua Layer", "复制完整图层",
                              "पूरी परतें कॉपी करें", "نسخ الطبقات بالكامل", "সম্পূর্ণ স্তর কপি করুন",
                              "مکمل تہیں کاپی کریں"),
    "Rifletti orizzontale": ("Flip Horizontal", "Reflejar horizontalmente", "Retourner horizontalement",
                             "Espelhar horizontalmente", "Balik Horizontal", "水平翻转",
                             "क्षैतिज पलटें", "انعكاس أفقي", "অনুভূমিকভাবে উল্টান", "افقی پلٹیں"),
    "Rifletti verticale": ("Flip Vertical", "Reflejar verticalmente", "Retourner verticalement",
                           "Espelhar verticalmente", "Balik Vertikal", "垂直翻转",
                           "लंबवत पलटें", "انعكاس عمودي", "উল্লম্বভাবে উল্টান", "عمودی پلٹیں"),
    "Ruota 90° orario": ("Rotate 90° Clockwise", "Rotar 90° en sentido horario",
                          "Pivoter de 90° dans le sens horaire", "Girar 90° no sentido horário",
                          "Putar 90° Searah Jarum Jam", "顺时针旋转 90°", "90° दक्षिणावर्त घुमाएँ",
                          "تدوير 90° مع عقارب الساعة", "90° ঘড়ির কাঁটার দিকে ঘোরান",
                          "90° گھڑی کی سمت گھمائیں"),
    "Ruota 90° antiorario": ("Rotate 90° Counterclockwise", "Rotar 90° en sentido antihorario",
                             "Pivoter de 90° dans le sens antihoraire", "Girar 90° no sentido anti-horário",
                             "Putar 90° Berlawanan Arah Jarum Jam", "逆时针旋转 90°",
                             "90° वामावर्त घुमाएँ", "تدوير 90° عكس عقارب الساعة",
                             "90° ঘড়ির কাঁটার বিপরীতে ঘোরান", "90° گھڑی کی مخالف سمت گھمائیں"),
    "Unisci selezionati": ("Merge Selected", "Combinar seleccionados", "Fusionner la sélection",
                           "Mesclar selecionados", "Gabungkan yang Dipilih", "合并所选项",
                           "चुने हुए मर्ज करें", "دمج المحدد", "নির্বাচিতগুলো একত্র করুন",
                           "منتخب کو ضم کریں"),
    "Unisci livelli selezionati": ("Merge Selected Layers", "Combinar capas seleccionadas",
                                   "Fusionner les calques sélectionnés", "Mesclar camadas selecionadas",
                                   "Gabungkan Lapisan Terpilih", "合并所选图层", "चुनी हुई परतें मिलाएँ",
                                   "دمج الطبقات المحددة", "নির্বাচিত স্তর একত্র করুন", "منتخب تہیں ضم کریں"),
    "Trasforma livelli selezionati": ("Transform Selected Layers", "Transformar capas seleccionadas",
                                      "Transformer les calques sélectionnés", "Transformar camadas selecionadas",
                                      "Transformasikan Lapisan Terpilih", "变换所选图层",
                                      "चुनी हुई परतों को रूपांतरित करें", "تحويل الطبقات المحددة",
                                      "নির্বাচিত স্তর রূপান্তর করুন", "منتخب تہوں کو تبدیل کریں"),
    "100% / pixel reali": ("100% / Actual Pixels", "100% / Píxeles reales", "100 % / Pixels réels",
                            "100% / Pixels reais", "100% / Piksel Sebenarnya", "100% / 实际像素",
                            "100% / वास्तविक पिक्सेल", "100% / وحدات البكسل الفعلية",
                            "100% / আসল পিক্সেল", "100% / حقیقی پکسل"),
    "Adatta ritaglio al contenuto": ("Fit Crop to Content", "Ajustar el recorte al contenido",
                                     "Ajuster le recadrage au contenu", "Ajustar recorte ao conteúdo",
                                     "Sesuaikan pangkasan dengan konten", "使裁剪框适合内容",
                                     "सामग्री के अनुसार क्रॉप समायोजित करें", "ملاءمة الاقتصاص مع المحتوى",
                                     "বিষয়বস্তুর সঙ্গে ক্রপ মানানসই করুন", "مواد کے مطابق کراپ ایڈجسٹ کریں"),
    "Annulla riquadro ritaglio": ("Cancel Crop Box", "Cancelar marco de recorte",
                                  "Annuler le cadre de recadrage", "Cancelar caixa de corte",
                                  "Batalkan bingkai pangkasan", "取消裁剪框", "क्रॉप बॉक्स रद्द करें",
                                  "إلغاء إطار الاقتصاص", "ক্রপ বাক্স বাতিল করুন", "کراپ باکس منسوخ کریں"),
    "Applica ritaglio": ("Apply Crop", "Aplicar recorte", "Appliquer le recadrage", "Aplicar corte",
                         "Terapkan pangkasan", "应用裁剪", "क्रॉप लागू करें", "تطبيق الاقتصاص",
                         "ক্রপ প্রয়োগ করুন", "کراپ لاگو کریں"),
    "Applica sfumatura": ("Apply Feather", "Aplicar calado", "Appliquer le contour progressif",
                           "Aplicar difusão", "Terapkan pelembutan", "应用羽化", "फ़ेदर लागू करें",
                           "تطبيق التدرج على الحواف", "ফেদার প্রয়োগ করুন", "کناروں کو نرم کریں"),
    "Attiva solo elaborati": ("Enable Processed Frames Only", "Activar solo fotogramas procesados",
                              "Activer uniquement les images traitées", "Ativar somente quadros processados",
                              "Aktifkan hanya frame yang diproses", "仅启用已处理帧",
                              "केवल संसाधित फ़्रेम सक्रिय करें", "تفعيل الإطارات المعالجة فقط",
                              "শুধু প্রক্রিয়াজাত ফ্রেম সক্রিয় করুন", "صرف پروسیس شدہ فریم فعال کریں"),
    "Attiva/disattiva selezionati": ("Toggle Selected", "Activar/desactivar seleccionados",
                                     "Activer/désactiver la sélection", "Ativar/desativar selecionados",
                                     "Alihkan pilihan", "切换所选项", "चयनित को चालू/बंद करें",
                                     "تبديل المحدد", "নির্বাচিতগুলো চালু/বন্ধ করুন", "منتخب کو فعال/غیر فعال کریں"),
    "Automazione sui frame…": ("Automate Frames…", "Automatizar fotogramas…", "Automatiser les images…",
                               "Automatizar quadros…", "Otomatiskan frame…", "自动处理帧…",
                               "फ़्रेम पर स्वचालन चलाएँ…", "تشغيل الأتمتة على الإطارات…",
                               "ফ্রেমে স্বয়ংক্রিয় কাজ চালান…", "فریموں پر خودکاری چلائیں…"),
    "Automazione sul solo frame selezionato": ("Automate Selected Frame Only",
                                                "Automatizar solo el fotograma seleccionado",
                                                "Automatiser uniquement l’image sélectionnée",
                                                "Automatizar somente o quadro selecionado",
                                                "Otomatiskan hanya frame yang dipilih", "仅自动处理所选帧",
                                                "केवल चयनित फ़्रेम पर स्वचालन चलाएँ",
                                                "تشغيل الأتمتة على الإطار المحدد فقط",
                                                "শুধু নির্বাচিত ফ্রেমে স্বয়ংক্রিয় কাজ চালান",
                                                "صرف منتخب فریم پر خودکاری چلائیں"),
    "Avvia automazione cartella": ("Start Folder Automation", "Iniciar automatización de carpeta",
                                   "Lancer l’automatisation du dossier", "Iniciar automação da pasta",
                                   "Mulai otomatisasi folder", "开始文件夹自动处理", "फ़ोल्डर स्वचालन शुरू करें",
                                   "بدء أتمتة المجلد", "ফোল্ডার স্বয়ংক্রিয় কাজ শুরু করুন", "فولڈر کی خودکاری شروع کریں"),
    "Carica cartella immagini…": ("Load Image Folder…", "Cargar carpeta de imágenes…",
                                  "Charger un dossier d’images…", "Carregar pasta de imagens…",
                                  "Muat folder gambar…", "加载图像文件夹…", "छवियों का फ़ोल्डर लोड करें…",
                                  "تحميل مجلد الصور…", "ছবির ফোল্ডার লোড করুন…", "تصاویر کا فولڈر لوڈ کریں…"),
    "Continua cartella": ("Continue Folder", "Continuar carpeta", "Continuer le dossier", "Continuar pasta",
                          "Lanjutkan folder", "继续处理文件夹", "फ़ोल्डर जारी रखें", "متابعة المجلد",
                          "ফোল্ডার চালিয়ে যান", "فولڈر جاری رکھیں"),
    "Continua dopo errore…": ("Continue After Error…", "Continuar tras el error…",
                               "Continuer après l’erreur…", "Continuar após o erro…",
                               "Lanjutkan setelah kesalahan…", "出错后继续…", "त्रुटि के बाद जारी रखें…",
                               "المتابعة بعد الخطأ…", "ত্রুটির পর চালিয়ে যান…", "خرابی کے بعد جاری رکھیں…"),
    "Cronologia generazioni…": ("Generation History…", "Historial de generaciones…",
                                "Historique des générations…", "Histórico de gerações…", "Riwayat generasi…",
                                "生成历史…", "जनरेशन इतिहास…", "سجل الإنشاءات…", "জেনারেশনের ইতিহাস…",
                                "جنریشن کی سرگزشت…"),
    "Esegui solo salvataggio / esportazione…": ("Run Save / Export Only…", "Ejecutar solo guardar / exportar…",
                                                "Exécuter uniquement l’enregistrement / l’exportation…",
                                                "Executar somente salvar / exportar…", "Jalankan hanya simpan / ekspor…",
                                                "仅执行保存 / 导出…", "केवल सहेजें / निर्यात करें…",
                                                "تنفيذ الحفظ / التصدير فقط…", "শুধু সংরক্ষণ / রপ্তানি চালান…",
                                                "صرف محفوظ / برآمد چلائیں…"),
    "Esporta frame attivi…": ("Export Active Frames…", "Exportar fotogramas activos…",
                               "Exporter les images actives…", "Exportar quadros ativos…", "Ekspor frame aktif…",
                               "导出启用的帧…", "सक्रिय फ़्रेम निर्यात करें…", "تصدير الإطارات النشطة…",
                               "সক্রিয় ফ্রেম রপ্তানি করুন…", "فعال فریم برآمد کریں…"),
    "Esporta risultati…": ("Export Results…", "Exportar resultados…", "Exporter les résultats…",
                           "Exportar resultados…", "Ekspor hasil…", "导出结果…", "परिणाम निर्यात करें…",
                           "تصدير النتائج…", "ফলাফল রপ্তানি করুন…", "نتائج برآمد کریں…"),
    "Galleria di tutti i frame…": ("All Frames Gallery…", "Galería de todos los fotogramas…",
                                    "Galerie de toutes les images…", "Galeria de todos os quadros…",
                                    "Galeri semua frame…", "所有帧图库…", "सभी फ़्रेम की गैलरी…",
                                    "معرض كل الإطارات…", "সব ফ্রেমের গ্যালারি…", "تمام فریموں کی گیلری…"),
    "Genera o trasforma immagine (IA locale)…": ("Generate or Transform Image (Local AI)…",
                                                  "Generar o transformar imagen (IA local)…",
                                                  "Générer ou transformer une image (IA locale)…",
                                                  "Gerar ou transformar imagem (IA local)…",
                                                  "Buat atau ubah gambar (AI lokal)…", "生成或变换图像（本地 AI）…",
                                                  "छवि बनाएँ या रूपांतरित करें (स्थानीय AI)…",
                                                  "إنشاء صورة أو تحويلها (ذكاء اصطناعي محلي)…",
                                                  "ছবি তৈরি বা রূপান্তর করুন (স্থানীয় এআই)…",
                                                  "تصویر بنائیں یا تبدیل کریں (مقامی AI)…"),
    "Gestisci componenti esterni…": ("Manage External Components…", "Gestionar componentes externos…",
                                     "Gérer les composants externes…", "Gerenciar componentes externos…",
                                     "Kelola komponen eksternal…", "管理外部组件…", "बाहरी घटक प्रबंधित करें…",
                                     "إدارة المكونات الخارجية…", "বাহ্যিক উপাদান পরিচালনা করুন…",
                                     "بیرونی اجزا کا انتظام کریں…"),
    "Imposta parametri automazione": ("Set Automation Parameters", "Configurar parámetros de automatización",
                                      "Définir les paramètres d’automatisation", "Definir parâmetros da automação",
                                      "Atur parameter otomatisasi", "设置自动处理参数", "स्वचालन पैरामीटर सेट करें",
                                      "ضبط معلمات الأتمتة", "স্বয়ংক্রিয় কাজের প্যারামিটার নির্ধারণ করুন",
                                      "خودکاری کے پیرامیٹرز مقرر کریں"),
    "Intervallo colori…": ("Color Range…", "Gama de colores…", "Plage de couleurs…", "Intervalo de cores…",
                           "Rentang Warna…", "色彩范围…", "रंग सीमा…", "نطاق الألوان…", "রঙের পরিসর…",
                           "رنگوں کی حد…"),
    "Luminosità / contrasto / colore…": ("Brightness / Contrast / Color…", "Brillo / contraste / color…",
                                         "Luminosité / contraste / couleur…", "Brilho / contraste / cor…",
                                         "Kecerahan / kontras / warna…", "亮度 / 对比度 / 颜色…",
                                         "चमक / कंट्रास्ट / रंग…", "السطوع / التباين / اللون…",
                                         "উজ্জ্বলতা / কনট্রাস্ট / রং…", "چمک / کنٹراسٹ / رنگ…"),
    "Marionetta · modifica con perni": ("Puppet Warp · Edit Pins", "Deformación de posición libre · editar pines",
                                        "Déformation de marionnette · modifier les épingles",
                                        "Deformação de marionete · editar pinos", "Puppet Warp · Edit Pin",
                                        "操控变形 · 编辑图钉", "पपेट वार्प · पिन संपादित करें",
                                        "تحريك الدمية · تحرير نقاط التثبيت", "পাপেট ওয়ার্প · পিন সম্পাদনা করুন",
                                        "پپٹ وارپ · پن میں ترمیم کریں"),
    "Modifica immagine mantenendo la struttura (ControlNet)…": (
        "Edit Image While Preserving Structure (ControlNet)…",
        "Editar imagen conservando la estructura (ControlNet)…",
        "Modifier l’image en préservant la structure (ControlNet)…",
        "Editar imagem mantendo a estrutura (ControlNet)…",
        "Edit gambar dengan mempertahankan struktur (ControlNet)…",
        "编辑图像并保留结构（ControlNet）…", "संरचना बनाए रखते हुए छवि संपादित करें (ControlNet)…",
        "تعديل الصورة مع الحفاظ على البنية (ControlNet)…",
        "গঠন বজায় রেখে ছবি সম্পাদনা করুন (ControlNet)…",
        "ساخت برقرار رکھتے ہوئے تصویر میں ترمیم کریں (ControlNet)…"),
    "Modifica solo il frame selezionato": ("Edit Selected Frame Only", "Editar solo el fotograma seleccionado",
                                           "Modifier uniquement l’image sélectionnée",
                                           "Editar somente o quadro selecionado", "Edit hanya frame yang dipilih",
                                           "仅编辑所选帧", "केवल चयनित फ़्रेम संपादित करें",
                                           "تعديل الإطار المحدد فقط", "শুধু নির্বাচিত ফ্রেম সম্পাদনা করুন",
                                           "صرف منتخب فریم میں ترمیم کریں"),
    "Pixel del livello": ("Layer Pixels", "Píxeles de la capa", "Pixels du calque", "Pixels da camada",
                          "Piksel Lapisan", "图层像素", "परत के पिक्सेल", "بكسلات الطبقة",
                          "স্তরের পিক্সেল", "تہہ کے پکسل"),
    "Riempi in base al contenuto della selezione": (
        "Content-Aware Fill Selection", "Rellenar la selección según el contenido",
        "Remplir la sélection d’après le contenu", "Preencher a seleção conforme o conteúdo",
        "Isi seleksi sesuai konten", "根据内容填充选区", "चयन को सामग्री के अनुसार भरें",
        "تعبئة التحديد بحسب المحتوى", "বিষয়বস্তু অনুযায়ী নির্বাচন পূরণ করুন", "مواد کے مطابق انتخاب بھریں"),
    "Riempi selezione": ("Fill Selection", "Rellenar selección", "Remplir la sélection", "Preencher seleção",
                         "Isi Seleksi", "填充选区", "चयन भरें", "تعبئة التحديد", "নির্বাচন পূরণ করুন",
                         "انتخاب بھریں"),
    "Rinomina…": ("Rename…", "Cambiar nombre…", "Renommer…", "Renomear…", "Ubah Nama…", "重命名…",
                  "नाम बदलें…", "إعادة تسمية…", "নাম পরিবর্তন…", "نام تبدیل کریں…"),
    "Ripristina Auto": ("Reset Auto", "Restablecer automático", "Réinitialiser Auto", "Redefinir Auto",
                        "Atur Ulang Otomatis", "重置自动", "ऑटो रीसेट करें", "إعادة ضبط تلقائي",
                        "অটো রিসেট করুন", "آٹو ری سیٹ کریں"),
    "Riproduci animazione…": ("Play Animation…", "Reproducir animación…", "Lire l’animation…",
                              "Reproduzir animação…", "Putar Animasi…", "播放动画…", "ऐनिमेशन चलाएँ…",
                              "تشغيل الحركة…", "অ্যানিমেশন চালান…", "اینیمیشن چلائیں…"),
    "Salva preset laccio": ("Save Lasso Preset", "Guardar ajuste preestablecido del lazo",
                            "Enregistrer le préréglage du lasso", "Salvar predefinição do laço",
                            "Simpan Preset Lasso", "保存套索预设", "लासो प्रीसेट सहेजें",
                            "حفظ إعدادات اللاسو", "ল্যাসো প্রিসেট সংরক্ষণ করুন", "لیسو پری سیٹ محفوظ کریں"),
    "Scegli destinazione…": ("Choose Destination…", "Elegir destino…", "Choisir la destination…",
                              "Escolher destino…", "Pilih Tujuan…", "选择目标位置…", "गंतव्य चुनें…",
                              "اختيار الوجهة…", "গন্তব্য বেছে নিন…", "منزل منتخب کریں…"),
    "Storia modifiche…": ("Edit History…", "Historial de edición…", "Historique des modifications…",
                          "Histórico de edição…", "Riwayat Edit…", "编辑历史…", "संपादन इतिहास…",
                          "سجل التعديلات…", "সম্পাদনার ইতিহাস…", "ترمیم کی سرگزشت…"),
    "Svuota": ("Clear", "Vaciar", "Effacer", "Limpar", "Kosongkan", "清空", "खाली करें", "مسح",
               "ফাঁকা করুন", "خالی کریں"),
    "Trasformazione libera · Ctrl+T": ("Free Transform · Ctrl+T", "Transformación libre · Ctrl+T",
                                       "Transformation manuelle · Ctrl+T", "Transformação livre · Ctrl+T",
                                       "Transformasi Bebas · Ctrl+T", "自由变换 · Ctrl+T",
                                       "मुक्त रूपांतरण · Ctrl+T", "تحويل حر · Ctrl+T",
                                       "মুক্ত রূপান্তর · Ctrl+T", "آزاد تبدیلی · Ctrl+T"),
    "Usa area e riempi": ("Use Region and Fill", "Usar área y rellenar", "Utiliser la zone et remplir",
                          "Usar área e preencher", "Gunakan Area lalu Isi", "使用区域并填充",
                          "क्षेत्र चुनें और भरें", "استخدم المنطقة واملأها", "এলাকা ব্যবহার করে পূরণ করুন",
                          "علاقہ استعمال کرکے بھریں"),
}
for _phrase, _translations in _RELEASE_LABEL_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad release localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated

# Labels assembled in auxiliary panels, docking menus, canvas overlays and
# model descriptions. Keep these exact sources in one catalog so the Tk
# wrapper can also refresh them after an in-app language change.
_MORE_UI_TRANSLATIONS = {
    "Palette colori  ▸": ("Color Palette  ▸", "Paleta de colores  ▸", "Palette de couleurs  ▸", "Paleta de cores  ▸", "Palet Warna  ▸", "调色板  ▸", "रंग पट्टिका  ▸", "لوحة الألوان  ▸", "রঙের প্যালেট  ▸", "رنگوں کی تختی  ▸"),
    "Calamita ON": ("Snap ON", "Ajuste activado", "Accrochage activé", "Encaixe ativado", "Jepret AKTIF", "吸附开启", "स्नैप चालू", "الالتقاط مُفعّل", "স্ন্যাপ চালু", "اسنیپ آن"),
    "Risultato non disponibile": ("Result unavailable", "Resultado no disponible", "Résultat indisponible", "Resultado indisponível", "Hasil tidak tersedia", "结果不可用", "परिणाम उपलब्ध नहीं", "النتيجة غير متاحة", "ফলাফল উপলভ্য নয়", "نتیجہ دستیاب نہیں"),
    "Nessun riferimento": ("No reference", "Sin referencia", "Aucune référence", "Sem referência", "Tidak ada referensi", "无参考图", "कोई संदर्भ नहीं", "لا يوجد مرجع", "কোনো রেফারেন্স নেই", "کوئی حوالہ نہیں"),
    "PP": ("FG", "F", "AV", "PF", "DP", "前", "अग्र", "أم", "অগ্র", "پیش"),
    "SF": ("BG", "Fd", "AR", "FD", "BL", "背", "पृ", "خ", "পট", "پس"),
    "Spingi sposta i pixel seguendo la direzione del tratto.": ("Push moves pixels along the stroke direction.", "Empujar mueve los píxeles siguiendo la dirección del trazo.", "Pousser déplace les pixels dans le sens du trait.", "Empurrar move os pixels na direção do traço.", "Dorong piksel mengikuti arah sapuan.", "推动会沿笔划方向移动像素。", "धकेलें ब्रश स्ट्रोक की दिशा में पिक्सेल खिसकाता है।", "يدفع البكسلات باتجاه حركة الفرشاة.", "ধাক্কা স্ট্রোকের দিকে পিক্সেল সরায়।", "دھکیلیں پکسلز کو اسٹروک کی سمت میں حرکت دیتا ہے۔"),
    "Ricostruisci riduce gradualmente le deformazioni sotto il pennello.": ("Reconstruct gradually reduces distortions under the brush.", "Reconstruir reduce gradualmente las deformaciones bajo el pincel.", "Reconstruire réduit progressivement les déformations sous le pinceau.", "Reconstruir reduz gradualmente as deformações sob o pincel.", "Rekonstruksi mengurangi distorsi di bawah kuas secara bertahap.", "重建会逐步减轻画笔下的变形。", "पुनर्निर्माण ब्रश के नीचे विकृति को धीरे-धीरे कम करता है।", "تعيد إعادة البناء تقليل التشوهات تدريجيًا تحت الفرشاة.", "পুনর্গঠন ব্রাশের নিচের বিকৃতি ধীরে ধীরে কমায়।", "دوبارہ تعمیر برش کے نیچے بگاڑ کو بتدریج کم کرتی ہے۔"),
    "Leviga ammorbidisce le variazioni brusche della deformazione.": ("Smooth softens abrupt deformation changes.", "Suavizar atenúa los cambios bruscos de deformación.", "Lisser adoucit les variations brusques de la déformation.", "Suavizar ameniza mudanças bruscas na deformação.", "Haluskan melembutkan perubahan distorsi yang tajam.", "平滑会柔化变形的突变。", "मुलायम करें विकृति के अचानक बदलावों को नरम करता है।", "يخفف التنعيم التغيرات الحادة في التشوه.", "মসৃণ বিকৃতির আকস্মিক পরিবর্তন নরম করে।", "ہموار کریں بگاڑ کی اچانک تبدیلیوں کو نرم کرتا ہے۔"),
    "Ruota oraria torce i pixel intorno al centro del pennello.": ("Clockwise rotation twists pixels around the brush center.", "La rotación horaria retuerce los píxeles alrededor del centro del pincel.", "La rotation horaire fait pivoter les pixels autour du centre du pinceau.", "A rotação horária torce os pixels em torno do centro do pincel.", "Putaran searah jarum jam memuntir piksel di sekitar pusat kuas.", "顺时针旋转会使画笔中心周围的像素扭曲。", "दक्षिणावर्त घुमाव ब्रश के केंद्र के चारों ओर पिक्सेल मोड़ता है।", "يلوي التدوير مع عقارب الساعة البكسلات حول مركز الفرشاة.", "ঘড়ির কাঁটার দিকে ঘোরালে ব্রাশের কেন্দ্রের চারপাশে পিক্সেল মোচড়ায়।", "گھڑی کی سمت گردش برش کے مرکز کے گرد پکسلز کو مروڑتی ہے۔"),
    "Ruota antioraria torce i pixel nel verso opposto.": ("Counterclockwise rotation twists pixels in the opposite direction.", "La rotación antihoraria retuerce los píxeles en sentido contrario.", "La rotation antihoraire fait pivoter les pixels dans le sens opposé.", "A rotação anti-horária torce os pixels no sentido oposto.", "Putaran berlawanan arah jarum jam memuntir piksel ke arah sebaliknya.", "逆时针旋转会使像素朝相反方向扭曲。", "वामावर्त घुमाव पिक्सेल को विपरीत दिशा में मोड़ता है।", "يلوي التدوير عكس عقارب الساعة البكسلات في الاتجاه المعاكس.", "ঘড়ির কাঁটার বিপরীত দিকে ঘোরালে পিক্সেল উল্টো দিকে মোচড়ায়।", "گھڑی کی مخالف سمت گردش پکسلز کو الٹی سمت میں مروڑتی ہے۔"),
    "Sgonfia comprime i pixel verso il centro del pennello.": ("Pucker compresses pixels toward the brush center.", "Contraer comprime los píxeles hacia el centro del pincel.", "Resserrer comprime les pixels vers le centre du pinceau.", "Contrair comprime os pixels em direção ao centro do pincel.", "Kempiskan memampatkan piksel ke pusat kuas.", "收缩会将像素压向画笔中心。", "सिकोड़ें पिक्सेल को ब्रश के केंद्र की ओर दबाता है।", "يُقلّص البكسلات باتجاه مركز الفرشاة.", "সংকোচন পিক্সেলকে ব্রাশের কেন্দ্রের দিকে চাপে।", "سکیڑیں پکسلز کو برش کے مرکز کی طرف سکیڑتا ہے۔"),
    "Gonfia espande i pixel dal centro del pennello.": ("Bloat expands pixels outward from the brush center.", "Inflar expande los píxeles desde el centro del pincel.", "Gonfler étend les pixels depuis le centre du pinceau.", "Inflar expande os pixels a partir do centro do pincel.", "Menggembungkan memperluas piksel dari pusat kuas.", "膨胀会从画笔中心向外扩展像素。", "फुलाएँ ब्रश के केंद्र से पिक्सेल फैलाता है।", "يوسّع الانتفاخ البكسلات انطلاقًا من مركز الفرشاة.", "ফুলিয়ে দেওয়া ব্রাশের কেন্দ্র থেকে পিক্সেল ছড়ায়।", "پھلانا برش کے مرکز سے پکسلز کو پھیلاتا ہے۔"),
    "Finestra · in alto": ("Window · top", "Ventana · arriba", "Fenêtre · en haut", "Janela · em cima", "Jendela · atas", "窗口 · 顶部", "विंडो · ऊपर", "نافذة · أعلى", "উইন্ডো · উপরে", "ونڈو · اوپر"),
    "Finestra · in basso": ("Window · bottom", "Ventana · abajo", "Fenêtre · en bas", "Janela · embaixo", "Jendela · bawah", "窗口 · 底部", "विंडो · नीचे", "نافذة · أسفل", "উইন্ডো · নিচে", "ونڈو · نیچے"),
    "Finestra · a sinistra": ("Window · left", "Ventana · izquierda", "Fenêtre · à gauche", "Janela · à esquerda", "Jendela · kiri", "窗口 · 左侧", "विंडो · बायाँ", "نافذة · يسار", "উইন্ডো · বামে", "ونڈو · بائیں"),
    "Finestra · a destra": ("Window · right", "Ventana · derecha", "Fenêtre · à droite", "Janela · à direita", "Jendela · kanan", "窗口 · 右侧", "विंडो · दायाँ", "نافذة · يمين", "উইন্ডো · ডানে", "ونڈو · دائیں"),
    "Dock Livelli/Video · sopra": ("Layers/Video Dock · above", "Panel Capas/Vídeo · arriba", "Dock Calques/Vidéo · au-dessus", "Dock Camadas/Vídeo · acima", "Dock Lapisan/Video · atas", "图层/视频停靠面板 · 上方", "परतें/वीडियो डॉक · ऊपर", "إرساء الطبقات/الفيديو · أعلى", "স্তর/ভিডিও ডক · উপরে", "لیئرز/ویڈیو ڈاک · اوپر"),
    "Dock Livelli/Video · sotto": ("Layers/Video Dock · below", "Panel Capas/Vídeo · abajo", "Dock Calques/Vidéo · en dessous", "Dock Camadas/Vídeo · abaixo", "Dock Lapisan/Video · bawah", "图层/视频停靠面板 · 下方", "परतें/वीडियो डॉक · नीचे", "إرساء الطبقات/الفيديو · أسفل", "স্তর/ভিডিও ডক · নিচে", "لیئرز/ویڈیو ڈاک · نیچے"),
    "Dock Livelli/Video · lato sinistro": ("Layers/Video Dock · left side", "Panel Capas/Vídeo · lado izquierdo", "Dock Calques/Vidéo · côté gauche", "Dock Camadas/Vídeo · lado esquerdo", "Dock Lapisan/Video · sisi kiri", "图层/视频停靠面板 · 左侧", "परतें/वीडियो डॉक · बायाँ किनारा", "إرساء الطبقات/الفيديو · الجانب الأيسر", "স্তর/ভিডিও ডক · বাম পাশে", "لیئرز/ویڈیو ڈاک · بائیں جانب"),
    "Dock Livelli/Video · lato destro": ("Layers/Video Dock · right side", "Panel Capas/Vídeo · lado derecho", "Dock Calques/Vidéo · côté droit", "Dock Camadas/Vídeo · lado direito", "Dock Lapisan/Video · sisi kanan", "图层/视频停靠面板 · 右侧", "परतें/वीडियो डॉक · दायाँ किनारा", "إرساء الطبقات/الفيديو · الجانب الأيمن", "স্তর/ভিডিও ডক · ডান পাশে", "لیئرز/ویڈیو ڈاک · دائیں جانب"),
    "Scheda nel gruppo Video / Livelli": ("Tab in Video / Layers group", "Pestaña en el grupo Vídeo / Capas", "Onglet dans le groupe Vidéo / Calques", "Aba no grupo Vídeo / Camadas", "Tab di grup Video / Lapisan", "作为标签加入视频/图层组", "वीडियो / परत समूह में टैब", "علامة تبويب في مجموعة الفيديو/الطبقات", "ভিডিও / স্তর গোষ্ঠীতে ট্যাব", "ویڈیو / لیئرز گروپ میں ٹیب"),
    "Scheda nel gruppo strumenti": ("Tab in Tools group", "Pestaña en el grupo Herramientas", "Onglet dans le groupe Outils", "Aba no grupo Ferramentas", "Tab di grup Alat", "作为标签加入工具组", "उपकरण समूह में टैब", "علامة تبويب في مجموعة الأدوات", "টুল গোষ্ঠীতে ট্যাব", "ٹولز گروپ میں ٹیب"),
    "AGGANCIA · ALTO": ("DOCK · TOP", "ACOPLAR · ARRIBA", "ANCRER · HAUT", "ENCAIXAR · EM CIMA", "DOCK · ATAS", "停靠 · 顶部", "डॉक · ऊपर", "إرساء · أعلى", "ডক · উপরে", "ڈاک · اوپر"),
    "AGGANCIA · BASSO": ("DOCK · BOTTOM", "ACOPLAR · ABAJO", "ANCRER · BAS", "ENCAIXAR · EMBAIXO", "DOCK · BAWAH", "停靠 · 底部", "डॉक · नीचे", "إرساء · أسفل", "ডক · নিচে", "ڈاک · نیچے"),
    "AGGANCIA · SINISTRA": ("DOCK · LEFT", "ACOPLAR · IZQUIERDA", "ANCRER · GAUCHE", "ENCAIXAR · ESQUERDA", "DOCK · KIRI", "停靠 · 左侧", "डॉक · बायाँ", "إرساء · يسار", "ডক · বামে", "ڈاک · بائیں"),
    "AGGANCIA · DESTRA": ("DOCK · RIGHT", "ACOPLAR · DERECHA", "ANCRER · DROITE", "ENCAIXAR · DIREITA", "DOCK · KANAN", "停靠 · 右侧", "डॉक · दायाँ", "إرساء · يمين", "ডক · ডানে", "ڈاک · دائیں"),
    "DOCK PANNELLI · SOPRA": ("PANEL DOCK · ABOVE", "PANEL · ENCIMA", "DOCK DES PANNEAUX · AU-DESSUS", "DOCK DE PAINÉIS · ACIMA", "DOCK PANEL · ATAS", "面板停靠 · 上方", "पैनल डॉक · ऊपर", "إرساء اللوحات · أعلى", "প্যানেল ডক · উপরে", "پینل ڈاک · اوپر"),
    "DOCK PANNELLI · SOTTO": ("PANEL DOCK · BELOW", "PANEL · DEBAJO", "DOCK DES PANNEAUX · EN DESSOUS", "DOCK DE PAINÉIS · ABAIXO", "DOCK PANEL · BAWAH", "面板停靠 · 下方", "पैनल डॉक · नीचे", "إرساء اللوحات · أسفل", "প্যানেল ডক · নিচে", "پینل ڈاک · نیچے"),
    "DOCK PANNELLI · SINISTRA": ("PANEL DOCK · LEFT", "PANEL · IZQUIERDA", "DOCK DES PANNEAUX · À GAUCHE", "DOCK DE PAINÉIS · À ESQUERDA", "DOCK PANEL · KIRI", "面板停靠 · 左侧", "पैनल डॉक · बायाँ", "إرساء اللوحات · يسار", "প্যানেল ডক · বামে", "پینل ڈاک · بائیں"),
    "DOCK PANNELLI · DESTRA": ("PANEL DOCK · RIGHT", "PANEL · DERECHA", "DOCK DES PANNEAUX · À DROITE", "DOCK DE PAINÉIS · À DIREITA", "DOCK PANEL · KANAN", "面板停靠 · 右侧", "पैनल डॉक · दायाँ", "إرساء اللوحات · يمين", "প্যানেল ডক · ডানে", "پینل ڈاک · دائیں"),
    "AGGIUNGI COME SCHEDA · VIDEO / LIVELLI": ("ADD AS TAB · VIDEO / LAYERS", "AÑADIR COMO PESTAÑA · VÍDEO / CAPAS", "AJOUTER COMME ONGLET · VIDÉO / CALQUES", "ADICIONAR COMO ABA · VÍDEO / CAMADAS", "TAMBAHKAN SEBAGAI TAB · VIDEO / LAPISAN", "添加为标签 · 视频/图层", "टैब के रूप में जोड़ें · वीडियो / परतें", "إضافة كعلامة تبويب · الفيديو/الطبقات", "ট্যাব হিসেবে যোগ করুন · ভিডিও / স্তর", "ٹیب کے طور پر شامل کریں · ویڈیو / لیئرز"),
    "AGGIUNGI COME SCHEDA · PANNELLI": ("ADD AS TAB · PANELS", "AÑADIR COMO PESTAÑA · PANELES", "AJOUTER COMME ONGLET · PANNEAUX", "ADICIONAR COMO ABA · PAINÉIS", "TAMBAHKAN SEBAGAI TAB · PANEL", "添加为标签 · 面板", "टैब के रूप में जोड़ें · पैनल", "إضافة كعلامة تبويب · اللوحات", "ট্যাব হিসেবে যোগ করুন · প্যানেল", "ٹیب کے طور پر شامل کریں · پینل"),
    "DOCK INTERO · SINISTRA": ("ENTIRE DOCK · LEFT", "DOCK COMPLETO · IZQUIERDA", "DOCK ENTIER · GAUCHE", "DOCK INTEIRO · ESQUERDA", "SELURUH DOCK · KIRI", "整个停靠区 · 左侧", "पूरा डॉक · बायाँ", "مجموعة الإرساء كاملة · يسار", "পুরো ডক · বামে", "مکمل ڈاک · بائیں"),
    "DOCK INTERO · DESTRA": ("ENTIRE DOCK · RIGHT", "DOCK COMPLETO · DERECHA", "DOCK ENTIER · DROITE", "DOCK INTEIRO · DIREITA", "SELURUH DOCK · KANAN", "整个停靠区 · 右侧", "पूरा डॉक · दायाँ", "مجموعة الإرساء كاملة · يمين", "পুরো ডক · ডানে", "مکمل ڈاک · دائیں"),
    "INSERISCI · VIDEO / LIVELLI": ("INSERT · VIDEO / LAYERS", "INSERTAR · VÍDEO / CAPAS", "INSÉRER · VIDÉO / CALQUES", "INSERIR · VÍDEO / CAMADAS", "SISIPKAN · VIDEO / LAPISAN", "插入 · 视频/图层", "डालें · वीडियो / परतें", "إدراج · الفيديو/الطبقات", "ঢোকান · ভিডিও / স্তর", "داخل کریں · ویڈیو / لیئرز"),
    "INSERISCI · PANNELLI STRUMENTI": ("INSERT · TOOL PANELS", "INSERTAR · PANELES DE HERRAMIENTAS", "INSÉRER · PANNEAUX D’OUTILS", "INSERIR · PAINÉIS DE FERRAMENTAS", "SISIPKAN · PANEL ALAT", "插入 · 工具面板", "डालें · टूल पैनल", "إدراج · لوحات الأدوات", "ঢোকান · টুল প্যানেল", "داخل کریں · ٹول پینلز"),
    "Comandi": ("Commands", "Comandos", "Commandes", "Comandos", "Perintah", "命令", "कमांड", "الأوامر", "কমান্ড", "کمانڈز"),
    "Prop.": ("Props.", "Prop.", "Prop.", "Prop.", "Properti", "属性", "गुण", "خصائص", "বৈশিষ্ট্য", "خصوصیات"),
    "Sel.": ("Sel.", "Sel.", "Sél.", "Sel.", "Pil.", "选区", "चयन", "تحديد", "নির্বাচন", "انتخاب"),
    "Strum.": ("Tools", "Herram.", "Outils", "Ferram.", "Alat", "工具", "उपकरण", "أدوات", "টুল", "ٹولز"),
    "Auto": ("Automation", "Automatización", "Automatisation", "Automação", "Otomatisasi", "自动化", "स्वचालन", "أتمتة", "স্বয়ংক্রিয়তা", "خودکاری"),
    "Real-ESRGAN — generale": ("Real-ESRGAN — general", "Real-ESRGAN — general", "Real-ESRGAN — général", "Real-ESRGAN — geral", "Real-ESRGAN — umum", "Real-ESRGAN — 通用", "Real-ESRGAN — सामान्य", "Real-ESRGAN — عام", "Real-ESRGAN — সাধারণ", "Real-ESRGAN — عمومی"),
    "Real-ESRGAN — anime": ("Real-ESRGAN — anime", "Real-ESRGAN — anime", "Real-ESRGAN — anime", "Real-ESRGAN — anime", "Real-ESRGAN — anime", "Real-ESRGAN — 动漫", "Real-ESRGAN — एनीमे", "Real-ESRGAN — أنمي", "Real-ESRGAN — অ্যানিমে", "Real-ESRGAN — اینیمی"),
    "Real-ESRGAN — anime veloce": ("Real-ESRGAN — fast anime", "Real-ESRGAN — anime rápido", "Real-ESRGAN — anime rapide", "Real-ESRGAN — anime rápido", "Real-ESRGAN — anime cepat", "Real-ESRGAN — 快速动漫", "Real-ESRGAN — तेज़ एनीमे", "Real-ESRGAN — أنمي سريع", "Real-ESRGAN — দ্রুত অ্যানিমে", "Real-ESRGAN — تیز اینیمی"),
    "SPAN HFA2k — illustrazioni": ("SPAN HFA2k — illustrations", "SPAN HFA2k — ilustraciones", "SPAN HFA2k — illustrations", "SPAN HFA2k — ilustrações", "SPAN HFA2k — ilustrasi", "SPAN HFA2k — 插画", "SPAN HFA2k — चित्रण", "SPAN HFA2k — رسوم توضيحية", "SPAN HFA2k — চিত্র", "SPAN HFA2k — عکاسی"),
    "RealPLKSR HFA2k — illustrazioni": ("RealPLKSR HFA2k — illustrations", "RealPLKSR HFA2k — ilustraciones", "RealPLKSR HFA2k — illustrations", "RealPLKSR HFA2k — ilustrações", "RealPLKSR HFA2k — ilustrasi", "RealPLKSR HFA2k — 插画", "RealPLKSR HFA2k — चित्रण", "RealPLKSR HFA2k — رسوم توضيحية", "RealPLKSR HFA2k — চিত্র", "RealPLKSR HFA2k — عکاسی"),
    "LexicaDAT2 — immagini IA": ("LexicaDAT2 — AI images", "LexicaDAT2 — imágenes de IA", "LexicaDAT2 — images IA", "LexicaDAT2 — imagens de IA", "LexicaDAT2 — gambar AI", "LexicaDAT2 — AI 图像", "LexicaDAT2 — AI छवियाँ", "LexicaDAT2 — صور ذكاء اصطناعي", "LexicaDAT2 — এআই ছবি", "LexicaDAT2 — AI تصاویر"),
    "Real-HAT Sharper — dettagli e strutture": ("Real-HAT Sharper — details and structures", "Real-HAT Sharper — detalles y estructuras", "Real-HAT Sharper — détails et structures", "Real-HAT Sharper — detalhes e estruturas", "Real-HAT Sharper — detail dan struktur", "Real-HAT Sharper — 细节与结构", "Real-HAT Sharper — विवरण और संरचनाएँ", "Real-HAT Sharper — تفاصيل وهياكل", "Real-HAT Sharper — বিবরণ ও কাঠামো", "Real-HAT Sharper — تفصیل اور ساخت"),
    "ATD RealWebPhoto — strutture e texture": ("ATD RealWebPhoto — structures and textures", "ATD RealWebPhoto — estructuras y texturas", "ATD RealWebPhoto — structures et textures", "ATD RealWebPhoto — estruturas e texturas", "ATD RealWebPhoto — struktur dan tekstur", "ATD RealWebPhoto — 结构与纹理", "ATD RealWebPhoto — संरचनाएँ और बनावट", "ATD RealWebPhoto — هياكل وخامات", "ATD RealWebPhoto — কাঠামো ও টেক্সচার", "ATD RealWebPhoto — ساخت اور بناوٹ"),
    "Installato": ("Installed", "Instalado", "Installé", "Instalado", "Terpasang", "已安装", "इंस्टॉल किया गया", "مثبّت", "ইনস্টল করা হয়েছে", "انسٹال شدہ"),
    "Non installato. Apri Immagine → Gestisci componenti IA… per scaricarlo e verificarlo.": ("Not installed. Open Image → Manage External Components… to download and verify it.", "No instalado. Abre Imagen → Gestionar componentes externos… para descargarlo y verificarlo.", "Non installé. Ouvrez Image → Gérer les composants externes… pour le télécharger et le vérifier.", "Não instalado. Abra Imagem → Gerenciar componentes externos… para baixar e verificar.", "Belum terpasang. Buka Gambar → Kelola Komponen Eksternal… untuk mengunduh dan memverifikasinya.", "未安装。打开“图像”→“管理外部组件…”以下载并验证。", "इंस्टॉल नहीं है। डाउनलोड और सत्यापन के लिए छवि → बाहरी घटक प्रबंधित करें… खोलें।", "غير مثبّت. افتح صورة ← إدارة المكونات الخارجية… لتنزيله والتحقق منه.", "ইনস্টল করা নেই। ডাউনলোড ও যাচাই করতে ছবি → বাহ্যিক উপাদান পরিচালনা করুন… খুলুন।", "انسٹال نہیں۔ ڈاؤن لوڈ اور تصدیق کے لیے تصویر → بیرونی اجزا کا انتظام کریں… کھولیں۔"),
    "Non installato. Questo modello non è ancora nel catalogo installabile della variante release.": ("Not installed. This model is not yet in the release build's installable catalog.", "No instalado. Este modelo aún no está en el catálogo instalable de la versión de lanzamiento.", "Non installé. Ce modèle ne figure pas encore dans le catalogue installable de la version de diffusion.", "Não instalado. Este modelo ainda não consta no catálogo instalável da versão de lançamento.", "Belum terpasang. Model ini belum tersedia di katalog instalasi rilis.", "未安装。此模型尚未列入发布版的可安装目录。", "इंस्टॉल नहीं है। यह मॉडल अभी रिलीज़ संस्करण की इंस्टॉल करने योग्य सूची में नहीं है।", "غير مثبّت. هذا النموذج غير موجود بعد في كتالوج التثبيت لهذا الإصدار.", "ইনস্টল করা নেই। এই মডেলটি এখনও রিলিজ সংস্করণের ইনস্টলযোগ্য তালিকায় নেই।", "انسٹال نہیں۔ یہ ماڈل ابھی ریلیز کے قابلِ تنصیب فہرست میں شامل نہیں۔"),
    "Tutti i livelli vengono ingranditi mantenendo trasparenza e posizioni.": ("All layers are upscaled while preserving transparency and positions.", "Todos los niveles se amplían conservando la transparencia y la posición.", "Tous les calques sont agrandis en conservant la transparence et leur position.", "Todas as camadas são ampliadas mantendo a transparência e as posições.", "Semua lapisan diperbesar dengan mempertahankan transparansi dan posisinya.", "放大所有图层，同时保留透明度和位置。", "पारदर्शिता और स्थिति बनाए रखते हुए सभी परतों का आकार बढ़ाया जाता है।", "يتم تكبير كل الطبقات مع الحفاظ على الشفافية والمواضع.", "স্বচ্ছতা ও অবস্থান বজায় রেখে সব স্তর বড় করা হয়।", "شفافیت اور پوزیشن برقرار رکھتے ہوئے تمام لیئرز کو بڑا کیا جاتا ہے۔"),
    "Auto usa NVIDIA se disponibile per i modelli PyTorch; Real-ESRGAN usa Vulkan. I modelli pesanti sono lenti sul processore.": ("Auto uses NVIDIA when available for PyTorch models; Real-ESRGAN uses Vulkan. Heavy models are slow on the CPU.", "Auto usa NVIDIA si está disponible para los modelos PyTorch; Real-ESRGAN usa Vulkan. Los modelos pesados son lentos en el procesador.", "Auto utilise NVIDIA si disponible pour les modèles PyTorch ; Real-ESRGAN utilise Vulkan. Les modèles lourds sont lents sur le processeur.", "Auto usa NVIDIA quando disponível para modelos PyTorch; Real-ESRGAN usa Vulkan. Modelos pesados são lentos no processador.", "Auto memakai NVIDIA jika tersedia untuk model PyTorch; Real-ESRGAN memakai Vulkan. Model berat lambat di prosesor.", "PyTorch 模型在可用时由 Auto 使用 NVIDIA；Real-ESRGAN 使用 Vulkan。大型模型在 CPU 上运行较慢。", "PyTorch मॉडल के लिए उपलब्ध होने पर Auto NVIDIA का उपयोग करता है; Real-ESRGAN Vulkan का उपयोग करता है। भारी मॉडल प्रोसेसर पर धीमे हैं।", "يستخدم Auto بطاقة NVIDIA عند توفرها لنماذج PyTorch؛ ويستخدم Real-ESRGAN تقنية Vulkan. النماذج الثقيلة بطيئة على المعالج.", "PyTorch মডেলের জন্য পাওয়া গেলে Auto NVIDIA ব্যবহার করে; Real-ESRGAN Vulkan ব্যবহার করে। ভারী মডেল প্রসেসরে ধীর।", "PyTorch ماڈلز کے لیے دستیاب ہونے پر Auto NVIDIA استعمال کرتا ہے؛ Real-ESRGAN Vulkan استعمال کرتا ہے۔ بھاری ماڈل پروسیسر پر سست ہیں۔"),
    "Medio": ("Medium", "Medio", "Moyen", "Médio", "Sedang", "中等", "मध्यम", "متوسط", "মাঝারি", "درمیانہ"),
    "Leggero": ("Light", "Ligero", "Léger", "Leve", "Ringan", "轻量", "हल्का", "خفيف", "হালকা", "ہلکا"),
    "Pesante": ("Heavy", "Pesado", "Lourd", "Pesado", "Berat", "重量级", "भारी", "ثقيل", "ভারী", "بھاری"),
    "Immagini generiche; dettagli più marcati.": ("General images; stronger details.", "Imágenes generales; detalles más marcados.", "Images générales ; détails plus marqués.", "Imagens gerais; detalhes mais acentuados.", "Gambar umum; detail lebih tegas.", "通用图像；细节更明显。", "सामान्य छवियाँ; अधिक स्पष्ट विवरण।", "للصور العامة؛ تفاصيل أوضح.", "সাধারণ ছবি; আরও স্পষ্ট বিবরণ।", "عام تصاویر؛ نمایاں تفصیلات۔"),
    "Disegni e illustrazioni.": ("Drawings and illustrations.", "Dibujos e ilustraciones.", "Dessins et illustrations.", "Desenhos e ilustrações.", "Gambar dan ilustrasi.", "绘画和插图。", "चित्र और चित्रण।", "للرسوم التوضيحية.", "অঙ্কন ও চিত্রণ।", "ڈرائنگ اور عکاسی۔"),
    "Illustrazioni e animazione; rapido, scale native 2×/3×/4×.": ("Illustrations and animation; fast, native 2×/3×/4× scales.", "Ilustraciones y animación; rápido, escalas nativas 2×/3×/4×.", "Illustrations et animation ; rapide, facteurs natifs 2×/3×/4×.", "Ilustrações e animação; rápido, escalas nativas 2×/3×/4×.", "Ilustrasi dan animasi; cepat, skala bawaan 2×/3×/4×.", "插画和动画；速度快，原生倍率为 2×/3×/4×。", "चित्रण और एनिमेशन; तेज़, मूल स्केल 2×/3×/4×।", "للرسوم المتحركة والتوضيحية؛ سريع وبمقاييس أصلية 2×/3×/4×.", "চিত্র ও অ্যানিমেশন; দ্রুত, নিজস্ব স্কেল 2×/3×/4×।", "عکاسی اور اینیمیشن؛ تیز، مقامی اسکیل 2×/3×/4×۔"),
    "Modello dedicato alle illustrazioni, nativo 2×.": ("Dedicated illustration model, native 2×.", "Modelo dedicado a ilustraciones, nativo 2×.", "Modèle dédié aux illustrations, natif 2×.", "Modelo dedicado a ilustrações, nativo 2×.", "Model khusus ilustrasi, skala bawaan 2×.", "专用插画模型，原生倍率 2×。", "चित्रण के लिए विशेष मॉडल, मूल स्केल 2×।", "نموذج مخصص للرسوم التوضيحية، بمقياس أصلي 2×.", "চিত্রের জন্য বিশেষ মডেল, নিজস্ব স্কেল 2×।", "عکاسی کے لیے مخصوص ماڈل، مقامی اسکیل 2×۔"),
    "Restauro di illustrazioni con compressione e sfocatura.": ("Illustration restoration with compression and blur.", "Restauración de ilustraciones con compresión y desenfoque.", "Restauration d’illustrations avec compression et flou.", "Restauração de ilustrações com compressão e desfoque.", "Pemulihan ilustrasi dengan kompresi dan blur.", "修复经过压缩和模糊处理的插画。", "कंप्रेशन और धुंधलेपन वाली चित्रकारी की बहाली।", "ترميم الرسوم التوضيحية المتأثرة بالضغط والضبابية.", "কমপ্রেশন ও ঝাপসা হওয়া চিত্র পুনরুদ্ধার।", "کمپریشن اور دھندلاہٹ والی عکاسی کی بحالی۔"),
    "Addestrato su immagini generate con IA; ricostruisce texture.": ("Trained on AI-generated images; reconstructs textures.", "Entrenado con imágenes generadas por IA; reconstruye texturas.", "Entraîné sur des images générées par IA ; reconstruit les textures.", "Treinado com imagens geradas por IA; reconstrói texturas.", "Dilatih dengan gambar buatan AI; merekonstruksi tekstur.", "使用 AI 生成图像训练；重建纹理。", "AI-जनित छवियों पर प्रशिक्षित; बनावट फिर से बनाता है।", "مدرّب على صور مولّدة بالذكاء الاصطناعي؛ يعيد بناء الخامات.", "এআই-তৈরি ছবিতে প্রশিক্ষিত; টেক্সচার পুনর্গঠন করে।", "AI سے تیار کردہ تصاویر پر تربیت یافتہ؛ بناوٹ دوبارہ بناتا ہے۔"),
    "Più nitidezza e dettaglio ricostruito: consigliato per strutture e materiali.": ("More sharpness and reconstructed detail: recommended for structures and materials.", "Más nitidez y detalle reconstruido: recomendado para estructuras y materiales.", "Plus de netteté et de détails reconstruits : recommandé pour les structures et les matériaux.", "Mais nitidez e detalhes reconstruídos: recomendado para estruturas e materiais.", "Ketajaman dan detail rekonstruksi lebih tinggi: disarankan untuk struktur dan material.", "更清晰并重建细节：适合结构和材质。", "अधिक स्पष्टता और पुनर्निर्मित विवरण: संरचनाओं और सामग्रियों के लिए अनुशंसित।", "حدة وتفاصيل معاد بناؤها أكثر: موصى به للهياكل والمواد.", "আরও তীক্ষ্ণতা ও পুনর্গঠিত বিবরণ: কাঠামো ও উপকরণের জন্য সুপারিশকৃত।", "زیادہ شارپنس اور دوبارہ بنائی گئی تفصیل: ساخت اور مواد کے لیے تجویز کردہ۔"),
    "Restauro percettivo di fotografie, edifici e texture; può modificare dettagli.": ("Perceptual restoration for photos, buildings, and textures; may alter details.", "Restauración perceptual de fotos, edificios y texturas; puede modificar detalles.", "Restauration perceptuelle de photos, bâtiments et textures ; peut modifier les détails.", "Restauração perceptual de fotos, edifícios e texturas; pode alterar detalhes.", "Pemulihan perseptual untuk foto, bangunan, dan tekstur; detail dapat berubah.", "用于照片、建筑和纹理的感知式修复；可能改变细节。", "फ़ोटो, इमारतों और बनावट का दृश्य-आधारित पुनर्स्थापन; विवरण बदल सकते हैं।", "استعادة إدراكية للصور والمباني والخامات؛ قد تغيّر التفاصيل.", "ছবি, ভবন ও টেক্সচারের পারসেপচুয়াল পুনরুদ্ধার; বিবরণ বদলাতে পারে।", "تصاویر، عمارتوں اور بناوٹ کی ادراکی بحالی؛ تفصیلات بدل سکتی ہیں۔"),
}
for _phrase, _translations in _MORE_UI_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad auxiliary release localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated
for _locale in _LOCALE_ORDER:
    _CORE.setdefault(_locale, {})["AutomAzioneHC"] = "AutomAzioneHC"

# Fixed choice labels used by comboboxes. These are stored in Italian by the
# editor and translated only for display. Unknown model and user-defined names
# remain unchanged.
_COMBO_VALUE_TRANSLATIONS = {
    "Aggiungi +": ("Add +", "Añadir +", "Ajouter +", "Adicionar +", "Tambahkan +", "添加 +", "जोड़ें +", "إضافة +", "যোগ করুন +", "شامل کریں +"),
    "Alto": ("High", "Alto", "Élevé", "Alto", "Tinggi", "高", "उच्च", "مرتفع", "উচ্চ", "بلند"),
    "Auto": ("Auto", "Auto", "Auto", "Auto", "Otomatis", "自动", "स्वचालित", "تلقائي", "স্বয়ংক্রিয়", "خودکار"),
    "Auto simile al bordo": ("Edge-like Auto", "Auto similar al borde", "Auto similaire au bord", "Auto semelhante à borda", "Otomatis mirip tepi", "类似边缘的自动模式", "किनारे जैसा ऑटो", "تلقائي مشابه للحافة", "প্রান্তের মতো স্বয়ংক্রিয়", "کنارے جیسا خودکار"),
    "Automatica": ("Automatic", "Automática", "Automatique", "Automática", "Otomatis", "自动", "स्वचालित", "تلقائي", "স্বয়ংক্রিয়", "خودکار"),
    "Automatico": ("Automatic", "Automático", "Automatique", "Automático", "Otomatis", "自动", "स्वचालित", "تلقائي", "স্বয়ংক্রিয়", "خودکار"),
    "Bianco": ("White", "Blanco", "Blanc", "Branco", "Putih", "白色", "सफेद", "أبيض", "সাদা", "سفید"),
    "Diamante": ("Diamond", "Diamante", "Diamant", "Diamante", "Berlian", "菱形", "हीरा", "ماسة", "হীরা", "ہیرا"),
    "Fondo scuro": ("Dark background", "Fondo oscuro", "Fond sombre", "Fundo escuro", "Latar gelap", "深色背景", "गहरा पृष्ठभूमि", "خلفية داكنة", "গাঢ় পটভূমি", "گہرا پس منظر"),
    "GPU NVIDIA": ("NVIDIA GPU", "GPU NVIDIA", "GPU NVIDIA", "GPU NVIDIA", "GPU NVIDIA", "NVIDIA GPU", "NVIDIA GPU", "وحدة معالجة رسومات NVIDIA", "NVIDIA GPU", "NVIDIA GPU"),
    "Gonfia (Bloat)": ("Inflate (Bloat)", "Inflar (Bloat)", "Gonfler (Bloat)", "Inflar (Bloat)", "Menggembungkan (Bloat)", "膨胀（Bloat）", "फुलाएँ (Bloat)", "انتفاخ (Bloat)", "ফুলিয়ে দিন (Bloat)", "پھلائیں (Bloat)"),
    "Graduale": ("Soft", "Suave", "Progressif", "Suave", "Lembut", "柔和", "नरम", "ناعم", "নরম", "نرم"),
    "Grandi": ("Large", "Grandes", "Grands", "Grandes", "Besar", "大", "बड़े", "كبيرة", "বড়", "بڑے"),
    "JPEG su bianco": ("JPEG on white", "JPEG sobre blanco", "JPEG sur fond blanc", "JPEG com fundo branco", "JPEG dengan latar putih", "白底 JPEG", "सफेद पृष्ठभूमि पर JPEG", "JPEG على خلفية بيضاء", "সাদা পটভূমিতে JPEG", "سفید پس منظر پر JPEG"),
    "Leviga": ("Smooth", "Suavizar", "Lisser", "Suavizar", "Haluskan", "平滑", "मुलायम करें", "تنعيم", "মসৃণ করুন", "ہموار کریں"),
    "Maschera": ("Mask", "Máscara", "Masque", "Máscara", "Masker", "蒙版", "मास्क", "قناع", "মাস্ক", "ماسک"),
    "Maschera IA": ("AI Mask", "Máscara de IA", "Masque IA", "Máscara de IA", "Masker AI", "AI 蒙版", "AI मास्क", "قناع الذكاء الاصطناعي", "AI মাস্ক", "AI ماسک"),
    "Molto alto": ("Very high", "Muy alto", "Très élevé", "Muito alto", "Sangat tinggi", "很高", "बहुत उच्च", "مرتفع جدًا", "খুব উচ্চ", "بہت بلند"),
    "Navier–Stokes · linee e sfumature": ("Navier–Stokes · lines and gradients", "Navier–Stokes · líneas y degradados", "Navier–Stokes · lignes et dégradés", "Navier–Stokes · linhas e gradientes", "Navier–Stokes · garis dan gradasi", "Navier–Stokes · 线条与渐变", "Navier–Stokes · रेखाएँ और ग्रेडिएंट", "Navier–Stokes · خطوط وتدرجات", "Navier–Stokes · রেখা ও গ্রেডিয়েন্ট", "Navier–Stokes · لکیریں اور گریڈینٹس"),
    "Nessuno": ("None", "Ninguno", "Aucun", "Nenhum", "Tidak ada", "无", "कोई नहीं", "لا شيء", "কোনোটিই নয়", "کوئی نہیں"),
    "Netto": ("Hard", "Duro", "Net", "Nítido", "Keras", "硬边", "सख्त", "حاد", "শক্ত", "سخت"),
    "Normali": ("Normal", "Normales", "Normaux", "Normais", "Normal", "普通", "सामान्य", "عادي", "স্বাভাবিক", "عام"),
    "Nuova selezione": ("New Selection", "Nueva selección", "Nouvelle sélection", "Nova seleção", "Seleksi Baru", "新建选区", "नया चयन", "تحديد جديد", "নতুন নির্বাচন", "نیا انتخاب"),
    "PNG su bianco": ("PNG on white", "PNG sobre blanco", "PNG sur fond blanc", "PNG com fundo branco", "PNG dengan latar putih", "白底 PNG", "सफेद पृष्ठभूमि पर PNG", "PNG على خلفية بيضاء", "সাদা পটভূমিতে PNG", "سفید پس منظر پر PNG"),
    "PNG trasparente": ("Transparent PNG", "PNG transparente", "PNG transparent", "PNG transparente", "PNG transparan", "透明 PNG", "पारदर्शी PNG", "PNG شفاف", "স্বচ্ছ PNG", "شفاف PNG"),
    "PatchMatch": ("PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch", "PatchMatch"),
    "Personalizzata": ("Custom", "Personalizada", "Personnalisée", "Personalizada", "Kustom", "自定义", "कस्टम", "مخصص", "কাস্টম", "حسبِ ضرورت"),
    "Piccoli": ("Small", "Pequeños", "Petits", "Pequenos", "Kecil", "小", "छोटे", "صغيرة", "ছোট", "چھوٹے"),
    "Predefinito": ("Default", "Predeterminado", "Par défaut", "Padrão", "Default", "默认", "डिफ़ॉल्ट", "افتراضي", "ডিফল্ট", "طے شدہ"),
    "Processore": ("Processor", "Procesador", "Processeur", "Processador", "Prosesor", "处理器", "प्रोसेसर", "المعالج", "প্রসেসর", "پروسیسر"),
    "Quadrata": ("Square", "Cuadrada", "Carrée", "Quadrada", "Persegi", "正方形", "वर्गाकार", "مربع", "বর্গাকার", "مربع"),
    "Rettangolare": ("Rectangular", "Rectangular", "Rectangulaire", "Retangular", "Persegi panjang", "矩形", "आयताकार", "مستطيل", "আয়তাকার", "مستطیل"),
    "Ricostruisci": ("Reconstruct", "Reconstruir", "Reconstruire", "Reconstruir", "Rekonstruksi", "重建", "पुनर्निर्माण", "إعادة البناء", "পুনর্গঠন", "دوبارہ بنائیں"),
    "Riempimento contestuale": ("Content-Aware Fill", "Relleno según el contenido", "Remplissage d’après le contenu", "Preenchimento sensível ao conteúdo", "Isi sesuai konten", "内容识别填充", "सामग्री के आधार पर भरें", "تعبئة حسب المحتوى", "বিষয়বস্তু অনুযায়ী পূরণ", "مواد کے مطابق بھریں"),
    "Rotonda": ("Round", "Redonda", "Ronde", "Redonda", "Bulat", "圆形", "गोल", "مستدير", "গোলাকার", "گول"),
    "Ruota antioraria": ("Rotate Counterclockwise", "Girar en sentido antihorario", "Rotation antihoraire", "Girar no sentido anti-horário", "Putar berlawanan arah jarum jam", "逆时针旋转", "वामावर्त घुमाएँ", "تدوير عكس عقارب الساعة", "ঘড়ির কাঁটার বিপরীতে ঘোরান", "گھڑی کی مخالف سمت گھمائیں"),
    "Ruota oraria": ("Rotate Clockwise", "Girar en sentido horario", "Rotation horaire", "Girar no sentido horário", "Putar searah jarum jam", "顺时针旋转", "दक्षिणावर्त घुमाएँ", "تدوير مع عقارب الساعة", "ঘড়ির কাঁটার দিকে ঘোরান", "گھڑی کی سمت گھمائیں"),
    "Sgonfia (Pucker)": ("Pucker (Pucker)", "Contraer (Pucker)", "Resserrer (Pucker)", "Contrair (Pucker)", "Kempiskan (Pucker)", "收缩（Pucker）", "सिकोड़ें (Pucker)", "تصغير (Pucker)", "সঙ্কুচিত করুন (Pucker)", "سکیڑیں (Pucker)"),
    "Sostituisci selezione": ("Replace Selection", "Reemplazar selección", "Remplacer la sélection", "Substituir seleção", "Ganti Seleksi", "替换选区", "चयन बदलें", "استبدال التحديد", "নির্বাচন প্রতিস্থাপন", "انتخاب بدلیں"),
    "Sottrai dalla selezione": ("Subtract from Selection", "Restar de la selección", "Soustraire de la sélection", "Subtrair da seleção", "Kurangi dari Seleksi", "从选区中减去", "चयन से घटाएँ", "طرح من التحديد", "নির্বাচন থেকে বাদ দিন", "انتخاب سے منہا کریں"),
    "Sottrai −": ("Subtract −", "Restar −", "Soustraire −", "Subtrair −", "Kurangi −", "减去 −", "घटाएँ −", "طرح −", "বাদ দিন −", "منہا کریں −"),
    "Spingi": ("Push", "Empujar", "Pousser", "Empurrar", "Dorong", "推动", "धकेलें", "دفع", "ঠেলুন", "دھکیلیں"),
    "Standard": ("Standard", "Estándar", "Standard", "Padrão", "Standar", "标准", "मानक", "قياسي", "মানক", "معیاری"),
    "Superfici uniformi": ("Uniform surfaces", "Superficies uniformes", "Surfaces uniformes", "Superfícies uniformes", "Permukaan seragam", "均匀表面", "समतल सतहें", "أسطح موحدة", "সমতল পৃষ্ঠ", "یکساں سطحیں"),
    "Texture e dettagli": ("Texture and Details", "Texturas y detalles", "Textures et détails", "Texturas e detalhes", "Tekstur dan Detail", "纹理与细节", "बनावट और विवरण", "مواد وتفاصيل", "টেক্সচার ও বিস্তারিত", "ساخت اور تفصیلات"),
}
for _phrase, _translations in _COMBO_VALUE_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad combo localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated

# Labels rendered outside ordinary Tk widgets (history lists, folder-frame
# rows and native file dialogs) still need presentation-only translations.
_AUXILIARY_UI_TRANSLATIONS = {
    "Documento aperto": ("Document opened", "Documento abierto", "Document ouvert", "Documento aberto", "Dokumen dibuka", "文档已打开", "दस्तावेज़ खोला गया", "تم فتح المستند", "নথি খোলা হয়েছে", "دستاویز کھولا گیا"),
    "Modifica selezione": ("Edit selection", "Editar selección", "Modifier la sélection", "Editar seleção", "Edit seleksi", "编辑选区", "चयन संपादित करें", "تعديل التحديد", "নির্বাচন সম্পাদনা", "انتخاب میں ترمیم"),
    "Ritaglio / ridimensionamento": ("Crop / resize", "Recorte / cambio de tamaño", "Recadrage / redimensionnement", "Corte / redimensionamento", "Pangkas / ubah ukuran", "裁剪 / 调整大小", "क्रॉप / आकार बदलें", "قص / تغيير الحجم", "ক্রপ / আকার পরিবর্তন", "تراشنا / سائز تبدیل کرنا"),
    "Elimina / unisci livelli": ("Delete / merge layers", "Eliminar / combinar capas", "Supprimer / fusionner les calques", "Excluir / mesclar camadas", "Hapus / gabungkan lapisan", "删除 / 合并图层", "परतें हटाएँ / मिलाएँ", "حذف / دمج الطبقات", "স্তর মুছুন / মার্জ করুন", "تہہ حذف / ضم کریں"),
    "Modifica livello / pixel": ("Edit layer / pixels", "Editar capa / píxeles", "Modifier le calque / les pixels", "Editar camada / pixels", "Edit lapisan / piksel", "编辑图层 / 像素", "परत / पिक्सेल संपादित करें", "تعديل الطبقة / وحدات البكسل", "স্তর / পিক্সেল সম্পাদনা", "تہہ / پکسل میں ترمیم"),
    "Modifica fotogrammi": ("Edit frames", "Editar fotogramas", "Modifier les images", "Editar quadros", "Edit frame", "编辑帧", "फ़्रेम संपादित करें", "تعديل الإطارات", "ফ্রেম সম্পাদনা", "فریم میں ترمیم"),
    "Cambia livello attivo": ("Change active layer", "Cambiar capa activa", "Changer de calque actif", "Mudar camada ativa", "Ubah lapisan aktif", "更改活动图层", "सक्रिय परत बदलें", "تغيير الطبقة النشطة", "সক্রিয় স্তর পরিবর্তন", "فعال تہہ بدلیں"),
    "Livello": ("Layer", "Capa", "Calque", "Camada", "Lapisan", "图层", "परत", "طبقة", "স্তর", "تہہ"),
    "Controllo": ("Review", "Revisión", "Vérification", "Revisão", "Tinjauan", "检查", "समीक्षा", "مراجعة", "পর্যালোচনা", "جائزہ"),
    "In attesa": ("Waiting", "En espera", "En attente", "Aguardando", "Menunggu", "等待中", "प्रतीक्षा में", "قيد الانتظار", "অপেক্ষমাণ", "زیرِ انتظار"),
    "ERRORE": ("ERROR", "ERROR", "ERREUR", "ERRO", "ERROR", "错误", "त्रुटि", "خطأ", "ত্রুটি", "خرابی"),
    "Tutti i file": ("All files", "Todos los archivos", "Tous les fichiers", "Todos os arquivos", "Semua file", "所有文件", "सभी फ़ाइलें", "كل الملفات", "সব ফাইল", "تمام فائلیں"),
    "Immagini e progetti": ("Images and projects", "Imágenes y proyectos", "Images et projets", "Imagens e projetos", "Gambar dan proyek", "图像和项目", "छवियाँ और प्रोजेक्ट", "الصور والمشاريع", "ছবি ও প্রকল্প", "تصاویر اور پروجیکٹس"),
    "Immagini": ("Images", "Imágenes", "Images", "Imagens", "Gambar", "图像", "छवियाँ", "الصور", "ছবি", "تصاویر"),
    "Tutti": ("All", "Todos", "Tous", "Todos", "Semua", "全部", "सभी", "الكل", "সব", "تمام"),
    "Nessun aggancio": ("No snap", "Sin ajuste", "Aucun repère", "Sem encaixe", "Tanpa panduan", "未吸附", "कोई स्नैप नहीं", "لا يوجد انجذاب", "কোনো স্ন্যাপ নেই", "کوئی اسنیپ نہیں"),
    "Storia": ("History", "Historial", "Historique", "Histórico", "Riwayat", "历史", "इतिहास", "السجل", "ইতিহাস", "تاریخچہ"),
}
for _phrase, _translations in _AUXILIARY_UI_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad auxiliary localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated

# This text is assembled into a history-list entry, not passed through a Tk
# text widget. Keep its dynamic point count while localizing the fixed words.
_LASSO_HISTORY_TRANSLATIONS = {
    "en": "Lasso: {0} points", "es": "Lazo: {0} puntos", "fr": "Lasso : {0} points",
    "pt-BR": "Laço: {0} pontos", "id": "Lasso: {0} titik", "zh-CN": "套索：{0} 个点",
    "hi": "लासो: {0} बिंदु", "ar": "اللاسو: {0} نقاط", "bn": "ল্যাসো: {0}টি পয়েন্ট",
    "ur": "لیسو: {0} پوائنٹس",
}
for _locale, _translated in _LASSO_HISTORY_TRANSLATIONS.items():
    _DYNAMIC_CATALOG.setdefault(_locale, {})["Laccio: {0} punti"] = _translated

# The automatic catalog translated “laccio” literally in several languages
# (for example English “lace”), which is not the name of the selection tool.
# Correct only catalog entries whose Italian source explicitly refers to it.
_LASSO_TERMS = {
    "en": (("lace", "lasso"),),
    "es": (("cordón", "lazo"), ("cordon", "lazo")),
    "fr": (("dentelle", "lasso"), ("lace", "lasso")),
    "pt-BR": (("renda", "laço"),),
    "id": (("renda", "lasso"),),
    "zh-CN": (("蕾丝", "套索"), ("花边", "套索"), ("挂绳", "套索")),
    "hi": (("फीता", "लासो"),),
    "ar": (("الدانتيل", "اللاسو"), ("رباط", "اللاسو")),
    "bn": (("লেইস", "ল্যাসো"), ("ফিতা", "ল্যাসো")),
    "ur": (("لیس", "لیسو"), ("رباط", "لیسو")),
}
for _locale, _catalog in _CORE.items():
    for _source, _translation in tuple(_catalog.items()):
        if "laccio" not in _source.casefold():
            continue
        for _wrong, _right in _LASSO_TERMS.get(_locale, ()):
            _translation = re.sub(
                re.escape(_wrong),
                lambda _match: _right.capitalize() if _match.group()[0].isupper() else _right,
                _translation,
                flags=re.IGNORECASE,
            )
        _catalog[_source] = _translation
for _locale, _catalog in _DYNAMIC_CATALOG.items():
    for _source, _translation in tuple(_catalog.items()):
        if "laccio" not in _source.casefold():
            continue
        for _wrong, _right in _LASSO_TERMS.get(_locale, ()):
            _translation = re.sub(
                re.escape(_wrong),
                lambda _match: _right.capitalize() if _match.group()[0].isupper() else _right,
                _translation,
                flags=re.IGNORECASE,
            )
        _catalog[_source] = _translation
_LASSO_POINT_STATUS = {
    "en": "Lasso: {0} points remain.",
    "es": "Lazo: quedan {0} puntos.",
    "fr": "Lasso : il reste {0} points.",
    "pt-BR": "Laço: restam {0} pontos.",
    "id": "Lasso: tersisa {0} titik.",
    "zh-CN": "套索：还剩 {0} 个点。",
    "hi": "लासो: {0} बिंदु शेष हैं।",
    "ar": "اللاسو: تبقى {0} نقاط.",
    "bn": "ল্যাসো: {0}টি পয়েন্ট বাকি।",
    "ur": "لیسو: {0} پوائنٹس باقی ہیں۔",
}
for _locale, _translated in _LASSO_POINT_STATUS.items():
    if "Laccio: restano {0} punti." in _DYNAMIC_CATALOG.get(_locale, {}):
        _DYNAMIC_CATALOG[_locale]["Laccio: restano {0} punti."] = _translated

_WINDOW_PREVIEW_TITLES = {
    "en": "WINDOW · {0}", "es": "VENTANA · {0}", "fr": "FENÊTRE · {0}",
    "pt-BR": "JANELA · {0}", "id": "JENDELA · {0}", "zh-CN": "窗口 · {0}",
    "hi": "विंडो · {0}", "ar": "نافذة · {0}", "bn": "উইন্ডো · {0}", "ur": "ونڈو · {0}",
}
for _locale, _translated in _WINDOW_PREVIEW_TITLES.items():
    _DYNAMIC_CATALOG.setdefault(_locale, {})["FINESTRA · {0}"] = _translated

_UNDO_LABELS = {
    "en": "Undo", "es": "Deshacer", "fr": "Annuler", "pt-BR": "Desfazer",
    "id": "Urungkan", "zh-CN": "撤销", "hi": "पूर्ववत करें", "ar": "تراجع",
    "bn": "পূর্বাবস্থায় ফেরান", "ur": "واپس کریں",
}
for _locale, _label in _UNDO_LABELS.items():
    _CORE.setdefault(_locale, {})["__undo_action__"] = _label

_DYNAMIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = []
for _template in _DYNAMIC_CATALOG.get("en", {}):
    _parts = re.split(r"(\{\d+\})", _template)
    _regex_parts = []
    for _part in _parts:
        if re.fullmatch(r"\{\d+\}", _part):
            _regex_parts.append("(.+?)")
        else:
            _regex_parts.append(re.escape(_part))
    _DYNAMIC_PATTERNS.append((_template, re.compile("^" + "".join(_regex_parts) + "$", re.DOTALL)))

_TRANSLATABLE_CANVAS_TEXT = frozenset().union(
    *(catalog.keys() for catalog in (*_CORE.values(), *_DYNAMIC_CATALOG.values()))
)

_language = DEFAULT_LANGUAGE
_initialized = False
_widget_labels: weakref.WeakKeyDictionary[Any, str] = weakref.WeakKeyDictionary()
_label_variables: dict[str, tuple[Any, Any, Any]] = {}
_menu_labels: weakref.WeakKeyDictionary[Any, dict[int, str]] = weakref.WeakKeyDictionary()
_menu_titles: weakref.WeakKeyDictionary[Any, str] = weakref.WeakKeyDictionary()
_notebook_labels: weakref.WeakKeyDictionary[Any, dict[Any, str]] = weakref.WeakKeyDictionary()
_widget_layout: weakref.WeakKeyDictionary[Any, tuple[Any, Any]] = weakref.WeakKeyDictionary()
_combobox_states: weakref.WeakKeyDictionary[Any, dict[str, Any]] = weakref.WeakKeyDictionary()
_canvas_labels: weakref.WeakKeyDictionary[Any, dict[int, str]] = weakref.WeakKeyDictionary()
_window_titles: weakref.WeakKeyDictionary[Any, str] = weakref.WeakKeyDictionary()
_localized_refreshers: weakref.WeakKeyDictionary[Any, Any] = weakref.WeakKeyDictionary()
_applying = False


def _translated_filetypes(filetypes: Any) -> Any:
    """Translate native file-dialog descriptions, preserving extension filters."""
    if not filetypes:
        return filetypes
    translated = []
    for entry in filetypes:
        if isinstance(entry, (tuple, list)) and entry:
            translated.append((tr(entry[0]), *entry[1:]))
        else:
            translated.append(entry)
    return tuple(translated)


def language_code(value: Any) -> str:
    candidate = str(value or DEFAULT_LANGUAGE)
    return candidate if candidate in dict(LANGUAGES) else DEFAULT_LANGUAGE


def language_name(code: str) -> str:
    return dict(LANGUAGES).get(language_code(code), "Italiano")


def is_rtl(code: str | None = None) -> bool:
    return language_code(code or _language) in RTL_LANGUAGES


_COMBO_CONTEXT_LABELS = {
    "Selezione": {
        "en": "Selection", "es": "Selección", "fr": "Sélection", "pt-BR": "Seleção",
        "id": "Seleksi", "zh-CN": "选区", "hi": "चयन", "ar": "تحديد",
        "bn": "নির্বাচন", "ur": "انتخاب",
    },
}


def _combo_translate(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    contextual = _COMBO_CONTEXT_LABELS.get(value, {}).get(_language)
    return contextual if contextual is not None else tr(value)


def _combo_values(values: Any) -> tuple[tuple[Any, ...], tuple[Any, ...]] | None:
    if isinstance(values, str):
        source_values = (values,)
    else:
        try:
            source_values = tuple(values)
        except TypeError:
            return None
    if not source_values:
        return None
    display_values: list[Any] = []
    known_sources = set().union(*(catalog.keys() for catalog in _CORE.values()))
    for value in source_values:
        if not isinstance(value, str):
            display_values.append(value)
            continue
        if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", value.strip()):
            display_values.append(value)
            continue
        if value not in known_sources and value not in _COMBO_CONTEXT_LABELS:
            return None
        display_values.append(_combo_translate(value))
    return source_values, tuple(display_values)


def _combo_map(state: dict[str, Any], source_values: tuple[Any, ...], display_values: tuple[Any, ...]) -> None:
    state["source_values"] = source_values
    state["display_values"] = display_values
    state["source_to_display"] = {}
    state["display_to_source"] = {}
    for source, display in zip(source_values, display_values):
        if isinstance(source, str):
            state["source_to_display"].setdefault(source, display)
            state["display_to_source"].setdefault(display, source)


def _detach_combobox_variable(state: dict[str, Any]) -> None:
    source = state.get("source_variable")
    display = state.get("display_variable")
    if source is not None and state.get("source_trace"):
        try:
            source.trace_remove("write", state["source_trace"])
        except Exception:
            pass
    if display is not None and state.get("display_trace"):
        try:
            display.trace_remove("write", state["display_trace"])
        except Exception:
            pass
    state["source_trace"] = None
    state["display_trace"] = None
    state["display_variable"] = None


def _attach_combobox_variable(widget: Any, state: dict[str, Any], tk_module: Any) -> Any:
    source = state.get("source_variable")
    if not isinstance(source, tk_module.Variable):
        return None
    if state.get("display_variable") is not None:
        return state["display_variable"]
    display = tk_module.StringVar(
        master=getattr(widget, "master", None),
        value=_combo_translate(source.get()),
    )
    widget_ref = weakref.ref(widget)
    source_ref = weakref.ref(source)
    display_ref = weakref.ref(display)

    def source_changed(*_args: Any) -> None:
        owner = widget_ref()
        source_var = source_ref()
        display_var = display_ref()
        current = _combobox_states.get(owner) if owner is not None else None
        if current is None or source_var is None or display_var is None or current.get("syncing"):
            return
        current["syncing"] = True
        try:
            display_var.set(current["source_to_display"].get(source_var.get(), _combo_translate(source_var.get())))
        finally:
            current["syncing"] = False

    def display_changed(*_args: Any) -> None:
        owner = widget_ref()
        source_var = source_ref()
        display_var = display_ref()
        current = _combobox_states.get(owner) if owner is not None else None
        if current is None or source_var is None or display_var is None or current.get("syncing"):
            return
        current["syncing"] = True
        try:
            source_var.set(current["display_to_source"].get(display_var.get(), display_var.get()))
        finally:
            current["syncing"] = False

    state["display_variable"] = display
    state["source_trace"] = source.trace_add("write", source_changed)
    state["display_trace"] = display.trace_add("write", display_changed)
    return display


def _refresh_combobox(widget: Any, state: dict[str, Any]) -> None:
    if not state.get("active") or not _widget_exists(widget):
        return
    mapped = _combo_values(state.get("source_values", ()))
    if mapped is None:
        return
    source_values, display_values = mapped
    _combo_map(state, source_values, display_values)
    state["updating"] = True
    try:
        widget.configure(values=display_values)
    except Exception:
        return
    finally:
        state["updating"] = False
    source = state.get("source_variable")
    display = state.get("display_variable")
    if source is not None and display is not None:
        state["syncing"] = True
        try:
            display.set(state["source_to_display"].get(source.get(), _combo_translate(source.get())))
        finally:
            state["syncing"] = False


def tr(value: Any) -> Any:
    if value == "__undo_action__":
        return "Annulla" if _language == DEFAULT_LANGUAGE else _CORE.get(_language, {}).get(value, "Undo")
    if not isinstance(value, str) or _language == DEFAULT_LANGUAGE:
        return value
    translated = _CORE.get(_language, {}).get(value)
    if translated is not None:
        return translated
    locale_catalog = _DYNAMIC_CATALOG.get(_language, {})
    for template, pattern in _DYNAMIC_PATTERNS:
        match = pattern.fullmatch(value)
        translated_template = locale_catalog.get(template)
        if match and translated_template:
            try:
                return translated_template.format(*match.groups())
            except (IndexError, KeyError, ValueError):
                return translated_template
    return value


def current_language() -> str:
    return _language


def read_language(path: str | Path) -> str:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return DEFAULT_LANGUAGE
    return language_code(data.get("language") if isinstance(data, dict) else None)


def save_language(path: str | Path, code: str) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(json.dumps({"language": language_code(code)}, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(destination)


def _widget_exists(widget: Any) -> bool:
    try:
        return bool(widget.winfo_exists())
    except Exception:
        return False


def register_localized_refresher(widget: Any, callback: Any) -> None:
    """Refresh composite/dynamic UI text whenever the app language changes."""
    _localized_refreshers[widget] = callback


def _localize_widget_config(widget: Any, original: Any) -> None:
    global _applying
    _applying = True
    try:
        updates = {"text": tr(original)} if original is not None else {}
        if widget in _widget_layout:
            anchor, justify = _widget_layout[widget]
            if is_rtl():
                if "anchor" in widget.keys():
                    updates["anchor"] = "e"
                if "justify" in widget.keys():
                    updates["justify"] = "right"
            else:
                if anchor is not None and "anchor" in widget.keys():
                    updates["anchor"] = anchor
                elif "anchor" in widget.keys():
                    updates["anchor"] = "center"
                if "justify" in widget.keys():
                    updates["justify"] = justify if justify is not None else "left"
        if updates:
            widget.configure(**updates)
    except Exception:
        pass
    finally:
        _applying = False


def _track_textvariable(widget: Any, variable: Any, tk_module: Any, master: Any = None) -> Any:
    if not isinstance(variable, tk_module.Variable):
        return variable
    variable_key = str(variable)
    existing = _label_variables.get(variable_key)
    if existing is not None:
        source_ref, display, _trace = existing
        if source_ref() is variable:
            return display
    try:
        display = tk_module.StringVar(master=master or widget, value=tr(variable.get()))
        source_ref = weakref.ref(variable)
        def update(*_args: Any, source_reference: Any = source_ref, target: Any = display) -> None:
            try:
                source = source_reference()
                if source is None:
                    return
                target.set(tr(source.get()))
            except Exception:
                pass
        variable.trace_add("write", update)
        _label_variables[variable_key] = (source_ref, display, update)
        return display
    except Exception:
        return variable


def install_tk(language: str = DEFAULT_LANGUAGE) -> None:
    """Install presentation-only translations before creating the first window."""
    global _language, _initialized
    _language = language_code(language)
    if _initialized:
        return
    import tkinter as tk
    from tkinter import messagebox, simpledialog, filedialog
    from tkinter import ttk

    # Constructors send their initial options directly to Misc._options instead
    # of calling configure(), so intercept that shared conversion point.
    original_options = tk.Misc._options
    def localize_options(self: Any, cnf: Any, kw: Any = None) -> Any:
        options = dict(cnf) if isinstance(cnf, dict) else {}
        if isinstance(kw, dict):
            options.update(kw)
        if isinstance(self, ttk.Combobox):
            state = _combobox_states.get(self)
            if state is None:
                state = {"active": False, "source_variable": None, "display_variable": None,
                         "source_trace": None, "display_trace": None, "syncing": False,
                         "updating": False, "source_values": (), "display_values": (),
                         "source_to_display": {}, "display_to_source": {}}
                _combobox_states[self] = state
            if not state.get("updating"):
                incoming_variable = options.get("textvariable")
                if isinstance(incoming_variable, tk.Variable):
                    if state.get("display_variable") is not None and incoming_variable is not state.get("source_variable"):
                        _detach_combobox_variable(state)
                    state["source_variable"] = incoming_variable
                if "values" in options:
                    source_values = tuple(options["values"]) if not isinstance(options["values"], str) else (options["values"],)
                    mapped = _combo_values(source_values)
                    state["source_values"] = source_values
                    if mapped is None:
                        state["active"] = False
                        if state.get("display_variable") is not None:
                            source_variable = state.get("source_variable")
                            _detach_combobox_variable(state)
                            if source_variable is not None:
                                options["textvariable"] = source_variable
                        options["values"] = source_values
                    else:
                        state["active"] = True
                        _combo_map(state, *mapped)
                        display_variable = _attach_combobox_variable(self, state, tk)
                        if display_variable is not None:
                            options["textvariable"] = display_variable
                        options["values"] = mapped[1]
                elif state.get("active") and isinstance(incoming_variable, tk.Variable):
                    display_variable = _attach_combobox_variable(self, state, tk)
                    if display_variable is not None:
                        options["textvariable"] = display_variable
        text_widgets = (
            tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton,
            ttk.Label, ttk.LabelFrame, ttk.Button, ttk.Checkbutton,
            ttk.Radiobutton, ttk.Menubutton,
        )
        if isinstance(self, text_widgets):
            text = options.get("text")
            if isinstance(text, str):
                if not _applying:
                    _widget_labels[self] = text
                    _widget_layout.setdefault(
                        self, (options.get("anchor"), options.get("justify"))
                    )
                options["text"] = tr(_widget_labels.get(self, text))
                if is_rtl():
                    options.setdefault("anchor", "e")
                    if isinstance(self, (tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton,
                                         ttk.Label, ttk.LabelFrame)):
                        options.setdefault("justify", "right")
            if "textvariable" in options:
                options["textvariable"] = _track_textvariable(
                    self, options["textvariable"], tk, master=getattr(self, "master", None)
                )
        directional_widgets = (tk.Entry, ttk.Entry, ttk.Combobox)
        if isinstance(self, directional_widgets):
            _widget_layout.setdefault(self, (None, options.get("justify")))
            if is_rtl():
                options["justify"] = "right"
        return original_options(self, options)
    tk.Misc._options = localize_options

    original_canvas_create_text = tk.Canvas.create_text
    def create_canvas_text(canvas: Any, *args: Any, **kwargs: Any) -> Any:
        source_text = kwargs.get("text")
        if (not isinstance(source_text, str) or source_text not in _TRANSLATABLE_CANVAS_TEXT
                or not any(character.isalpha() for character in source_text)):
            return original_canvas_create_text(canvas, *args, **kwargs)
        kwargs["text"] = tr(source_text)
        item = original_canvas_create_text(canvas, *args, **kwargs)
        _canvas_labels.setdefault(canvas, {})[item] = source_text
        return item
    tk.Canvas.create_text = create_canvas_text

    original_title = tk.Wm.title
    def title(window: Any, string: Any = None) -> Any:
        if string is None:
            return original_title(window)
        if isinstance(string, str):
            _window_titles[window] = string
        return original_title(window, tr(string))
    tk.Wm.title = title

    for method_name in ("add_command", "add_checkbutton", "add_radiobutton", "add_cascade"):
        original = getattr(tk.Menu, method_name)
        def make_menu_method(original_method: Any):
            def add(owner: Any, *args: Any, **kwargs: Any) -> Any:
                label = kwargs.get("label")
                if isinstance(label, str):
                    source_label = label
                    if label == "Annulla" and _menu_titles.get(owner) == "Modifica":
                        source_label = "__undo_action__"
                    entries = _menu_labels.setdefault(owner, {})
                    index = owner.index("end")
                    index = 0 if index is None else int(index) + 1
                    entries[index] = source_label
                    kwargs["label"] = tr(source_label)
                    if method_name == "add_cascade" and kwargs.get("menu") is not None:
                        _menu_titles[kwargs["menu"]] = label
                return original_method(owner, *args, **kwargs)
            return add
        setattr(tk.Menu, method_name, make_menu_method(original))
    original_notebook_add = ttk.Notebook.add
    def notebook_add(notebook: Any, child: Any, **kwargs: Any) -> Any:
        label = kwargs.get("text")
        if isinstance(label, str):
            _notebook_labels.setdefault(notebook, {})[child] = label
            kwargs["text"] = tr(label)
        return original_notebook_add(notebook, child, **kwargs)
    ttk.Notebook.add = notebook_add
    original_combobox_get = ttk.Combobox.get
    def combobox_get(widget: Any) -> Any:
        value = original_combobox_get(widget)
        state = _combobox_states.get(widget)
        return state["display_to_source"].get(value, value) if state and state.get("active") else value
    ttk.Combobox.get = combobox_get
    original_combobox_set = ttk.Combobox.set
    def combobox_set(widget: Any, value: Any) -> Any:
        state = _combobox_states.get(widget)
        if state and state.get("active"):
            value = state["source_to_display"].get(value, value)
        return original_combobox_set(widget, value)
    ttk.Combobox.set = combobox_set

    for module, names in ((messagebox, ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel")),
                          (simpledialog, ("askstring", "askinteger", "askfloat")),
                          (filedialog, ("askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory"))):
        for name in names:
            original = getattr(module, name)
            def make_dialog(original_function: Any):
                def dialog(*args: Any, **kwargs: Any) -> Any:
                    if len(args) > 0:
                        args = (tr(args[0]), *args[1:])
                    if len(args) > 1:
                        args = (args[0], tr(args[1]), *args[2:])
                    for key in ("title", "message", "prompt"):
                        if isinstance(kwargs.get(key), str):
                            kwargs[key] = tr(kwargs[key])
                    if "filetypes" in kwargs:
                        kwargs["filetypes"] = _translated_filetypes(kwargs["filetypes"])
                    return original_function(*args, **kwargs)
                return dialog
            setattr(module, name, make_dialog(original))

    _initialized = True


def set_language(code: str, root: Any = None) -> str:
    """Change visible labels in existing windows; document/user text is untouched."""
    global _language, _applying
    _language = language_code(code)
    for widget, source in list(_widget_labels.items()):
        if _widget_exists(widget):
            _localize_widget_config(widget, source)
        else:
            _widget_labels.pop(widget, None)
    for widget in list(_widget_layout):
        if widget not in _widget_labels:
            if _widget_exists(widget):
                _localize_widget_config(widget, None)
            else:
                _widget_layout.pop(widget, None)
    for key, (source_ref, display, _trace) in list(_label_variables.items()):
        source=source_ref()
        if source is None:
            _label_variables.pop(key, None)
            continue
        try:
            display.set(tr(source.get()))
        except Exception:
            _label_variables.pop(key, None)
    for widget, state in list(_combobox_states.items()):
        _refresh_combobox(widget, state)
    for canvas, items in list(_canvas_labels.items()):
        if not _widget_exists(canvas):
            _canvas_labels.pop(canvas, None)
            continue
        for item, source in list(items.items()):
            try:
                canvas.itemconfigure(item, text=tr(source))
            except Exception:
                items.pop(item, None)
    for menu, labels in list(_menu_labels.items()):
        if not _widget_exists(menu):
            _menu_labels.pop(menu, None)
            continue
        for index, source in labels.items():
            try:
                menu.entryconfigure(index, label=tr(source))
            except Exception:
                continue
    for notebook, children in list(_notebook_labels.items()):
        if not _widget_exists(notebook):
            _notebook_labels.pop(notebook, None)
            continue
        for child, source in children.items():
            try:
                notebook.tab(child, text=tr(source))
            except Exception:
                continue
    for window, source in list(_window_titles.items()):
        if _widget_exists(window):
            try:
                window.title(source)
            except Exception:
                _window_titles.pop(window, None)
        else:
            _window_titles.pop(window, None)
    for widget, refresh in list(_localized_refreshers.items()):
        if _widget_exists(widget):
            try:
                refresh(widget)
            except Exception:
                continue
        else:
            _localized_refreshers.pop(widget, None)
    return _language
