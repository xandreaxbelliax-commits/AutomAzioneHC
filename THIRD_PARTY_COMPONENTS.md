# Inventario componenti e licenze di terze parti

Stato dell’audit: **preliminare, 2 dicembre 2026**. Questo documento fotografa il codice presente in AutomAzioneHC-Release e i file che risultano disponibili nell’ambiente locale; non autorizza da solo la redistribuzione. Prima di pubblicare installer o pesi, verificare nuovamente le licenze sui file/versioni effettivamente inclusi e allegare gli avvisi richiesti.

Legenda: **utilizzabile con avvisi** = licenza identificata, restano da preparare gli avvisi; **scaricabile con consenso** = non redistribuire, lasciare che l’utente lo ottenga dalla fonte e accetti le condizioni; **bloccato** = provenienza/licenza o confezionamento non sufficientemente verificati.

## Rilievi che bloccano un pacchetto riproducibile

- **Risolto in questa variante:** launcher, pesi di scontorno/ingrandimento, cache, preset e configurazioni non usano più per default le cartelle della copia sorella o il percorso `E:/ScontornoStudio-AI`; la configurazione viene migrata una volta nell'area dati per utente. Restano da verificare la migrazione su un profilo Windows pulito e i percorsi effettivi dopo l'installazione.
- requirements-lock.txt non è un lock completo: mancano dipendenze dirette dichiarate, fra cui imageio-ffmpeg, OpenCV, PyPatchMatch, spandrel, torch e torchvision, e parte dei rispettivi requisiti transitivi. Il lock non descrive neppure l’indice CPU/GPU usato per PyTorch. Non è sufficiente per ricreare l’ambiente dell’app su un altro PC.
- La variante non è ancora autosufficiente: `Avvia.cmd` cerca l'ambiente isolato `.venv` dentro la cartella release, che al momento non è incluso; inoltre `requirements-lock.txt` non consente una ricreazione riproducibile. Servono un runtime di release verificato e un ambiente isolato.
- Il motore InSPyReNet scarica ancora il modello al primo uso. Questo va sostituito con una procedura esplicita dal gestore componenti prima della release, per evitare download impliciti e mostrare licenza, avanzamento ed esito.
- Il generatore e la modifica guidata accettano percorsi configurabili e l'area dati utente, ma il rilevamento, l'installazione e la verifica dei motori/modelli non sono ancora gestiti da un catalogo in-app.
- Nell’ambiente sorgente è presente imageio-ffmpeg 0.6.0, il cui eseguibile Windows FFmpeg riporta --enable-gpl e --enable-version3. Il wrapper Python è BSD-2-Clause, ma quel binario FFmpeg è GPL: non inserirlo nell’installer senza scegliere una build compatibile e soddisfare gli obblighi della licenza (incluse le sorgenti corrispondenti e gli avvisi richiesti), oppure sostituirlo con una build LGPL adeguatamente verificata.
- La licenza MIT corrente limita esplicitamente il proprio ambito a app.py, engine.py e documentazione/launcher originali. Va risolto l’ambito del codice completo prima di dichiarare che l’intero repository è MIT.
- Gli asset in esempio/ sono esempi del progetto rembg, ma i diritti di redistribuzione delle immagini non sono stati accertati. La cartella è esclusa dal versionamento finché l’origine e la licenza di ciascuna immagine non sono registrate.
- I binari legacy Scontorno*.dll, Refresh-Thumbnail.exe e scontorno.ico in shell_preview/ non vanno pubblicati nella variante. Non coincidono con il marchio AutomAzioneHC e provenienza/licenza/build non sono state ricostruite. Il componente ArcThumb ha un avviso locale MIT/Apache, ma va verificato il contenuto effettivo del pacchetto e la sua integrazione prima di inserirlo nell’installer.

## Runtime e librerie Python

Le versioni della colonna “presente” provengono dai metadati dell’ambiente condiviso di sviluppo; non attestano un ambiente pulito della release. Le specifiche attuali sono in requirements.txt e il lock deve essere rigenerato dopo aver fissato Python e le varianti Windows.

| Componente | Uso | Versione / licenza individuata | Esito per la release |
|---|---|---|---|
| CPython + Tcl/Tk | Runtime desktop, GUI e script | Python 3.12 x64 è il requisito scritto nella guida; licenza PSF, Tcl/Tk con rispettive licenze | **Utilizzabile con avvisi** se l’installer usa il redistributable ufficiale e include avvisi e licenze di Tcl/Tk. Verificare che l’installazione contenga Tcl/Tk funzionanti. [Licenze CPython](https://docs.python.org/3/license.html) |
| Pillow | Lettura/scrittura immagini e conversioni | 12.3.0, MIT-CMU | **Utilizzabile con avvisi**. [Sorgente e licenza](https://github.com/python-pillow/Pillow/blob/main/LICENSE) |
| rembg | API locale di rimozione sfondo e gestione dei modelli | 2.0.85, MIT | **Utilizzabile con avvisi**; la licenza del codice non sostituisce quella dei singoli pesi. [Repository/licenza](https://github.com/danielgatis/rembg) |
| ONNX Runtime | Inferenza ONNX (BiRefNet/InSPyReNet e altri) | 1.30.0 nel lock, MIT | **Utilizzabile con avvisi**. Distribuire i file di licenza inclusi nel pacchetto Windows scelto. [Licenza](https://github.com/microsoft/onnxruntime/blob/main/LICENSE) |
| OpenCV headless | Elaborazione immagini e funzioni native | requisito >=4.10; ambiente locale 5.0.0.93, Apache-2.0 | **Utilizzabile con avvisi**, ma fissare una versione Windows compatibile prima del lock. [Licenza ufficiale](https://github.com/opencv/opencv/blob/5.x/LICENSE) |
| NumPy, SciPy, scikit-image, Numba, llvmlite | Calcoli e operazioni raster | NumPy 2.5.3, SciPy 1.18.1, scikit-image 0.26.0, Numba 0.68.0, llvmlite 0.50.0 nel lock; licenze permissive/BSD e componenti nativi con avvisi propri | **Utilizzabili con avvisi**; includere le licenze e le notices delle ruote Windows, comprese le librerie native/OpenBLAS quando presenti. [NumPy](https://github.com/numpy/numpy/blob/main/LICENSE.txt) · [SciPy](https://github.com/scipy/scipy/blob/main/LICENSE.txt) · [Numba](https://github.com/numba/numba/blob/main/LICENSE) |
| tkinterdnd2 e tkdnd | Drag and drop nativo Tk | requisito 0.4.3; wrapper con file MIT; include l’estensione nativa tkdnd, con licenza separata | **Utilizzabile con avvisi**, dopo aver fissato la ruota esatta e incluso entrambe le licenze. [Wrapper](https://github.com/pmgagne/tkinterdnd2) · [licenza tkdnd](https://github.com/petasis/tkdnd/blob/master/license.terms) |
| imageio-ffmpeg / FFmpeg | Lettura/esportazione video | imageio-ffmpeg 0.6.0, wrapper BSD-2-Clause; eseguibile locale FFmpeg con GPL abilitata | Wrapper **utilizzabile con avvisi**; l’eseguibile corrente è **bloccato per il bundling finché non viene risolta la GPL**. [Wrapper](https://github.com/imageio/imageio-ffmpeg) · [licenza/build FFmpeg](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md) |
| PyPatchMatch | Riempimento/inpainting PatchMatch | 2.1.1, metadati PyPI MIT; progetto pubblicato dal maintainer mauwii | **Utilizzabile con avvisi** dopo aver fissato la ruota Windows, il commit sorgente e le licenze dei componenti nativi. [Release PyPI](https://pypi.org/project/PyPatchMatch/2.1.1/) · [progetto upstream](https://github.com/mauwii/PyPatchMatch) |
| Spandrel | Caricamento architetture di modelli di upscaling | 0.4.2, MIT | **Utilizzabile con avvisi**. [Licenza](https://github.com/chaiNNer-org/spandrel/blob/main/LICENSE) |
| PyTorch / torchvision | Upscaler SPAN/HAT/DAT/ATD e supporto GPU opzionale | requisiti non fissati (torch>=2.6, torchvision>=0.21); l’ambiente condiviso contiene build CPU 2.14.1+cpu / 0.29.1+cpu | **Utilizzabili con avvisi**, ma occorre fissare la coppia Windows CPU o CUDA e includere le notices delle librerie native. Lo script GPU è opzionale e non deve installare pacchetti all’avvio. [PyTorch](https://github.com/pytorch/pytorch) · [torchvision](https://github.com/pytorch/vision) |
| requests, pooch, jsonschema, PyMatting e altre dipendenze transitive | Download modelli, validazione e matting | Presenti nel lock; licenze dei pacchetti e componenti nativi da riportare nel notice bundle | **Utilizzabili con avvisi** dopo generazione SBOM e raccolta automatica delle licenze dalle ruote effettivamente distribuite. |

## Riconoscimento e scontorno: pesi separati dal codice

| Modello / artefatto | Fonte e licenza rilevata | Regola di distribuzione |
|---|---|---|
| InSPyReNet ONNX base | Conversione [yashmishra12/inspyrenet-onnx](https://github.com/yashmishra12/inspyrenet-onnx), pesi base dichiarati invariati rispetto al checkpoint transparent-background; MIT dichiarata nel progetto. La guida locale registra SHA-256 31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016. | Candidato a download on-demand dalla fonte fissata, con hash e avviso MIT incorporato. Non includere nel setup iniziale senza ulteriore controllo del file e delle notices del checkpoint sorgente. [Progetto originale](https://github.com/plemeri/InSPyReNet) |
| BiRefNet Lite dinamico ONNX | [senty-au/BiRefNet_lite-ONNX-dynamic](https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic), scheda MIT e pesi dichiarati come esportazione dei pesi BiRefNet Lite; hash locale documentato nella guida 1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391. | Candidato a download on-demand con revisione/hash fissati e licenze originali incluse. Non fare promesse generali sui diritti delle immagini in input/output. [BiRefNet upstream](https://github.com/ZhengPeng7/BiRefNet) |
| Silueta, IS-Net, BiRefNet General/Lite/Portrait gestiti da rembg | I pesi hanno licenze distinte dal pacchetto rembg; il codice li scarica dal provider rembg a seconda della scelta. Il singolo checkpoint e la revisione non sono ancora congelati nell’installer. | **Non distribuire né scaricare in silenzio**. Prima di esporre Installa per ogni modello, fissare URL/revisione/hash/licenza e mostrare le condizioni pertinenti. La licenza MIT di rembg non copre ogni peso. [Catalogo rembg](https://github.com/danielgatis/rembg) |
| BRIA RMBG-2.0 | CC BY-NC 4.0, uso commerciale soggetto a licenza separata | Escluso dalla variante pubblica e dai download dell’app. [Fonte/licenza](https://github.com/Bria-AI/RMBG-2.0) |

## Ingrandimento: motori e pesi

Il codice seleziona Real-ESRGAN, Real-CUGAN e modelli caricati tramite Spandrel. I pesi individuati nel computer di sviluppo sono esterni alla cartella release; non vanno committati o inseriti nell’installer finché non è stata completata la verifica file per file.

| Elemento | Licenza / provenienza rilevata | Esito |
|---|---|---|
| Real-ESRGAN source | Repository upstream BSD-3-Clause; la build NCNN Vulkan dichiara MIT. | Licenze del codice identificate, ma ciò **non chiarisce da solo i diritti dei checkpoint**. [Source](https://github.com/xinntao/Real-ESRGAN) · [NCNN Vulkan](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) |
| Pesi Real-ESRGAN x4plus/anime | Le questioni pubbliche degli autori sui diritti commerciali dei pesi restano senza chiarimento sufficiente per questo audit. | **Non includere né proporre download in-app** finché non c’è una licenza esplicita per i pesi esatti. [Issue upstream](https://github.com/xinntao/Real-ESRGAN/issues/1015) |
| Real-CUGAN NCNN Vulkan | Codice del progetto MIT; pesi inclusi nei pacchetti upstream ma da fissare per versione/hash e relativo avviso. | Candidato a download ufficiale dopo verifica degli archivi/versione e licenza dei singoli pesi. [Repository e release](https://github.com/nihui/realcugan-ncnn-vulkan) |
| SPAN HFA2k, LexicaDAT2, RealWebPhoto ATD | Modelli specifici di Phhofm con licenza CC BY 4.0 nelle rispettive pagine. | Scaricare solo da quelle release; conservare attribuzione, collegamento, versione e indicazione delle modifiche. [SPAN HFA2k](https://github.com/Phhofm/models/releases/tag/2xHFA2kSPAN) · [LexicaDAT2](https://github.com/Phhofm/models/releases/tag/4xLexicaDAT2_otf) · [ATD RealWebPhoto](https://github.com/Phhofm/models/releases/tag/4xRealWebPhoto_v3_atd) |
| RealPLKSR HFA2k | La release usa l’etichetta non standard CC-BY-0.4; non è una licenza SPDX chiara. | **Bloccato**: non includere e non automatizzare il download finché l’autore non chiarisce per iscritto la licenza. [Release](https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample) |
| SPAN Nomos8k, HAT-S, Real-HAT Sharper e DAT | Il codice contiene nomi di checkpoint, ma non è stata chiusa la corrispondenza tra ogni file locale e repository/versione/licenza del peso. HAT ha licenza Apache-2.0 per il repository, che non prova da sola i diritti di ciascun peso terzo. | **Non bundlare** fino alla tracciatura esatta di checkpoint, autore, hash e licenza. [HAT](https://github.com/XPixelGroup/HAT) · [SPAN](https://github.com/hongyuanyu/SPAN) |
| ESRGAN/RealCUGAN executables | Binari Windows presenti nella cartella modelli condivisa, non nella variante. | Non includere prima di registrare checksum, versione, sorgente di build, licenze native e file di notice. |

## Generazione e modifica guidata con IA

Queste funzioni sono presenti nel codice della variante e nella guida: generatore locale e modifica strutturale sono raggiungibili dal menu Immagine. I file dei motori/modelli non risultano installati nella cartella release; i percorsi ora sono configurabili o collocati nell'area dati utente, ma manca ancora il gestore in-app per rilevarli e installarli esplicitamente. Non sono quindi funzioni “pronte all’uso” in una distribuzione pulita.

| Profilo/componente | Condizioni rilevate | Esito release |
|---|---|---|
| stable-diffusion.cpp | Codice MIT. | Il codice può essere acquisito/compilato con gli avvisi MIT. [Repository/licenza](https://github.com/leejet/stable-diffusion.cpp/blob/master/LICENSE) |
| FLUX.2 Klein 4B | Model card/licenza Apache-2.0 e uso commerciale dichiarato dal titolare per il modello indicato; file e hash non presenti nella variante. | Candidato a download esplicito dall’utente dalla fonte ufficiale, dopo aver verificato file esatto, componenti encoder/VAE e relative licenze. [Model card ufficiale](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) |
| FLUX 3 Image Klein | FLUX Kommunity License v1.0: non-commerciale e generazione di output commerciali solo per “Qualifying Users” con ricavi annualizzati lordi con affiliate inferiori a 5 milioni USD; valgono ulteriori restrizioni. Encoder Qwen3-VL indicato Apache-2.0. | Non trattare come uso commerciale senza limiti. Solo download manuale/consapevole, con schermata della licenza completa e attribuzione richiesta. [Model card/licenza](https://huggingface.co/black-forest-labs/flux-3-image-klein) |
| Qwen-Image 2.1 | Qwen Research License Agreement; la sezione 2 concede uso non commerciale e richiede una licenza separata per uso commerciale. | Non preinstallare o scaricare automaticamente. Se mantenuto come opzione, disabilitarlo per uso commerciale salvo licenza appropriata e mostrare le condizioni prima di scaricarlo. [Licenza ufficiale](https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) |
| Stable Diffusion 1.5, ControlNet v1.1, LCM LoRA | Il codice backend prevede questi file ma non sono presenti nella cartella release; non sono stati fissati repository, revisioni, hash e licenza di ciascun file esatto. | **Non includere né installare in-app** finché non si completa la verifica di ogni checkpoint e dei termini d’uso. |
| FLUX.3 profilato dal codice | La scheda ufficiale individuata è FLUX 3 Image Klein e usa FLUX Kommunity License; non va confusa con FLUX.2 Klein Apache-2.0. | Far vedere in UI la licenza specifica del profilo scelto, non una nota comune per tutti i modelli. |

## Anteprime Esplora file e file di esempio

- ArcThumb è presente come DLL x64 accompagnata localmente da NOTICE.md e testi MIT/Apache-2.0. Prima di redistribuirla verificare che la DLL e gli avvisi corrispondano al componente upstream indicato e usare l’installer ufficiale o una build verificata.
- I restanti binari ScontornoFileIcon.dll, ScontornoIcons.dll, ScontornoThumbnail*.dll, Refresh-Thumbnail.exe e scontorno.ico sono esclusi dal repository release fino a ricostruzione e audit. Non sono sufficienti i soli sorgenti vicini per dimostrare la provenienza del binario già presente.
- Le immagini in esempio/ e il progetto test .scontorno sono esclusi da Git per ora. Reintrodurli solo dopo aver verificato titolarità, licenza, contenuto e consenso alla pubblicazione.

## Donazioni e attribuzioni

Non aggiungere link di donazione inventati o generici. Per ogni motore/modello installabile, registrare il link di sostegno solo se compare su una pagina ufficiale dell’autore o del progetto. Al momento le pagine di licenza/fonte sopra sono verificate, ma la destinazione ufficiale di donazione va controllata e registrata singolarmente durante l’integrazione dell’installer. Il sostegno ad AutomAzioneHC deve restare distinto dal sostegno agli autori di modelli esterni.

## Prossime verifiche necessarie

1. Confrontare la variante, sorgente per sorgente, con la copia outputs/ScontornoStudio-Photoshop, escludendo .venv, cache, modelli e configurazioni personali; registrare differenze e funzioni che non sono presenti o visibili.
2. Ricostruire un lock Windows pulito e riproducibile (CPU base; pacchetto GPU opzionale separato) e produrre notices/SBOM dai wheel effettivi.
3. Rimuovere dipendenze dai percorsi fratelli/E: e spostare configurazione, cataloghi, cache e modelli nei percorsi utente/versione release.
4. Verificare provenienza e redistribuzione di ogni peso, FFmpeg e anteprima shell prima di decidere l’inclusione.
5. Rendere ogni download esplicito, con fonte, versione, licenza, hash, progresso e possibilità di riprovare/annullare.
