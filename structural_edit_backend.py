"""Small optional SD 1.5 ControlNet/LCM adapter for structural edits."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageOps

import generation
from app_paths import app_data_dir


ENGINE_ROOT = app_data_dir() / "ai"
CONTROL_NET = ENGINE_ROOT / "live-edit/controlnet/control_v11p_sd15_canny_fp16.safetensors"
LCM_LORA = ENGINE_ROOT / "live-edit/loras/lcm-sd15.safetensors"


def default_settings() -> dict:
    """Return generation-compatible defaults, honoring a valid local SD config."""
    config_path = generation.CONFIG
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        config = {}
    profiles = config.get("profiles", {}) if isinstance(config, dict) else {}
    sd_config = profiles.get("SD 1.5", {}) if isinstance(profiles, dict) else {}
    if not isinstance(sd_config, dict):
        sd_config = {}
    if not sd_config and isinstance(config, dict):
        sd_config = config
    executable = Path(sd_config.get("executable") or "")
    model = Path(sd_config.get("model") or "")
    if not executable.is_file():
        executable = ENGINE_ROOT / "engine/sd-cli.exe"
    if not model.is_file():
        model = ENGINE_ROOT / "sd15-q4.gguf"
    settings = {
        "profile": "SD 1.5",
        "executable": str(executable),
        "model": str(model),
        "llm": "", "vae": "", "llm_vision": "",
        "prompt": "", "negative": "", "width": 512, "height": 512,
        "steps": 6, "seed": -1, "strength": 0.4, "cfg": 1,
        "sampling_method": "lcm", "offload_to_cpu": False, "low_vram": None,
        "control_net": str(CONTROL_NET), "control_strength": 0.85,
        "lcm_lora": str(LCM_LORA), "preserve_alpha": True,
    }
    return settings


def preview_size(source: Image.Image, max_size: int = 512) -> tuple[int, int]:
    """Choose a 64-aligned canvas close to the source aspect ratio, within max_size."""
    if not isinstance(source, Image.Image) or source.width < 1 or source.height < 1:
        raise ValueError("Serve un’immagine di partenza valida.")
    scale = min(max_size / source.width, max_size / source.height)
    scaled_w, scaled_h = source.width * scale, source.height * scale
    # Search aligned sizes and minimize aspect-ratio distortion, favoring larger canvases.
    choices = [(w, h) for w in range(256, max_size + 1, 64)
               for h in range(256, max_size + 1, 64)]
    ratio = source.width / source.height
    return min(choices, key=lambda size: (abs(size[0] / size[1] - ratio), -size[0] * size[1]))


def prepare_source(source: Image.Image, size: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    """Pad an RGBA source to the canvas and return white-composited RGB plus exact alpha."""
    rgba = source.copy().convert("RGBA")
    alpha = ImageOps.pad(rgba.getchannel("A"), size, color=0)
    white = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    white.alpha_composite(rgba)
    rgb = ImageOps.pad(white.convert("RGB"), size, color="white")
    return rgb, alpha


def generate_edit(settings: dict, source: Image.Image, stop, progress):
    """Generate one structural edit; original source is preserved in generation history."""
    if source is None:
        raise ValueError("Serve un’immagine di partenza per l’editing strutturale.")
    if not isinstance(settings, dict):
        raise TypeError("settings deve essere un dizionario.")
    run_settings = dict(settings)
    run_settings["profile"] = "SD 1.5"
    run_settings["preserve_alpha"] = bool(run_settings.get("preserve_alpha", True))
    return generation.generate(run_settings, source.copy(), stop, progress)
