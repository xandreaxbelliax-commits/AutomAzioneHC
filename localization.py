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

_language = DEFAULT_LANGUAGE
_initialized = False
_widget_labels: weakref.WeakKeyDictionary[Any, str] = weakref.WeakKeyDictionary()
_label_variables: dict[str, tuple[Any, Any, Any]] = {}
_menu_labels: weakref.WeakKeyDictionary[Any, dict[int, str]] = weakref.WeakKeyDictionary()
_menu_titles: weakref.WeakKeyDictionary[Any, str] = weakref.WeakKeyDictionary()
_notebook_labels: weakref.WeakKeyDictionary[Any, dict[Any, str]] = weakref.WeakKeyDictionary()
_widget_layout: weakref.WeakKeyDictionary[Any, tuple[Any, Any]] = weakref.WeakKeyDictionary()
_applying = False


def language_code(value: Any) -> str:
    candidate = str(value or DEFAULT_LANGUAGE)
    return candidate if candidate in dict(LANGUAGES) else DEFAULT_LANGUAGE


def language_name(code: str) -> str:
    return dict(LANGUAGES).get(language_code(code), "Italiano")


def is_rtl(code: str | None = None) -> bool:
    return language_code(code or _language) in RTL_LANGUAGES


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

    original_title = tk.Wm.title
    def title(window: Any, string: Any = None) -> Any:
        if string is None:
            return original_title(window)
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
    return _language
