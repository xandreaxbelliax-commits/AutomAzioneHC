# AutomAzioneHC — editor with layers

[Italian](GUIDA.md) · [English](GUIDE_EN.md)

New projects are saved in `.aahc`. You can continue to open `.scontorno` projects created with Scontorno Studio.

## Guide available in the program

Open **Help → Tool Instructions** to search for a tool and read usage, modifiers, options, and local requirements. **Help → Shortcuts** contains a searchable table of key, command, and menu path. **Help → Search Commands…** or **Ctrl+Shift+P** opens the existing palette, which searches for and launches menu actions.

The in-app help takes tool names from `tool_icons.py`; when a tool changes it also updates `TOOL_GUIDE` to `help_center.py`. If a key or command path changes, update `QUICK_SHORTCUTS` to `help_center.py` along with the binding to `app.py` or `shortcuts.py`.

## Move selections and pixels

In the toolbar **Move selection** only moves the edge: if it goes out of the canvas, the out-of-field part remains preserved and you can bring it back in with another drag. **Move Selected Pixels**, next, cuts the pixels covered by the selection on the active layer and moves them along with the border. Even pixels that end up outside the canvas remain in the layer and in the `.aahc` project; **Ctrl+Z** cancel.

## Dropper, clone, distortion, puppet and fills

- **Color…** opens a selector without blocking the canvas: click on the image to pick a color, adjust RGB or enter a hexadecimal code, then Confirm. Undo restores the previous color. The **Eyedropper** tool is also available in the left bar.
- **Clone Stamp**: Alt+click sets source; drag to copy. In **Properties → Clone & Puppet** choose Aligned, sampling from active/active layer and bottom/all visible and Normal/Darken/Lighten mode. In **Color and Brush** and **Size** you will find tip shape (round, square or diamond), opacity, flow, spacing, radius and hardness. The settings remain independent for Brush, Eraser and Clone Stamp; the zero of the spacing preserves the previous behavior. Presets apply to the active instrument. The selection limits where to paint; Ctrl+Z cancels the stroke.
- **Transform (Ctrl+T)**: Ctrl+drag a corner to distort it, or turn on **Free Distort**. Ctrl on one side moves the two vertices of the side. Shift constrains the axis; Ctrl+Alt+Shift on one corner moves the opposite one symmetrically. Without Ctrl, Shift continues to reverse the aspect ratio constraint. Press Enter or click Apply.
- **Puppet**: click to insert pins, drag the movable ones and leave the others still to anchor the parts. Alt+click deletes a pin. **Preview** calculates the deformation; **Apply** confirmation, **Cancel** restores original. Up to 64 pins. It is a pinned local deformation with an anchored boundary and preserved layer dimensions: it does not include ARAP mesh, pin depth, or Adobe puppet intersection handling. Outside the selection the pixels remain unchanged. Parts moved off the layer are cut.
- **Liquify**: Open **Properties → Clone and Puppet**. **Push**, **Rebuild**, **Smooth**, **Rotate clockwise/counterclockwise**, **Deflate (Pucker)** and **Inflate (Bloat)** are available. Still modes also work with a single click; Push drag the pixels following the gesture. Adjust radius, intensity and speed. **Undo Stroke**, **Redo Stroke** and **Redo All** act in the window. The selection limits the modified area, including partial coverages. During drawing the grid is reduced; **Apply** reconstructs the deformation at full resolution in the background and creates a single undo operation in the document. **Cancel** or X closes without changing the active layer.
- **Fill → Properties → Content-Aware Fill** contains the **Texture and Detail**, **Smooth Surfaces (Canvas)**, and **Navier–Stokes · Lines and Gradients** methods, plus the **PatchMatch** engine. Set detail, source area and **Edge blending (px)**. To rebuild use the dedicated button after creating a selection; clicking with the bucket instead performs the color filling. PatchMatch chooses textures with its own algorithm and does not use the Standard method selected below. None of these are generative AI fillers.

## File Explorer automations and previews

The five run/resume/restore/save buttons are at the top of the Automations tab. The chosen preset is remembered in **ui_preferences.json** even after reopening the program and when changing documents. To change it choose another preset; to update its values ​​use Save preset.

**.aahc** projects and older **.scontorno** files include a composite thumbnail of the visible layers. With the AutomAzioneHC installer, File Explorer shows the `.aahc` preview and program badge. The installer registers the ArcThumb provider, the `.aahc` extension, and the **Open** command for the current user; does not set AutomAzioneHC as the default app. It also adds AutomAzioneHC to **Open with** for `.scontorno`, while the `.scontorno` preview remains linked to the possible ScontornoStudio legacy integration. Do not run the `Install-Preview.ps1` or `Install-AAHC-Preview.ps1` manual scripts to complete a normal release installation. Old projects without a thumbnail may show an internal image: re-save them to update. After each successful `.aahc` save, the program updates the thumbnail in the background; use the Large Icons view if you want to check the preview.

## AI upscaling for large images

The final limit is **320 megapixels** and the internal resolution of the model is also checked. Before starting, the program estimates the RAM needed for levels, selections and preview: if it is not enough, it shows the estimate and the available memory. The portion size mostly reduces GPU usage; it does not eliminate the RAM needed to maintain the final result. An image of 4096 × 4096 pixels at ×2 goes up to 8192 × 8192, approximately 67 megapixels; at ×4 comes to approximately 268 megapixels. To save memory at ×2 choose a native ×2 template, such as **SPAN HFA2k**, or **Real-ESRGAN fast anime** at ×2.

## Additional expansions and deletions in automation

The two default **Deletion** entries execute **3 Delete** and **1 Delete** respectively; each entry has its own number, from 1 to 100. You can add other **Deletions** without limit, immediately choose the insertion position and then move, activate/deactivate or remove each step. Existing passages move down when you insert an entry before them. The InSPyReNet recognition remains fixed at the top and the only **Control** remains immediately after: if active, it stops there waiting for **Continue from selections**.

From the **Add** menu you can also enter **Invert Selection**, **Select Layer Pixels**, **Expand Selection**, **Contract Selection**, **Apply Gradient** and **Repeat Expand + Erase**. Expansion, contraction and feathering have a configurable pixel value for each step, in increments of 0.1. The gradient affects the current selection before the next step starts; expansion and contraction share the setting to flatten percentages.

**Repeat Expand + Erase** offers **Expand/Loop**, **Loops** (1 to 100), and **Flatten Selection in These Loops**. Each loop expands the current selection and clears once; expansions are cumulative and do not repeat recognition. This option remains independent of the flattening of other expansions and is saved in the presets and project.

The phase is initially disabled and precedes cropping and exporting. It applies to image, folder, and frame automations and saves to presets and projects. The number of repetitions is integer; the distance accepts decimals with both comma and period. Old presets keep the phase turned off.

**9. Crop image/frame to content** also works on a single image and when it is the only active step. After deletions delete completely transparent edges and update canvas, layers and masks before exporting. **Ctrl+Z** cancels the entire automation, including cropping. The status bar indicates the before and after dimensions. If the content already reaches the edges or no visible pixels remain, the dimensions are preserved and the status bar indicates why.

## Layers in new tabs or windows

Select one or more layers in the **Layers** tab, then right-click and choose **Open in new tab** or **Open in new window**. All selected layers are copied together into the same new document, preserving their order, names, transparency, opacity, and relative positions. Right clicking on one of the already selected layers maintains the multiple selection; on another layer select only that. The originals remain in the source document.

You can also drag selected layers from the list to the **open file tab bar** and drop them there - a new tab is created for the entire group. The pointer **+** marks the drop point. If you drop outside the bar and outside the list nothing moves. In the list, dragging continues to reorder the layers.

The new document canvas includes the chosen layers without maintaining the outer empty space of the old canvas. A single level opens to its size. The new tab or window is a document to be saved with **Save**, in the path you choose.

## Continuous Magic Wand and percentage-based selections

With the **Magic Wand**, hold down the click and drag over the other areas you want to select. **Alt/+** adds, **Ctrl** subtracts, and **Shift** swaps addition and subtraction. In New Selection mode the first point creates the selection and the rest of the dragging adds more areas. **Ctrl+Z** undoes the entire gesture and **Ctrl+Y** restores it. Passing over the same area does not accumulate changes.

**Expand / Collapse** now retains all selection weights. Each band expands or contracts by the indicated distance, even very faint selections. With **1.2 px** the result is the transition of 1 pixels plus the 20% of the transition to the next pixel, for all intensities. The internal pixels maintain their weights; the fraction changes the edge coverage. 20 does not add percentage points to your entire selection.

The **Flatten percentages when expanding/collapsing** checkbox, initially turned off, re-enables the previous behavior based on uniform selection. Control is shared between Selection and Automations and is preserved in presets and projects. Deletion works on the affected part of the layer, preserving the behavior of partial selections and cancellation.

## Folders as layers and manual launch

In the **Folder** tab, **Load Images Folder…** creates a single document with all images as layers, visible in the **Layers** tab, without performing automation. Each layer maintains its name, size and transparency. Initially **Show selected only** is active to see one image at a time; turn it off to see the overlapping layers. The list in the Folder tab and **◀ / ▶** select layers from the same document. **Include subfolders** can be turned on or off before starting the job.

Choose the preset or steps in the **Automations** tab. The first optional step for folders is **0. Increase resolution with AI**, disabled initially: default magnification **×4**, changeable to ×2/×3, model, device and slice size configurable. The chosen model must be installed. These parameters and your choice of subfolders are saved in presets.

Go back to **Folder** and press **Start Folder Automation** when you're ready. Resolution increase, if active, precedes recognition and all other steps. By turning off the other steps you can also only zoom. Automation uses the layers' current pixels, including manual edits, and updates the results in the same document. The originals remain preserved. In Control mode, the layers and selections shown are already at the enlarged resolution; **Continue Folder** reuses these images without enlarging them a second time. The results are PNG and each frame can be reopened from the list.

## Free transformation and weight of selections

**Ctrl+T**, the new **Transform** tool or **Layers → Free Transform** open a preview on the active layer. If a selection exists, only the selected content is transformed; the rest of the level remains stationary. Without selection the entire level is transformed. Drag the center to move, the handles to resize, and the circle above the box or just outside the edge to rotate. In the panel you can enter position, width, height and angle. **Enter / Apply** confirms, **Esc / Cancel** exits the preview. **Ctrl+Z** undoes and **Ctrl+Y** redo the applied change.

The four **sides** change width or height; the four **corners** maintain aspect ratio by default. **Shift** reverses the constraint while dragging. The opposite side or corner remains stationary; **Alt** resizes from the center instead. During rotation, **Shift** constrains rotation to 15° increments. The frame and handles follow the rotation of the object, even when you resize it after rotating it.

As you move the pointer closer to a line, the edge is highlighted in yellow and the cursor shows the direction of the scaling. Snapping works along the entire side and does not require you to center the square. **Edge Snapping (px)** adjusts the capture distance, initially 12 pixels on the screen and constant at any zoom. Just outside this area the rotation cursor appears.

In the **Selection** tab, under the colored bands, you will find **Change selection weight**. Choose a range (for example **11–20% Green**) or indicate a precise range. **Increase / Reduce** add or remove percentage points; **Set to %** assigns a precise value. **Exclude · 0%** and **Complete · 100%** are the two extremes. The command modifies the mask, leaving the colors and transparency of the image unchanged. Each click affects pixels that are currently within the range: if they go outside the range, choose the new range or cancel with Ctrl+Z.

## Optional local generator

This extension is not necessary to open AutomAzioneHC, edit images, crop or use the previous functions. It doesn't download models, doesn't load generative libraries at startup, and doesn't require new Python dependencies. On the laptop you can leave the generator unconfigured: it won't take up several GB.

**Warning:** Generative AIs have not yet been fully tested and may have issues.

Open **Image → Generate or Transform Image (Local AI)…**. To use the function on a capable computer you need a `sd-cli.exe` executable of [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases) and a template in `.safetensors` or `.gguf` format. In the **Model** menu you can choose **SD ​​1.5**, **FLUX.2 Klein 4B**, **FLUX.3 Image Klein** or **Qwen-Image 2.1**. SD 1.5 uses a full model; other profiles require separate files for diffusion, text encoder (`--llm`) and VAE. FLUX.3 Image Klein and Qwen also require the Visual Projector (`--llm_vision`) when transforming an image. If the encoder is in GGUF format, select the relevant mmproj. On Windows with AMD GPUs, choose the Vulkan distribution of the engine and keep the DLLs contained in the relevant archive together with the executable. Check the license of the chosen model for your intended use.

To install **FLUX.2 Klein 4B**, open **External Components → Manage External Components…** and install the **Windows Vulkan x64** engine, **FLUX.2 Klein 4B** checkpoint, **Qwen3 4B** encoder, and **VAE FLUX.2**. The total download is approximately 15 GiB. The engine requires a GPU and drivers with Vulkan. When the components are present, reopen the generator and select FLUX.2 Klein 4B: the paths are populated from the local catalog.

To use **SD 1.5** in the builder or **Modify image maintaining structure (ControlNet)**, install the **Windows Vulkan x64** engine and the **Stable Diffusion 1.5** checkpoint from the same manager. For structural modification also install **ControlNet v1.1 Canny** and **LCM-LoRA SD 1.5**. The panel automatically uses managed files; you can continue to choose manual routes already configured. Each tab shows source, author, license and attribution and requires confirmation before download; files are checked for size and SHA-256, with progress, cancellation, and the ability to retry.

**FLUX.3 Image Klein** remains manual and has a separate license from FLUX.2: commercial outputs are only permitted to users who fall within the definition of “Qualifying User” and comply with all terms. **Qwen-Image 2.1** is not in the installable catalog: the official license allows non-commercial use and requires a separate agreement for commercial use. In the generator you will find a note and the **Profile License** button. Files are downloaded from the sources shown and saved in `%LOCALAPPDATA%/AutomAzioneHC/models`; they are not part of the app or the installer.

Open **Image → Generation History…** to see previews, prompts, references and parameters of images already created. From the generator you will find the same **History…** button. Select an entry and choose **Reuse prompt and reference** or **Use result as reference**: the values ​​are reloaded into the generator, which does not start on its own. Previews are loaded when you scroll through the gallery; Missing files or corrupted entries are ignored. History also reads old parameter files without image reference.

**Image → Edit Image While Maintaining Structure (ControlNet)…** opens a separate flow for editing a photo while maintaining its structure. Choose a file or use a copy of the open composition, describe the change, adjust the strength of the transformation and that of the structural constraint, then press **Update Preview**. LCM fast mode is active at start (6 steps, CFG 1); disabling it uses 20 steps, CFG 7 and the Euler sampler. The initial seed is 97531. The transparency box tries to keep the original alpha. ControlNet can cut out new parts that leave the initial shape. The preview is at most 512 px; **Add as new layer** inserts that resolution, without automatically enlarging it. You can then use the existing magnification. The result depends on the model and parameters: the quick preview does not guarantee final quality or perfect editing. No templates are downloaded while the panel is idle or when you press the preview button; install engine, SD 1.5, ControlNet Canny and LCM-LoRA from the manager in advance.

Engine and models can be on E:, on another disk or on an external disk. Select them with **Browse**: they are not copied to the project folder. Paths are saved per profile in `%LOCALAPPDATA%/AutomAzioneHC/config/generation_config.json`, outside the repository; the file may contain different paths on different computers. The profile catalog is configured with `AUTOMAZIONEHC_AI_CATALOG` (the compatible variable `SCONTORNO_AI_CATALOG` is still accepted). In the absence of a variable, the app uses `%LOCALAPPDATA%/AutomAzioneHC/config/profiles.json`. The menu reads installed profiles and paths without starting downloads. Shows if the files are incomplete or verified but not yet tested on the engine. Generator and template files do not need to be added to the repository. A copy of the program on another computer remains usable even if these paths do not exist; install SD 1.5 or FLUX.2 from the manager. FLUX.3 and Qwen-Image remain manual configurations with specific license.

- **From text:** write the desired description, preferably in English, choose dimensions and press **Generate**.
- **Transform Image:** Choose a photo or press **Use Open Composition** and describe the result. With SD 1.5 adjusts **How ​​much to change**: low values ​​preserve the original more; others reinterpret it. FLUX and Qwen receive the image for reference and apply the written instruction; Qwen preserves the transparency of the source image.
- The initial values are SD 1.5: 20 steps and CFG 7; FLUX.2 Klein: 4 steps and CFG 1; FLUX.3 Image Klein: 16 steps and CFG 1; Qwen-Image 2.1: 40 steps and CFG 6. You can change them. FLUX and Qwen use `euler` and `--offload-to-cpu`. The dimensions must be multiples of 32 for Qwen and 64 for others, between 256 and 1024. The photo is adapted to the chosen dimensions.
- Qwen-Image 2.1 uses Q4 weights and requires more system memory than other profiles. With 16 GB of RAM the engine can run out of RAM, even with active offload; reduce the resolution and close other applications if the calculation does not start. **Low memory configuration for Qwen** is active from the start: limit VRAM to 5 GB, assign diffusion to Vulkan and text encoder, visual encoder and VAE to CPU, disable batch CFG, enable VAE tiling and leave Flash Attention on auto. Encoding text and images can take over 20 minutes. You can uncheck to use automatic backends and keep encoders on the GPU; the first attempt terminated due to insufficient Vulkan memory during encoding. These options reduce VRAM usage but do not guarantee that every resolution will be runnable: Qwen also requires a lot of RAM and can exceed the available 16 GB.
- For FLUX.3 write a complete caption describing subject, setting, composition, light, style, colors and details. An automatic rewriter is not downloaded. For Qwen, if you want a transparent result, explicitly ask for an RGBA image with a transparent background in the prompt.
- **Seed -1** uses random variation; a fixed seed allows you to repeat a test with the same configuration, within the limits of the engine and hardware.
- The bar indicates that the calculation is active, not an estimated percentage. During sampling it shows the steps read from the engine log; loading, encoding and decoding remain indicated as phases without invented percentages. **Abort** kills the engine and leaves the document unchanged.
- After the calculation, check the preview and press **Add as new layer**. The result is inserted at the origin of the current canvas without changing its size: if it is larger, part of the layer remains outside the canvas. The original remains on a separate layer. Ctrl+Z cancels insertion.

The images produced also remain in `cache/generated`, together with the parameters and the engine log; this folder is excluded from Git. To keep them on your laptop, export a PNG or save a `.aahc` project in a folder of your choice. The panel configuration does not install the engine or download the model: without those components it displays a message and the editor maintains normal functions.


Open **Start.cmd** with a double click. After this update, close and reopen the program. The GitHub copy contains the sources: follow the installation section before the first launch. Python environments, Tcl/Tk runtimes, templates, test images, and personal presets are not included.

## Really cut out and erase

1. Press **Open**, choose a photo, then **Recognize subject**. The recognition creates a green selection without changing the photo.
2. Adjust the mask parameters and the transparency of the outline band, then press **Clear AI Background**. The clipping is applied to the pixels of the layer, preserving the semi-transparent edges. To do it again with different parameters, first use **Undo**.
3. Alternatively, **Select AI Subject**, **Invert Selection**, **Clear Pixels** completely deletes the selected background pixels. This hard erasure does not preserve the soft transparencies of the AI ​​mask.
4. Export as **transparent PNG**: the file contains the current composition of the visible layers, without recalculating the mask. **PNG on White** and **JPEG on White** purposely add a white background.

**Delete** actually resets the color and transparency of the selected pixels on the active layer. **Deselect** only deletes the selection. **Eraser** directly erases pixels. To recover them use **Undo**, which retains up to 12 changes. There is no longer experimental contour recoloring.

## Lasso, expansion and reduction

The toolbar offers two lassos: **Lasso 1** applies a shared selection across layers; **Lasso ∞** maintains an independent selection for each layer or frame. Click the vertices, then press **Enter** or double-click to close. **Alt** or **+** adds to the selection and **Ctrl** subtracts. Hold **Shift** to temporarily activate the magnet: the dots only enter when you click. **Ctrl+Shift** reverses the open path mode. **Esc** or right click cancels the lasso; **Delete** removes the last vertex. Ctrl+Z removes points one at a time.

## Panels

Right-click a tab to detach it in a window, hide it, reorder it, or move it to the other dock group. The **Hang up** button or the X in the window returns you to the assigned group. **View → Panels** reopens the hidden ones. The program remembers the group, visibility, order and position of detached windows.

From **View → Workspaces** you can save the current layout with a name, load a saved one, delete it, or return to the default layout. A workspace stores groups and order of panels, hidden ones and detached windows with their position.

Set the number of pixels in the selection control, then press **Expand Selection** or **Shrink Selection**. The measurement is in pixels of the original photo, regardless of zoom. Only the selection is changed; then use Delete, Cut or Copy. Reduction can eliminate a selection thinner than the set value. **Undo** restores the previous size.

## Cut, copy, paste and layers

- **Ctrl+C** copies the selected pixels of the active layer to the program's internal clipboard.
- **Ctrl+X** actually copies and deletes them from the layer.
- **Ctrl+V** pastes them into a new layer, in the original position.
- **Ctrl+Shift+V** pastes them into the active layer. You can first select another level in the list.
- Use **Move Layer** and drag to change the position of the active layer.

The clipboard is internal to AutomAzioneHC: it does not allow direct pasting from or to other programs. The levels at the top of the list cover those below; you can create them, rename them, move them in order, hide them or delete them. If you delete from a higher level, content from a lower level may appear: for transparency, hide or delete that content too.

**Save Project** creates a `.aahc` file with modified pixels, layers, positions, visibility and selection. Reopen it with **Open** to continue. Previous `.scontorno` projects remain openable. It is the program’s native editable format. Exported image formats merge the visible layers; to export just one, hide the others. History and notes are not saved in the project.

## Navigation and control

Zoom wheel; **center button pressed and dragged** to move the view with any tool. **Fit** recenters the photo. With **AI Parameter Preview** active, the White, Dark Background and Transparency views show the proposed crop with the current parameters, without modifying the document. Press **Clear AI Background** to apply it before exporting. The box is deactivated after application: the views return to showing real pixels. You can deactivate it manually to compare the result with the document. **Mask** shows real transparency; **AI Mask** instead shows the AI ​​proposal, which may be different after manual changes.

**Ctrl+I** inverts the selection, **Ctrl+D** deselects, **Ctrl+A** selects the entire canvas, **Ctrl+Z** cancels. The sidebar is scrollable. One selection concerns the coordinates of the canvas; Copy, Cut and Delete act on the active layer.

## Downloads and performance

**Adaptive BiRefNet** is a more compact alternative, approximately 181 MB: uses senty-au's dynamic ONNX export, with native convolutions and BiRefNet Lite weights. **Automatic** tries 512 analysis pixels and, only in case of insufficient memory, retries 384 and 256. You can set a manual resolution among those proposed: to make it effective press Recognize subject again. Higher resolution can recover details but consumes more memory; it does not increase the final size of the file, which is always the original size.

**InSPyReNet** is the model initially selected. Before using it, open **External Components → Manage External Components…** and press **Install**; the download is approximately 377 MiB. Adaptive BiRefNet also installs from that window. The app shows author, license, attribution and source, verifies hash and size, and allows you to cancel or try again. Does not download templates on startup or when choosing a template. After installation the templates work offline. InSPyReNet parses to 1024 × 1024 and requires more memory; the resolution control above is ignored. On your current PC, it may help to close other programs; if you don't have enough memory, you can go back to adaptive BiRefNet.

The release variant currently only exposes InSPyReNet and adaptive BiRefNet, because the weights of the other rembg options do not yet have a provenance, revision and license fixed for the installation procedure. The original working copy has not been modified. Images are processed locally. Only one template remains loaded, with settings that limit copies and retained memory. Cropping and exporting may be slower for large photos. The aperture limit is 60 megapixels. Automatic selection preserves the dominant subject, which can include multiple objects.

## Reinstallation on another computer

### Installation of the release variant

Use the Windows x64 installer, which includes the app, Python, Tcl/Tk, and locked libraries. The installer configures thumbnails and file opening `.aahc` for the current user; It does not require administrative privileges and does not change the default app. AI models and video engines are not included: they are installed on request from **External Components → Manage External Components…**.

The logging helper is compiled for .NET Framework 4. Windows 10 and Windows 11 support .NET Framework 4.x; There is no need to download Python or install a separate .NET runtime on supported systems. [Microsoft: .NET versions included in Windows](https://learn.microsoft.com/en-us/dotnet/framework/install/on-windows-and-server).

### Booting from source

For development install Python 3.12 to 64 bits with Tcl/Tk from Python official site. From this folder run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\prepare-environment.ps1` - installs locked dependencies, but does not download AI models or engines. Boot with `Avvia.cmd`. Don't just copy the `.venv` to another computer: Python environments have local paths.

## Licenses and sources

The `LICENSE` file specifies the code files to which it applies; does not automatically extend the same license to models, dependencies, or assets. The scope of the license for the entire repository is still under review. The comparison with sources and conditions of use is in `RICERCA.md` and `THIRD_PARTY_COMPONENTS.md`. The development checkout sample images are from the public samples of [rembg](https://github.com/danielgatis/rembg/tree/main/examples) and are excluded from the release repository until rights are verified.

Adaptive model: [senty-au/BiRefNet_lite-ONNX-dynamic](https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic), license MIT, fixed revision `173d635935b93839608b9b9039da8d1d212471e9`. SHA-256 of the verified file: `1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391`. The app checks this fingerprint when it loads the model. Does not run remote repository code.

InSPyReNet: original project [plemeri/InSPyReNet](https://github.com/plemeri/InSPyReNet), MIT; ONNX conversion [yashmishra12/inspyrenet-onnx](https://github.com/yashmishra12/inspyrenet-onnx), based on the `ckpt_base.pth` checkpoint of the `transparent-background` 1.2.12 release, with weights declared unchanged. SHA-256 ONNX: `31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016`. The file is verified during download and before use. For commercial terms of images, please see **Commercial use of resulting images** in `RICERCA.md`.

## Level selection and magic wand

**Select Layer Pixels** loads the transparency of the active layer's pixels as a selection, excluding fully transparent areas and retaining partial values. It does not require AI recognition and respects the position of the layer on the canvas.

The green selection is also visible on **Dark Background**, **White** and **Transparency**. **Expand Selection** and **Shrink Selection** retain the chosen view and are no longer overridden by the AI ​​selection. Turn on **Preview Selection Clipping** to temporarily hide everything outside the selection; turn it off to see green again. It's just a preview: to modify the pixels use Delete or Invert and Delete; saving exports the actual document.

With **Wand 1** or **Wand ∞**, click or drag over the areas to select. The **0–255** tolerance determines how much colors can differ; **Contiguous areas only** limits the result to the area connected to the clicked point. **Alt** or **+** adds, **Ctrl** subtracts; a press of **Shift** switches the +/− mode. You can also choose **New Selection**, **Add** or **Subtract** in the Properties. The suffix 1 indicates shared selection; ∞ stores one selection per layer/frame. The comparison uses the layer's pixels, not the preview background color.

## Take colors from another layer

Select the layer to fix and the pixels to recolor. Press **Get colors from another layer…**, choose the source layer and the maximum distance in original pixels, then **Apply colors**. The program copies RGB from the closest not completely transparent pixel of the source layer, respecting the position of the two layers on the canvas. A pixel at the same position takes precedence; with zero distance only overlapping samples are used. Pixels without a sample within the distance remain unchanged. The transparency of the active layer and the source layer do not change. The source can be hidden. **Undo** restores previous colors. The selection remains available; **Deselect** removes the green to see the result better. To avoid copying a halo already present in the source, prepare that layer by first eliminating unwanted pixels.

## Adjustments, palette, and eraser

The **Brightness / Contrast / Color…** button in the sidebar opens a panel with Brightness, Contrast, Vibrance and three balances Cyan–Red, Magenta–Green and Yellow–Blue. Values ​​start from zero. **Preview** shows adjustments without changing the document; **Apply** records them on the active layer, **Cancel** closes without applying, and **Reset** returns the controls to zero. After applying you can use Ctrl+Z. Transparency remains unchanged. If a selection exists, only that area is corrected; otherwise the whole level. Deselect to see colors without the green. Color balance adjusts channels across the entire tonal range; it doesn't replicate all of Photoshop's controls for shadows, midtones, and highlights.

In the **COLOR & BRUSH** panel, choose a palette swatch or press **Color…** for the custom color picker. Use **Brush** to paint on the active layer. You can also paint on an empty layer.

**Brush**, **Eraser**, and **Clone Stamp** have independent settings. Choose a **Round**, **Square** or **Diamond** tip. In the **Brush / Eraser / Clone Presets** box, choose a preset to load it on the selected tool; enter a name to save a new one. **Default** is protected, other presets can be updated or deleted. With **Netto** the edge is dry; **Soft edge** fades it, adjusting the **Hardness**: low values ​​give a broad transition, high values ​​a sharper center. **Opacity** controls the overall effect of the stroke; **Flow** controls the accumulation of individual steps; with Eraser the result reduces alpha. **Spacing** 1 to 200% creates separate impressions based on diameter; at 0 the previous behavior remains active. Exceptionally long drags adjust spacing to limit work and maintain fluidity. If there is a selection the tools act only within it. Each drag is canceled with a single Ctrl+Z. Scroll down the sidebar to reach these controls.

## Brush slider and Color range

With **Brush** and **Eraser**, the circle under the slider shows the actual size on the photo, following the zoom and size control. With **Gradual**, the inner dashed circle indicates the sharpest core; the outer circle indicates the edge of the gradient. The existing control measures the radius in original pixels: the diameter of the circle is double.

**Color range…**, next to the button to take colors from a layer, opens a window with photo and mask. Click on the photo to choose a color; **Shift+click** adds a sample, **Ctrl+click** excludes a sample. You can also use the three mode buttons. **Tolerance / Gradient** widens the range: zero selects the exact color, larger values ​​include similar colors with a smooth transition. White indicates full selection, gray partial selection and black exclusion. Completely transparent pixels are always excluded.

You can sample the active layer or all visible layers, reverse the range, and replace, add, or subtract from the previous selection. **Apply Selection** only changes the selection; **Cancel** closes without modifying it. Ctrl+Z cancels the applied selection. The color adjustments, the brush, Delete, Cut and Copy respect the partial values ​​of the mask. This tool reproduces the core features of Color Range, not Photoshop's proprietary algorithm or its tone and skin tone presets.

### Choose the color in the range

The window distinguishes **PHOTO** and **MASK**. The black of the mask means “not selected”, it is not the sampled color. Now even clicking on the mask takes the color from the same position as the photo. The swatch pane shows the actual color, hexadecimal and RGB code. **Choose color…** allows you to directly choose any color without sampling it. By default, all visible layers are sampled; turn off the checkbox to limit yourself to the active level.

## New layout, pixels and layers

The interface uses a dark theme with quick tools on the left, image in the center, and **Layers**, **AI**, and **Properties** tabs on the right. The File, Edit, Image, Selection, Layers, View and Help menus allow you to reach the commands. The Properties tab contains size, opacity, palette and adjustments. The tabs are scrollable.

Zooming in from 100% and up, the pixels are shown without interpolation: they become clean squares. From **800%** you can view the **Pixel Grid**, which can be deactivated with the box above the image. The actual percentage appears in the document note. **Real pixels** brings to 100%, **Fit** centers the image. The zoom reaches 6400%; for large images only the visible area is rendered. The central button also allows you to move while zooming.

**Rename** or double click on the layer (or F2) changes the name. **Merge Below** (Ctrl+E) merges the active layer with the one immediately below it; both must be visible. **Merge visible** (Ctrl+Shift+E) merges the visible layers while keeping the hidden ones; the visible layers must be consecutive in order, otherwise reorder the hidden ones first. The commands preserve the result and transparency on the canvas, but the parts outside the canvas are eliminated by the merge. Ctrl+Z restores separate layers. Save a project before merging if you want to keep an editable copy.

## Color balance by tonal range

Use **Image → Color Balance…** or button on the Properties tab. The three tabs **Shadows**, **Midtones**, and **Highlights** each have their own Cyan–Red, Magenta–Green, and Yellow–Blue controls −100 to +100. The settings of the three tabs are added in the same preview; changing the card does not delete the other values. **Preserve Brightness** limits the change in brightness as it shifts colors; for colors out of gamut it reduces the saturation to maintain the light value. **Preview**, **Apply**, **Reset all** and **Cancel** allow comparison and confirmation. The selection is respected and the transparency is not changed. The algorithm is original, not an exact copy of Photoshop. The controls reflect those documented by [Adobe for Color Balance](https://helpx.adobe.com/photoshop/desktop/adjust-color/color-corrections/apply-color-balance-and-photo-filter-adjustments.html).

The dragged center button always moves the view, even with the strap open. Double clicking or Enter closes the polygon (at least three vertices are needed).

## Layer opacity and balance adjustments

In the **Properties** tab you will find **Layer Opacity**: 100% shows the layer fully, 0% makes it completely transparent. The change affects the entire layer, not just the selection, and preserves the original pixels. By changing the level the control shows the value of that level. The exported PNG respects opacity; the `.aahc` project retains the editable value. Ctrl+Z cancel. Eraser opacity remains a separate control.

In **Color Balance**, each Shadows, Midtones, and Highlights tab now also contains **Brightness**, **Contrast**, and **Vibrance of this range**. You can adjust color and these three values ​​in the same preview, with independent settings for the three tonal bands. The selection, if present, limits the intervention area. **Preserve brightness** preserves brightness during color shift; the added Brightness control can still intentionally change it. Apply confirm all together; Reset All restores all controls on the three tabs. These controls act on the tonal band, not on a single sampled color: to isolate a specific color, first create a selection with Color Range.

## Partial selections and performances

With the wheel, both enlargement and reduction keep the same point of the image under the cursor. The AI ​​preview and mask are reused as long as the document and parameters do not change; moving the view, changing zoom, or drawing lasso vertices does not repeat the AI ​​clipping. Close-up zoom and brushstroke updates are grouped together; enlarging renders only the visible area. Very large photos and actual adjustments may still require processing.

**Antialias loop** keeps edges partially selected, even when the outline passes between pixels. For a strictly clean edge, deactivate the checkbox before closing the lasso. **Feather Selection (px)** and **Apply Gradient** add a smooth transition to the existing selection; zero adds no nuance. AI recognition, Color Range and layer selection maintain partial coverage.

A pixel selected at 50% is not physically divided: the selection assigns coverage. **Delete** reduces its opacity by about half; selection at 100% eliminates the pixel and at 0% leaves it unchanged. **Copy** and **Cut** keep this coverage in the crop. Repeating Delete on the same partial selection further softens the pixel. Cutting and pasting partial edges can leave a semi-transparent combination: it is not the same as automatically reconstructing the original image. Actual transparencies are saved in the PNG and project; Ctrl+Z restores previous pixels.

This handling follows the antialiasing and feathering principle described by [Adobe for selection borders](https://helpx.adobe.com/photoshop/desktop/make-selections/refine-modify-selections/refine-and-soften-selection-edges.html) and selection values derived from transparency in the [Selection](https://developer.adobe.com/photoshop/uxp/ps_reference/classes/selection/) documentation. The app algorithm remains original. Expand/Shrink uses the geometry of the selection and, for fractional distances, interpolates the coverage between the two adjacent full distances, creating partially selected pixels. You can add additional softness with Apply Gradient.

## Delete on the lasso and tenths of pixels

With the lasso still open, **Delete** removes the last stitch; by pressing it repeatedly you go back point by point. Does not erase pixels while open vertices are present. Close the lasso with double click or Enter; then Delete deletes or dims the selected pixels as before.

The **Selection Border** control accepts steps of **0.1 pixels**, including 0.1–1.0 and larger values, such as 1.5. You can write either `0.1` or `0.1`. Expand and Shrink change the selection, without changing the image. Fractions are represented by partial pixel coverage: 0.1 expansion adds approximately 10% selection in the adjacent band; reduction 0.1 reduces edge coverage. The mask has 256 levels, so the value is rounded to this precision. The operation is relative to the current selection; Ctrl+Z cancels it. To try different values ​​on the same selection, first undo the previous attempt.

## Mouse Zoom, Fill and Continuous Lasso

The wheel zooms in and out around the point under the mouse, keeping it in the same position in the view. **Fit** remains the command to recenter the entire image.

**Fill** uses palette color and opacity in Properties. Left-click in the area: the tolerance determines similar colors to fill; Only contiguous areas limits the intervention to the area connected to the click. The existing selection further limits the padding and maintains partial coverage. To fill the entire selection, without comparing colors, use **Edit → Fill Selection**; without selection this command fills the entire level. The fill affects the bitmap area of ​​the active layer and is canceled with Ctrl+Z.

For the lasso: **left** adds a vertex; holding it down and dragging adds approximately **six points per second**, plus the final point on release. **Right** cancels the open path, **center dragged** moves the view; use Enter or double-click to close the outline. **Delete** removes the last vertex. **Ctrl+Z** undoes an added point or restores a removed point; after right clicking it recovers the previous path, even if it was not closed. Immediately after closing, Ctrl+Z reopens the path to continue editing. A new path without Shift/Ctrl replaces the previous selection; Shift adds and Ctrl subtracts when closing the new outline.

## Lasso colors and update during brush strokes

The opened path is **blue** in addition mode (Shift to first point), **red** in subtraction mode (Ctrl to first point), green when replacing the selection. Lines and vertices use the same color. Dragging adds about six points per second, plus the final point on release.

The update is no longer postponed by each subsequent movement: during the drawing it remains programmed at short intervals. Brush and Eraser reuses a bitmap for the entire brush stroke and updates the composition only in the modified area. Ctrl+Z still retains the entire pre-drag state. Actual speed still depends on photo size, zoom and number of layers.

## Layers with the mouse and merging the selected ones

In the **Layers** list, click a name to select it; **Ctrl+click** adds or removes layers from the multiple selection. Drag a selected layer into the list to change the order: if you have more than one selected they move together, maintaining their relative order. With **Move layer** instead drag on the canvas to move the images of the selected layers together. Ctrl+Z cancels both moves.

Double clicking on the name, **Rename** or F2 opens a field directly in the level row: **Enter** confirms, **Esc** cancels; exiting the field confirms the name. A separate window does not appear.

**Merge Selected** in the Layers tab or in the Layers menu merges only those chosen with Ctrl; you need at least two levels, all visible. The others remain separated. The merge maintains opacity and transparency and is placed at the position of the topmost selected layer. If among those chosen there are other unselected layers, this new position can change the overlaps: Ctrl+Z always restores the previous structure. Parts outside the canvas are deleted by the merge, as in other merge commands.

Multiple selection affects reordering, moving with the Move Layer tool and Merging Selected. Brush, erasing and adjustments continue to act on the active layer, i.e. the last one selected.

## Middle key, scroll and delete on layers

The dragged **center button** always moves the view: it no longer closes the loop. To close it use **double left click** or Enter. The vertices of the lasso remain open when you move the view.

On the image, **Ctrl+wheel** scrolls horizontally right/left; **Shift+wheel** scrolls vertically up/down. Without modifiers the wheel keeps the zoom anchored to the mouse. If you press both modifiers, horizontal scrolling takes precedence.

In the Layers list, **Delete** deletes the selected layers, even more than one chosen with Ctrl. The selection must have focus in the list (click a level). Ctrl+Z restores them. If you delete all the layers you are left with a transparent empty layer. When the focus is on the canvas, Delete instead continues to remove a point from the open loop or delete selected pixels. During renaming, Delete acts on the text, without deleting the layer.

## Automations

The **Automations** tab runs this sequence on the active layer:

1. Always recognize subject with **InSPyReNet**.
2. Reverse AI selection.
3. Erases the selected pixels.
4. Select pixels from the resulting layer, maintaining partial transparency values.
5. Invert this new selection.
6. Expand the selection border by **1.5 px** (stepwise adjustable value of 0.1).
7. Clear again.

The second selection comes from the pixels left after the first deletion. The initial AI mask is not reused for the second pass. The result corresponds to the same manual operations of the program; the two cancellations preserve the partial coverage values.

The model is fixed to InSPyReNet, regardless of the one chosen in the IA tab. The mask parameters in the IA tab are applied to the first selection; with the initial values ​​shown in the interface the mask remains natural. The only option **Check: Pause after all selections** is found immediately after recognition: if active, the automation stops after creating the AI ​​selections, so you can check and correct them before pressing **Continue from selections**. There are no pauses or check marks after deletions. You can add, reorder, activate, deactivate and remove steps. Deletions can be added multiple times and each retains its own count. Distances accept values ​​between 0 and 200 pixels, even with the decimal point. All mask parameters can be adjusted directly in Automations and are the same as on the AI ​​tab: thresholds, edge, gradient, band and transparency, as well as halo correction. **Restore Basic Sequence** restores the selection and cleanup flow with 3 Delete, layer pixel selection, second inversion, 0.2 px expansion, and a delete; the control pause remains active. **Save configuration** preserves steps, order, expansion, AI parameters and halo correction for future launches.

Press **Run Automation** to apply all steps. A single **Ctrl+Z** cancels the entire sequence. Other layers, the position and opacity of the active layer remain unchanged. It is not exported automatically: check the result and use Export whenever you want.

### Comparison between automation and manual operations

After manual Delete and Cut, **AI Parameter Preview** now turns off, same as after automation. Previously it remained active and applied a second mask only on screen: edges and tufts could appear darker or more transparent than the real PNG. The two procedures now show the actual pixels, without this display difference. To compare, start from the same original, use the same parameters and the same zoom percentage.

With **Fix halos** off, deletions change the alpha and reset completely deleted pixels; they do not lighten the RGB of the remaining pixels. A white residue present in the original color may remain visible if the pixel is only dimmed. With halo correction turned on, the automation corrects RGB during the first inverted background erasure; this is an additional intervention compared to manual Delete. To play the pure manual sequence leave the correction turned off, as in the user's home screen.

## Repeated erasures and view preservation

The initial automation preset is **InSPyReNet → invert → Erase (3 Delete) → select layer pixels → invert → expand 0.2 px → Erase (1 Delete)**. Each deletion keeps its own count, from 1 to 100. Old presets with “First Clear” and “Second Clear” are automatically converted into these generic voices, maintaining order, counts and active states.

Subsequent erases use the same phase selection and further smooth partially selected pixels. The level selection is made only after completing all the deletions of the first phase. A Ctrl+Z cancels the entire automation however.

Manual Delete, Cut, Clear Background AI and automation maintain the chosen view: Dark Background, White or Transparency are not automatically replaced after deletion. The transparent PNG continues to save the real transparency, regardless of the background used to see the image.

## Video: frames, gallery and automation

The **Video** tab (or File → Open Video) opens MP4, MOV, MKV, AVI, WebM and other formats recognized by FFmpeg. In the Release variant, FFmpeg is not included in the installer: install it on demand from **External Components → Manage External Components…** (Video section, download approximately 170 MB), or use an FFmpeg executable configured on your PC. The read pulls all frames, numbered from **1**, into a local cache and generates thumbnails. The program only keeps the open frame and thumbnails of the current page in memory: the disk cache can take up a lot of space for long or large videos.

The list shows all frame numbers: select one to open it on the canvas. **Gallery of all frames** shows thumbnails, twelve per page, with Previous/Next; clicking a thumbnail opens that frame. You can use normal tools on individual frames; Moving to another frame keeps changes in cached projects. To keep work out of the cache, use Save Project or Export.

For processing, first configure the **Automations** tab, then under Video choose:

- **First frame** and **Last frame**: interval between the two values.
- **Every N frame**: 1 processes all; 2 processes one yes and one no; 3 processes one out of every three. With first frame 1, N=3 processes 1, 4, 7…; with first frame 2 processes 2, 5, 8…

Press **Automation on frames…** and choose a folder. The app creates a new subfolder containing the **transparent RGBA PNGs** of only the selected frames, keeping the original number in the name. The `sequenza.json` file records processed frames, interval, pace, fps of the video and parameters used. The automation reads the original video frames and uses the same engine as single images, with InSPyReNet and all passes and repeats configured. Manual changes made in the editor are not added to batch processing.

**Show processed frames, if available** allows you to compare the result and the original on the canvas. Skipped frames remain viewable as original. **Stop reading/processing** stops at first available pause between frames; an AI recognition already in progress must end. Already completed files remain saved and the summary records the interruption.

This version exports a sequence of images, not a new movie: audio and editing are not exported. Each frame is recognized independently; Temporal edge stabilization is not applied. The cache contains video frames and edit projects - don't delete it while the video is open. The `imageio-ffmpeg` wrapper is a Python dependency; in the Release build its GPL executable included in the wheel is excluded and the program uses the separately installed FFmpeg LGPL component.

## Crop with magnet and frame management

Choose **Crop** and drag onto the canvas; you can then move the edges of the box. **Magnet** snaps edges to nearby content, with adjustable distance in screen pixels. **Fit crop to content** includes all pixels with alpha greater than zero, even **1 to 255**, which are almost invisible: only completely transparent pixels are excluded. Enter or **Apply crop** confirm; Esc cancels the box. Ctrl+Z also restores the previous size.

In the Video tab you can select multiple frames with Ctrl, activate/deactivate them individually, activate them all or deactivate them all. Double clicking changes the activation. **Delete**, when the frame list has focus, removes the selected frames from the job; **Ctrl+Z** restores removal. The original video and original files remain preserved. Disabled or removed frames are excluded from automation.

**Overlay all active frames** shows them together as layers. The opaque parts of the upper frames can cover the ones below. **Activate only elaborates** helps to see the contours together. In this view, Crop applies the same frame to all active frames and preserves transparency. Turn off overlay to work on just one frame.

**Export active frames…** saves the active frames in the version shown (original or processed) in a new folder, including retained manual changes. Instead, automation continues starting from the originals. The gallery allows you to change the activation also from the thumbnails.

## Video projects, final saving and content filling

**Save Project** now includes the video session in the `.aahc` file: original extracted frames, processed results, individual frame changes, active/removed frames, current frame, overlay view and automation range. You can reopen it without depending on the original video or old cache. The file can be large because it contains frame images. Old projects only retain the document they already contained: to include the video you need to save it again from the open work.

In **Automations**, the final step **8. Export the result after automation** is optional and partly deactivated. Without this step the video processing keeps the results in the job cache, it does not ask for an export folder. Save Project to keep them in the project, or use **Perform Save/Export Only…** or **Export Active Frames…** later. By activating the final step, choose the folder before video processing. For a single image, the export opens once processing is complete. Save Configuration also preserves this preference.

The lasso is drawn with a thin line of one screen pixel, keeping blue for addition and red for subtraction.

Select the area to rebuild and press **Fill to contents of selection** in Properties (also in the Edit menu). **Automatic** chooses Navier–Stokes for smooth surfaces and PatchMatch for texture or detail; when it recognizes a long and thin line it uses the contextual reconstruction at the original scale, if the comparison area remains contained. **Standard** lets you choose the method from the menu below. The **Auto** source area looks for similar context near the edge, **Custom** uses green painted areas, and **Sample all visible layers** uses composite but applies the reconstructed pixels only to the active layer. Ctrl+Z cancel. PhotoCraft uses an EM/PatchMatch pyramid with overlapping voting; Scontorno continues to use PyPatchMatch/OpenCV and does not yet reproduce the entire PhotoCraft solver.

## Visibility of frames as layers

The video now opens in **Layers View: Show active frames together**. Activate All, Deactivate All, Toggle Selected, and the gallery boxes automatically update this composition. By deactivating all frames, the canvas becomes blank and shows the chosen display background. Click on the dot to the left of the frame to show/hide it directly. Selecting a row in the layers view does not hide other frames.

The frames are composed in ascending order: those with the highest number are on top. An opaque frame covers those below, just like an opaque layer; after the contour, the transparent areas allow you to see the other subjects. **Edit selected frame only** opens the single frame for working on. When you change the visibility again, the composition of the active frames returns and retains the single frame changes. The frames remain separate in the video session, without loading all the original layers into memory.

## Improved fill: texture and sampling

Under Properties, **Automatic** chooses Navier–Stokes for smooth surfaces and PatchMatch for textures or structures. The **Auto** source area uses a window sized around the selection; **Edge-like auto** restricts donors to areas whose color and contrast resemble the immediate context; **Rectangular** uses the margin you set. **Custom** opens a view of the image: green indicates the areas that can provide pixels and orange the selection to fill. Paint with the left to add sources and with the right to exclude them. **Auto Reset** returns to initial source; **Empty** clears the area and allows you to paint it from scratch. Only opaque pixels outside the selection are allowed; if there are none left, the program displays an error. Car similar to the edge returns to all valid donors if too few are found.

**Contextual Fill** is also available in the **Engine** menu. Use visible pixels around the hole to compare patches, but only copy from the allowed source area. For thin strokes, **Automatic** tries this route without reducing resolution when the estimated cost is limited. **Color Adaptation** applies to each patch a gain and an offset per channel estimated from the known context; the None/Default/High/Very High levels follow the principle documented by PhotoCraft. The contextual engine remains slower than PatchMatch and does not yet use its EM pyramid or the voting of all overlapping patches.

Detail Size (3–31 px; default 11) adjusts the size of the tiles. On the synthetic banded and striped sample described in `PERF.md`, 11×11 maintained pattern continuity better than 9×9; Different structures may require different values. Pixels completely outside the selection remain identical, and transparent or nearly transparent pixels are not used as the source. The Standard method reduces work areas above 640 px; contextual padding reduces those above 768 px only if the selection is not long and thin. Thin holes maintain resolution even if they are long - this can take longer. The filling remains undoable.

**Edge-like auto** takes PhotoCraft's documented idea of describing the contour with average color and local contrast and narrowing the source area, but the mask is a lighter estimate and does not include PhotoCraft's edge-sensitive clipping. The PyPatchMatch engine already uses a multiresolution pyramid and EM-like steps; PhotoCraft adds more swatch scaling options, such as color, rotation, scaling, and reflection. The results must be compared on the concrete content: on textures and structures the customized source can avoid sampling extraneous elements, while for uniform surfaces Auto may be more suitable.

## Standard / PatchMatch choice

In Properties → Content-Aware Fill → **Engine**, choose **Standard**, **PatchMatch** (PyPatchMatch 2.1.1, MIT), or **Contextual Fill**. The new engine uses context even when it can't copy from that area; it is not a replica of PhotoCraft's multiscale engine. PatchMatch remains a texture reconstruction, not a generative model capable of inventing semantically plausible objects. The Texture/Smooth Surfaces method affects Standard only. Detail size and Sampling area apply to all. Transparent or nearly transparent pixels are not used as a source and the result only changes the selection; partially selected edges are blended. Ctrl+Z cancel. The calculation is local and may take longer on large details and large areas.

References: https://github.com/mauwii/PyPatchMatch and https://pypi.org/project/PyPatchMatch/. The comparison concerns the principle of classical filling; it is not a certification of equivalence with Photoshop. Licenses of the engine and its dependencies are included in the program environment.

## Separate frames, position and animated selection

The ensemble video view now contains a separate layer for each active frame. After automation, only the actually processed frames are active: the skipped original frames are not automatically mixed with the trimmed ones. The project retains the saved composition, frame position, and dimensions after cropping. The cache keeps the originals for comparison, but does not add a second copy into the composition.

In Properties active **Select layer / frame by clicking on the canvas**. With Navigate or Move Layer, one click selects the top layer with a non-transparent pixel under the mouse; drag to move it. With the canvas active, the arrows move the selected layers by 1 pixels, Shift+arrow by 10 pixels. List selection continues to work even with the checkbox disabled. Frames are also listed under Layers in the ensemble view. To limit memory, this view supports up to 240 million total active frame pixels.

The selection is shown with an animated dashed black/white outline, without the green tint. The animation updates only the edge, it does not recalculate the image. The selection mask and its gradient remain unchanged.

## Copy and paste between projects

Select one or more layers/frames in the list, or with the layer selection tools on the canvas, and use **Ctrl+C**. **Ctrl+V** creates separate copies in the current project, maintaining pixels, position, visibility and opacity. You can open another project or create a new one before pasting: the program's internal clipboard remains available as long as the program remains open. In layered video view, pasted copies become new frames in the session. With a pixel selection and a selection/touchup tool, Copy continues to copy the selected portion of the active layer. The clipboard is internal to AutomAzioneHC: this command does not automatically transfer the content to other applications.

## Independent selections and pause Control

**Independent selections per layer / frame** are active by default. Moving to another layer in the ensemble view shows its selection; snare, wand, expand and shrink change that of the current layer. The **Independent selection (lasso)** button in Properties activates this mode and the lasso. Uncheck the box to use a common selection.

Under Automations, turn on **Control: Pause after all selections**. For videos, the program first recognizes the subject of all active frames in the interval (respecting Every N), then stops without deleting pixels. Select frames or layers in the lists and fix your selections. Press **Continue Automation**: Deletions, optional common cropping, and optional export use the correct masks without repeating recognition. In a normal image project the control recognizes all visible layers and allows you to correct them separately. The parameters of the subsequent steps are those of the start of the control. The checkbox must be active together with the recognition step to create the pause.

Independent masks associated with layers in the document are included in the saved project. The pause and the Continue button belong to the current session: opening another project cancels the pending continuation. In videos, muting or deleting a frame while checking excludes it from continuation.

## Fractional feathering and partial selections

The normal white/black outline indicates the areas selected at least at 50%; a second animated red dashed outline shows the selected zones between 1/255 and less than 50%. The lasso with **Antialias Lasso** active calculates the coverage with 8×8 samples in the center of the pixel fractions: a rectangle covering half a pixel produces 128/255 selection and Delete attenuates its alpha, rather than erasing it entirely. With antialias disabled the selection remains clear.

Lasso: hold **+** (also on the keypad) or **Alt** to add; **Ctrl** subtracts. Shift is no longer the lasso add modifier. The cursor is a cross with a circle in the center, and the +/− symbol next to it indicates the modifier. While dragging the lasso accepts up to 60 points per second, depending on mouse events; single-click, double-click close, and right-click cancel remain available.


The lasso only updates the path during the movement, without rebuilding the preview. Alt or + add, Ctrl subtracts; the symbol changes when the button is pressed. The purple erase area uses ten gradations: light when Delete removes little, dark when it removes a lot. The 0% remains colorless; 100% is the darkest purple. The gradations indicate the coverage of the selection for one press of Delete.

The purple gradations are separated by one-pixel black outlines on the screen. Dragging out of layer and frame lists no longer triggers unintentional auto-scrolling.

Color-based erase intensity: 10% yellow, 20% green, 30% red, 40% blue, 50% orange, 60% purple, 70% white, 80% black, 90% brown, 100% grey. Legend visible above the image; zero without color. The outlines of the bands alternate purple and black and move; the main outline remains black and white. The percentages are indicative, rounded to the nearest ten.

Update: 70% Pink and 80% Light Blue replace White and Black. The animated outlines alternate between the color of their percentage and black. Opaque colors shows the bands without transparency; by deactivating it they become semi-transparent again. The red outline has been removed.

Each color has a box to hide or show that band without changing the selection. Bands detail 1–10% sets the percentage distance of the internal contours; 1 distinguishes each percentage point. The readout under the cursor shows actual coverage. Lasso intensity 1–100% determines the selection created: for example 25% partially selects pixels; antialiasing further smoothes edges.

Show only selected, present in Layers and Videos, isolates all selected elements in the preview, even if they are deactivated. The original visibility and active frames do not change; removing the check returns normal vision. Multiple selection is supported. Selected frames that are not yet loaded are loaded upon first use.

The arrows in the layer list update the layer/frame shown. Shift in the lasso reverses addition and subtraction and the blue/red color of the path. The lasso has a thin white border on a dark background or black on a light background. The 0% White box is always visible in the legend next to Gray and is selected by default. White on the image appears only when Color-Based Erase Intensity is on. The red outline has been removed. Fixed automation transition: old pixels do not overwrite new results, and coordinates of processed NPCs do not inherit old shifts.

Continue from selections can also be used without pausing Control: uses existing selections of active layers/frames, including those saved in the project, and skips AI recognition. For frames, use the current pixels (even cropped ones), without starting from the originals. Each active element to be processed must have a mask. The White 0% is in the legend next to the Grey. Shift in the lasso now works on a single press: it changes addition/subtraction and stays in the new mode until the next press.

Ctrl+Z gives priority to the open lasso: cancels one point at a time until it is empty, without first modifying the previous selection. Then the chronology of the actions resumes; a newly lassoed selection is reopened and its points can also be removed one at a time.

Levels: Enable All and Disable All change the visibility of the entire list; Ctrl+Z cancel. In video view the same buttons control all frames. Show Only Selected Frames is above the list on the Video tab. Open also directly accepts MP4, MOV, MKV, AVI, WEBM, M4V and GIF and starts loading frames.


## Local AI magnification

Press **Magnify AI** in the top bar. Choose the model and factor **2×, 3× or 4×**, then **Calculate preview**. The bar shows the percentage when the engine communicates it; during phases without measurable progress it remains animated. With multiple levels, the overall percentage takes their size into account. The comparison initially shows the entire image: on the left the conventional magnification, on the right the AI ​​one. Use the wheel to zoom on the mouse point and drag with the left or central button to move; the two views remain synchronized. «100%» shows the pixels at actual size and «Show all» restores the full view. **Apply to Project** zooms all layers, including hidden ones, and preserves names, visibility, opacity, positions, and selections. **Ctrl+Z** cancels zoom. After applying you can save the project or export normally.

- **General Real-ESRGAN**: First choice for general images; use Vulkan on the Radeon.
- **Real-ESRGAN anime**: Try it for illustrated characters and drawings.
- **Real-ESRGAN fast core**: Lighter network, 2×/3×/4× native factors. Installable templates are not included in the app or installer: they are downloaded on request from **External Components → Manage External Components…**. The models listed in «Additional models» and the official **Real-ESRGAN NCNN Vulkan** archive are available, which includes the general, anime and fast anime variants. Warning: The code and engine license does not clarify the commercial rights of Real-ESRGAN weights. Before using the results commercially, ask the authors for confirmation from the **Contact author** button in the Real-ESRGAN tab; the [official request #677](https://github.com/xinntao/Real-ESRGAN/issues/677) is still open. The installation does not grant commercial rights. Color is processed by AI and transparency is enlarged separately; Fully transparent pixel colors are extended by neighboring pixels before processing to avoid edge contamination. Halos already present in the visible pixels of the original can still remain.

The 4× models produce the native 4× result first and reduce it if you choose 2×/3×. The working limit is 60 megapixels, even for the intermediate result. The **Stop** button stops the calculation; PyTorch models finish the current portion.

This first integration works on image projects with layers. Direct processing of the entire video session is not yet linked: you can copy the frames into a new image project.

Sources: [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN), [trade clarification on weights #677](https://github.com/xinntao/Real-ESRGAN/issues/677), [HAT / Real-HAT Sharper](https://github.com/XPixelGroup/HAT), [SPAN HFA2k](https://github.com/Phhofm/models/releases/tag/2xHFA2kSPAN), [Spandrel](https://github.com/chaiNNer-org/spandrel).


## Additional models: light and heavy

The **Enlarge AI** list indicates **Light**, **Medium**, or **Heavy** next to each model. It is a processing load rating, not a quality rating.

| Model | Weight | Suggested use |
|---|---|---|
| SPAN HFA2k | Lightweight | Illustrations, native model 2×. |
| RealPLKSR HFA2k | Medium | Illustrations with blur/compression. |
| LexicaDAT2 | Heavy | Images generated with AI and textures. |
| Real-HAT Sharper | Heavy | Structures and materials with greater clarity and reconstructed detail. |
| ATD RealWebPhoto | Heavy | Photographs, buildings, structures and textures with perceptual restoration. |

For structures try **Real-HAT Sharper** and **ATD RealWebPhoto**, then **LexicaDAT2** if the image comes from an AI generator. These models can reconstruct or modify textures and small details; compare the preview to 100%.

**PyTorch calculation**: Auto chooses NVIDIA GPU when PyTorch detects it, otherwise the processor. You can force Processor or NVIDIA GPU. This setting affects SPAN, RealPLKSR, DAT, Real-HAT, and ATD; Real-ESRGAN uses its own Vulkan engine. Heavy models also run on the processor, but can take a long time.

On your Windows desktop with NVIDIA, close the program and run **Prepare GPU NVIDIA.cmd** in the program folder. The command installs PyTorch CUDA from the official repository, then shows if the GPU is available. Requires a 12.8 CUDA compatible card and driver. Restart the program and leave Auto or select NVIDIA GPU. The desktop GPU was not tested by this installation on the laptop.

**Tiles (px)**: 64 reduces memory used; 128/256 can speed up processing on the desktop, but require more memory. The model remains in memory to avoid reloading the weights for each level; by changing the model the previous one is freed.

In the Release variant, **SPAN HFA2k**, **RealPLKSR HFA2k**, **LexicaDAT2**, **Real-HAT Sharper** and **ATD RealWebPhoto** are downloaded as single files; the **Real-ESRGAN NCNN Vulkan** archive installs the engine and its models. Everything is managed from **External components → Manage external components...**, in the user data area `models/upscale`; the files are not in the repository or installer. SPAN HFA2k works at 2× and scales for 3×/4×; the other PyTorch models work at 4×. The Real-ESRGAN board warns that the commercial rights of the weights are not clarified and offers the link to ask the authors. For RealPLKSR the tab shows the discrepancy between `CC BY 4.0` and `CC-BY-0.4`. Transparency remains processed separately.

Weight sources: [SPAN HFA2k](https://github.com/Phhofm/models/releases/tag/2xHFA2kSPAN), [RealPLKSR HFA2k](https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample), [LexicaDAT2](https://github.com/Phhofm/models/releases/tag/4xLexicaDAT2_otf), [Real-HAT](https://github.com/XPixelGroup/HAT), [ATD RealWebPhoto](https://github.com/Phhofm/models/releases/tag/4xRealWebPhoto_v3_atd).


### Progress and view of the selected
During cropping, a percentage for the current recognition phases and an animated indicator appear. AI analysis is a one-time call: the percentage remains on the analysis stage until the model returns the mask. In videos these phases refer to the individual recognition, not the total percentage of frames. The “Show only selected” view processes only the selected layers, even if they are hidden. Changing between already loaded frames does not reread the files and does not recompose all the other layers.


### Panel interface
The tools are on the left and the canvas occupies the center. On the right, Layers and Video are in the top panel; AI, Properties, Selection and Automations are in the bottom panel. Drag the dividers to change the width of the canvas and the height of the two panels. The properties show the controls of the active tool; intensity, colors and borders of the selection are in the Selection tab. Layer Opacity is in the Layers tab. Copy, cut, and paste remain in the Edit menu and available with shortcuts.


### Resume after an error during video automation
Press «Continue after error…» in Video or Automations. The program retries the failed frame using the same parameters, reusing already retained selections, and skipping completed frames. The «Continue from selections» button also resumes a pending video error. The work remains in the same folder: selections and progress are saved to disk. After a reboot, open the original video/project, press «Continue after error…» and choose the folder containing sequence.json. Old sequences without resume.json can be recovered when the original video is still available: saved frames are retained, while old unsaved masks need to be recognized again. Do not change videos while shooting. If you continue to run out of memory, free up RAM before trying again.


### Quick lasso closure
Lasso maintains 8×8 antialias sampling and the same partial pixel precision, with a vector calculation that avoids repeatedly scanning all segments. Closing the lasso updates the selection without recomposing layers or recalculating the AI ​​preview. Percent color calculations are performed only when the related display is active.


### Play the frame animation
In the Video tab, press «Play animation…». The window shows the active frames one at a time, in video order, with the currently available changes. You can use Pause/Play, Stop, Previous/Next, scroll bar, FPS and Repeat. The background can be transparency, white or dark. Playback is a preview and does not change the project or your selections. Frames are read with separate processing with a limited cache.

### Automating an image folder
Open the Folder tab and press «Load image folder…». You can include subfolders. The list loads files without keeping all pixels in memory at the same time. Set the steps and parameters in the Automations tab, then press «Dewdrop all images». This automation treats each image separately and respects the Control box. If cropping is on, it fits the contents of the individual image, including semi-transparent pixels. «Save PNGs in the destination folder» chooses between saving in the indicated destination and temporary storage in the work; «Export results...» allows you to save them later. The results are always PNG RGBA and are collected in a new subfolder. Duplicate names receive a number; the originals remain intact. Double-clicking in the list opens the available result or the original. You can stop processing after the current image and resume with «Continue folder», even after a memory error. Already completed images are skipped. Unreadable files are reported in the list and the others are still processed.


### Checking images in a folder
Turn on “Control: Pause after all selections” in the Folder or Automations tab – it's the same option. Starts folder contour. First all the subjects are recognized and the relevant selections saved; deletions and final NPCs await your confirmation. The first image opens: fix the selection with the lasso, then double-click the other images in the list to check them. Corrections are stored separately for each file. Press «Continue folder» or «Continue from selections» to apply the following steps without redoing the recognition.

### Automation on a single frame
Select the frame and press «Automation on selected frame only» in the Video tab, or «Run on selected frame only» in Automations. It also works on a hidden frame, without processing the other frames or changing which ones are active. Uses the current parameters and, if Control is active, stops to correct the selection of that frame. Single frame cropping maintains the common dimensions of the document and aligns the result to the position of the content.


### Automation presets
At the top of the Automations tab you will find AUTOMATION PRESET. Choose a name in the list to upload it; to save the current settings write a name and press «Save preset». To update a preset use the same name and confirm the replacement. To delete it, select it and press «Delete preset»: the settings currently applied remain active. Presets are stored in the automation_presets.json file and remain available after the program is closed. The «Default» preset contains the standard sequence (InSPyReNet, 3 Initial deletion, 0.2 px expansion, 1 Final deletion, neutral AI parameters). It is always available: it cannot be overwritten or deleted. If there was already a saved configuration, it is also retained as «Previous configuration». Each preset retains all steps, AI parameters, Delete repeats, expansion, Control pause, independent selections, halo correction, cropping, export, format, save folder and “every N frames” interval. File paths and the first/last frame of the current video are not part of the presets. “Save configuration” continues to save settings for use at startup.


### Wand: addition, subtraction and slider
Select Wand and use «Wand Mode» in Properties: New Selection, Add + or Subtract −. As in the lasso, hold Alt or + to add and Ctrl to subtract; a press of Shift swaps addition and subtraction. The circle and cross pointer shows the active symbol and adapts to the lightness/darkness of the image. The wand uses the current tolerance and “Contiguous Areas Only”. Detection maintains the same results and treats totally transparent areas separately. Subsequent clicks reuse layer data when possible and update the selection without recomposing all layers. Ctrl+Z undoes the last selection change.


### Temporary magnetic lasso and Ctrl+Shift
In the lasso, hold Shift to snap the path to the active layer's nearby image edges, both color and transparency. Move the pointer while holding Shift to see the snap point, then click to add a single point. Moving without pressing the button only shows locking. By holding down the left button and moving the mouse, magnetic points are added continuously as in the normal lasso. Releasing the button adds no extra points. When Shift is released the normal stitched lasso returns. The letter M and the yellow dot indicate the magnet and the attachment position. You can adjust the radius in the Selection options, expressed in pixels on the screen. In an area without a nearby edge the point follows the mouse. The exchange between addition and subtraction of the current loop is done with Ctrl+Shift, once per press; the combination works in both orders. Press it again to reverse again. Each new lasso without Alt or Ctrl starts as a new green selection. Alt/+ starts addition, Ctrl starts subtraction. The wand maintains its previous exchange with Shift. Ctrl+Z undoes the magnetic points one at a time.


### Magnet tolerance: color and opacity
In the Selection tab, under the magnet radius, you will find two independent boxes: «Color difference (0–255)» and «Opacity difference (%)». Turn on color only, opacity only, or both. With both active, all that is needed is for the edge to exceed one of the thresholds. By deactivating both there is no locking. The numbers indicate the minimum difference between neighboring pixels: a low value intercepts weak edges, a high value requires greater contrast. Color uses the maximum difference of an RGB channel; opacity is expressed in percentage points. Transparency differences are also not counted as color differences, and hidden colors of fully transparent pixels are ignored. Zero accepts any actual difference, but does not capture a perfectly uniform area.


### Change the stitches of the open lasso
With a path still open, Alt+clicking near a line places a point on the line. Alt+dragging near a point moves it, without adding more points. You can also place a point on a line and drag it right away. The pointer shows + on the line and an arrow on the point. The snap zone remains easy to select with each zoom. Ctrl+Z cancels insertions and movements; Ctrl+Shift maintains the switch between addition and subtraction.


### Updated keys and lasso presets
Alt+click on a line inserts a point; Alt+drag on a point moves it. Ctrl+click on an existing point deletes it. Ctrl+Z also cancels the removal. Shift holds the temporary magnet and Ctrl+Shift swaps addition/subtraction. In the Selection tab you will find «Lasso PRESET»: save as, load from the list and delete customized presets. By default it is always available and protected. The presets are independent from those of the automations, persist in the lasso_presets.json file, and include antialias, gradient, lasso intensity, magnet radius, thresholds, and color/transparency boxes. They do not store the track or points. The difference in opacity is a difference in alpha (real transparency): a white and a black pixel both opaque at 100% have the same opacity. For their border turn on Color. The Transparency criterion instead finds transitions between opaque, semi-transparent or transparent pixels, if the variation between neighboring pixels exceeds the threshold. AI preview and selection colors do not change the alpha of the layer: the layer may still be entirely opaque before clipping.


## Contents of the GitHub copy

Contour templates and zoom components are explicitly downloaded from **External Components → Manage External Components…**. The catalog offers **SPAN HFA2k** for anime and illustrations (light, 2×), **RealPLKSR HFA2k** (medium, 4×), **LexicaDAT2** for AI images (heavy, 4×), **Real-HAT Sharper** for structures (heavy, 4×), **ATD RealWebPhoto** for photos and textures (heavy, 4×) and the **Real-ESRGAN NCNN Vulkan** archive for general/anime. For Real-ESRGAN the commercial rights of the weights are not clarified; the tab shows the notice and the link to the authors. For RealPLKSR the manager warns about the discrepancy between the license statements. The files are saved in the user's template area and are not included in the installer. The manager shows source, author, license and attribution, checks hash and size, allows you to cancel or retry and uninstall components. The old entries Real-CUGAN Pro, SPAN Nomos8k and HAT-S do not appear in the menu because files and conditions of their weights have not been verified for in-app download; details remain in audit `THIRD_PARTY_COMPONENTS.md`.

## Lasso controls, history and opening by dragging

**Multiple documents in the same window:** Open / Ctrl+O allows you to select multiple images or projects together (Ctrl/Shift in the file window). You can also drag multiple files onto the canvas: each opens in a tab above the image. Click a tab name or use Ctrl+Tab / Ctrl+Shift+Tab to switch documents. Each document maintains its own layers, selections, open loop, view, zoom, AI preview, Undo/Redo and History. The clipboard remains shared for copying and pasting between documents. Opening the same file again takes you back to its tab without reloading it. During processing, the card change waits for completion, so the result remains in the correct document.

The asterisk next to the name indicates unsaved changes. Close the active tab with ×, Ctrl+W or File → Close Tab; you can also close it by middle clicking on the name. If it contains changes, the program asks you to save them, discard them, or cancel closing. A canceled or failed save leaves the document open. Documents remain in memory during the session: save projects before exiting.

**Straight lasso lines and preview:** After the first point, a dotted line shows the segment up to the next point before the click. Hold down the spacebar to constrain its corner. In the Selection tab choose «Angles with Space · step (°)»: 15°, 30°, 45°, 60° or 90°; the initial value is 45° and is also saved in the lasso presets. With 90° you get horizontal/vertical lines; with smaller steps you also get the corresponding diagonals. The cursor shows the end point and angle. You can click to fix it or drag: dragging with Space creates a single straight segment, which can be undone with Ctrl+Z. Releasing Space returns the lasso free. The angular constraint has priority over the Shift magnet as long as Space is held down. In text fields the space bar maintains normal typing.

**Reflect and Rotate:** in the Layers panel, in the Layers menu and in the right-click menu → Transform Layers you will find Flip Horizontal, Flip Vertical, Rotate 90° Clockwise and Rotate 90° Counterclockwise. They act on the entire selected levels; multiple layers are transformed together around the center of the group. They preserve RGBA pixels without resampling, transparency, opacity, visibility and layer order. The associated selections follow the transformation. Ctrl+Z cancels the operation on all layers together, Ctrl+Y restores it; the state also appears in History. The canvas maintains its dimensions. If you need more space for a rotation, extend it with Crop before transforming the layers.

**Clear selection:** Select one or more layers in the list and press Delete to delete the selected pixels on those layers. This also works while the Layers list has focus. An open lasso with at least three stitches is first closed. If independent selections are active, each layer uses its own saved selection; a layer without its own selection uses that of the active layer. Turn off the option to apply the same selection to everyone. Deleting multiple layer pixels is undone with a single Ctrl+Z and redone with Ctrl+Y. To delete an entire layer, use the Delete button in the Layers panel.

**Copy and paste a selection:** select the pixels in the active layer, press Ctrl+C and then Ctrl+V. If the lasso is still open, Copia closes it first. The selection also has priority with the Move tool or the Layers in Focus list. Ctrl+V creates a new selected layer and places it exactly above the original: use Move Layer to drag the copy. Ctrl+Shift+V instead pastes into the pixels of the active layer. You can also find Copy and Paste in the Selection tab, in the Edit menu and in the right-click menu.

**Duplicate Layer:** Press Ctrl+J or use the Duplicate Layer button on the Layers tab, the Layers menu, or the right-click menu. Duplicates selected layers in full, even if a pixel selection exists; preserves position, transparency, opacity and visibility. Does not edit notes. To copy entire layers between documents when you have an active selection, use Layers → Copy Entire Layers, then Ctrl+V in the destination document.

**Crop can also extend the canvas:** Drag an edge or corner of the frame beyond the image, then press Enter or Apply Crop. The added areas are completely transparent; existing pixels retain size and quality. You can extend to all four sides, or crop and enlarge different sides in the same operation. Ctrl+Z undo, Ctrl+Y redo. If the border snaps too close to the content, turn off “Magnet on visible pixels” in the Crop options.

- No modifiers: a new lasso creates a new green selection.
- Alt/+ to first point: add to selection. Ctrl to first point: subtract.
- Ctrl+Shift: Reverses addition/subtraction in the open loop, only once per press. Repeat the combination to reverse again.
- Shift held down: activates the magnet. Without Shift the lasso is normal.
- Space held down: constrains the angle of the line to the step chosen between 15° and 90°, with preview of the point and the angle.
- Ctrl+A, with the lasso tool: toggle “stitches only on hooked edges”. The option works exclusively while Shift is pressed; without Shift you can insert points freely, even outside the image. If the option is off, Shift continues snapping but allows free points when it doesn't find an edge.
- Ctrl+Z / Ctrl+Y: undo / redo, also lasso stitches. In the text fields the keys remain dedicated to writing.

The **History** button opens the editing history of the active document. Click a state to restore it; subsequent states remain available until you make a new change. Each document holds up to 12 pixel states and 150 selection/lasso steps, with images shared in memory. The history remains available by switching tabs during the session and is not saved in the project.

Drag one or more images from File Explorer onto the canvas or window to open them in separate tabs. The required component, `tkinterdnd2`, is included in the installation requirements; in its absence the program still opens and the Open button remains available.
