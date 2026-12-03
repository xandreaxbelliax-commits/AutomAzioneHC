"""Pinned, explicitly installed model files used by AutomAzioneHC-Release."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
from pathlib import PurePosixPath
import shutil
import stat
import tempfile
import threading
from typing import Callable
from urllib.request import urlopen
import zipfile

from app_paths import model_dir


ProgressCallback = Callable[[int, int], None]
MAX_UNSIZED_DOWNLOAD = 1024 * 1024 * 1024


@dataclass(frozen=True)
class ComponentSpec:
    id: str
    name: str
    description: str
    url: str
    sha256: str
    relative_path: Path
    expected_size: int | None
    size_label: str
    author: str
    license_name: str
    attribution: str
    source_url: str
    license_url: str
    donation_url: str | None = None
    clarification_url: str | None = None
    use_note: str = ""
    category: str = "Scontorno"
    archive: bool = False
    required_files: tuple[str, ...] = ()


COMPONENTS: dict[str, ComponentSpec] = {
    "inspyrenet": ComponentSpec(
        id="inspyrenet",
        name="InSPyReNet · scontorno 1024 px",
        description="Modello di riconoscimento del soggetto usato dal comando Riconosci soggetto.",
        url="https://github.com/yashmishra12/inspyrenet-onnx/releases/download/v1.0.0/inspyrenet_base.onnx",
        sha256="31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016",
        relative_path=Path("inspyrenet") / "inspyrenet_base.onnx",
        expected_size=395_399_874,
        size_label="circa 377 MiB",
        author="InSPyReNet: Taehun Kim; conversione ONNX: Yash Mishra",
        license_name="MIT",
        attribution="InSPyReNet, Taehun Kim (MIT); ONNX export by Yash Mishra (MIT).",
        source_url="https://github.com/yashmishra12/inspyrenet-onnx/releases/tag/v1.0.0",
        license_url="https://github.com/plemeri/InSPyReNet/blob/main/LICENSE",
        donation_url="https://github.com/sponsors/plemeri",
        use_note=(
            "L'app scarica il file dal rilascio ONNX indicato e ne controlla dimensione e SHA-256. "
            "I file di licenza e attribuzione devono accompagnare la distribuzione del modello."
        ),
    ),
    "birefnet-dynamic": ComponentSpec(
        id="birefnet-dynamic",
        name="BiRefNet Lite dinamico · CPU",
        description="Alternativa adattiva per il riconoscimento del soggetto, con inferenza ONNX.",
        url=(
            "https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic/resolve/"
            "173d635935b93839608b9b9039da8d1d212471e9/onnx/model.onnx?download=true"
        ),
        sha256="1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391",
        relative_path=Path("birefnet-dynamic") / "model.onnx",
        expected_size=None,
        size_label="circa 181 MB",
        author="Pesi BiRefNet Lite: ZhengPeng; conversione ONNX dinamica: senty-au",
        license_name="MIT dichiarata dal progetto e dall'autore dei pesi",
        attribution="BiRefNet, Zheng Peng et al.; ONNX export by senty-au. Cite the BiRefNet paper.",
        source_url=(
            "https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic/commit/"
            "173d635935b93839608b9b9039da8d1d212471e9"
        ),
        license_url="https://github.com/ZhengPeng7/BiRefNet/blob/main/LICENSE",
        donation_url=None,
        use_note=(
            "L'autore conferma la licenza MIT dei pesi, ma ha anche discusso pubblicamente le condizioni "
            "dei dati di addestramento. L'installazione non costituisce una garanzia sui diritti di ogni "
            "uso commerciale: consulta le fonti collegate se questo aspetto è determinante."
        ),
    ),
    "upscale-hfa2k-span": ComponentSpec(
        id="upscale-hfa2k-span",
        name="SPAN HFA2k · illustrazioni · 2×",
        description="Ingrandimento leggero 2× per anime, disegni e illustrazioni.",
        url=(
            "https://huggingface.co/Phips/2xHFA2kSPAN/resolve/"
            "5aa99d4dc1602482550fa466c8482698910d030b/2xHFA2kSPAN.safetensors?download=true"
        ),
        sha256="616666ffaa9ccdf604e3d6b98bf1ec32c6ed08c4d36da7fed1d013843e5a45e9",
        relative_path=Path("upscale") / "2xHFA2kSPAN.safetensors",
        expected_size=8_903_384,
        size_label="circa 8,5 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 2xHFA2kSPAN · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/2xHFA2kSPAN",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale descrive un modello 2× per anime e riporta l'attribuzione dell'autore."
        ),
        category="Ingrandimento",
    ),
    "upscale-hfa2k-realplksr": ComponentSpec(
        id="upscale-hfa2k-realplksr",
        name="RealPLKSR HFA2k · illustrazioni · 4×",
        description="Restauro leggero 4× per illustrazioni con degradazioni realistiche; circa 30 MB.",
        url=(
            "https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/resolve/"
            "96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc/"
            "4xHFA2k_ludvae_realplksr_dysample.safetensors?download=true"
        ),
        sha256="392c1e812c1092ec3947a45d04c62f5a1b07c2e5c317b7796cd8d6f095e5a03b",
        relative_path=Path("upscale") / "4xHFA2k_ludvae_realplksr_dysample.safetensors",
        expected_size=None,
        size_label="circa 29,6 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution=(
            "Philip Hofmann, 4xHFA2k_ludvae_realplksr_dysample · CC BY 4.0; modello scaricato senza modifiche."
        ),
        source_url=(
            "https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/"
            "96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc"
        ),
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Hugging Face dichiara CC BY 4.0 (cc-by-4.0), mentre la scheda nella release GitHub dell'autore scrive "
            "CC-BY-0.4. Sono diciture discordanti; non assumiamo che quella della release sia un refuso. "
            "Per usi che richiedono certezza sui diritti, non basarti su una correzione presunta e chiedi "
            "conferma all'autore. Modello: https://huggingface.co/Phips/4xHFA2k_ludvae_realplksr_dysample/tree/96c2a2e13fee3f9926a13c8d80c6923fcc9d15bc. "
            "Release autore: https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample. "
            "Il peso non è incluso nell'installer; il file safetensors è fissato a revisione e SHA-256, con attribuzione."
        ),
        category="Ingrandimento",
    ),
    "upscale-lexica-dat2": ComponentSpec(
        id="upscale-lexica-dat2",
        name="LexicaDAT2 · immagini IA · 4×",
        description="Ingrandimento pesante 4× per immagini generate con IA e texture ricostruite.",
        url=(
            "https://huggingface.co/Phips/4xLexicaDAT2_otf/resolve/"
            "18592463f6927aa4b5d368f8fbd36eb0cceab0b7/4xLexicaDAT2_otf.safetensors?download=true"
        ),
        sha256="d88ff4fa56cda009664728d20932df027544aececcd3229ade0c5690ccc02360",
        relative_path=Path("upscale") / "4xLexicaDAT2_otf.safetensors",
        expected_size=139_792_588,
        size_label="circa 133 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 4xLexicaDAT2_otf · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/4xLexicaDAT2_otf",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale lo descrive come modello 4× per immagini generate con IA."
        ),
        category="Ingrandimento",
    ),
    "upscale-realwebphoto-atd": ComponentSpec(
        id="upscale-realwebphoto-atd",
        name="ATD RealWebPhoto · foto e strutture · 4×",
        description="Ingrandimento pesante 4× per foto web, strutture e texture; può ricostruire dettagli.",
        url=(
            "https://huggingface.co/Phips/4xRealWebPhoto_v3_atd/resolve/"
            "c2a862eaffccaddf038b4f5f47370c9c73979fec/4xRealWebPhoto_v3_atd.safetensors?download=true"
        ),
        sha256="1812b76bb92e0a1af04c3cf02b7bd192acbe35abb071442026bc3827033a5412",
        relative_path=Path("upscale") / "4xRealWebPhoto_v3_atd.safetensors",
        expected_size=81_689_540,
        size_label="circa 77,9 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 4xRealWebPhoto_v3_atd · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/4xRealWebPhoto_v3_atd",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale lo descrive per foto web e degradazioni da compressione, ridimensionamento e sfocatura."
        ),
        category="Ingrandimento",
    ),
    "upscale-real-hat-sharper": ComponentSpec(
        id="upscale-real-hat-sharper",
        name="Real-HAT GAN Sharper · dettagli e strutture · 4×",
        description="Modello pesante da circa 162 MiB, pensato per ricostruire dettagli e texture.",
        url=(
            "https://huggingface.co/Acly/hat/resolve/"
            "8403819bcbf5959d54c72383f0725f2525472d30/Real_HAT_GAN_sharper.pth"
        ),
        sha256="5800b67136006eb8cab3b4ed7c8d73b6a195bb18e6cc709b674f9aa069c00271",
        relative_path=Path("upscale") / "Real_HAT_GAN_sharper.pth",
        expected_size=170_277_017,
        size_label="circa 162 MiB",
        author="Autori HAT; file mirror e distribuito da Acly",
        license_name="Apache-2.0",
        attribution=(
            "HAT: Xiangyu Chen, Xintao Wang, Wenlong Zhang, Xiangtao Kong, Jiantao Zhou e Chao Dong; "
            "pesi mirror di Acly/hat, licenza Apache-2.0 dichiarata."
        ),
        source_url=(
            "https://huggingface.co/Acly/hat/tree/"
            "8403819bcbf5959d54c72383f0725f2525472d30"
        ),
        license_url="https://github.com/XPixelGroup/HAT/blob/main/LICENSE",
        use_note=(
            "La scheda del mirror dichiara che il file riflette pesi HAT originali e indica Apache-2.0. "
            "Il file .pth è fissato a una revisione immutabile e verificato per dimensione e SHA-256."
        ),
        category="Ingrandimento",
    ),
    "upscale-realesrgan-ncnn": ComponentSpec(
        id="upscale-realesrgan-ncnn",
        name="Real-ESRGAN NCNN Vulkan · x4plus · Windows",
        description="Motore Vulkan ufficiale e modelli Real-ESRGAN per immagini generiche e illustrazioni.",
        url=(
            "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
            "realesrgan-ncnn-vulkan-20220424-windows.zip"
        ),
        sha256="abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d",
        relative_path=Path("upscale") / "official",
        expected_size=None,
        size_label="circa 43 MB",
        author="Xintao Wang e contributori Real-ESRGAN; nihui e contributori NCNN Vulkan",
        license_name=(
            "Codice Real-ESRGAN: BSD-3-Clause · motore NCNN Vulkan: MIT · "
            "licenza commerciale dei pesi: non chiarita dagli autori"
        ),
        attribution=(
            "Real-ESRGAN di Xintao Wang et al.; implementazione NCNN Vulkan di Xintao Wang, nihui e contributori. "
            "Archivio originale scaricato dalla release ufficiale."
        ),
        source_url="https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0",
        license_url="https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE",
        clarification_url="https://github.com/xinntao/Real-ESRGAN/issues/677",
        use_note=(
            "ATTENZIONE: il download è l'archivio ufficiale Real-ESRGAN, non incluso nell'app. La licenza BSD-3-Clause "
            "del codice e la MIT del motore non chiariscono da sole i diritti dei pesi preaddestrati. L'issue ufficiale "
            "#677 chiede agli autori se i pesi RealESRGAN_x4plus (compresi i file NCNN usati qui) e le immagini elaborate "
            "possano essere usati commercialmente; la richiesta è ancora aperta senza risposta del maintainer. "
            "Prima di un uso commerciale, chiedi conferma agli autori dal pulsante Contatta autore. L'installazione non "
            "costituisce una licenza o una garanzia per l'uso commerciale."
        ),
        category="Ingrandimento",
        archive=True,
        required_files=(
            "realesrgan-ncnn-vulkan.exe",
            "realesrgan-x4plus.param", "realesrgan-x4plus.bin",
            "realesrgan-x4plus-anime.param", "realesrgan-x4plus-anime.bin",
            "realesr-animevideov3-x2.param", "realesr-animevideov3-x2.bin",
            "realesr-animevideov3-x3.param", "realesr-animevideov3-x3.bin",
            "realesr-animevideov3-x4.param", "realesr-animevideov3-x4.bin",
        ),
    ),
    "generation-flux2-klein-4b": ComponentSpec(
        id="generation-flux2-klein-4b",
        name="FLUX.2 Klein 4B · modello diffusione",
        description="Checkpoint principale per generazione ed editing guidato; file pesante da 7,23 GiB.",
        url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/"
            "split_files/diffusion_models/flux-2-klein-4b.safetensors?download=true"
        ),
        sha256="ec3d4e733a771f61c052fb4856c48b336c55eaf2c65487c2a1faeb9bbda7a343",
        relative_path=Path("generation") / "diffusion_models" / "flux-2-klein-4b.safetensors",
        expected_size=7_751_105_712,
        size_label="circa 7,23 GiB",
        author="Black Forest Labs; file redistribuito da Comfy-Org",
        license_name="Apache-2.0",
        attribution="FLUX.2 Klein 4B di Black Forest Labs; distribuzione dei file Comfy-Org; Apache-2.0.",
        source_url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/tree/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/split_files/diffusion_models"
        ),
        license_url="https://www.apache.org/licenses/LICENSE-2.0",
        use_note=(
            "File fissato alla revisione indicata; SHA-256 e dimensione sono controllati prima dell’installazione. "
            "La scheda BFL dichiara Apache-2.0 e uso commerciale per la variante 4B."
        ),
        category="Generazione",
    ),
    "generation-qwen3-4b": ComponentSpec(
        id="generation-qwen3-4b",
        name="Qwen3 4B · encoder testuale",
        description="Encoder richiesto da stable-diffusion.cpp per FLUX.2 Klein 4B; 7,50 GiB.",
        url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/"
            "split_files/text_encoders/qwen_3_4b.safetensors?download=true"
        ),
        sha256="6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a",
        relative_path=Path("generation") / "text_encoders" / "qwen_3_4b.safetensors",
        expected_size=8_044_982_048,
        size_label="circa 7,50 GiB",
        author="Alibaba Cloud (Qwen3); file redistribuito da Comfy-Org",
        license_name="Apache-2.0",
        attribution="Qwen3 4B di Alibaba Cloud; distribuzione dei file Comfy-Org; Apache-2.0.",
        source_url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/tree/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/split_files/text_encoders"
        ),
        license_url="https://huggingface.co/Qwen/Qwen3-4B/blob/main/LICENSE",
        use_note=(
            "File fissato alla revisione indicata e verificato con SHA-256. La repository Comfy-Org dichiara "
            "Apache-2.0; la licenza del modello Qwen3 originale è Apache-2.0."
        ),
        category="Generazione",
    ),
    "generation-flux2-vae": ComponentSpec(
        id="generation-flux2-vae",
        name="FLUX.2 VAE",
        description="Decoder richiesto dalla ricetta FLUX.2 Klein 4B; 321 MiB.",
        url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/resolve/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/"
            "split_files/vae/flux2-vae.safetensors?download=true"
        ),
        sha256="868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3",
        relative_path=Path("generation") / "vae" / "flux2-vae.safetensors",
        expected_size=336_211_292,
        size_label="circa 321 MiB",
        author="Black Forest Labs; file redistribuito da Comfy-Org",
        license_name="Apache-2.0",
        attribution="VAE FLUX.2 di Black Forest Labs; distribuzione dei file Comfy-Org; Apache-2.0.",
        source_url=(
            "https://huggingface.co/Comfy-Org/Flux-2-Klein-4B/tree/"
            "5b3abca5c0dc1ecd4eaf3340868d09063fc1c965/split_files/vae"
        ),
        license_url="https://www.apache.org/licenses/LICENSE-2.0",
        use_note=(
            "File fissato alla revisione indicata e verificato con SHA-256. La repository Comfy-Org dichiara "
            "Apache-2.0; la scheda BFL del modello di riferimento dichiara Apache-2.0."
        ),
        category="Generazione",
    ),
    "generation-sd15": ComponentSpec(
        id="generation-sd15",
        name="Stable Diffusion 1.5 · modello base",
        description="Checkpoint singolo per generazione locale e modifica strutturale; download circa 3,97 GiB.",
        url=(
            "https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/"
            "451f4fe16113bff5a5d2269ed5ad43b0592e9a14/v1-5-pruned-emaonly.safetensors"
        ),
        sha256="6ce0161689b3853acaa03779ec93eafe75a02f4ced659bee03f50797806fa2fa",
        relative_path=Path("generation") / "checkpoints" / "v1-5-pruned-emaonly.safetensors",
        expected_size=4_265_146_304,
        size_label="circa 3,97 GiB",
        author="Stable Diffusion v1.5 · repository stable-diffusion-v1-5",
        license_name="CreativeML OpenRAIL-M",
        attribution="Stable Diffusion v1.5; repository stable-diffusion-v1-5; CreativeML OpenRAIL-M.",
        source_url=(
            "https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5/tree/"
            "451f4fe16113bff5a5d2269ed5ad43b0592e9a14"
        ),
        license_url="https://huggingface.co/spaces/CompVis/stable-diffusion-license",
        use_note=(
            "Prima di installare, leggi la CreativeML OpenRAIL-M: autorizza usi commerciali soggetti alle "
            "restrizioni d’uso e agli obblighi di redistribuzione della licenza. Il componente viene scaricato "
            "solo dopo conferma e verificato con dimensione e SHA-256."
        ),
        category="Generazione",
    ),
    "generation-controlnet-canny": ComponentSpec(
        id="generation-controlnet-canny",
        name="ControlNet v1.1 Canny · SD 1.5",
        description="Condizionamento dei bordi per la modifica strutturale; download circa 1,35 GiB.",
        url=(
            "https://huggingface.co/lllyasviel/ControlNet-v1-1/resolve/"
            "459bf90/control_v11p_sd15_canny.pth"
        ),
        sha256="f99cfe4c70910e38e3fece9918a4979ed7d3dcf9b81cee293e1755363af5406a",
        relative_path=Path("generation") / "controlnet" / "control_v11p_sd15_canny.pth",
        expected_size=1_445_234_681,
        size_label="circa 1,35 GiB",
        author="Lvmin Zhang e Maneesh Agrawala",
        license_name="CreativeML OpenRAIL-M",
        attribution="ControlNet v1.1 Canny di Lvmin Zhang e Maneesh Agrawala; CreativeML OpenRAIL-M.",
        source_url="https://huggingface.co/lllyasviel/ControlNet-v1-1/tree/459bf90",
        license_url="https://huggingface.co/spaces/CompVis/stable-diffusion-license",
        use_note=(
            "Checkpoint originale Canny v1.1, compatibile con Stable Diffusion 1.5. Leggi la CreativeML "
            "OpenRAIL-M e i relativi limiti d’uso prima di confermare. SHA-256 e dimensione sono verificati."
        ),
        category="Modifica strutturale",
    ),
    "generation-lcm-lora-sd15": ComponentSpec(
        id="generation-lcm-lora-sd15",
        name="LCM-LoRA · SD 1.5",
        description="Adattatore opzionale per accelerare Stable Diffusion 1.5; download circa 135 MiB.",
        url=(
            "https://huggingface.co/latent-consistency/lcm-lora-sdv1-5/resolve/"
            "7bc50e80a3dfd5e318a09f678274d6b81bf25f13/pytorch_lora_weights.safetensors"
        ),
        sha256="8f90d840e075ff588a58e22c6586e2ae9a6f7922996ee6649a7f01072333afe4",
        relative_path=Path("generation") / "loras" / "lcm-lora-sdv1-5.safetensors",
        expected_size=None,
        size_label="circa 135 MiB",
        author="Latent Consistency Models · Simian Luo, Yiqin Tan, Suraj Patil et al.",
        license_name="OpenRAIL++",
        attribution="LCM-LoRA SDv1-5, progetto Latent Consistency Models; licenza OpenRAIL++.",
        source_url=(
            "https://huggingface.co/latent-consistency/lcm-lora-sdv1-5/tree/"
            "7bc50e80a3dfd5e318a09f678274d6b81bf25f13"
        ),
        license_url="https://huggingface.co/latent-consistency/lcm-lora-sdv1-5",
        use_note=(
            "Adattatore per Stable Diffusion v1.5; la licenza del modello è indicata come OpenRAIL++ nella "
            "scheda ufficiale. L’installazione verifica SHA-256 e limita il download non dimensionato a 1 GiB."
        ),
        category="Generazione",
    ),
    "generation-engine-vulkan": ComponentSpec(
        id="generation-engine-vulkan",
        name="stable-diffusion.cpp · Windows Vulkan x64",
        description="Motore locale per il profilo FLUX.2 Klein 4B; richiede GPU e driver con Vulkan.",
        url=(
            "https://github.com/leejet/stable-diffusion.cpp/releases/download/"
            "master-1171-f93d45b/sd-master-f93d45b-bin-win-vulkan-x64.zip"
        ),
        sha256="9373dc79588d8c251dd7d775ec2b75008515f354b4de836b33b64bf3848f3a96",
        relative_path=Path("engine"),
        expected_size=31_139_756,
        size_label="circa 29,7 MiB",
        author="leejet e contributori di stable-diffusion.cpp",
        license_name="MIT",
        attribution="stable-diffusion.cpp di leejet; dipendenze ggml, libwebm e libwebp con avvisi inclusi nell’archivio.",
        source_url="https://github.com/leejet/stable-diffusion.cpp/releases/tag/master-1171-f93d45b",
        license_url="https://github.com/leejet/stable-diffusion.cpp/blob/master/LICENSE",
        use_note=(
            "Archivio Windows Vulkan x64 fissato alla release master-1171-f93d45b e verificato con SHA-256. "
            "La build upstream include gli avvisi di stable-diffusion.cpp, ggml, libwebm e libwebp; "
            "il driver Vulkan deve essere già presente sul PC."
        ),
        category="Generazione",
        archive=True,
        required_files=("sd-cli.exe", "stable-diffusion.cpp.txt", "ggml.txt", "libwebm.txt", "libwebp.txt"),
    ),
    "ffmpeg-lgpl": ComponentSpec(
        id="ffmpeg-lgpl",
        name="FFmpeg 9.1 · LGPL · Windows x64",
        description="Lettore video per importare ed estrarre i frame; download esterno di circa 170 MB.",
        url=(
            "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/"
            "autobuild-2026-11-30-12-45/ffmpeg-n9.1-7-gb19b76de55-win64-lgpl-9.1.zip"
        ),
        sha256="b6542fbb6d391bab3c52f77210e2403b3804b90241c3099f8497d8f4ca772536",
        relative_path=Path("video") / "ffmpeg-n9.1-lgpl",
        expected_size=None,
        size_label="circa 170 MB",
        author="FFmpeg; build Windows x64 da BtbN / FFmpeg-Builds",
        license_name="LGPL-2.1-or-later · build LGPL",
        attribution="FFmpeg, progetto FFmpeg; build Windows fornita da BtbN / FFmpeg-Builds.",
        source_url="https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-11-30-12-45",
        license_url="https://ffmpeg.org/legal.html",
        donation_url="https://ffmpeg.org/donations.html",
        use_note=(
            "Archivio fissato e verificato con SHA-256. La variante LGPL omette le librerie solo-GPL; "
            "il binario non viene incluso nel repository o nell'installer e viene scaricato solo su richiesta. "
            "FFmpeg resta un componente esterno con licenza propria."
        ),
        category="Video",
        archive=True,
        required_files=("ffmpeg.exe",),
    ),
}


class DownloadCancelled(Exception):
    """Raised when the user cancels a component download."""


class MissingComponentError(RuntimeError):
    """Raised when an operation needs a model that is not installed locally."""

    def __init__(self, component_id: str, message: str):
        super().__init__(message)
        self.component_id = component_id


def get_component(component_id: str) -> ComponentSpec:
    try:
        return COMPONENTS[component_id]
    except KeyError as error:
        raise ValueError(f"Componente non presente nel catalogo: {component_id}") from error


def component_path(component_id: str, root: str | Path | None = None) -> Path:
    spec = get_component(component_id)
    base = Path(root) if root is not None else model_dir()
    path = (base / spec.relative_path).resolve()
    resolved_base = base.resolve()
    if path != resolved_base and resolved_base not in path.parents:
        raise ValueError("Il percorso del componente esce dalla cartella modelli.")
    return path


def _matches_spec(path: Path, spec: ComponentSpec) -> bool:
    if spec.archive:
        return _matches_archive_install(path, spec)
    if not path.is_file():
        return False
    metadata = path.stat()
    if spec.expected_size is not None and metadata.st_size != spec.expected_size:
        return False
    marker = path.with_name(path.name + ".aahc-verified.json")
    try:
        cached = json.loads(marker.read_text(encoding="utf-8"))
        if (
            cached.get("component_id") == spec.id
            and cached.get("sha256") == spec.sha256
            and cached.get("size") == metadata.st_size
            and cached.get("mtime_ns") == metadata.st_mtime_ns
        ):
            return True
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if _file_sha256(path) != spec.sha256:
        return False
    _write_verified_file_marker(path, spec)
    return True


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_verified_file_marker(path: Path, spec: ComponentSpec) -> None:
    metadata = path.stat()
    marker = path.with_name(path.name + ".aahc-verified.json")
    temporary = marker.with_name(marker.name + ".tmp")
    temporary.write_text(json.dumps({
        "component_id": spec.id,
        "sha256": spec.sha256,
        "size": metadata.st_size,
        "mtime_ns": metadata.st_mtime_ns,
    }, indent=2), encoding="utf-8")
    os.replace(temporary, marker)


def _matches_archive_install(path: Path, spec: ComponentSpec) -> bool:
    marker = path / ".automazionehc-component.json"
    try:
        if marker.stat().st_size > 1024 * 1024:
            return False
        state = json.loads(marker.read_text(encoding="utf-8"))
        files = state["files"]
        if state.get("component_id") != spec.id or state.get("archive_sha256") != spec.sha256:
            return False
        if not isinstance(files, dict) or len(files) > 4096 or not spec.required_files:
            return False
        if not set(spec.required_files).issubset({Path(name).name for name in files}):
            return False
        root = path.resolve()
        seen = set()
        required_names = set(spec.required_files)
        verified_required = set()
        for name, digest in files.items():
            if (
                not isinstance(name, str)
                or not isinstance(digest, str)
                or len(digest) != 64
                or any(char not in "0123456789abcdefABCDEF" for char in digest)
            ):
                return False
            member = _safe_member_path(name)
            key = member.as_posix().casefold()
            if key in seen:
                return False
            seen.add(key)
            if member.name not in required_names:
                continue
            file_path = path.joinpath(*member.parts)
            resolved_path = file_path.resolve()
            if (
                file_path.is_symlink()
                or (resolved_path != root and root not in resolved_path.parents)
                or not file_path.is_file()
                or _file_sha256(file_path) != digest
            ):
                return False
            verified_required.add(member.name)
        return required_names.issubset(verified_required)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return False


def _safe_member_path(name: str) -> PurePosixPath:
    if not name or "\\" in name:
        raise ValueError(f"Archivio con percorso non sicuro: {name!r}.")
    raw_parts = name.split("/")
    reserved_names = {"CON", "PRN", "AUX", "NUL"}
    reserved_names.update(f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10))
    invalid_windows_chars = set('<>:"|?*')
    for part in raw_parts:
        device_stem = part.split(".", 1)[0].upper()
        if (
            not part
            or part in (".", "..")
            or part.endswith((" ", "."))
            or device_stem in reserved_names
            or any(ord(char) < 32 or char in invalid_windows_chars for char in part)
        ):
            raise ValueError(f"Archivio con percorso non sicuro: {name!r}.")
    member = PurePosixPath(name)
    if member.is_absolute() or any(part in ("", ".", "..") for part in member.parts):
        raise ValueError(f"Archivio con percorso non sicuro: {name!r}.")
    if member.parts and (":" in member.parts[0] or member.parts[0].startswith("~")):
        raise ValueError(f"Archivio con percorso non sicuro: {name!r}.")
    return member


def _extract_verified_archive(archive_path: Path, destination: Path, spec: ComponentSpec,
                              cancel: threading.Event) -> Path:
    staging = Path(tempfile.mkdtemp(prefix=destination.name + ".install-", dir=destination.parent))
    backup = destination.with_name(destination.name + ".previous")
    try:
        with zipfile.ZipFile(archive_path) as package:
            entries = package.infolist()
            if len(entries) > 4096:
                raise ValueError(f"Archivio di {spec.name} con troppi file.")
            total_uncompressed = sum(item.file_size for item in entries)
            if total_uncompressed > 1024 * 1024 * 1024:
                raise ValueError(f"Archivio di {spec.name} supera il limite di estrazione consentito.")
            seen = set()
            hashes = {}
            for item in entries:
                if cancel.is_set():
                    raise DownloadCancelled("Installazione annullata.")
                member = _safe_member_path(item.filename.rstrip("/")) if item.filename.rstrip("/") else None
                if member is None:
                    continue
                key = member.as_posix().casefold()
                if key in seen:
                    raise ValueError(f"Archivio di {spec.name} contiene percorsi duplicati.")
                seen.add(key)
                mode = (item.external_attr >> 16) & 0xFFFF
                if stat.S_ISLNK(mode) or item.flag_bits & 0x1:
                    raise ValueError(f"Archivio di {spec.name} contiene un elemento non supportato.")
                if item.file_size > 0 and item.file_size / max(1, item.compress_size) > 1000:
                    raise ValueError(f"Archivio di {spec.name} contiene un file compresso in modo anomalo.")
                target = staging.joinpath(*member.parts)
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                written = 0
                with package.open(item, "r") as source, target.open("xb") as output:
                    while True:
                        if cancel.is_set():
                            raise DownloadCancelled("Installazione annullata.")
                        block = source.read(1024 * 1024)
                        if not block:
                            break
                        written += len(block)
                        if written > item.file_size:
                            raise ValueError(f"Dimensione incoerente nell’archivio di {spec.name}.")
                        output.write(block)
                        digest.update(block)
                if written != item.file_size:
                    raise ValueError(f"Dimensione incoerente nell’archivio di {spec.name}.")
                hashes[member.as_posix()] = digest.hexdigest()
        present = {Path(name).name for name in hashes}
        missing = set(spec.required_files) - present
        if missing:
            raise ValueError("Nell’archivio del motore mancano file richiesti: " + ", ".join(sorted(missing)))
        marker = {
            "component_id": spec.id,
            "archive_sha256": spec.sha256,
            "files": hashes,
        }
        (staging / ".automazionehc-component.json").write_text(
            json.dumps(marker, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if backup.exists():
            shutil.rmtree(backup)
        if destination.exists():
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except Exception:
            if backup.exists() and not destination.exists():
                os.replace(backup, destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        return destination
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


def verify_component(component_id: str, root: str | Path | None = None) -> bool:
    return _matches_spec(component_path(component_id, root), get_component(component_id))


def component_status(component_id: str, root: str | Path | None = None) -> str:
    path = component_path(component_id, root)
    if not path.exists():
        return "missing"
    spec = get_component(component_id)
    if spec.archive and not (path / ".automazionehc-component.json").exists():
        if not any(any(path.rglob(name)) for name in spec.required_files):
            return "missing"
    return "installed" if verify_component(component_id, root) else "corrupt"


def _assert_no_linked_path(base: Path, relative: Path) -> None:
    current = base
    for part in relative.parts:
        current = current / part
        is_junction = getattr(current, "is_junction", lambda: False)
        if current.is_symlink() or is_junction():
            raise ValueError("Il componente contiene un collegamento simbolico: non è stato rimosso alcun file.")


def _is_within(parent: Path, candidate: Path) -> bool:
    return candidate == parent or parent in candidate.parents


def _read_owned_marker(marker: Path, *, component_id: str, digest_key: str, digest: str) -> dict:
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_size > 1024 * 1024:
        raise ValueError("Il file di verifica del componente manca o non è valido: il componente non è stato rimosso.")
    try:
        state = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as error:
        raise ValueError("Il file di verifica del componente è illeggibile: il componente non è stato rimosso.") from error
    if not isinstance(state, dict) or state.get("component_id") != component_id or state.get(digest_key) != digest:
        raise ValueError("Il componente non risulta installato dal gestore: non è stato rimosso alcun file.")
    return state


def remove_component(component_id: str, root: str | Path | None = None) -> Path:
    """Remove only files recorded as belonging to one managed component."""
    spec = get_component(component_id)
    base = Path(root) if root is not None else model_dir()
    base = base.resolve()
    path = component_path(component_id, base)
    relative_root = spec.relative_path
    _assert_no_linked_path(base, relative_root)

    if not spec.archive:
        marker = path.with_name(path.name + ".aahc-verified.json")
        if not path.exists() and not marker.exists():
            return path
        if not marker.exists():
            raise ValueError("Il file non risulta installato dal gestore componenti: non è stato rimosso alcun file.")
        _read_owned_marker(marker, component_id=spec.id, digest_key="sha256", digest=spec.sha256)
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError("Il percorso del componente non è un file regolare: non è stato rimosso.")
        resolved_path = path.resolve()
        if not _is_within(base, resolved_path):
            raise ValueError("Il percorso del componente esce dalla cartella modelli: non è stato rimosso.")
        if path.exists():
            path.unlink()
        marker.unlink(missing_ok=True)
        return path

    marker = path / ".automazionehc-component.json"
    if not marker.exists():
        if not path.exists():
            return path
        raise ValueError("L’archivio non risulta installato dal gestore: non è stato rimosso alcun file.")
    state = _read_owned_marker(
        marker, component_id=spec.id, digest_key="archive_sha256", digest=spec.sha256
    )
    files = state.get("files")
    if not isinstance(files, dict) or len(files) > 4096 or not spec.required_files:
        raise ValueError("Il manifesto dell’archivio non è valido: non è stato rimosso alcun file.")
    if not set(spec.required_files).issubset({Path(name).name for name in files if isinstance(name, str)}):
        raise ValueError("Il manifesto non identifica i file richiesti: non è stato rimosso alcun file.")

    archive_root = path.resolve()
    targets = []
    for name, file_digest in files.items():
        if (
            not isinstance(name, str)
            or not isinstance(file_digest, str)
            or len(file_digest) != 64
            or any(char not in "0123456789abcdefABCDEF" for char in file_digest)
        ):
            raise ValueError("Il manifesto dell’archivio contiene dati non validi: non è stato rimosso alcun file.")
        member = _safe_member_path(name)
        relative = Path(*member.parts)
        _assert_no_linked_path(archive_root, relative)
        target = archive_root.joinpath(*member.parts)
        resolved_target = target.resolve()
        if not _is_within(archive_root, resolved_target):
            raise ValueError("Il manifesto dell’archivio esce dalla cartella del componente.")
        if target.exists() and not target.is_file():
            raise ValueError("Il manifesto dell’archivio punta a un percorso non regolare.")
        targets.append(target)

    for target in targets:
        target.unlink(missing_ok=True)
    marker.unlink(missing_ok=True)

    directories = {target.parent for target in targets}
    for directory in sorted(directories, key=lambda item: len(item.parts), reverse=True):
        current = directory
        while current != archive_root and _is_within(archive_root, current):
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent
    try:
        archive_root.rmdir()
    except OSError:
        pass
    return path


def install_component(
    component_id: str,
    root: str | Path | None = None,
    *,
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    chunk_size: int = 1024 * 1024,
) -> Path:
    """Download one pinned model and atomically install it after hash checks."""
    spec = get_component(component_id)
    destination = component_path(component_id, root)
    if _matches_spec(destination, spec):
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    cancel = cancel_event or threading.Event()
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=destination.name + ".", suffix=".part", dir=destination.parent, delete=False
        ) as target:
            temporary_path = Path(target.name)
            with urlopen(spec.url, timeout=30) as response:
                try:
                    total = int(response.headers.get("Content-Length", "0"))
                except (AttributeError, TypeError, ValueError):
                    total = 0
                downloaded = 0
                digest = hashlib.sha256()
                while True:
                    if cancel.is_set():
                        raise DownloadCancelled("Installazione annullata.")
                    block = response.read(chunk_size)
                    if not block:
                        break
                    downloaded += len(block)
                    max_download = spec.expected_size or MAX_UNSIZED_DOWNLOAD
                    if downloaded > max_download:
                        raise ValueError(
                            f"Dimensione non valida per {spec.name}: il download supera "
                            f"il limite consentito di {max_download} byte."
                        )
                    target.write(block)
                    digest.update(block)
                    if progress is not None:
                        progress(downloaded, total)
                target.flush()
                os.fsync(target.fileno())

        if cancel.is_set():
            raise DownloadCancelled("Installazione annullata.")
        if spec.expected_size is not None and downloaded != spec.expected_size:
            raise ValueError(
                f"Dimensione non valida per {spec.name}: ricevuti {downloaded} byte, "
                f"attesi {spec.expected_size}."
            )
        if digest.hexdigest() != spec.sha256:
            raise ValueError(f"Il file di {spec.name} non supera il controllo hash SHA-256.")
        if spec.archive:
            installed = _extract_verified_archive(temporary_path, destination, spec, cancel)
            return installed
        os.replace(temporary_path, destination)
        temporary_path = None
        _write_verified_file_marker(destination, spec)
        return destination
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
