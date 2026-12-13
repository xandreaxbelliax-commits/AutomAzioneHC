# Research: open-source cutout tools and recent models

[English](RESEARCH_EN.md) · [Italiano](RICERCA.md)

Official-source review dated **December 2, 2026**. Scope: still images, automatic subject recognition, visible selection and compositing on white. The practical evaluations below are design choices, not a benchmark of every image and model.

> **Status in the release variant:** Since December 2, 2026, the app no longer uses rembg to create sessions or download weights on first use. InSPyReNet and adaptive BiRefNet can be selected; both are installed explicitly from **Image → Manage AI components…**, with pinned revisions and hashes. Later notes that describe first-use downloads or other rembg models are historical information about an earlier version. Current licensing and packaging notes are in the [component inventory](THIRD_PARTY_COMPONENTS_EN.md).

## Why segmentation and matting differ

Segmentation identifies subject pixels. Matting also estimates how much of the subject is present in mixed boundary pixels such as hair, fur, veils and motion blur. A binary selection can have the right outline and still look poorly cut out. Old background colors can also remain mixed into partially transparent pixels. In some cases, estimating the foreground color is needed in addition to the mask.

For this reason, the app retains a soft mask, exposes moderate controls and offers color correction during export. It does not automatically replace every light pixel: that would also erase white parts of the subject. The [rembg documentation](https://github.com/danielgatis/rembg) describes masks, matting and color decontamination.

## Model comparison

| Project | What it offers | Constraints and relevance to this app |
|---|---|---|
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | High-resolution segmentation; general, lightweight and portrait checkpoints. The original project dates from 2024 and documents updates in 2025. | MIT repository. Chosen as the main engine through ONNX: a useful base for general subjects without requiring an account or CUDA. It is not presented as the newest model of 2026. |
| [InSPyReNet](https://github.com/plemeri/InSPyReNet) | High-resolution salient-object detection that can extract a subject; the base SwinB variant has been converted to ONNX for local use. | The conversion project declares MIT and says the weights are unchanged; upstream [issue #59 about checkpoint terms](https://github.com/plemeri/InSPyReNet/issues/59) remains open. The code/conversion license is clear, but this review does not present commercial rights for the checkpoint as conclusively resolved. Fixed 1024 × 1024 input, about 395 MB of weights and higher CPU memory use. No comparative benchmark was run here. |
| [rembg](https://github.com/danielgatis/rembg) | Background-removal library and tools, multiple models, CPU/GPU, alpha matting and color correction. | MIT code; each model has its own license. Kept here as a historical comparison, but the release variant no longer lists it as a dependency or uses it for AI recognition. |
| [BEN2](https://github.com/PramaLLC/BEN2) | Background Erase Network using Confidence Guided Matting; a base model and ONNX weights are documented. | MIT repository. The authors distinguish the open base model from the commercial full model; results from the service should not automatically be attributed to the local version. A useful alternative to compare on real photographs. |
| [SAM3 / SAM 3.1](https://github.com/facebookresearch/sam3) | Segmentation guided by text and visual prompts. The README announces SAM 3.1 Object Multiplex on March 27, 2026, focused on tracking multiple objects. | The official path requires Python 3.12 or later, PyTorch 2.7 or later, a CUDA GPU and authorized access to checkpoints. Meta's license is separate. Useful for choosing an object; it does not by itself solve every matting edge. Not installed in the app's CPU workflow. |
| [SAM2Matting](https://github.com/FudanCVL/SAM2Matting) | ECCV 2026 framework for images and video, separating tracking from matting, with SAM2/SAM3 variants and point, box or text prompts depending on the variant. | The official sources conflict: the [LICENSE](https://github.com/FudanCVL/SAM2Matting/blob/main/LICENSE) says CC BY-NC 4.0, while the [README](https://github.com/FudanCVL/SAM2Matting/blob/main/README.md) says CC BY-NC-SA 4.0. It is not integrated into AutomAzioneHC; do not assume commercial use or redistribution is authorized until the authors clarify which text controls. |
| [ZIM](https://github.com/naver-ai/ZIM) | Interactive zero-shot matting, conceptually compatible with SAM prompts; an ICCV 2025 Highlight. | CC BY-NC 4.0. Interesting when a specific object must be selected. It is not an unrestricted commercial-use option and is not integrated into this app. |
| [SDMatte / LiteSDMatte](https://github.com/vivoCameraResearch/SDMatte) | Interactive matting with points, rectangles and masks; weights released in August 2025. | Official installation uses research dependencies including Detectron2. Interesting for complex detail, but Windows integration is more demanding. Check code and checkpoint terms for the intended use. |
| [nobg / FeyNobg](https://github.com/feyninc/nobg) | 2026 library with a unified API, BiRefNet, SAM3, foreground refinement and a FeyNobg checkpoint. | Apache-2.0 library, while SAM retains its own license and gated access. Requires PyTorch/torchvision suited to the hardware. Superiority claims in the README are the authors' claims, not an independent benchmark run here. |
| [Lucida](https://github.com/egeorcun/lucida) | BiRefNet fine-tuned for glass, camouflaged subjects, text, glow and illustrations; code and weights are stated as MIT. | Relevant recent work in this review. Its README reports comparisons on 203 images, gains in several categories and limitations on hair/thin structures. Those are the authors' benchmarks and include synthetic categories. It also documents reverting to v7 weights after regressions in a later model on real collages; practical use should pin and test a checkpoint on the intended material. |
| [withoutBG Open Weights](https://github.com/withoutbg/withoutbg-python) | Local CPU ONNX SDK with matting and BiRefNet paths selected by a router; explicitly separated from the cloud service. | Apache-2.0 SDK with additional terms for the composite model involving DINOv3/Meta. The README indicates about 1.5 GB downloaded on first use. Worth comparing for hair and transparency; do not confuse local model quality with the cloud service. |
| [ComfyUI-RMBG](https://github.com/1038lab/ComfyUI-RMBG) | Node-based interface integrating BiRefNet, BEN2, SDMatte, SAM/SAM2/SAM3 and other models. | Convenient for existing ComfyUI users. It is an integrator, not a new model; each component keeps its own license and requirements. A dedicated, simpler window was preferred for this app. |

## Why BRIA RMBG-2.0 is not the default

[BRIA RMBG-2.0](https://github.com/Bria-AI/RMBG-2.0) is an important candidate based on BiRefNet. Its authors describe it as **source-available for non-commercial use**, under CC BY-NC 4.0, with a separate commercial agreement. It would be misleading to present it as unrestricted open source for product or e-commerce photography. Source availability alone does not grant commercial-use rights.

The official [BRIA VRMBG-3.0 model card](https://huggingface.co/briaai/VRMBG-3.0/blob/main/README.md) concerns video and refers still-image users to RMBG-2.0. It should not automatically be treated as version 3.0 of the still-image model. Another local interface is [LumaCut](https://github.com/ihateSAS/lumacut), with MIT code and mask/export features: a new interface should be distinguished from a new underlying model.

## Current choice

AutomAzioneHC uses **BiRefNet Lite with dynamic ONNX export and native convolutions** as its default. Standard General and Lite exports were downloaded, but failed because of insufficient memory, during loading and inference respectively. A system check at that time found about 6.94 GiB total RAM, 1.76 GiB available and 1.25 GiB of remaining committed memory. These are momentary readings, not official model requirements.

The selected option is the [senty-au export](https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic), using original BiRefNet Lite weights, a native ONNX DeformConv operator and analysis sizes divisible by 64. The author's page reports a major memory reduction against the standard graph; its timings and comparisons are not measurements from this computer. The app starts at 512 pixels and can fall back to 384/256 if a memory request fails. The checkpoint and SHA-256 are pinned in the guide. This is a community export, not a new model trained by the BiRefNet authors.

The release variant does not expose Silueta, BiRefNet Portrait or IS-Net until each model's checkpoint and terms are pinned. InSPyReNet uses ONNX published by a conversion project, with base weights stated to be unchanged; adaptive BiRefNet uses a pinned revision of the dynamic export. Both download only after **Install** and are checked with SHA-256. Only one model remains loaded to limit memory. The mask is restored to the original image size. Saving a large image does not mean the model analyzed every detail at that resolution.

This choice favors local operation, available weights and ease of modification. It does not promise BiRefNet wins on every subject: transparency, camouflaged objects, small subjects and competing objects may require an interactive model or manual correction.

## What the parameters do

The mask ranges from 0 (background) to 255 (subject). With thresholds b and f, the transformation is alpha = clamp((mask − b)/(f − b), 0, 1). Feathering and dilation/erosion apply to the mask; the original color is not redrawn.

| Preset | Background threshold | Subject threshold | Edge | Feather | Color correction |
|---|---:|---:|---:|---:|---|
| Natural / hair | 0 | 255 | 0 px | 0 px | Off; enable if needed |
| Opaque product | 10 | 245 | 0 px | 0.3 px | Off |
| Reduce halo | 5 | 250 | −1 px | 0.2 px | On |

These are conservative starting points, not universally optimal settings. For hair, start with Natural; shrinking the edge can erase fine strands. For a colored halo, try color correction first and inspect the export. For solid background remnants, use the brush or background threshold. Avoid increasing feathering indiscriminately, as it can create a washed-out edge.

Color correction uses PyMatting's estimate_foreground_ml with the user-edited mask. It is not subject whitening. It is optional because it can be slow and can alter colors undesirably on some transparent objects. No algorithm can exactly reconstruct the foreground and background that were mixed in a single photograph.

## Verification and limitations

Testing was completed with **adaptive BiRefNet at 512 pixels** on three public photos from the rembg repository: an animal, a portrait and a car. Results are in esempio/confronto.jpg; data is in esempio/verifica.json and esempio/verifica_completa.json. The first run with loading and color correction took 20.81 seconds; subsequent runs with the model already loaded took 3.52 and 3.59 seconds. These timings apply to those images, not every system. Inference, soft alpha, original dimensions, pure white where alpha is zero and actual preset application were checked. The GUI passed opening, five previews, brush use, undo and presets. This is not a quality benchmark on the user's photos. The app allows manual correction because automatic results need review.

InSPyReNet downloads, passes its expected hash check and loads correctly; inference at 1024 pixels on this computer ends with bad allocation, even with one thread. The app shows an error and unloads the model. InSPyReNet results are therefore not validated on this machine; testing requires more free memory. Adaptive BiRefNet is the path verified here.

The app processes still images. It does not implement text prompts for subjects, video, batch processing or SAM3 selection. Brushes add or remove mask regions; they are not prompts to retrain or rerun the model. Parameters apply to the original mask in preview as well. Verify Save computes color correction at original resolution; Actual Pixels allows comparison at 100%. The preview was checked to match the exported PNG pixel for pixel.

## Commercial use of generated images

The terms for code, weights, training data and input images are separate questions. BiRefNet publishes weights with an MIT declaration, and its author answered “from my perspective, yes” when asked about commercial use; in the same discussion, however, the author acknowledged restrictive terms for some datasets and that not all permissions had been obtained. For InSPyReNet, the ONNX conversion declares MIT and says the weights are unchanged, but the request for clarification about commercial checkpoint terms remains open. This is not a legal guarantee for a particular use: check the sources and obtain any permissions your use requires. [BiRefNet: checkpoint and dataset discussion](https://github.com/ZhengPeng7/BiRefNet/issues/331) · [BiRefNet: dataset licensing](https://github.com/ZhengPeng7/BiRefNet/issues/306) · [InSPyReNet: checkpoint terms](https://github.com/plemeri/InSPyReNet/issues/59) · [ONNX conversion project](https://github.com/yashmishra12/inspyrenet-onnx).

**Do not use local BRIA RMBG-2.0 weights to create images for commercial activity without an agreement with BRIA**: the published license is CC BY-NC 4.0. AutomAzioneHC does not include them. Options based on other weights, such as IS-Net or Silueta, must be assessed under the license of the specific checkpoint, separate from rembg's MIT license. In all cases, the app does not grant rights to the original photograph, trademarks or people portrayed, and does not guarantee that the source image itself may be used commercially.
