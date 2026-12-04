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
    "Riconosci IA": ("Recognize AI", "Reconocer IA", "Reconnaître l’IA", "Reconhecer IA",
                     "Kenali AI", "识别 AI", "AI पहचानें", "التعرّف على الذكاء الاصطناعي",
                     "এআই শনাক্ত করুন", "AI شناختیں"),
    "Rimuovi sfondo": ("Remove Background", "Quitar fondo", "Supprimer le fond", "Remover fundo",
                       "Hapus latar", "移除背景", "पृष्ठभूमि हटाएँ", "إزالة الخلفية",
                       "পটভূমি সরান", "پس منظر ہٹائیں"),
    "Upscale IA": ("AI Upscale", "Ampliar con IA", "Agrandir avec l’IA", "Aumentar com IA",
                   "Upscale AI", "AI 放大", "AI अपस्केल", "تكبير بالذكاء الاصطناعي",
                   "এআই আপস্কেল", "AI اپ اسکیل"),
    "Sostieni AutomAzioneHC": (
        "Support AutomAzioneHC", "Apoya a AutomAzioneHC", "Soutenir AutomAzioneHC",
        "Apoie AutomAzioneHC", "Dukung AutomAzioneHC", "支持 AutomAzioneHC",
        "AutomAzioneHC का समर्थन करें", "ادعم AutomAzioneHC", "AutomAzioneHC-কে সমর্থন করুন",
        "AutomAzioneHC کی حمایت کریں"),
    "Informazioni su AutomAzioneHC": (
        "About AutomAzioneHC", "Acerca de AutomAzioneHC", "À propos d’AutomAzioneHC",
        "Sobre o AutomAzioneHC", "Tentang AutomAzioneHC", "关于 AutomAzioneHC 的信息",
        "AutomAzioneHC के बारे में", "حول AutomAzioneHC", "AutomAzioneHC সম্পর্কে",
        "AutomAzioneHC کے بارے میں"),
    "Informazioni su AutomAzioneHC…": (
        "About AutomAzioneHC…", "Acerca de AutomAzioneHC…", "À propos d’AutomAzioneHC…",
        "Sobre o AutomAzioneHC…", "Tentang AutomAzioneHC…", "关于 AutomAzioneHC…",
        "AutomAzioneHC के बारे में…", "حول AutomAzioneHC…", "AutomAzioneHC সম্পর্কে…",
        "AutomAzioneHC کے بارے میں…"),
    "Salva progetto AutomAzioneHC": (
        "Save AutomAzioneHC Project", "Guardar proyecto de AutomAzioneHC", "Enregistrer le projet AutomAzioneHC",
        "Salvar projeto do AutomAzioneHC", "Simpan Proyek AutomAzioneHC", "保存 AutomAzioneHC 项目",
        "AutomAzioneHC प्रोजेक्ट सहेजें", "حفظ مشروع AutomAzioneHC", "AutomAzioneHC প্রকল্প সংরক্ষণ করুন",
        "AutomAzioneHC پروجیکٹ محفوظ کریں"),
    "☕ Dona con PayPal": (
        "☕ Donate with PayPal", "☕ Donar con PayPal", "☕ Faire un don avec PayPal",
        "☕ Doar com PayPal", "☕ Donasi via PayPal", "☕ 使用 PayPal 捐赠",
        "☕ PayPal से दान करें", "☕ تبرع عبر PayPal", "☕ PayPal দিয়ে দান করুন",
        "☕ PayPal کے ذریعے عطیہ کریں"),
    "Dona con PayPal": (
        "Donate with PayPal", "Donar con PayPal", "Faire un don avec PayPal", "Doar com PayPal",
        "Donasi via PayPal", "使用 PayPal 捐赠", "PayPal से दान करें", "تبرع عبر PayPal",
        "PayPal দিয়ে দান করুন", "PayPal کے ذریعے عطیہ کریں"),
    "Il programma è gratis e open source. Il caffè, purtroppo, no.": (
        "The program is free and open source. The coffee, unfortunately, is not.",
        "El programa es gratis y de código abierto. El café, por desgracia, no.",
        "Le programme est gratuit et open source. Le café, malheureusement, ne l’est pas.",
        "O programa é gratuito e de código aberto. O café, infelizmente, não.",
        "Program ini gratis dan sumber terbuka. Sayangnya, kopi tidak gratis.",
        "本程序免费且开源。可惜咖啡不是免费的。",
        "कार्यक्रम मुफ़्त और ओपन सोर्स है। दुर्भाग्य से, कॉफ़ी मुफ़्त नहीं है।",
        "البرنامج مجاني ومفتوح المصدر. لكن القهوة ليست مجانية، للأسف.",
        "প্রোগ্রামটি বিনামূল্যে ও ওপেন সোর্স। তবে কফি বিনামূল্যে নয়।",
        "پروگرام مفت اور اوپن سورس ہے۔ بدقسمتی سے کافی مفت نہیں ہے۔"),
    ("Se AutomAzioneHC ti evita qualche clic o il mouse in sciopero, "
     "puoi sostenere sviluppo e manutenzione.\n\n"
     "Anche 2 spicci fanno la differenza.\n\n"
     "È facoltativo: puoi continuare senza donare.\n"
     "Niente paywall, niente ricatto cyberpunk."): (
        "If AutomAzioneHC saves you a few clicks or a mouse strike, you can support development and maintenance.\n\n"
        "Even a couple of coins make a difference.\n\n"
        "Donations are optional: you can continue without donating.\n"
        "No paywall, no cyberpunk extortion.",
        "Si AutomAzioneHC te ahorra algún clic o el mouse está en huelga, puedes apoyar el desarrollo y el mantenimiento.\n\n"
        "Hasta un par de monedas marcan la diferencia.\n\n"
        "Donar es opcional: puedes continuar sin hacerlo.\n"
        "Sin muro de pago ni chantaje cyberpunk.",
        "Si AutomAzioneHC vous évite quelques clics ou si votre souris fait grève, vous pouvez soutenir son développement et sa maintenance.\n\n"
        "Même quelques pièces font la différence.\n\n"
        "Le don est facultatif : vous pouvez continuer sans donner.\n"
        "Pas de péage, pas de chantage cyberpunk.",
        "Se o AutomAzioneHC poupa alguns cliques ou se o mouse entrou em greve, você pode apoiar o desenvolvimento e a manutenção.\n\n"
        "Até algumas moedinhas fazem diferença.\n\n"
        "Doar é opcional: você pode continuar sem doar.\n"
        "Sem paywall, sem chantagem cyberpunk.",
        "Jika AutomAzioneHC menghemat beberapa klik atau mouse sedang mogok, Anda dapat mendukung pengembangan dan pemeliharaan.\n\n"
        "Sedikit uang pun berarti.\n\n"
        "Donasi bersifat opsional: Anda dapat melanjutkan tanpa berdonasi.\n"
        "Tanpa paywall, tanpa pemerasan cyberpunk.",
        "如果 AutomAzioneHC 帮你少点几下鼠标，或鼠标罢工了，你可以支持项目开发与维护。\n\n"
        "哪怕几枚硬币也有帮助。\n\n"
        "捐赠完全自愿：不捐也可以继续。\n"
        "没有付费墙，也没有赛博朋克式勒索。",
        "अगर AutomAzioneHC आपके कुछ क्लिक बचाता है या माउस हड़ताल पर है, तो आप विकास और रखरखाव में सहयोग कर सकते हैं।\n\n"
        "कुछ सिक्के भी फर्क डालते हैं।\n\n"
        "दान वैकल्पिक है: आप बिना दान दिए जारी रख सकते हैं।\n"
        "कोई पेवॉल नहीं, कोई साइबरपंक वसूली नहीं।",
        "إذا وفّر عليك AutomAzioneHC بعض النقرات أو كان الفأر مضربًا، يمكنك دعم التطوير والصيانة.\n\n"
        "حتى القليل من المال يصنع فرقًا.\n\n"
        "التبرع اختياري: يمكنك المتابعة من دونه.\n"
        "لا جدار دفع ولا ابتزاز سايبربانك.",
        "AutomAzioneHC যদি আপনার কয়েকটি ক্লিক বাঁচায় বা মাউস ধর্মঘটে থাকে, তবে উন্নয়ন ও রক্ষণাবেক্ষণে সহায়তা করতে পারেন।\n\n"
        "সামান্য কয়েনও কাজে আসে।\n\n"
        "দান ঐচ্ছিক: দান না করেও চালিয়ে যেতে পারেন।\n"
        "কোনো পেওয়াল নেই, সাইবারপাঙ্ক কায়দায় চাঁদাবাজিও নেই।",
        "اگر AutomAzioneHC آپ کے چند کلک بچاتا ہے یا ماؤس ہڑتال پر ہے تو آپ ترقی اور دیکھ بھال میں مدد کر سکتے ہیں۔\n\n"
        "چند سکے بھی فرق ڈالتے ہیں۔\n\n"
        "عطیہ اختیاری ہے: آپ عطیہ کیے بغیر جاری رکھ سکتے ہیں۔\n"
        "نہ پے وال، نہ سائبرپنک انداز کی بھتہ خوری۔"),
    "Grazie per la collaborazione e goditi il programma.": (
        "Thank you for your support, and enjoy the program.",
        "Gracias por colaborar y disfruta del programa.",
        "Merci pour votre soutien et profitez du programme.",
        "Obrigado por colaborar e aproveite o programa.",
        "Terima kasih atas dukungannya, dan selamat menikmati program ini.",
        "感谢你的支持，祝你使用愉快。", "सहयोग के लिए धन्यवाद, और कार्यक्रम का आनंद लें।",
        "شكرًا لدعمك، واستمتع باستخدام البرنامج.", "সহযোগিতার জন্য ধন্যবাদ, প্রোগ্রামটি উপভোগ করুন।",
        "آپ کے تعاون کا شکریہ، پروگرام سے لطف اندوز ہوں۔"),
    "Copia livelli interi": ("Copy Full Layers", "Copiar capas completas", "Copier les calques entiers",
                              "Copiar camadas inteiras", "Salin Semua Layer", "复制完整图层",
                              "पूरी परतें कॉपी करें", "نسخ الطبقات بالكامل", "সম্পূর্ণ স্তর কপি করুন",
                              "مکمل تہیں کاپی کریں"),
    "Barra comandi": ("Command bar", "Barra de comandos", "Barre de commandes", "Barra de comandos",
                       "Bilah perintah", "命令栏", "कमांड बार", "شريط الأوامر", "কমান্ড বার", "کمانڈ بار"),
    "⟲ Storia": ("⟲ History", "⟲ Historial", "⟲ Historique", "⟲ Histórico", "⟲ Riwayat",
                   "⟲ 历史记录", "⟲ इतिहास", "⟲ السجل", "⟲ ইতিহাস", "⟲ تاریخ"),
    "SCONTORNO": ("CUTOUT", "RECORTE", "DÉTOURAGE", "RECORTE", "PENGHAPUSAN LATAR",
                  "抠图", "पृष्ठभूमि हटाना", "إزالة الخلفية", "পটভূমি অপসারণ", "پس منظر ہٹانا"),
    "INGRANDIMENTO": ("UPSCALING", "AMPLIACIÓN", "AGRANDISSEMENT", "AMPLIAÇÃO", "PENINGKATAN RESOLUSI",
                      "图像放大", "अपस्केलिंग", "تكبير الدقة", "রেজোলিউশন বৃদ্ধি", "ریزولوشن بڑھانا"),
    "GENERAZIONE": ("GENERATION", "GENERACIÓN", "GÉNÉRATION", "GERAÇÃO", "GENERASI",
                     "生成", "जनरेशन", "التوليد", "প্রজন্ম", "تولید"),
    "MODIFICA STRUTTURALE": ("STRUCTURAL EDITING", "EDICIÓN ESTRUCTURAL", "MODIFICATION STRUCTURELLE",
                             "EDIÇÃO ESTRUTURAL", "PENYUNTINGAN STRUKTURAL", "结构化编辑",
                             "संरचनात्मक संपादन", "تحرير بنيوي", "কাঠামোগত সম্পাদনা", "ساختی ترمیم"),
    "VIDEO": ("VIDEO", "VÍDEO", "VIDÉO", "VÍDEO", "VIDEO", "视频", "वीडियो", "فيديو", "ভিডিও", "ویڈیو"),
    "Sposta nel gruppo Livelli / Video": (
        "Move to Layers / Video group", "Mover al grupo Capas / Vídeo", "Déplacer dans le groupe Calques / Vidéo",
        "Mover para o grupo Camadas / Vídeo", "Pindahkan ke grup Layer / Video", "移至图层 / 视频组",
        "परतें / वीडियो समूह में ले जाएँ", "نقل إلى مجموعة الطبقات / الفيديو", "স্তর / ভিডিও গোষ্ঠীতে সরান",
        "تہوں / ویڈیو گروپ میں منتقل کریں"),
    "Sposta nel gruppo Strumenti / Automazioni": (
        "Move to Tools / Automation group", "Mover al grupo Herramientas / Automatización",
        "Déplacer dans le groupe Outils / Automatisation", "Mover para o grupo Ferramentas / Automação",
        "Pindahkan ke grup Alat / Otomatisasi", "移至工具 / 自动化组", "टूल / ऑटोमेशन समूह में ले जाएँ",
        "نقل إلى مجموعة الأدوات / الأتمتة", "সরঞ্জাম / স্বয়ংক্রিয়করণ গোষ্ঠীতে সরান",
        "اوزار / خودکاری گروپ میں منتقل کریں"),
    "Stacca pannello": ("Detach panel", "Separar panel", "Détacher le panneau", "Desencaixar painel",
                        "Lepaskan panel", "分离面板", "पैनल अलग करें", "فصل اللوحة",
                        "প্যানেল আলাদা করুন", "پینل الگ کریں"),
    "Stacca barra": ("Detach bar", "Separar barra", "Détacher la barre", "Desencaixar barra",
                      "Lepaskan bilah", "分离工具栏", "बार अलग करें", "فصل الشريط",
                      "বার আলাদা করুন", "بار الگ کریں"),
    "Sposta scheda prima": ("Move tab before", "Mover pestaña antes", "Déplacer l’onglet avant",
                            "Mover guia antes", "Pindahkan tab sebelum", "将标签页前移",
                            "टैब को पहले ले जाएँ", "انقل علامة التبويب إلى ما قبل",
                            "ট্যাবটি আগে সরান", "ٹیب کو پہلے منتقل کریں"),
    "Sposta scheda dopo": ("Move tab after", "Mover pestaña después", "Déplacer l’onglet après",
                           "Mover guia depois", "Pindahkan tab sesudah", "将标签页后移",
                           "टैब को बाद में ले जाएँ", "انقل علامة التبويب إلى ما بعد",
                           "ট্যাবটি পরে সরান", "ٹیب کو بعد میں منتقل کریں"),
    "La cronologia è della sessione: chiudendo il documento si azzera.": (
        "History is session-based and resets when you close the document.",
        "El historial pertenece a la sesión y se reinicia al cerrar el documento.",
        "L’historique est propre à la session et est réinitialisé à la fermeture du document.",
        "O histórico pertence à sessão e é reiniciado ao fechar o documento.",
        "Riwayat berlaku untuk sesi ini dan diatur ulang saat dokumen ditutup.",
        "历史记录仅在当前会话中保留；关闭文档后会重置。",
        "इतिहास इसी सत्र का है और दस्तावेज़ बंद करने पर रीसेट हो जाता है।",
        "السجل خاص بالجلسة ويُعاد ضبطه عند إغلاق المستند.",
        "ইতিহাসটি এই সেশনের জন্য; নথি বন্ধ করলে এটি রিসেট হয়।",
        "تاریخچہ اسی سیشن کا ہے اور دستاویز بند کرنے پر ری سیٹ ہو جاتا ہے۔"),
    "Colore di primo piano · seleziona tonalità e saturazione": (
        "Foreground color · choose hue and saturation", "Color frontal · elige tono y saturación",
        "Couleur de premier plan · choisir la teinte et la saturation", "Cor do primeiro plano · escolha matiz e saturação",
        "Warna latar depan · pilih rona dan saturasi", "前景色 · 选择色相和饱和度", "अग्रभूमि रंग · रंगत और संतृप्ति चुनें",
        "لون المقدمة · اختر درجة اللون والتشبع", "অগ্রভাগের রং · হিউ ও স্যাচুরেশন বেছে নিন", "پیش منظر کا رنگ · ہیو اور سیچوریشن منتخب کریں"),
    "Colore di sfondo · seleziona tonalità e saturazione": (
        "Background color · choose hue and saturation", "Color de fondo · elige tono y saturación",
        "Couleur d’arrière-plan · choisir la teinte et la saturation", "Cor do fundo · escolha matiz e saturação",
        "Warna latar belakang · pilih rona dan saturasi", "背景色 · 选择色相和饱和度", "पृष्ठभूमि रंग · रंगत और संतृप्ति चुनें",
        "لون الخلفية · اختر درجة اللون والتشبع", "পটভূমির রং · হিউ ও স্যাচুরেশন বেছে নিন", "پس منظر کا رنگ · ہیو اور سیچوریشن منتخب کریں"),
    "Puoi anche campionare il colore primo piano direttamente sulla tela.": (
        "You can also sample the foreground color directly from the canvas.",
        "También puedes tomar una muestra del color frontal directamente del lienzo.",
        "Vous pouvez aussi prélever la couleur de premier plan directement sur la toile.",
        "Você também pode selecionar a cor do primeiro plano diretamente na tela.",
        "Anda juga dapat mengambil sampel warna latar depan langsung dari kanvas.",
        "您也可以直接从画布取样前景色。", "आप कैनवास से सीधे अग्रभूमि रंग का नमूना भी ले सकते हैं।",
        "يمكنك أيضًا أخذ عينة من لون المقدمة مباشرة من اللوحة.", "ক্যানভাস থেকেই অগ্রভাগের রঙের নমুনা নিতে পারেন।",
        "آپ کینوس سے براہِ راست پیش منظر کے رنگ کا نمونہ بھی لے سکتے ہیں۔"),
    "Puoi anche campionare il colore sfondo direttamente sulla tela.": (
        "You can also sample the background color directly from the canvas.",
        "También puedes tomar una muestra del color de fondo directamente del lienzo.",
        "Vous pouvez aussi prélever la couleur d’arrière-plan directement sur la toile.",
        "Você também pode selecionar a cor do fundo diretamente na tela.",
        "Anda juga dapat mengambil sampel warna latar belakang langsung dari kanvas.",
        "您也可以直接从画布取样背景色。", "आप कैनवास से सीधे पृष्ठभूमि रंग का नमूना भी ले सकते हैं।",
        "يمكنك أيضًا أخذ عينة من لون الخلفية مباشرة من اللوحة.", "ক্যানভাস থেকেই পটভূমির রঙের নমুনা নিতে পারেন।",
        "آپ کینوس سے براہِ راست پس منظر کے رنگ کا نمونہ بھی لے سکتے ہیں۔"),
    "Trascina la maniglia su uno dei quattro bordi per spostare la barra. Clic destro per scegliere finestra, dock o scheda; l’anteprima mostra il rilascio.": (
        "Drag the handle to any of the four edges to move the bar. Right-click to choose a window, dock, or tab; the preview shows where it will drop.",
        "Arrastra el asa a cualquiera de los cuatro bordes para mover la barra. Haz clic derecho para elegir ventana, panel acoplado o pestaña; la vista previa muestra dónde se soltará.",
        "Faites glisser la poignée vers l’un des quatre bords pour déplacer la barre. Cliquez avec le bouton droit pour choisir une fenêtre, un dock ou un onglet ; l’aperçu indique où elle sera déposée.",
        "Arraste a alça para uma das quatro bordas para mover a barra. Clique com o botão direito para escolher janela, dock ou aba; a prévia mostra onde ela será solta.",
        "Seret gagang ke salah satu dari empat sisi untuk memindahkan bilah. Klik kanan untuk memilih jendela, dock, atau tab; pratinjau menunjukkan lokasi pelepasannya.",
        "拖动手柄到四边之一以移动工具栏。右键可选择窗口、停靠区或标签页；预览会显示松开后的停靠位置。", "बार को खिसकाने के लिए हैंडल को चारों किनारों में से किसी पर खींचें। विंडो, डॉक या टैब चुनने के लिए दायाँ क्लिक करें; पूर्वावलोकन छोड़ने की जगह दिखाता है।",
        "اس شريط الأدوات بسحب المقبض إلى أحد الجوانب الأربعة. انقر بزر الفأرة الأيمن لاختيار نافذة أو لوحة مثبتة أو علامة تبويب؛ وتعرض المعاينة موضع الإفلات.",
        "বার সরাতে হ্যান্ডেলটি চার পাশের যেকোনো এক পাশে টানুন। উইন্ডো, ডক বা ট্যাব বেছে নিতে ডান-ক্লিক করুন; প্রিভিউ ছাড়ার অবস্থান দেখায়।",
        "بار کو منتقل کرنے کے لیے ہینڈل کو چار کناروں میں سے کسی ایک تک کھینچیں۔ ونڈو، ڈاک یا ٹیب منتخب کرنے کے لیے دایاں کلک کریں؛ پیش منظر چھوڑنے کی جگہ دکھاتا ہے۔"),
    "Trascina la maniglia su un bordo per mettere Strumenti in alto, in basso o ai lati; vicino a Video/Livelli puoi agganciarla sopra, sotto o ai lati. Clic destro per scegliere la posizione.": (
        "Drag the handle to an edge to place Tools at the top, bottom, or sides; near Video/Layers you can dock it above, below, or beside them. Right-click to choose a position.",
        "Arrastra el asa a un borde para colocar Herramientas arriba, abajo o a los lados; junto a Vídeo/Capas puedes acoplarla encima, debajo o al lado. Haz clic derecho para elegir la posición.",
        "Faites glisser la poignée vers un bord pour placer Outils en haut, en bas ou sur les côtés ; près de Vidéo/Calques, vous pouvez l’ancrer au-dessus, en dessous ou à côté. Cliquez avec le bouton droit pour choisir la position.",
        "Arraste a alça até uma borda para colocar Ferramentas em cima, embaixo ou nas laterais; perto de Vídeo/Camadas, você pode encaixá-la acima, abaixo ou ao lado. Clique com o botão direito para escolher a posição.",
        "Seret gagang ke sisi untuk menempatkan Alat di atas, bawah, atau samping; dekat Video/Layer, bilah dapat didock di atas, bawah, atau di sisi. Klik kanan untuk memilih posisi.",
        "拖动手柄到边缘，将工具栏放在顶部、底部或两侧；靠近“视频/图层”时，还可停靠在其上方、下方或旁边。右键选择位置。", "टूल को ऊपर, नीचे या किनारे रखने के लिए हैंडल को किनारे तक खींचें; वीडियो/परतों के पास इसे ऊपर, नीचे या बगल में डॉक कर सकते हैं। स्थान चुनने के लिए दायाँ क्लिक करें।",
        "اسحب المقبض إلى الحافة لوضع الأدوات أعلى أو أسفل أو على الجوانب؛ وبجوار الفيديو/الطبقات يمكن تثبيتها فوقها أو تحتها أو بجانبها. انقر بزر الفأرة الأيمن لاختيار الموضع.",
        "সরঞ্জাম উপরে, নিচে বা পাশে রাখতে হ্যান্ডেলটি প্রান্তে টানুন; ভিডিও/স্তরের কাছে এর উপরে, নিচে বা পাশে ডক করা যায়। অবস্থান বেছে নিতে ডান-ক্লিক করুন।",
        "ٹولز کو اوپر، نیچے یا کناروں پر رکھنے کے لیے ہینڈل کو کنارے تک کھینچیں؛ ویڈیو/تہوں کے قریب اسے اوپر، نیچے یا ساتھ ڈاک کر سکتے ہیں۔ جگہ منتخب کرنے کے لیے دایاں کلک کریں۔"),
    "Anteprima IA non applicata. Clicca per aprire i comandi Annulla, Cancella sfondo o Mantieni selezione.": (
        "AI preview not applied. Click to open Undo, Remove Background, or Keep Selection.",
        "La vista previa de IA no está aplicada. Haz clic para abrir Deshacer, Quitar fondo o Mantener selección.",
        "L’aperçu IA n’est pas appliqué. Cliquez pour afficher Annuler, Supprimer l’arrière-plan ou Conserver la sélection.",
        "A prévia de IA não foi aplicada. Clique para abrir Desfazer, Remover fundo ou Manter seleção.",
        "Pratinjau AI belum diterapkan. Klik untuk membuka Urungkan, Hapus Latar, atau Pertahankan Pilihan.",
        "AI 预览尚未应用。点击可打开“撤销”“移除背景”或“保留选区”。", "AI पूर्वावलोकन लागू नहीं हुआ है। पूर्ववत करें, पृष्ठभूमि हटाएँ या चयन रखें विकल्प खोलने के लिए क्लिक करें।",
        "لم يُطبّق معاينة الذكاء الاصطناعي. انقر لفتح التراجع أو إزالة الخلفية أو الاحتفاظ بالتحديد.",
        "এআই প্রিভিউ প্রয়োগ করা হয়নি। পূর্বাবস্থায় ফেরান, পটভূমি সরান বা নির্বাচন রাখুন খুলতে ক্লিক করুন।",
        "AI پیش منظر لاگو نہیں ہوا۔ واپس کریں، پس منظر ہٹائیں یا انتخاب برقرار رکھیں کھولنے کے لیے کلک کریں۔"),
    "Trascina le icone per riordinarle": ("Drag icons to reorder them", "Arrastra los iconos para reordenarlos",
        "Faites glisser les icônes pour les réorganiser", "Arraste os ícones para reordená-los", "Seret ikon untuk mengurutkannya",
        "拖动图标以重新排序", "आइकन क्रम बदलने के लिए खींचें", "اسحب الأيقونات لإعادة ترتيبها",
        "আইকন টেনে ক্রম বদলান", "آئیکنز کو ترتیب دینے کے لیے کھینچیں"),
    "Alt sulla tela: contagocce": ("Alt on canvas: eyedropper", "Alt en el lienzo: cuentagotas",
        "Alt sur la toile : pipette", "Alt na tela: conta-gotas", "Alt di kanvas: pipet",
        "画布上按 Alt：吸管", "कैनवास पर Alt: आईड्रॉपर", "Alt على اللوحة: القطّارة",
        "ক্যানভাসে Alt: আইড্রপার", "کینوس پر Alt: آئی ڈراپر"),
    "Tasto centrale:\nsposta la vista\n\nRotella: zoom\nCtrl+rotella: ↔\nShift+rotella: ↕": (
        "Middle button:\npan the view\n\nWheel: zoom\nCtrl+wheel: ↔\nShift+wheel: ↕",
        "Botón central:\nmover la vista\n\nRueda: zoom\nCtrl+rueda: ↔\nShift+rueda: ↕",
        "Bouton central :\ndéplacer la vue\n\nMolette : zoom\nCtrl+molette : ↔\nMaj+molette : ↕",
        "Botão do meio:\nmover a visualização\n\nRoda: zoom\nCtrl+roda: ↔\nShift+roda: ↕",
        "Tombol tengah:\ngeser tampilan\n\nRoda: zoom\nCtrl+roda: ↔\nShift+roda: ↕",
        "鼠标中键：\n平移视图\n\n滚轮：缩放\nCtrl+滚轮：↔\nShift+滚轮：↕", "मध्य बटन:\nदृश्य खिसकाएँ\n\nपहिया: ज़ूम\nCtrl+पहिया: ↔\nShift+पहिया: ↕",
        "الزر الأوسط:\nتحريك العرض\n\nالعجلة: تكبير/تصغير\nCtrl+العجلة: ↔\nShift+العجلة: ↕",
        "মাঝের বোতাম:\nদৃশ্য সরান\n\nচাকা: জুম\nCtrl+চাকা: ↔\nShift+চাকা: ↕",
        "درمیانی بٹن:\nمنظر حرکت دیں\n\nپہیہ: زوم\nCtrl+پہیہ: ↔\nShift+پہیہ: ↕"),
    "Trascina la scheda per riordinarla o spostarla nell’altro gruppo; doppio clic per staccarla. Menu destro: chiudi o sposta. Visualizza la riapre.": (
        "Drag the tab to reorder it or move it to the other group; double-click to detach it. Right-click for close or move. Use View to reopen it.",
        "Arrastra la pestaña para ordenarla o moverla al otro grupo; haz doble clic para separarla. Clic derecho: cerrar o mover. Ábrela de nuevo desde Ver.",
        "Faites glisser l’onglet pour le réordonner ou le déplacer dans l’autre groupe ; double-cliquez pour le détacher. Clic droit : fermer ou déplacer. Rouvrez-le dans Affichage.",
        "Arraste a aba para reordená-la ou movê-la para o outro grupo; clique duas vezes para destacá-la. Clique com o botão direito para fechar ou mover. Reabra em Exibir.",
        "Seret tab untuk mengurutkan atau memindahkannya ke grup lain; klik dua kali untuk melepasnya. Klik kanan untuk menutup atau memindahkan. Buka kembali dari Tampilan.",
        "拖动标签页可重新排序或移到另一组；双击可分离。右键可关闭或移动。可从“视图”重新打开。", "टैब को क्रम बदलने या दूसरे समूह में ले जाने के लिए खींचें; अलग करने के लिए डबल-क्लिक करें। बंद करने या स्थानांतरित करने के लिए दायाँ क्लिक करें। दृश्य मेनू से फिर खोलें।",
        "اسحب علامة التبويب لإعادة ترتيبها أو نقلها إلى المجموعة الأخرى؛ انقر مرتين لفصلها. انقر بزر الفأرة الأيمن للإغلاق أو النقل. أعد فتحها من قائمة العرض.",
        "ট্যাব সাজাতে বা অন্য গোষ্ঠীতে নিতে টানুন; আলাদা করতে ডাবল-ক্লিক করুন। বন্ধ বা সরাতে ডান-ক্লিক করুন। দেখুন মেনু থেকে আবার খুলুন।",
        "ٹیب کو ترتیب دینے یا دوسرے گروپ میں لے جانے کے لیے کھینچیں؛ الگ کرنے کے لیے ڈبل کلک کریں۔ بند یا منتقل کرنے کے لیے دایاں کلک کریں۔ دیکھیں مینو سے دوبارہ کھولیں۔"),
    "Aggancia durante lo spostamento a bordi e centro della tela, guide trascinate dai righelli e tacche principali.": (
        "Snap while moving to canvas edges and center, guides dragged from rulers, and major ticks.",
        "Ajusta al mover a los bordes y al centro del lienzo, a las guías arrastradas desde las reglas y a las marcas principales.",
        "Aligne pendant le déplacement sur les bords et le centre de la toile, les repères tirés des règles et les graduations principales.",
        "Encaixe durante o movimento nas bordas e no centro da tela, nas guias arrastadas das réguas e nas marcas principais.",
        "Jepret saat digeser ke tepi dan tengah kanvas, panduan yang diseret dari penggaris, serta tanda skala utama.",
        "移动时吸附到画布边缘和中心、从标尺拖出的参考线以及主刻度。", "खींचते समय कैनवास के किनारों व केंद्र, रूलर से खींची गई गाइड और मुख्य टिक पर स्नैप करें।",
        "التقط أثناء التحريك إلى حواف اللوحة ومركزها، والأدلة المسحوبة من المساطر، والعلامات الرئيسية.",
        "সরানোর সময় ক্যানভাসের প্রান্ত ও কেন্দ্র, রুলার থেকে টানা গাইড এবং প্রধান দাগে স্ন্যাপ করুন।",
        "حرکت کے دوران کینوس کے کناروں اور مرکز، رولر سے کھینچی گئی گائیڈز اور بڑے نشانات پر اسنیپ کریں۔"),
    "Sposta livello o frame selezionati sulla tela.": (
        "Move selected layers or frames on the canvas.", "Mueve las capas o fotogramas seleccionados por el lienzo.",
        "Déplace les calques ou images sélectionnés sur la toile.", "Mova as camadas ou quadros selecionados na tela.",
        "Pindahkan layer atau frame yang dipilih di kanvas.", "在画布上移动所选图层或帧。", "चुनी हुई परतों या फ़्रेम को कैनवास पर खिसकाएँ।",
        "حرّك الطبقات أو الإطارات المحددة على اللوحة.", "ক্যানভাসে নির্বাচিত স্তর বা ফ্রেম সরান।", "منتخب تہوں یا فریموں کو کینوس پر منتقل کریں۔"),
    "Taglia e sposta i pixel coperti dalla selezione; la selezione segue lo spostamento.": (
        "Cut and move the pixels inside the selection; the selection moves with them.",
        "Corta y mueve los píxeles de la selección; la selección sigue el desplazamiento.",
        "Coupe et déplace les pixels de la sélection ; celle-ci suit le déplacement.",
        "Recorta e move os pixels da seleção; a seleção acompanha o movimento.",
        "Potong dan pindahkan piksel dalam pilihan; pilihan mengikuti perpindahan.",
        "剪切并移动选区内的像素；选区会随之移动。", "चयन के अंदर के पिक्सेल काटकर खिसकाएँ; चयन भी साथ चलेगा।",
        "اقطع وحدات البكسل داخل التحديد وحرّكها؛ ويتحرك التحديد معها.", "নির্বাচিত পিক্সেল কেটে সরান; নির্বাচনও সঙ্গে সরবে।",
        "انتخاب کے اندر کے پکسل کاٹ کر منتقل کریں؛ انتخاب بھی ساتھ منتقل ہوگا۔"),
    "Campiona un pixel: la selezione indica la percentuale di quel colore presente nei pixel.": (
        "Sample a pixel: the selection shows the percentage of that color in each pixel.",
        "Muestrea un píxel: la selección indica qué porcentaje de ese color hay en cada píxel.",
        "Échantillonnez un pixel : la sélection indique la proportion de cette couleur dans chaque pixel.",
        "Amostre um pixel: a seleção indica a porcentagem daquela cor presente em cada pixel.",
        "Ambil sampel piksel: pilihan menunjukkan persentase warna tersebut pada tiap piksel.",
        "取样一个像素：选区表示每个像素中该颜色所占的百分比。", "एक पिक्सेल का नमूना लें: चयन हर पिक्सेल में उस रंग का प्रतिशत दिखाता है।",
        "خذ عينة بكسل: يبيّن التحديد نسبة هذا اللون الموجودة في كل بكسل.",
        "একটি পিক্সেল নমুনা নিন: নির্বাচন প্রতিটি পিক্সেলে ওই রঙের শতাংশ দেখায়।",
        "ایک پکسل کا نمونہ لیں: انتخاب ہر پکسل میں اس رنگ کا فیصد دکھاتا ہے۔"),
    "Naviga: trascina per spostare la vista; con selezione automatica clicca e trascina un livello/frame.": (
        "Navigate: drag to pan; with automatic selection, click and drag a layer or frame.",
        "Navegar: arrastra para mover la vista; con selección automática, haz clic y arrastra una capa o fotograma.",
        "Naviguer : faites glisser pour déplacer la vue ; avec la sélection automatique, cliquez et faites glisser un calque ou une image.",
        "Navegar: arraste para mover a visualização; com seleção automática, clique e arraste uma camada ou quadro.",
        "Navigasi: seret untuk menggeser tampilan; dengan pilihan otomatis, klik dan seret layer atau frame.",
        "导航：拖动以平移视图；启用自动选择时，单击并拖动图层或帧。", "नेविगेट करें: दृश्य खिसकाने के लिए खींचें; स्वतः चयन में परत/फ़्रेम पर क्लिक करके खींचें।",
        "تنقّل: اسحب لتحريك العرض؛ ومع التحديد التلقائي، انقر واسحب طبقة أو إطارًا.",
        "নেভিগেট: দৃশ্য সরাতে টানুন; স্বয়ংক্রিয় নির্বাচনে স্তর/ফ্রেমে ক্লিক করে টানুন।",
        "نیویگیٹ: منظر کو پین کرنے کے لیے کھینچیں؛ خودکار انتخاب میں تہہ یا فریم پر کلک کرکے کھینچیں۔"),
    "Colore di primo piano campionato: {0}": (
        "Foreground color sampled: {0}", "Color frontal muestreado: {0}", "Couleur de premier plan échantillonnée : {0}",
        "Cor do primeiro plano amostrada: {0}", "Warna latar depan diambil: {0}", "已取样前景色：{0}",
        "अग्रभूमि रंग का नमूना लिया गया: {0}", "تم أخذ عينة من لون المقدمة: {0}",
        "অগ্রভাগের রঙের নমুনা নেওয়া হয়েছে: {0}", "پیش منظر کے رنگ کا نمونہ لیا گیا: {0}"),
    "Colore di sfondo campionato: {0}": (
        "Background color sampled: {0}", "Color de fondo muestreado: {0}", "Couleur d’arrière-plan échantillonnée : {0}",
        "Cor do fundo amostrada: {0}", "Warna latar belakang diambil: {0}", "已取样背景色：{0}",
        "पृष्ठभूमि रंग का नमूना लिया गया: {0}", "تم أخذ عينة من لون الخلفية: {0}",
        "পটভূমির রঙের নমুনা নেওয়া হয়েছে: {0}", "پس منظر کے رنگ کا نمونہ لیا گیا: {0}"),
    "Modello di riconoscimento del soggetto usato dal comando Riconosci soggetto.": (
        "Subject recognition model used by the Recognize Subject command.",
        "Modelo de reconocimiento de sujetos utilizado por el comando Reconocer sujeto.",
        "Modèle de reconnaissance du sujet utilisé par la commande Reconnaître le sujet.",
        "Modelo de reconhecimento de sujeitos usado pelo comando Reconhecer assunto.",
        "Model pengenalan subjek yang digunakan oleh perintah Kenali Subjek.",
        "“识别主体”命令使用的主体识别模型。", "विषय पहचानें कमांड में इस्तेमाल किया जाने वाला विषय पहचान मॉडल।",
        "نموذج التعرّف على العنصر الذي يستخدمه أمر التعرّف على العنصر.",
        "বিষয় শনাক্ত করুন কমান্ডে ব্যবহৃত বিষয় শনাক্তকরণ মডেল।",
        "موضوع پہچانیں کمانڈ میں استعمال ہونے والا موضوع شناختی ماڈل۔"),
    "Alternativa adattiva per il riconoscimento del soggetto, con inferenza ONNX.": (
        "Adaptive alternative for subject recognition, using ONNX inference.",
        "Alternativa adaptable para reconocer sujetos mediante inferencia ONNX.",
        "Alternative adaptative pour la reconnaissance du sujet avec inférence ONNX.",
        "Alternativa adaptativa para reconhecimento de sujeitos com inferência ONNX.",
        "Alternatif adaptif untuk pengenalan subjek dengan inferensi ONNX.",
        "采用 ONNX 推理的自适应主体识别替代模型。", "ONNX अनुमान वाला विषय पहचान का अनुकूल विकल्प।",
        "بديل متكيف للتعرّف على العناصر باستخدام استدلال ONNX.",
        "ONNX ইনফারেন্সসহ বিষয় শনাক্তকরণের অভিযোজিত বিকল্প।", "ONNX استدلال کے ساتھ موضوع شناخت کا موافق متبادل۔"),
    "Ingrandimento leggero 2× per anime, disegni e illustrazioni.": (
        "Lightweight 2× upscaling for anime, drawings, and illustrations.",
        "Ampliación ligera 2× para anime, dibujos e ilustraciones.",
        "Agrandissement léger 2× pour les animes, dessins et illustrations.",
        "Ampliação leve 2× para anime, desenhos e ilustrações.",
        "Peningkatan ringan 2× untuk anime, gambar, dan ilustrasi.",
        "适用于动漫、绘画和插画的轻量级 2× 放大。", "एनीमे, चित्रों और इलस्ट्रेशन के लिए हल्का 2× अपस्केलिंग।",
        "تكبير خفيف 2× للأنمي والرسوم التوضيحية.", "অ্যানিমে, আঁকা ছবি ও ইলাস্ট্রেশনের জন্য হালকা ২× আপস্কেলিং।",
        "اینیمے، ڈرائنگ اور خاکوں کے لیے ہلکی 2× ریزولوشن افزائی۔"),
    "Restauro leggero 4× per illustrazioni con degradazioni realistiche; circa 30 MB.": (
        "Lightweight 4× restoration for illustrations with realistic degradation; about 30 MB.",
        "Restauración ligera 4× para ilustraciones con degradación realista; unos 30 MB.",
        "Restauration légère 4× pour les illustrations dégradées de façon réaliste ; environ 30 Mo.",
        "Restauração leve 4× para ilustrações com degradação realista; cerca de 30 MB.",
        "Pemulihan ringan 4× untuk ilustrasi dengan penurunan kualitas realistis; sekitar 30 MB.",
        "适用于有真实感画质损失插画的轻量级 4× 修复；约 30 MB。", "यथार्थवादी गुणवत्ता-क्षरण वाले चित्रों के लिए हल्का 4× पुनर्स्थापन; लगभग 30 MB।",
        "استعادة خفيفة 4× للرسوم ذات التدهور الواقعي؛ نحو 30 ميغابايت.",
        "বাস্তবসম্মত মানহানি থাকা ইলাস্ট্রেশনের জন্য হালকা ৪× পুনরুদ্ধার; প্রায় ৩০ MB।",
        "حقیقت سے قریب خرابی والی تصاویر کی ہلکی 4× بحالی؛ تقریباً 30 MB۔"),
    "Ingrandimento pesante 4× per immagini generate con IA e texture ricostruite.": (
        "Heavy 4× upscaling for AI-generated images and reconstructed textures.",
        "Ampliación pesada 4× para imágenes generadas con IA y texturas reconstruidas.",
        "Agrandissement lourd 4× pour les images générées par IA et les textures reconstruites.",
        "Ampliação pesada 4× para imagens geradas por IA e texturas reconstruídas.",
        "Peningkatan berat 4× untuk gambar buatan AI dan tekstur yang direkonstruksi.",
        "适用于 AI 生成图像和重建纹理的高负载 4× 放大。", "AI से बनी छवियों और पुनर्निर्मित टेक्सचर के लिए भारी 4× अपस्केलिंग।",
        "تكبير ثقيل 4× للصور المنشأة بالذكاء الاصطناعي والأنسجة المعاد بناؤها.",
        "এআই-তৈরি ছবি ও পুনর্গঠিত টেক্সচারের জন্য ভারী ৪× আপস্কেলিং।",
        "AI سے بنی تصاویر اور دوبارہ تخلیق شدہ ساختوں کے لیے بھاری 4× ریزولوشن افزائی۔"),
    "Ingrandimento pesante 4× per foto web, strutture e texture; può ricostruire dettagli.": (
        "Heavy 4× upscaling for web photos, structures, and textures; it may reconstruct details.",
        "Ampliación pesada 4× para fotos web, estructuras y texturas; puede reconstruir detalles.",
        "Agrandissement lourd 4× pour les photos web, structures et textures ; peut reconstruire des détails.",
        "Ampliação pesada 4× para fotos da web, estruturas e texturas; pode reconstruir detalhes.",
        "Peningkatan berat 4× untuk foto web, struktur, dan tekstur; dapat merekonstruksi detail.",
        "适用于网络照片、结构和纹理的高负载 4× 放大；可能会重建细节。", "वेब फ़ोटो, संरचनाओं और टेक्सचर के लिए भारी 4× अपस्केलिंग; विवरण फिर से बना सकता है।",
        "تكبير ثقيل 4× لصور الويب والبنى والأنسجة؛ وقد يعيد بناء التفاصيل.",
        "ওয়েব ফটো, কাঠামো ও টেক্সচারের জন্য ভারী ৪× আপস্কেলিং; বিস্তারিত পুনর্গঠন করতে পারে।",
        "ویب تصاویر، ساختوں اور بناوٹ کے لیے بھاری 4× افزائی؛ تفصیلات دوبارہ بنا سکتا ہے۔"),
    "Modello pesante da circa 162 MiB, pensato per ricostruire dettagli e texture.": (
        "Heavy model of about 162 MiB, designed to reconstruct details and textures.",
        "Modelo pesado de unos 162 MiB, diseñado para reconstruir detalles y texturas.",
        "Modèle lourd d’environ 162 Mio, conçu pour reconstruire les détails et les textures.",
        "Modelo pesado de cerca de 162 MiB, criado para reconstruir detalhes e texturas.",
        "Model berat sekitar 162 MiB yang dirancang untuk merekonstruksi detail dan tekstur.",
        "约 162 MiB 的高负载模型，旨在重建细节和纹理。", "लगभग 162 MiB का भारी मॉडल, विवरण और टेक्सचर फिर से बनाने के लिए।",
        "نموذج ثقيل بحجم يقارب 162 MiB، مصمم لإعادة بناء التفاصيل والأنسجة.",
        "প্রায় ১৬২ MiB-এর ভারী মডেল, বিস্তারিত ও টেক্সচার পুনর্গঠনের জন্য তৈরি।",
        "تقریباً 162 MiB کا بھاری ماڈل، تفصیلات اور بناوٹ دوبارہ بنانے کے لیے۔"),
    "Motore Vulkan ufficiale e modelli Real-ESRGAN per immagini generiche e illustrazioni.": (
        "Official Vulkan engine and Real-ESRGAN models for general images and illustrations.",
        "Motor Vulkan oficial y modelos Real-ESRGAN para imágenes generales e ilustraciones.",
        "Moteur Vulkan officiel et modèles Real-ESRGAN pour les images générales et les illustrations.",
        "Mecanismo Vulkan oficial e modelos Real-ESRGAN para imagens em geral e ilustrações.",
        "Mesin Vulkan resmi dan model Real-ESRGAN untuk gambar umum dan ilustrasi.",
        "适用于通用图像和插画的官方 Vulkan 引擎及 Real-ESRGAN 模型。", "सामान्य छवियों और इलस्ट्रेशन के लिए आधिकारिक Vulkan इंजन और Real-ESRGAN मॉडल।",
        "محرك Vulkan الرسمي ونماذج Real-ESRGAN للصور العامة والرسوم التوضيحية.",
        "সাধারণ ছবি ও ইলাস্ট্রেশনের জন্য অফিসিয়াল Vulkan ইঞ্জিন ও Real-ESRGAN মডেল।",
        "عام تصاویر اور خاکوں کے لیے سرکاری Vulkan انجن اور Real-ESRGAN ماڈلز۔"),
    "Checkpoint principale per generazione ed editing guidato; file pesante da 7,23 GiB.": (
        "Main checkpoint for generation and guided editing; large 7.23 GiB file.",
        "Checkpoint principal para generar y editar con guía; archivo grande de 7,23 GiB.",
        "Checkpoint principal pour la génération et l’édition guidée ; fichier volumineux de 7,23 Gio.",
        "Checkpoint principal para geração e edição guiada; arquivo grande de 7,23 GiB.",
        "Checkpoint utama untuk pembuatan dan penyuntingan terpandu; berkas besar 7,23 GiB.",
        "用于生成和引导式编辑的主检查点；文件较大，为 7.23 GiB。", "जनरेशन और निर्देशित संपादन के लिए मुख्य चेकपॉइंट; 7.23 GiB की बड़ी फ़ाइल।",
        "نقطة التحقق الرئيسية للتوليد والتحرير الموجّه؛ ملف كبير بحجم 7.23 GiB.",
        "জেনারেশন ও নির্দেশিত সম্পাদনার প্রধান চেকপয়েন্ট; ৭.২৩ GiB-এর বড় ফাইল।",
        "تخلیق اور رہنمائی شدہ تدوین کا بنیادی چیک پوائنٹ؛ 7.23 GiB کی بڑی فائل۔"),
    "Encoder richiesto da stable-diffusion.cpp per FLUX.2 Klein 4B; 7,50 GiB.": (
        "Encoder required by stable-diffusion.cpp for FLUX.2 Klein 4B; 7.50 GiB.",
        "Codificador necesario para FLUX.2 Klein 4B en stable-diffusion.cpp; 7,50 GiB.",
        "Encodeur requis par stable-diffusion.cpp pour FLUX.2 Klein 4B ; 7,50 Gio.",
        "Codificador exigido pelo stable-diffusion.cpp para FLUX.2 Klein 4B; 7,50 GiB.",
        "Encoder yang diperlukan stable-diffusion.cpp untuk FLUX.2 Klein 4B; 7,50 GiB.",
        "stable-diffusion.cpp 运行 FLUX.2 Klein 4B 所需的编码器；7.50 GiB。", "FLUX.2 Klein 4B के लिए stable-diffusion.cpp द्वारा आवश्यक एन्कोडर; 7.50 GiB।",
        "المشفّر المطلوب من stable-diffusion.cpp لتشغيل FLUX.2 Klein 4B؛ حجمه 7.50 GiB.",
        "FLUX.2 Klein 4B-এর জন্য stable-diffusion.cpp-এ প্রয়োজনীয় এনকোডার; ৭.৫০ GiB।",
        "FLUX.2 Klein 4B کے لیے stable-diffusion.cpp کا مطلوبہ انکوڈر؛ 7.50 GiB۔"),
    "Decoder richiesto dalla ricetta FLUX.2 Klein 4B; 321 MiB.": (
        "Decoder required by the FLUX.2 Klein 4B recipe; 321 MiB.",
        "Decodificador necesario para el flujo FLUX.2 Klein 4B; 321 MiB.",
        "Décodeur requis par la configuration FLUX.2 Klein 4B ; 321 Mio.",
        "Decodificador necessário para a configuração FLUX.2 Klein 4B; 321 MiB.",
        "Decoder yang diperlukan dalam konfigurasi FLUX.2 Klein 4B; 321 MiB.",
        "FLUX.2 Klein 4B 配置所需的解码器；321 MiB。", "FLUX.2 Klein 4B कॉन्फ़िगरेशन के लिए आवश्यक डिकोडर; 321 MiB।",
        "مفكّك الترميز المطلوب لإعداد FLUX.2 Klein 4B؛ حجمه 321 MiB.",
        "FLUX.2 Klein 4B কনফিগারেশনের জন্য প্রয়োজনীয় ডিকোডার; ৩২১ MiB।",
        "FLUX.2 Klein 4B سیٹ اپ کے لیے مطلوبہ ڈیکوڈر؛ 321 MiB۔"),
    "Checkpoint singolo per generazione locale e modifica strutturale; download circa 3,97 GiB.": (
        "Single checkpoint for local generation and structural editing; about 3.97 GiB to download.",
        "Checkpoint único para generación local y edición estructural; descarga de unos 3,97 GiB.",
        "Checkpoint unique pour la génération locale et l’édition structurelle ; téléchargement d’environ 3,97 Gio.",
        "Checkpoint único para geração local e edição estrutural; download de cerca de 3,97 GiB.",
        "Checkpoint tunggal untuk pembuatan lokal dan penyuntingan struktural; unduhan sekitar 3,97 GiB.",
        "用于本地生成和结构编辑的单一检查点；下载约 3.97 GiB。", "स्थानीय जनरेशन और संरचनात्मक संपादन के लिए एकल चेकपॉइंट; लगभग 3.97 GiB डाउनलोड।",
        "نقطة تحقق واحدة للتوليد المحلي والتحرير البنيوي؛ حجم التنزيل نحو 3.97 GiB.",
        "স্থানীয় জেনারেশন ও কাঠামোগত সম্পাদনার একক চেকপয়েন্ট; ডাউনলোড প্রায় ৩.৯৭ GiB।",
        "مقامی تخلیق اور ساختی تدوین کے لیے واحد چیک پوائنٹ؛ تقریباً 3.97 GiB ڈاؤن لوڈ۔"),
    "Condizionamento dei bordi per la modifica strutturale; download circa 1,35 GiB.": (
        "Edge conditioning for structural editing; about 1.35 GiB to download.",
        "Condicionamiento de bordes para edición estructural; descarga de unos 1,35 GiB.",
        "Conditionnement des contours pour l’édition structurelle ; téléchargement d’environ 1,35 Gio.",
        "Condicionamento de bordas para edição estrutural; download de cerca de 1,35 GiB.",
        "Pengondisian tepi untuk penyuntingan struktural; unduhan sekitar 1,35 GiB.",
        "用于结构编辑的边缘条件控制；下载约 1.35 GiB。", "संरचनात्मक संपादन के लिए किनारा नियंत्रण; लगभग 1.35 GiB डाउनलोड।",
        "تهيئة الحواف للتحرير البنيوي؛ حجم التنزيل نحو 1.35 GiB.",
        "কাঠামোগত সম্পাদনার জন্য প্রান্ত-নিয়ন্ত্রণ; ডাউনলোড প্রায় ১.৩৫ GiB।",
        "ساختی تدوین کے لیے کناروں کی رہنمائی؛ تقریباً 1.35 GiB ڈاؤن لوڈ۔"),
    "Adattatore opzionale per accelerare Stable Diffusion 1.5; download circa 135 MiB.": (
        "Optional adapter to speed up Stable Diffusion 1.5; about 135 MiB to download.",
        "Adaptador opcional para acelerar Stable Diffusion 1.5; descarga de unos 135 MiB.",
        "Adaptateur facultatif pour accélérer Stable Diffusion 1.5 ; téléchargement d’environ 135 Mio.",
        "Adaptador opcional para acelerar o Stable Diffusion 1.5; download de cerca de 135 MiB.",
        "Adaptor opsional untuk mempercepat Stable Diffusion 1.5; unduhan sekitar 135 MiB.",
        "用于加速 Stable Diffusion 1.5 的可选适配器；下载约 135 MiB。", "Stable Diffusion 1.5 का काम तेज़ करने वाला वैकल्पिक एडाप्टर; लगभग 135 MiB डाउनलोड।",
        "محوّل اختياري لتسريع Stable Diffusion 1.5؛ حجم التنزيل نحو 135 MiB.",
        "Stable Diffusion 1.5 দ্রুত করার ঐচ্ছিক অ্যাডাপ্টার; ডাউনলোড প্রায় ১৩৫ MiB।",
        "Stable Diffusion 1.5 کو تیز کرنے والا اختیاری اڈاپٹر؛ تقریباً 135 MiB ڈاؤن لوڈ۔"),
    "Motore locale per il profilo FLUX.2 Klein 4B; richiede GPU e driver con Vulkan.": (
        "Local engine for the FLUX.2 Klein 4B profile; requires a GPU and Vulkan drivers.",
        "Motor local para el perfil FLUX.2 Klein 4B; requiere una GPU y controladores Vulkan.",
        "Moteur local pour le profil FLUX.2 Klein 4B ; nécessite un GPU et des pilotes Vulkan.",
        "Mecanismo local para o perfil FLUX.2 Klein 4B; requer GPU e drivers Vulkan.",
        "Mesin lokal untuk profil FLUX.2 Klein 4B; memerlukan GPU dan driver Vulkan.",
        "FLUX.2 Klein 4B 配置的本地引擎；需要 GPU 和 Vulkan 驱动程序。", "FLUX.2 Klein 4B प्रोफ़ाइल के लिए स्थानीय इंजन; GPU और Vulkan ड्राइवर आवश्यक हैं।",
        "محرك محلي لملف FLUX.2 Klein 4B؛ يتطلب وحدة GPU وبرامج تشغيل Vulkan.",
        "FLUX.2 Klein 4B প্রোফাইলের স্থানীয় ইঞ্জিন; GPU ও Vulkan ড্রাইভার প্রয়োজন।",
        "FLUX.2 Klein 4B پروفائل کا مقامی انجن؛ GPU اور Vulkan ڈرائیور درکار ہیں۔"),
    "Lettore video per importare ed estrarre i frame; download esterno di circa 170 MB.": (
        "Video reader for importing clips and extracting frames; external download of about 170 MB.",
        "Lector de vídeo para importar clips y extraer fotogramas; descarga externa de unos 170 MB.",
        "Lecteur vidéo pour importer des clips et extraire des images ; téléchargement externe d’environ 170 Mo.",
        "Leitor de vídeo para importar clipes e extrair quadros; download externo de cerca de 170 MB.",
        "Pembaca video untuk mengimpor klip dan mengekstrak frame; unduhan eksternal sekitar 170 MB.",
        "用于导入视频并提取帧的视频读取器；外部下载约 170 MB。", "वीडियो आयात करने और फ़्रेम निकालने के लिए रीडर; लगभग 170 MB का बाहरी डाउनलोड।",
        "قارئ فيديو لاستيراد المقاطع واستخراج الإطارات؛ تنزيل خارجي بحجم نحو 170 MB.",
        "ভিডিও আমদানি ও ফ্রেম বের করার রিডার; বাইরের উৎস থেকে প্রায় ১৭০ MB ডাউনলোড।",
        "ویڈیو درآمد اور فریم نکالنے کا ریڈر؛ بیرونی ڈاؤن لوڈ تقریباً 170 MB۔"),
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

_PAINT_COLOR_TRANSLATIONS = {
    "Nero": ("Black", "Negro", "Noir", "Preto", "Hitam", "黑色", "काला", "أسود", "কালো", "سیاہ"),
    "Grigio scuro": ("Dark gray", "Gris oscuro", "Gris foncé", "Cinza-escuro", "Abu-abu tua", "深灰色", "गहरा धूसर", "رمادي داكن", "গাঢ় ধূসর", "گہرا سرمئی"),
    "Grigio": ("Gray", "Gris", "Gris", "Cinza", "Abu-abu", "灰色", "धूसर", "رمادي", "ধূসর", "سرمئی"),
    "Bianco": ("White", "Blanco", "Blanc", "Branco", "Putih", "白色", "सफ़ेद", "أبيض", "সাদা", "سفید"),
    "Borgogna": ("Burgundy", "Burdeos", "Bordeaux", "Bordô", "Burgundi", "勃艮第红", "बरगंडी", "عنابي", "বারগান্ডি", "قرمزی مائل به عنابی"),
    "Rosso": ("Red", "Rojo", "Rouge", "Vermelho", "Merah", "红色", "लाल", "أحمر", "লাল", "سرخ"),
    "Corallo": ("Coral", "Coral", "Corail", "Coral", "Koral", "珊瑚色", "मूंगा", "مرجاني", "কোরাল", "مرجانی"),
    "Arancione": ("Orange", "Naranja", "Orange", "Laranja", "Jingga", "橙色", "नारंगी", "برتقالي", "কমলা", "نارنجی"),
    "Giallo": ("Yellow", "Amarillo", "Jaune", "Amarelo", "Kuning", "黄色", "पीला", "أصفر", "হলুদ", "پیلا"),
    "Giallo chiaro": ("Light yellow", "Amarillo claro", "Jaune clair", "Amarelo-claro", "Kuning muda", "浅黄色", "हल्का पीला", "أصفر فاتح", "হালকা হলুদ", "ہلکا پیلا"),
    "Verde": ("Green", "Verde", "Vert", "Verde", "Hijau", "绿色", "हरा", "أخضر", "সবুজ", "سبز"),
    "Verde brillante": ("Bright green", "Verde brillante", "Vert vif", "Verde vivo", "Hijau cerah", "亮绿色", "चमकीला हरा", "أخضر زاهٍ", "উজ্জ্বল সবুজ", "چمک دار سبز"),
    "Petrolio": ("Teal", "Verde azulado", "Sarcelle", "Verde-petróleo", "Hijau kebiruan", "蓝绿色", "नील-हरित", "أزرق مخضر", "টিল", "نیلگوں سبز"),
    "Ciano": ("Cyan", "Cian", "Cyan", "Ciano", "Sian", "青色", "सियान", "سماوي", "সায়ান", "سائین"),
    "Celeste": ("Light blue", "Celeste", "Bleu clair", "Azul-claro", "Biru muda", "浅蓝色", "हल्का नीला", "أزرق فاتح", "হালকা নীল", "ہلکا نیلا"),
    "Azzurro": ("Sky blue", "Azul celeste", "Bleu ciel", "Azul-celeste", "Biru langit", "天蓝色", "आसमानी", "أزرق سماوي", "আকাশি", "آسمانی"),
    "Blu": ("Blue", "Azul", "Bleu", "Azul", "Biru", "蓝色", "नीला", "أزرق", "নীল", "نیلا"),
    "Indaco": ("Indigo", "Índigo", "Indigo", "Índigo", "Nila", "靛蓝", "जामुनी", "نيلي", "নীলচে বেগুনি", "نیلگوں"),
    "Viola": ("Violet", "Violeta", "Violet", "Violeta", "Ungu", "紫色", "बैंगनी", "بنفسجي", "বেগুনি", "جامنی"),
    "Magenta": ("Magenta", "Magenta", "Magenta", "Magenta", "Magenta", "品红", "मैजेंटा", "أرجواني", "ম্যাজেন্টা", "میجنٹا"),
    "Rosa": ("Pink", "Rosa", "Rose", "Rosa", "Merah muda", "粉色", "गुलाबी", "وردي", "গোলাপি", "گلابی"),
    "Marrone": ("Brown", "Marrón", "Marron", "Marrom", "Cokelat", "棕色", "भूरा", "بني", "বাদামি", "بھورا"),
    "Caramello": ("Caramel", "Caramelo", "Caramel", "Caramelo", "Karamel", "焦糖色", "कारमेल", "كراميل", "ক্যারামেল", "کیریمل"),
    "Beige": ("Beige", "Beige", "Beige", "Bege", "Krem", "米色", "बेज", "بيج", "বেইজ", "بیج"),
    "Grigio azzurro": ("Blue gray", "Gris azulado", "Gris bleuté", "Cinza-azulado", "Abu-abu kebiruan", "蓝灰色", "नीला धूसर", "رمادي مزرق", "নীলচে ধূসর", "نیلا سرمئی"),
}
for _phrase, _translations in _PAINT_COLOR_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad paint color localization row: {_phrase}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_phrase] = _translated

# Component descriptions and use notes live in external_components.py so the
# installer metadata stays authoritative. Bind their localized display copy
# here by component id; the Italian source strings remain the catalog keys.
from external_components import COMPONENTS as _EXTERNAL_COMPONENTS

_COMPONENT_USE_NOTE_TRANSLATIONS = {
    "inspyrenet": (
        "The app downloads the file from the linked ONNX release and checks its size and SHA-256. License and attribution files must accompany distribution of the model.",
        "La aplicación descarga el archivo de la versión ONNX enlazada y comprueba su tamaño y SHA-256. La distribución del modelo debe incluir los archivos de licencia y atribución.",
        "L’application télécharge le fichier depuis la version ONNX indiquée et vérifie sa taille et son SHA-256. Les fichiers de licence et d’attribution doivent accompagner toute distribution du modèle.",
        "O app baixa o arquivo da versão ONNX indicada e confere o tamanho e o SHA-256. Os arquivos de licença e atribuição devem acompanhar a distribuição do modelo.",
        "Aplikasi mengunduh berkas dari rilis ONNX yang ditautkan lalu memeriksa ukuran dan SHA-256. Berkas lisensi dan atribusi harus disertakan saat model didistribusikan.",
        "应用会从所链接的 ONNX 发布页面下载文件，并检查文件大小和 SHA-256。分发该模型时必须一并提供许可证和署名文件。",
        "ऐप लिंक की गई ONNX रिलीज़ से फ़ाइल डाउनलोड करता है और आकार तथा SHA-256 जाँचता है। मॉडल वितरित करते समय लाइसेंस और श्रेय फ़ाइलें साथ देना आवश्यक है।",
        "ينزّل التطبيق الملف من إصدار ONNX المرتبط ويتحقق من حجمه وبصمة SHA-256. يجب إرفاق ملفات الترخيص والإسناد عند توزيع النموذج.",
        "অ্যাপটি লিংক করা ONNX রিলিজ থেকে ফাইল ডাউনলোড করে এবং আকার ও SHA-256 যাচাই করে। মডেল বিতরণের সময় লাইসেন্স ও স্বীকৃতির ফাইল সঙ্গে দিতে হবে।",
        "ایپ لنک شدہ ONNX ریلیز سے فائل ڈاؤن لوڈ کرتی ہے اور اس کا سائز اور SHA-256 جانچتی ہے۔ ماڈل تقسیم کرتے وقت لائسنس اور انتساب کی فائلیں ساتھ دینا ضروری ہے۔",
    ),
    "birefnet-dynamic": (
        "The author confirms the weights are MIT-licensed but has also publicly discussed training-data terms. Installation does not guarantee rights for every commercial use; consult the linked sources if this matters to your use.",
        "El autor confirma que los pesos tienen licencia MIT, pero también ha hablado públicamente sobre las condiciones de los datos de entrenamiento. La instalación no garantiza derechos para todos los usos comerciales; consulta las fuentes enlazadas si esto es importante para tu caso.",
        "L’auteur confirme que les poids sont sous licence MIT, mais a aussi évoqué publiquement les conditions des données d’entraînement. L’installation ne garantit pas les droits pour tout usage commercial ; consultez les sources liées si ce point est déterminant.",
        "O autor confirma que os pesos usam a licença MIT, mas também discutiu publicamente os termos dos dados de treinamento. A instalação não garante os direitos para todo uso comercial; consulte as fontes vinculadas se isso for importante para seu caso.",
        "Penulis memastikan bobot berlisensi MIT, tetapi juga pernah membahas ketentuan data pelatihan secara publik. Instalasi tidak menjamin hak untuk setiap penggunaan komersial; periksa sumber tertaut jika hal ini penting bagi penggunaan Anda.",
        "作者确认权重采用 MIT 许可证，但也曾公开讨论训练数据的使用条件。安装并不保证所有商业用途均有相应权利；如这对您的用途很重要，请查阅所链接的来源。",
        "लेखक पुष्टि करते हैं कि वज़न MIT लाइसेंस के अंतर्गत हैं, लेकिन प्रशिक्षण डेटा की शर्तों पर सार्वजनिक चर्चा भी हुई है। इंस्टॉल करने से हर व्यावसायिक उपयोग के अधिकार की गारंटी नहीं मिलती; यह आपके लिए महत्वपूर्ण हो तो लिंक किए गए स्रोत देखें।",
        "يؤكد المؤلف أن الأوزان مرخصة بموجب MIT، لكنه ناقش علنًا أيضًا شروط بيانات التدريب. لا يضمن التثبيت حقوق كل استخدام تجاري؛ راجع المصادر المرتبطة إذا كان ذلك مهمًا لاستخدامك.",
        "লেখক নিশ্চিত করেছেন যে ওজনগুলো MIT লাইসেন্সের অধীনে, তবে প্রশিক্ষণ-তথ্যের শর্ত নিয়েও প্রকাশ্যে আলোচনা করেছেন। ইনস্টল করলেই সব বাণিজ্যিক ব্যবহারের অধিকার নিশ্চিত হয় না; বিষয়টি গুরুত্বপূর্ণ হলে লিংক করা উৎস দেখুন।",
        "مصنف تصدیق کرتا ہے کہ وزن MIT لائسنس کے تحت ہیں، مگر تربیتی ڈیٹا کی شرائط پر عوامی گفتگو بھی کی ہے۔ انسٹال کرنے سے ہر تجارتی استعمال کے حقوق کی ضمانت نہیں ملتی؛ یہ آپ کے لیے اہم ہو تو منسلک ذرائع دیکھیں۔",
    ),
    "upscale-hfa2k-span": (
        "The safetensors weight is pinned to an immutable revision and checked by size and SHA-256. The official page describes it as a 2× anime model and provides the author attribution.",
        "El peso safetensors está fijado a una revisión inmutable y se comprueba por tamaño y SHA-256. La página oficial lo describe como un modelo 2× para anime e incluye la atribución del autor.",
        "Le poids safetensors est fixé à une révision immuable et vérifié par sa taille et son SHA-256. La page officielle le présente comme un modèle 2× pour anime et indique l’attribution de l’auteur.",
        "O peso safetensors está fixado em uma revisão imutável e é verificado pelo tamanho e SHA-256. A página oficial o descreve como modelo 2× para anime e informa a atribuição do autor.",
        "Bobot safetensors dipatok pada revisi yang tidak berubah, lalu diperiksa berdasarkan ukuran dan SHA-256. Halaman resmi menyebutnya model anime 2× dan mencantumkan atribusi penulis.",
        "Safetensors 权重固定到不可变版本，并通过大小和 SHA-256 校验。官方页面将其描述为 2× 动漫模型，并提供作者署名信息。",
        "Safetensors वज़न को अपरिवर्तनीय संस्करण पर पिन किया गया है और आकार व SHA-256 से जाँचा जाता है। आधिकारिक पृष्ठ इसे anime के लिए 2× मॉडल बताता है और लेखक का श्रेय देता है।",
        "ثُبّتت أوزان safetensors على مراجعة غير قابلة للتغيير، ويُتحقق منها بالحجم وبصمة SHA-256. تصفها الصفحة الرسمية بأنها نموذج 2× للأنمي وتذكر إسناد المؤلف.",
        "Safetensors ওজন অপরিবর্তনীয় রিভিশনে স্থির করা এবং আকার ও SHA-256 দিয়ে যাচাই করা হয়। অফিসিয়াল পৃষ্ঠায় একে অ্যানিমের ২× মডেল বলা হয়েছে এবং লেখকের স্বীকৃতি দেওয়া আছে।",
        "Safetensors وزن ایک ناقابلِ تبدیلی ریویژن پر مقفل ہے اور سائز و SHA-256 سے جانچا جاتا ہے۔ سرکاری صفحہ اسے اینیمی کے لیے 2× ماڈل بتاتا اور مصنف کا انتساب دیتا ہے۔",
    ),
    "upscale-hfa2k-realplksr": (
        "Hugging Face lists CC BY 4.0, while the author's GitHub release page says CC-BY-0.4. These labels conflict; we do not assume the release label is a typo. If you need certainty about rights, do not rely on an assumed correction—ask the author. Model: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. Author release: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. The weight is not bundled with the installer; the safetensors file is pinned to a revision and SHA-256, with attribution.",
        "Hugging Face indica CC BY 4.0, mientras que la página de lanzamientos de GitHub del autor indica CC-BY-0.4. Las etiquetas discrepan; no damos por hecho que la de la versión sea un error tipográfico. Si necesitas certeza sobre los derechos, no presupongas una corrección: consulta al autor. Modelo: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. Versión del autor: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. El peso no se incluye en el instalador; el archivo safetensors está fijado a una revisión y SHA-256, con atribución.",
        "Hugging Face indique CC BY 4.0, tandis que la page des versions GitHub de l’auteur indique CC-BY-0.4. Ces mentions divergent ; nous ne supposons pas que celle de la version soit une faute de frappe. Si vous avez besoin de certitude sur les droits, ne présumez pas d’une correction et demandez confirmation à l’auteur. Modèle : https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. Version de l’auteur : https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. Le poids n’est pas inclus dans l’installeur ; le fichier safetensors est fixé à une révision et à un SHA-256, avec attribution.",
        "O Hugging Face informa CC BY 4.0, enquanto a página de releases do GitHub do autor informa CC-BY-0.4. As indicações divergem; não presumimos que a da release seja um erro de digitação. Se precisar de certeza sobre os direitos, não presuma uma correção: consulte o autor. Modelo: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. Release do autor: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. O peso não vem no instalador; o arquivo safetensors é fixado a uma revisão e SHA-256, com atribuição.",
        "Hugging Face mencantumkan CC BY 4.0, sedangkan halaman rilis GitHub penulis mencantumkan CC-BY-0.4. Keterangan ini bertentangan; kami tidak menganggap keterangan rilis sebagai salah ketik. Jika kepastian hak diperlukan, jangan mengandalkan dugaan koreksi—tanyakan kepada penulis. Model: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. Rilis penulis: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. Bobot tidak disertakan dalam installer; berkas safetensors dipatok ke revisi dan SHA-256, beserta atribusi.",
        "Hugging Face 标注 CC BY 4.0，而作者的 GitHub 发布页面标注 CC-BY-0.4。两种标注不一致；我们不推定发布页面的标注是笔误。如果您需要确定权利，请勿自行假定已纠正，应向作者确认。模型：https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc。作者发布页：https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample。安装程序不包含权重；safetensors 文件固定到指定版本并校验 SHA-256，同时保留署名。",
        "Hugging Face CC BY 4.0 बताता है, जबकि लेखक का GitHub रिलीज़ पृष्ठ CC-BY-0.4 बताता है। ये विवरण अलग हैं; हम रिलीज़ वाले विवरण को टाइपो नहीं मानते। अधिकारों की निश्चितता चाहिए तो स्वयं सुधार मानकर न चलें—लेखक से पुष्टि लें। मॉडल: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. लेखक रिलीज़: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. वज़न इंस्टॉलर में शामिल नहीं है; safetensors फ़ाइल एक निश्चित संस्करण और SHA-256 से बँधी है, और श्रेय दिया गया है।",
        "يذكر Hugging Face ترخيص CC BY 4.0، بينما تذكر صفحة إصدارات GitHub للمؤلف CC-BY-0.4. الوصفان متعارضان؛ ولا نفترض أن وصف الإصدار خطأ مطبعي. إذا كنت تحتاج إلى يقين بشأن الحقوق، فلا تفترض تصحيحًا واسأل المؤلف. النموذج: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. إصدار المؤلف: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. لا تُضمّن الأوزان في المثبّت؛ ملف safetensors مثبت على مراجعة وبصمة SHA-256 مع الإسناد.",
        "Hugging Face CC BY 4.0 উল্লেখ করে, আর লেখকের GitHub রিলিজ পৃষ্ঠা CC-BY-0.4 বলে। তথ্য দুটি মেলে না; রিলিজের লেখাকে আমরা টাইপো ধরে নিচ্ছি না। অধিকার সম্পর্কে নিশ্চিত হতে হলে অনুমান করে সংশোধন না করে লেখকের কাছে জিজ্ঞাসা করুন। মডেল: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. লেখকের রিলিজ: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. ওজন ইনস্টলারে নেই; safetensors ফাইল নির্দিষ্ট রিভিশন ও SHA-256-এ স্থির, সঙ্গে স্বীকৃতি দেওয়া আছে।",
        "Hugging Face پر CC BY 4.0 درج ہے، جبکہ مصنف کے GitHub ریلیز صفحے پر CC-BY-0.4 لکھا ہے۔ دونوں اندراجات مختلف ہیں؛ ہم ریلیز والے اندراج کو ٹائپو نہیں سمجھتے۔ حقوق کی یقین دہانی درکار ہو تو خود سے درستگی فرض نہ کریں، مصنف سے پوچھیں۔ ماڈل: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. مصنف کی ریلیز: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. وزن انسٹالر میں شامل نہیں؛ safetensors فائل مخصوص ریویژن اور SHA-256 کے ساتھ مقفل ہے اور انتساب موجود ہے۔",
    ),
    "upscale-lexica-dat2": (
        "The safetensors weight is pinned to an immutable revision and checked by size and SHA-256. The official page describes it as a 4× model for AI-generated images.",
        "El peso safetensors está fijado a una revisión inmutable y se comprueba por tamaño y SHA-256. La página oficial lo describe como un modelo 4× para imágenes generadas con IA.",
        "Le poids safetensors est fixé à une révision immuable et vérifié par sa taille et son SHA-256. La page officielle le présente comme un modèle 4× pour les images générées par IA.",
        "O peso safetensors está fixado em uma revisão imutável e é verificado pelo tamanho e SHA-256. A página oficial o descreve como modelo 4× para imagens geradas por IA.",
        "Bobot safetensors dipatok pada revisi yang tidak berubah dan diperiksa berdasarkan ukuran serta SHA-256. Halaman resmi menyebutnya model 4× untuk gambar buatan AI.",
        "Safetensors 权重固定到不可变版本，并通过大小和 SHA-256 校验。官方页面将其描述为用于 AI 生成图像的 4× 模型。", "Safetensors वज़न को अपरिवर्तनीय संस्करण पर पिन किया गया है और आकार व SHA-256 से जाँचा जाता है। आधिकारिक पृष्ठ इसे AI-निर्मित छवियों के लिए 4× मॉडल बताता है।",
        "ثُبّتت أوزان safetensors على مراجعة غير قابلة للتغيير، ويُتحقق منها بالحجم وبصمة SHA-256. تصفها الصفحة الرسمية بأنها نموذج 4× للصور المنشأة بالذكاء الاصطناعي.",
        "Safetensors ওজন অপরিবর্তনীয় রিভিশনে স্থির এবং আকার ও SHA-256 দিয়ে যাচাই করা হয়। অফিসিয়াল পৃষ্ঠায় একে এআই-তৈরি ছবির ৪× মডেল বলা হয়েছে।",
        "Safetensors وزن ناقابلِ تبدیلی ریویژن پر مقفل ہے اور سائز و SHA-256 سے جانچا جاتا ہے۔ سرکاری صفحہ اسے AI سے بنی تصاویر کے لیے 4× ماڈل بتاتا ہے۔",
    ),
    "upscale-realwebphoto-atd": (
        "The safetensors weight is pinned to an immutable revision and checked by size and SHA-256. The official page describes it for web photos and degradation from compression, resizing, and blur.",
        "El peso safetensors está fijado a una revisión inmutable y se comprueba por tamaño y SHA-256. La página oficial lo recomienda para fotos web y degradación por compresión, cambio de tamaño y desenfoque.",
        "Le poids safetensors est fixé à une révision immuable et vérifié par sa taille et son SHA-256. La page officielle le destine aux photos web dégradées par la compression, le redimensionnement et le flou.",
        "O peso safetensors está fixado em uma revisão imutável e é verificado pelo tamanho e SHA-256. A página oficial o descreve para fotos da web degradadas por compressão, redimensionamento e desfoque.",
        "Bobot safetensors dipatok pada revisi yang tidak berubah dan diperiksa berdasarkan ukuran serta SHA-256. Halaman resmi menyebut penggunaan untuk foto web yang rusak karena kompresi, perubahan ukuran, dan buram.",
        "Safetensors 权重固定到不可变版本，并通过大小和 SHA-256 校验。官方页面将其用于因压缩、缩放和模糊而退化的网络照片。", "Safetensors वज़न अपरिवर्तनीय संस्करण पर पिन है और आकार व SHA-256 से जाँचा जाता है। आधिकारिक पृष्ठ इसे संपीड़न, आकार बदलने और धुंधलेपन से खराब वेब फ़ोटो के लिए बताता है।",
        "ثُبّتت أوزان safetensors على مراجعة غير قابلة للتغيير، ويُتحقق منها بالحجم وبصمة SHA-256. تخصصها الصفحة الرسمية لصور الويب المتدهورة بسبب الضغط وتغيير الحجم والضبابية.",
        "Safetensors ওজন অপরিবর্তনীয় রিভিশনে স্থির এবং আকার ও SHA-256 দিয়ে যাচাই করা হয়। অফিসিয়াল পৃষ্ঠায় কম্প্রেশন, রিসাইজ ও ঝাপসায় ক্ষতিগ্রস্ত ওয়েব ফটোর জন্য বলা হয়েছে।",
        "Safetensors وزن ناقابلِ تبدیلی ریویژن پر مقفل اور سائز و SHA-256 سے جانچا جاتا ہے۔ سرکاری صفحہ اسے کمپریشن، سائز بدلنے اور دھندلاہٹ سے متاثر ویب تصاویر کے لیے بتاتا ہے۔",
    ),
    "upscale-real-hat-sharper": (
        "The mirror page says the file contains original HAT weights and lists Apache-2.0. The .pth file is pinned to an immutable revision and checked by size and SHA-256.",
        "La página del mirror indica que el archivo contiene los pesos HAT originales y señala Apache-2.0. El archivo .pth está fijado a una revisión inmutable y se comprueba por tamaño y SHA-256.",
        "La page miroir indique que le fichier contient les poids HAT d’origine et mentionne Apache-2.0. Le fichier .pth est fixé à une révision immuable et vérifié par sa taille et son SHA-256.",
        "A página do espelho diz que o arquivo contém os pesos HAT originais e indica Apache-2.0. O arquivo .pth está fixado em uma revisão imutável e é verificado pelo tamanho e SHA-256.",
        "Halaman mirror menyatakan berkas berisi bobot HAT asli dan mencantumkan Apache-2.0. Berkas .pth dipatok ke revisi yang tidak berubah dan diperiksa berdasarkan ukuran serta SHA-256.",
        "镜像页面称该文件包含原始 HAT 权重，并标注 Apache-2.0。.pth 文件固定到不可变版本，并通过大小和 SHA-256 校验。", "मिरर पृष्ठ कहता है कि फ़ाइल में मूल HAT वज़न हैं और Apache-2.0 बताता है। .pth फ़ाइल अपरिवर्तनीय संस्करण पर पिन है और आकार व SHA-256 से जाँची जाती है।",
        "تذكر صفحة المرآة أن الملف يحتوي على أوزان HAT الأصلية وتشير إلى Apache-2.0. ثُبّت ملف .pth على مراجعة غير قابلة للتغيير ويُتحقق منه بالحجم وبصمة SHA-256.",
        "মিরর পৃষ্ঠায় বলা হয়েছে ফাইলে আসল HAT ওজন রয়েছে এবং Apache-2.0 উল্লেখ করা হয়েছে। .pth ফাইল অপরিবর্তনীয় রিভিশনে স্থির এবং আকার ও SHA-256 দিয়ে যাচাই করা হয়।",
        "مرر صفحے کے مطابق فائل میں اصل HAT وزن ہیں اور Apache-2.0 درج ہے۔ .pth فائل ناقابلِ تبدیلی ریویژن پر مقفل ہے اور سائز و SHA-256 سے جانچی جاتی ہے۔",
    ),
    "upscale-realesrgan-ncnn": (
        "NOTICE: this downloads the official Real-ESRGAN archive; it is not bundled with the app. The code's BSD-3-Clause and the engine's MIT license do not by themselves clarify rights for pretrained weights. Official issue #677 asks whether RealESRGAN_x4plus weights (including the NCNN files used here) and processed images may be used commercially; it remains open without a maintainer response. Before commercial use, ask the authors using Contact Author. Installation is not a license or guarantee of commercial-use rights.",
        "AVISO: se descarga el archivo oficial de Real-ESRGAN; no viene incluido en la aplicación. Las licencias BSD-3-Clause del código y MIT del motor no aclaran por sí solas los derechos de los pesos preentrenados. La incidencia oficial #677 pregunta si los pesos RealESRGAN_x4plus (incluidos aquí los archivos NCNN) y las imágenes procesadas pueden usarse comercialmente; sigue abierta y sin respuesta del mantenedor. Antes de un uso comercial, consulta a los autores con Contactar al autor. La instalación no otorga licencia ni garantiza derechos de uso comercial.",
        "AVERTISSEMENT : le téléchargement est l’archive officielle Real-ESRGAN, qui n’est pas incluse dans l’application. Les licences BSD-3-Clause du code et MIT du moteur ne clarifient pas à elles seules les droits sur les poids préentraînés. La demande officielle n° 677 demande si les poids RealESRGAN_x4plus (y compris les fichiers NCNN utilisés ici) et les images traitées peuvent être utilisés commercialement ; elle est toujours ouverte, sans réponse du mainteneur. Avant tout usage commercial, demandez confirmation aux auteurs avec Contacter l’auteur. L’installation ne constitue ni une licence ni une garantie de droits commerciaux.",
        "AVISO: o download é o arquivo oficial do Real-ESRGAN, não incluído no app. As licenças BSD-3-Clause do código e MIT do mecanismo, por si só, não esclarecem os direitos sobre os pesos pré-treinados. A issue oficial #677 pergunta se os pesos RealESRGAN_x4plus (incluindo os arquivos NCNN usados aqui) e as imagens processadas podem ser usados comercialmente; ela continua aberta, sem resposta do mantenedor. Antes de uso comercial, confirme com os autores pelo botão Contatar autor. A instalação não é uma licença nem garante direitos de uso comercial.",
        "PERHATIAN: unduhan ini adalah arsip resmi Real-ESRGAN dan tidak disertakan dalam aplikasi. Lisensi BSD-3-Clause untuk kode dan MIT untuk mesin tidak dengan sendirinya menjelaskan hak atas bobot pralatih. Issue resmi #677 menanyakan apakah bobot RealESRGAN_x4plus (termasuk berkas NCNN yang digunakan di sini) dan gambar hasil olahan boleh digunakan secara komersial; issue tersebut masih terbuka tanpa jawaban maintainer. Sebelum penggunaan komersial, tanyakan kepada penulis melalui tombol Hubungi penulis. Instalasi bukan lisensi dan tidak menjamin hak penggunaan komersial.",
        "注意：下载的是 Real-ESRGAN 官方压缩包，应用程序不包含该文件。代码的 BSD-3-Clause 许可证和引擎的 MIT 许可证本身并未说明预训练权重的使用权。官方问题 #677 询问 RealESRGAN_x4plus 权重（包括此处使用的 NCNN 文件）及处理后的图像是否可用于商业用途；该问题仍未关闭，维护者尚未回复。商业使用前，请通过“联系作者”向作者确认。安装不构成许可证，也不保证商业使用权。",
        "ध्यान दें: डाउनलोड आधिकारिक Real-ESRGAN संग्रह है और ऐप में शामिल नहीं है। कोड का BSD-3-Clause और इंजन का MIT लाइसेंस अपने-आप में प्रीट्रेन्ड वज़न के अधिकार स्पष्ट नहीं करते। आधिकारिक issue #677 पूछता है कि RealESRGAN_x4plus वज़न (यहाँ उपयोग की गई NCNN फ़ाइलों सहित) और संसाधित छवियों का व्यावसायिक उपयोग हो सकता है या नहीं; यह maintainer के उत्तर के बिना खुला है। व्यावसायिक उपयोग से पहले लेखक से संपर्क करें। इंस्टॉलेशन लाइसेंस नहीं है और व्यावसायिक अधिकारों की गारंटी नहीं देता।",
        "تنبيه: هذا تنزيل لأرشيف Real-ESRGAN الرسمي، وهو غير مضمّن في التطبيق. لا توضح رخصتا BSD-3-Clause للكود وMIT للمحرك وحدهما حقوق الأوزان المدرّبة مسبقًا. يسأل الطلب الرسمي رقم 677 عمّا إذا كان يمكن استخدام أوزان RealESRGAN_x4plus (بما فيها ملفات NCNN المستخدمة هنا) والصور المعالجة تجاريًا؛ وما زال مفتوحًا بلا رد من المشرف. قبل الاستخدام التجاري، تواصل مع المؤلفين عبر زر الاتصال بالمؤلف. التثبيت ليس ترخيصًا ولا يضمن حقوق الاستخدام التجاري.",
        "সতর্কতা: এটি Real-ESRGAN-এর অফিসিয়াল আর্কাইভ ডাউনলোড করে; অ্যাপে এটি অন্তর্ভুক্ত নয়। কোডের BSD-3-Clause এবং ইঞ্জিনের MIT লাইসেন্স প্রি-ট্রেইনড ওজনের অধিকার একা স্পষ্ট করে না। অফিসিয়াল #677 ইস্যুতে RealESRGAN_x4plus ওজন (এখানে ব্যবহৃত NCNN ফাইলসহ) এবং প্রক্রিয়াকৃত ছবি বাণিজ্যিকভাবে ব্যবহার করা যায় কি না জিজ্ঞাসা করা হয়েছে; রক্ষণাবেক্ষণকারীর উত্তর ছাড়া এটি খোলা রয়েছে। বাণিজ্যিক ব্যবহারের আগে লেখকের সঙ্গে যোগাযোগ করুন। ইনস্টলেশন লাইসেন্স নয় এবং বাণিজ্যিক অধিকারের নিশ্চয়তা দেয় না।",
        "انتباہ: یہ سرکاری Real-ESRGAN آرکائیو ڈاؤن لوڈ کرتا ہے؛ یہ ایپ میں شامل نہیں۔ کوڈ کا BSD-3-Clause اور انجن کا MIT لائسنس پہلے سے تربیت یافتہ وزن کے حقوق خود واضح نہیں کرتے۔ سرکاری مسئلہ #677 پوچھتا ہے کہ RealESRGAN_x4plus وزن (یہاں استعمال ہونے والی NCNN فائلوں سمیت) اور پراسیس شدہ تصاویر تجارتی طور پر استعمال ہو سکتی ہیں یا نہیں؛ منتظم کے جواب کے بغیر یہ ابھی کھلا ہے۔ تجارتی استعمال سے پہلے مصنفین سے رابطہ کریں۔ انسٹالیشن لائسنس نہیں اور تجارتی حقوق کی ضمانت نہیں۔",
    ),
    "generation-flux2-klein-4b": (
        "The file is pinned to the stated revision; size and SHA-256 are checked before installation. BFL's page states Apache-2.0 and commercial use for the 4B variant.",
        "El archivo está fijado a la revisión indicada; se comprueban su tamaño y SHA-256 antes de instalarlo. La página de BFL indica Apache-2.0 y permite el uso comercial de la variante 4B.",
        "Le fichier est fixé à la révision indiquée ; sa taille et son SHA-256 sont vérifiés avant l’installation. La page de BFL indique Apache-2.0 et autorise l’usage commercial de la variante 4B.",
        "O arquivo está fixado na revisão indicada; tamanho e SHA-256 são verificados antes da instalação. A página da BFL informa Apache-2.0 e uso comercial para a variante 4B.",
        "Berkas dipatok ke revisi yang ditentukan; ukuran dan SHA-256 diperiksa sebelum instalasi. Halaman BFL menyatakan Apache-2.0 dan penggunaan komersial untuk varian 4B.",
        "文件固定到所标明的版本；安装前会检查大小和 SHA-256。BFL 页面声明 4B 版本采用 Apache-2.0 并可用于商业用途。", "फ़ाइल निर्दिष्ट संस्करण पर पिन है; इंस्टॉल करने से पहले आकार और SHA-256 जाँचे जाते हैं। BFL पृष्ठ 4B संस्करण के लिए Apache-2.0 और व्यावसायिक उपयोग बताता है।",
        "الملف مثبت على المراجعة المحددة؛ ويُتحقق من الحجم وبصمة SHA-256 قبل التثبيت. تذكر صفحة BFL ترخيص Apache-2.0 والاستخدام التجاري للنسخة 4B.",
        "ফাইলটি নির্দিষ্ট রিভিশনে স্থির; ইনস্টলের আগে আকার ও SHA-256 যাচাই করা হয়। BFL-এর পৃষ্ঠায় 4B সংস্করণের জন্য Apache-2.0 এবং বাণিজ্যিক ব্যবহারের কথা বলা হয়েছে।",
        "فائل مقررہ ریویژن پر مقفل ہے؛ انسٹال کرنے سے پہلے سائز اور SHA-256 جانچے جاتے ہیں۔ BFL صفحہ 4B قسم کے لیے Apache-2.0 اور تجارتی استعمال بتاتا ہے۔",
    ),
    "generation-qwen3-4b": (
        "The file is pinned to the stated revision and checked by SHA-256. The Comfy-Org repository states Apache-2.0; the original Qwen3 model is also Apache-2.0.",
        "El archivo está fijado a la revisión indicada y se comprueba por SHA-256. El repositorio de Comfy-Org indica Apache-2.0; el modelo Qwen3 original también usa Apache-2.0.",
        "Le fichier est fixé à la révision indiquée et vérifié par SHA-256. Le dépôt Comfy-Org indique Apache-2.0 ; le modèle Qwen3 d’origine est également sous Apache-2.0.",
        "O arquivo está fixado na revisão indicada e é verificado por SHA-256. O repositório Comfy-Org informa Apache-2.0; o modelo Qwen3 original também usa Apache-2.0.",
        "Berkas dipatok ke revisi yang ditentukan dan diperiksa dengan SHA-256. Repositori Comfy-Org menyatakan Apache-2.0; model Qwen3 asli juga menggunakan Apache-2.0.",
        "文件固定到所标明的版本，并通过 SHA-256 校验。Comfy-Org 仓库声明 Apache-2.0；原始 Qwen3 模型也采用 Apache-2.0。", "फ़ाइल निर्दिष्ट संस्करण पर पिन है और SHA-256 से जाँची जाती है। Comfy-Org रिपॉज़िटरी Apache-2.0 बताती है; मूल Qwen3 मॉडल भी Apache-2.0 है।",
        "الملف مثبت على المراجعة المحددة ويُتحقق منه ببصمة SHA-256. يذكر مستودع Comfy-Org ترخيص Apache-2.0؛ ونموذج Qwen3 الأصلي مرخص به أيضًا.",
        "ফাইলটি নির্দিষ্ট রিভিশনে স্থির এবং SHA-256 দিয়ে যাচাই করা হয়। Comfy-Org রিপোজিটরিতে Apache-2.0 বলা হয়েছে; মূল Qwen3 মডেলও Apache-2.0।",
        "فائل مقررہ ریویژن پر مقفل اور SHA-256 سے جانچی جاتی ہے۔ Comfy-Org ذخیرہ Apache-2.0 بتاتا ہے؛ اصل Qwen3 ماڈل بھی Apache-2.0 ہے۔",
    ),
    "generation-flux2-vae": (
        "The file is pinned to the stated revision and checked by SHA-256. The Comfy-Org repository states Apache-2.0; BFL's page for the reference model also states Apache-2.0.",
        "El archivo está fijado a la revisión indicada y se comprueba por SHA-256. El repositorio de Comfy-Org indica Apache-2.0; la página de BFL del modelo de referencia también indica Apache-2.0.",
        "Le fichier est fixé à la révision indiquée et vérifié par SHA-256. Le dépôt Comfy-Org indique Apache-2.0 ; la page de BFL consacrée au modèle de référence indique également Apache-2.0.",
        "O arquivo está fixado na revisão indicada e é verificado por SHA-256. O repositório Comfy-Org informa Apache-2.0; a página da BFL para o modelo de referência também informa Apache-2.0.",
        "Berkas dipatok ke revisi yang ditentukan dan diperiksa dengan SHA-256. Repositori Comfy-Org menyatakan Apache-2.0; halaman BFL untuk model acuan juga menyatakan Apache-2.0.",
        "文件固定到所标明的版本，并通过 SHA-256 校验。Comfy-Org 仓库声明 Apache-2.0；BFL 的参考模型页面也声明 Apache-2.0。", "फ़ाइल निर्दिष्ट संस्करण पर पिन है और SHA-256 से जाँची जाती है। Comfy-Org रिपॉज़िटरी Apache-2.0 बताती है; संदर्भ मॉडल का BFL पृष्ठ भी Apache-2.0 बताता है।",
        "الملف مثبت على المراجعة المحددة ويُتحقق منه ببصمة SHA-256. يذكر مستودع Comfy-Org ترخيص Apache-2.0؛ كما تذكر صفحة BFL للنموذج المرجعي الترخيص نفسه.",
        "ফাইলটি নির্দিষ্ট রিভিশনে স্থির এবং SHA-256 দিয়ে যাচাই করা হয়। Comfy-Org রিপোজিটরিতে Apache-2.0 বলা হয়েছে; রেফারেন্স মডেলের BFL পৃষ্ঠাতেও Apache-2.0 বলা হয়েছে।",
        "فائل مقررہ ریویژن پر مقفل اور SHA-256 سے جانچی جاتی ہے۔ Comfy-Org ذخیرہ Apache-2.0 بتاتا ہے؛ حوالہ ماڈل کا BFL صفحہ بھی Apache-2.0 بتاتا ہے۔",
    ),
    "generation-sd15": (
        "Before installing, read the CreativeML OpenRAIL-M: it permits commercial uses subject to its use restrictions and redistribution obligations. This component downloads only after confirmation and is checked by size and SHA-256.",
        "Antes de instalar, lee la CreativeML OpenRAIL-M: permite usos comerciales sujetos a sus restricciones de uso y obligaciones de redistribución. Este componente solo se descarga tras confirmarlo y se comprueba por tamaño y SHA-256.",
        "Avant l’installation, lisez la CreativeML OpenRAIL-M : elle autorise les usages commerciaux sous réserve de ses restrictions d’utilisation et obligations de redistribution. Ce composant n’est téléchargé qu’après confirmation et sa taille et son SHA-256 sont vérifiés.",
        "Antes de instalar, leia a CreativeML OpenRAIL-M: ela permite usos comerciais sujeitos às restrições de uso e obrigações de redistribuição. Este componente só é baixado após confirmação e é verificado por tamanho e SHA-256.",
        "Sebelum memasang, baca CreativeML OpenRAIL-M: lisensi ini mengizinkan penggunaan komersial dengan tunduk pada batasan penggunaan dan kewajiban redistribusi. Komponen hanya diunduh setelah konfirmasi serta diperiksa berdasarkan ukuran dan SHA-256.",
        "安装前请阅读 CreativeML OpenRAIL-M：它允许商业用途，但须遵守使用限制和再分发义务。该组件仅在确认后下载，并检查大小和 SHA-256。", "इंस्टॉल करने से पहले CreativeML OpenRAIL-M पढ़ें: यह उपयोग प्रतिबंधों और पुनर्वितरण दायित्वों के अधीन व्यावसायिक उपयोग की अनुमति देता है। पुष्टि के बाद ही यह घटक डाउनलोड होता है और आकार व SHA-256 से जाँचा जाता है।",
        "اقرأ CreativeML OpenRAIL-M قبل التثبيت؛ فهي تسمح بالاستخدام التجاري مع الالتزام بقيود الاستخدام ومتطلبات إعادة التوزيع. لا يُنزّل هذا المكوّن إلا بعد التأكيد، ويُتحقق من حجمه وبصمة SHA-256.",
        "ইনস্টলের আগে CreativeML OpenRAIL-M পড়ুন: ব্যবহারের সীমা ও পুনর্বিতরণের শর্ত মেনে এটি বাণিজ্যিক ব্যবহার অনুমোদন করে। নিশ্চিত করার পরেই এই উপাদান ডাউনলোড হয় এবং আকার ও SHA-256 যাচাই করা হয়।",
        "انسٹال کرنے سے پہلے CreativeML OpenRAIL-M پڑھیں: یہ استعمال کی پابندیوں اور دوبارہ تقسیم کی شرائط کے تابع تجارتی استعمال کی اجازت دیتی ہے۔ تصدیق کے بعد ہی یہ جزو ڈاؤن لوڈ ہوتا ہے اور سائز و SHA-256 جانچے جاتے ہیں۔",
    ),
    "generation-controlnet-canny": (
        "Original Canny v1.1 checkpoint, compatible with Stable Diffusion 1.5. Read CreativeML OpenRAIL-M and its use limits before confirming. Size and SHA-256 are checked.",
        "Checkpoint Canny v1.1 original, compatible con Stable Diffusion 1.5. Lee la CreativeML OpenRAIL-M y sus límites de uso antes de confirmar. Se comprueban el tamaño y SHA-256.",
        "Checkpoint Canny v1.1 d’origine, compatible avec Stable Diffusion 1.5. Lisez la CreativeML OpenRAIL-M et ses limites d’utilisation avant de confirmer. La taille et le SHA-256 sont vérifiés.",
        "Checkpoint Canny v1.1 original, compatível com Stable Diffusion 1.5. Leia a CreativeML OpenRAIL-M e seus limites de uso antes de confirmar. Tamanho e SHA-256 são verificados.",
        "Checkpoint Canny v1.1 asli, kompatibel dengan Stable Diffusion 1.5. Baca CreativeML OpenRAIL-M dan batas penggunaannya sebelum mengonfirmasi. Ukuran dan SHA-256 diperiksa.",
        "原版 Canny v1.1 检查点，兼容 Stable Diffusion 1.5。确认前请阅读 CreativeML OpenRAIL-M 及其使用限制。系统会检查大小和 SHA-256。", "मूल Canny v1.1 चेकपॉइंट, Stable Diffusion 1.5 के अनुकूल। पुष्टि से पहले CreativeML OpenRAIL-M और उसकी उपयोग सीमाएँ पढ़ें। आकार और SHA-256 जाँचे जाते हैं।",
        "نقطة تحقق Canny v1.1 الأصلية، متوافقة مع Stable Diffusion 1.5. اقرأ CreativeML OpenRAIL-M وقيود استخدامها قبل التأكيد. يُتحقق من الحجم وبصمة SHA-256.",
        "আসল Canny v1.1 চেকপয়েন্ট, Stable Diffusion 1.5-এর সঙ্গে সামঞ্জস্যপূর্ণ। নিশ্চিত করার আগে CreativeML OpenRAIL-M ও ব্যবহারের সীমা পড়ুন। আকার ও SHA-256 যাচাই করা হয়।",
        "اصل Canny v1.1 چیک پوائنٹ، Stable Diffusion 1.5 کے ساتھ مطابقت رکھتا ہے۔ تصدیق سے پہلے CreativeML OpenRAIL-M اور اس کی استعمال کی حدود پڑھیں۔ سائز اور SHA-256 جانچے جاتے ہیں۔",
    ),
    "generation-lcm-lora-sd15": (
        "Adapter for Stable Diffusion v1.5; the official page lists the model license as OpenRAIL++. Installation checks SHA-256 and limits an unsized download to 1 GiB.",
        "Adaptador para Stable Diffusion v1.5; la página oficial indica OpenRAIL++ como licencia del modelo. La instalación comprueba SHA-256 y limita a 1 GiB las descargas sin tamaño declarado.",
        "Adaptateur pour Stable Diffusion v1.5 ; la page officielle indique OpenRAIL++ comme licence du modèle. L’installation vérifie le SHA-256 et limite à 1 Gio les téléchargements sans taille annoncée.",
        "Adaptador para Stable Diffusion v1.5; a página oficial indica OpenRAIL++ como licença do modelo. A instalação verifica SHA-256 e limita a 1 GiB downloads sem tamanho informado.",
        "Adaptor untuk Stable Diffusion v1.5; halaman resmi mencantumkan OpenRAIL++ sebagai lisensi model. Instalasi memeriksa SHA-256 dan membatasi unduhan tanpa ukuran menjadi 1 GiB.",
        "适用于 Stable Diffusion v1.5 的适配器；官方页面将模型许可证标为 OpenRAIL++。安装时会校验 SHA-256，并将未声明大小的下载限制为 1 GiB。", "Stable Diffusion v1.5 का एडाप्टर; आधिकारिक पृष्ठ मॉडल लाइसेंस को OpenRAIL++ बताता है। इंस्टॉल SHA-256 जाँचता है और बिना आकार बताए गए डाउनलोड को 1 GiB तक सीमित करता है।",
        "محوّل لـ Stable Diffusion v1.5؛ تذكر الصفحة الرسمية أن ترخيص النموذج هو OpenRAIL++. يتحقق التثبيت من SHA-256 ويحد التنزيل غير محدد الحجم إلى 1 GiB.",
        "Stable Diffusion v1.5-এর অ্যাডাপ্টার; অফিসিয়াল পৃষ্ঠায় মডেলের লাইসেন্স OpenRAIL++ বলা হয়েছে। ইনস্টলেশনে SHA-256 যাচাই হয় এবং আকার-অনির্দিষ্ট ডাউনলোড ১ GiB-এ সীমিত থাকে।",
        "Stable Diffusion v1.5 کے لیے اڈاپٹر؛ سرکاری صفحہ ماڈل کا لائسنس OpenRAIL++ بتاتا ہے۔ انسٹالیشن SHA-256 جانچتی ہے اور غیر متعین سائز کے ڈاؤن لوڈ کو 1 GiB تک محدود کرتی ہے۔",
    ),
    "generation-engine-vulkan": (
        "Windows x64 Vulkan archive pinned to release master-1171-f93d45b and checked by SHA-256. The upstream build includes notices for stable-diffusion.cpp, ggml, libwebm, and libwebp; a Vulkan driver must already be installed on the PC.",
        "Archivo Vulkan para Windows x64 fijado a la versión master-1171-f93d45b y comprobado por SHA-256. La compilación upstream incluye avisos de stable-diffusion.cpp, ggml, libwebm y libwebp; el PC debe tener ya un controlador Vulkan.",
        "Archive Vulkan Windows x64 fixé à la version master-1171-f93d45b et vérifié par SHA-256. La compilation amont inclut les avis de stable-diffusion.cpp, ggml, libwebm et libwebp ; un pilote Vulkan doit déjà être installé sur le PC.",
        "Arquivo Vulkan para Windows x64 fixado na release master-1171-f93d45b e verificado por SHA-256. A build upstream inclui avisos de stable-diffusion.cpp, ggml, libwebm e libwebp; o PC já precisa ter um driver Vulkan.",
        "Arsip Vulkan Windows x64 dipatok ke rilis master-1171-f93d45b dan diperiksa dengan SHA-256. Build upstream menyertakan pemberitahuan stable-diffusion.cpp, ggml, libwebm, dan libwebp; PC harus sudah memiliki driver Vulkan.",
        "Windows x64 Vulkan 压缩包固定到 master-1171-f93d45b 发布版，并通过 SHA-256 校验。上游构建包含 stable-diffusion.cpp、ggml、libwebm 和 libwebp 的声明；电脑必须已安装 Vulkan 驱动。", "Windows x64 Vulkan संग्रह master-1171-f93d45b रिलीज़ पर पिन और SHA-256 से जाँचा जाता है। upstream build में stable-diffusion.cpp, ggml, libwebm और libwebp के नोटिस हैं; PC पर Vulkan ड्राइवर पहले से होना चाहिए।",
        "أرشيف Vulkan لـ Windows x64 مثبت على الإصدار master-1171-f93d45b ويُتحقق منه ببصمة SHA-256. يتضمن البناء upstream إشعارات stable-diffusion.cpp وggml وlibwebm وlibwebp؛ ويجب أن يكون برنامج تشغيل Vulkan مثبتًا مسبقًا على الحاسوب.",
        "Windows x64 Vulkan আর্কাইভ master-1171-f93d45b রিলিজে স্থির এবং SHA-256 দিয়ে যাচাই করা হয়। upstream build-এ stable-diffusion.cpp, ggml, libwebm ও libwebp-এর নোটিস আছে; PC-তে আগে থেকেই Vulkan ড্রাইভার থাকতে হবে।",
        "Windows x64 Vulkan آرکائیو master-1171-f93d45b ریلیز پر مقفل اور SHA-256 سے جانچا جاتا ہے۔ upstream build میں stable-diffusion.cpp، ggml، libwebm اور libwebp کے نوٹس شامل ہیں؛ PC پر Vulkan ڈرائیور پہلے سے نصب ہونا چاہیے۔",
    ),
    "ffmpeg-lgpl": (
        "The archive is pinned and checked by SHA-256. The LGPL variant omits GPL-only libraries; the binary is not included in the repository or installer and is downloaded only on request. FFmpeg remains an external component with its own license.",
        "El archivo está fijado y se comprueba por SHA-256. La variante LGPL omite las bibliotecas exclusivas de GPL; el binario no se incluye en el repositorio ni en el instalador y solo se descarga a petición. FFmpeg sigue siendo un componente externo con licencia propia.",
        "L’archive est fixée et vérifiée par SHA-256. La variante LGPL omet les bibliothèques réservées à la GPL ; le binaire n’est inclus ni dans le dépôt ni dans l’installeur et n’est téléchargé qu’à la demande. FFmpeg reste un composant externe soumis à sa propre licence.",
        "O arquivo está fixado e é verificado por SHA-256. A variante LGPL omite bibliotecas exclusivas da GPL; o binário não vem no repositório nem no instalador e só é baixado quando solicitado. O FFmpeg continua sendo um componente externo com licença própria.",
        "Arsip dipatok dan diperiksa dengan SHA-256. Varian LGPL tidak menyertakan pustaka khusus GPL; binari tidak disertakan dalam repositori atau installer dan hanya diunduh jika diminta. FFmpeg tetap merupakan komponen eksternal dengan lisensinya sendiri.",
        "压缩包固定版本并通过 SHA-256 校验。LGPL 版本不含仅限 GPL 的库；二进制文件不放入仓库或安装程序，只按需下载。FFmpeg 仍是具有自身许可证的外部组件。", "संग्रह पिन किया गया है और SHA-256 से जाँचा जाता है। LGPL संस्करण केवल-GPL लाइब्रेरी छोड़ता है; बाइनरी रिपॉज़िटरी या इंस्टॉलर में नहीं है और केवल अनुरोध पर डाउनलोड होती है। FFmpeg अपने लाइसेंस वाला बाहरी घटक है।",
        "الأرشيف مثبت ويُتحقق منه ببصمة SHA-256. لا تتضمن نسخة LGPL المكتبات المقتصرة على GPL؛ ولا يُضمّن الملف التنفيذي في المستودع أو المثبّت، بل يُنزّل عند الطلب فقط. يظل FFmpeg مكوّنًا خارجيًا بترخيصه الخاص.",
        "আর্কাইভটি স্থির এবং SHA-256 দিয়ে যাচাই করা হয়। LGPL সংস্করণে শুধু-GPL লাইব্রেরি নেই; বাইনারি রিপোজিটরি বা ইনস্টলারে থাকে না, কেবল অনুরোধে ডাউনলোড হয়। FFmpeg নিজস্ব লাইসেন্সসহ বহিরাগত উপাদান।",
        "آرکائیو مقفل ہے اور SHA-256 سے جانچا جاتا ہے۔ LGPL قسم میں صرف-GPL لائبریریاں شامل نہیں؛ بائنری ذخیرے یا انسٹالر میں نہیں ہوتی اور صرف درخواست پر ڈاؤن لوڈ ہوتی ہے۔ FFmpeg اپنے لائسنس والا بیرونی جزو ہے۔",
    ),
}

for _component_id, _translations in _COMPONENT_USE_NOTE_TRANSLATIONS.items():
    _source_note = _EXTERNAL_COMPONENTS[_component_id].use_note
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad component-note localization row: {_component_id}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _CORE.setdefault(_locale, {})[_source_note] = _translated

# Labels assembled in auxiliary panels, docking menus, canvas overlays and
# model descriptions. Keep these exact sources in one catalog so the Tk
# wrapper can also refresh them after an in-app language change.
_MORE_UI_TRANSLATIONS = {
    "Trascina per spostare il bordo della selezione; i pixel dell’immagine restano fermi.": (
        "Drag to move the selection border; image pixels stay in place.",
        "Arrastra para mover el borde de la selección; los píxeles de la imagen permanecen en su sitio.",
        "Faites glisser pour déplacer le contour de la sélection ; les pixels de l’image restent en place.",
        "Arraste para mover o contorno da seleção; os pixels da imagem permanecem no lugar.",
        "Seret untuk memindahkan batas seleksi; piksel gambar tetap di tempat.",
        "拖动以移动选区边界；图像像素保持原位。",
        "चयन की सीमा खिसकाने के लिए खींचें; छवि के पिक्सेल अपनी जगह रहेंगे।",
        "اسحب لتحريك حد التحديد؛ ستبقى بكسلات الصورة في مكانها.",
        "নির্বাচনের সীমানা সরাতে টানুন; ছবির পিক্সেল একই জায়গায় থাকবে।",
        "انتخاب کی حد کو منتقل کرنے کے لیے کھینچیں؛ تصویر کے پکسل اپنی جگہ رہیں گے۔"),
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

_DYNAMIC_LABEL_TRANSLATIONS = {
    "{0} · Trascina per riordinare": (
        "{0} · Drag to reorder", "{0} · Arrastra para reordenar", "{0} · Faites glisser pour réorganiser",
        "{0} · Arraste para reordenar", "{0} · Seret untuk mengurutkan", "{0} · 拖动以重新排序",
        "{0} · क्रम बदलने के लिए खींचें", "{0} · اسحب لإعادة الترتيب", "{0} · টেনে ক্রম বদলান", "{0} · ترتیب کے لیے کھینچیں"),
    "{0}  ·  data non disponibile": (
        "{0}  ·  date unavailable", "{0}  ·  fecha no disponible", "{0}  ·  date indisponible",
        "{0}  ·  data indisponível", "{0}  ·  tanggal tidak tersedia", "{0}  ·  日期不可用",
        "{0}  ·  तारीख उपलब्ध नहीं", "{0}  ·  التاريخ غير متاح", "{0}  ·  তারিখ পাওয়া যায়নি",
        "{0}  ·  تاریخ دستیاب نہیں"),
    "Colore di primo piano campionato: {0}": (
        "Foreground color sampled: {0}", "Color frontal muestreado: {0}", "Couleur de premier plan échantillonnée : {0}",
        "Cor do primeiro plano amostrada: {0}", "Warna latar depan diambil: {0}", "已取样前景色：{0}",
        "अग्रभूमि रंग का नमूना लिया गया: {0}", "تم أخذ عينة من لون المقدمة: {0}",
        "অগ্রভাগের রঙের নমুনা নেওয়া হয়েছে: {0}", "پیش منظر کے رنگ کا نمونہ لیا گیا: {0}"),
    "Colore di sfondo campionato: {0}": (
        "Background color sampled: {0}", "Color de fondo muestreado: {0}", "Couleur d’arrière-plan échantillonnée : {0}",
        "Cor do fundo amostrada: {0}", "Warna latar belakang diambil: {0}", "已取样背景色：{0}",
        "पृष्ठभूमि रंग का नमूना लिया गया: {0}", "تم أخذ عينة من لون الخلفية: {0}",
        "পটভূমির রঙের নমুনা নেওয়া হয়েছে: {0}", "پس منظر کے رنگ کا نمونہ لیا گیا: {0}"),
    "Frame {0}": (
        "Frame {0}", "Fotograma {0}", "Image {0}", "Quadro {0}", "Frame {0}", "帧 {0}",
        "फ़्रेम {0}", "الإطار {0}", "ফ্রেম {0}", "فریم {0}"),
    "Frame {0}/{1} • elaborato": (
        "Frame {0}/{1} • processed", "Fotograma {0}/{1} • procesado", "Image {0}/{1} • traitée",
        "Quadro {0}/{1} • processado", "Frame {0}/{1} • diproses", "帧 {0}/{1} • 已处理",
        "फ़्रेम {0}/{1} • संसाधित", "الإطار {0}/{1} • تمت معالجته", "ফ্রেম {0}/{1} • প্রক্রিয়াজাত",
        "فریم {0}/{1} • پراسیس شدہ"),
    "Frame {0}/{1} • originale": (
        "Frame {0}/{1} • original", "Fotograma {0}/{1} • original", "Image {0}/{1} • originale",
        "Quadro {0}/{1} • original", "Frame {0}/{1} • asli", "帧 {0}/{1} • 原始",
        "फ़्रेम {0}/{1} • मूल", "الإطار {0}/{1} • أصلي", "ফ্রেম {0}/{1} • মূল",
        "فریم {0}/{1} • اصل"),
    "Frame {0}: elaborazione interrotta.": (
        "Frame {0}: processing stopped.", "Fotograma {0}: procesamiento interrumpido.",
        "Image {0} : traitement interrompu.", "Quadro {0}: processamento interrompido.",
        "Frame {0}: pemrosesan dihentikan.", "帧 {0}：处理已中断。", "फ़्रेम {0}: संसाधन रोक दिया गया।",
        "الإطار {0}: توقفت المعالجة.", "ফ্রেম {0}: প্রক্রিয়াকরণ থেমে গেছে।", "فریم {0}: پراسیسنگ رک گئی۔"),
    "Automazione completata solo sul frame {0}.": (
        "Automation completed on frame {0} only.", "Automatización completada solo en el fotograma {0}.",
        "Automatisation terminée uniquement sur l’image {0}.", "Automação concluída somente no quadro {0}.",
        "Otomatisasi hanya selesai pada frame {0}.", "仅完成了帧 {0} 的自动处理。", "स्वचालन केवल फ़्रेम {0} पर पूरा हुआ।",
        "اكتملت الأتمتة على الإطار {0} فقط.", "শুধু ফ্রেম {0}-এ স্বয়ংক্রিয় কাজ শেষ হয়েছে।",
        "خودکاری صرف فریم {0} پر مکمل ہوئی۔"),
}
for _template, _translations in _DYNAMIC_LABEL_TRANSLATIONS.items():
    if len(_translations) != len(_LOCALE_ORDER):
        raise ValueError(f"Bad dynamic localization row: {_template}")
    for _locale, _translated in zip(_LOCALE_ORDER, _translations):
        _DYNAMIC_CATALOG.setdefault(_locale, {})[_template] = _translated

# The weighted-selection legend has a numeric interval plus a known palette
# name. Keep the range and localize only the source color word.
for _color_name in ("Giallo", "Verde", "Rosso", "Blu", "Arancione", "Viola", "Rosa", "Celeste", "Marrone", "Grigio"):
    _source_template = f"{{0}}–{{1}}% {_color_name}"
    for _locale, _translated_color in zip(_LOCALE_ORDER, _PAINT_COLOR_TRANSLATIONS[_color_name]):
        _DYNAMIC_CATALOG.setdefault(_locale, {})[_source_template] = f"{{0}}–{{1}}% {_translated_color}"

_UNDO_LABELS = {
    "en": "Undo", "es": "Deshacer", "fr": "Annuler", "pt-BR": "Desfazer",
    "id": "Urungkan", "zh-CN": "撤销", "hi": "पूर्ववत करें", "ar": "تراجع",
    "bn": "পূর্বাবস্থায় ফেরান", "ur": "واپس کریں",
}
for _locale, _label in _UNDO_LABELS.items():
    _CORE.setdefault(_locale, {})["__undo_action__"] = _label

_DYNAMIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = []
for _template in sorted(_DYNAMIC_CATALOG.get("en", {}), key=len, reverse=True):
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
    swatch = re.fullmatch(r"(.+?) · (#[0-9A-Fa-f]{6})", value)
    if swatch and swatch.group(1) in _PAINT_COLOR_TRANSLATIONS:
        return f"{tr(swatch.group(1))} · {swatch.group(2)}"
    locale_catalog = _DYNAMIC_CATALOG.get(_language, {})
    for template, pattern in _DYNAMIC_PATTERNS:
        match = pattern.fullmatch(value)
        translated_template = locale_catalog.get(template)
        if match and translated_template:
            try:
                values = list(match.groups())
                if template == "FINESTRA · {0}":
                    values[0] = tr(values[0]).upper()
                elif template == "{0} · Trascina per riordinare":
                    values[0] = tr(values[0])
                return translated_template.format(*values)
            except (IndexError, KeyError, ValueError):
                return translated_template
    return value


def panel_tab_context_menu_labels(
    target_group: str, *, include_before: bool = True, include_after: bool = True
) -> tuple[str, ...]:
    """Return the visible labels for a panel-tab context menu in the active locale."""
    source_labels = ["Chiudi", "Stacca pannello", f"Sposta nel gruppo {target_group}"]
    if include_before:
        source_labels.append("Sposta scheda prima")
    if include_after:
        source_labels.append("Sposta scheda dopo")
    return tuple(tr(label) for label in source_labels)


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


def set_window_title(window: Any, source_title: str) -> None:
    """Set and track the title of a Tk window, including wm-managed Frames."""
    _window_titles[window] = source_title
    title_method = getattr(window, "title", None)
    if callable(title_method):
        title_method(source_title)
        return
    window.tk.call("wm", "title", window._w, tr(source_title))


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
                    if "anchor" in self.keys():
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
                title_method = getattr(window, "title", None)
                if callable(title_method):
                    title_method(source)
                else:
                    window.tk.call("wm", "title", window._w, tr(source))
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
