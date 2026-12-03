"""Small optional SD 1.5 ControlNet/LCM adapter for structural edits."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageOps

import generation
from app_paths import app_data_dir
import external_components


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
    control_net = Path(sd_config.get("control_net") or "")
    lcm_lora = Path(sd_config.get("lcm_lora") or "")
    if not executable.is_file():
        managed_engine_root = external_components.component_path("generation-engine-vulkan")
        managed_engines = sorted(managed_engine_root.rglob("sd-cli.exe")) if managed_engine_root.is_dir() else []
        executable = managed_engines[0] if managed_engines else ENGINE_ROOT / "engine/sd-cli.exe"
    if not model.is_file():
        managed_model = external_components.component_path("generation-sd15")
        model = managed_model if managed_model.is_file() else ENGINE_ROOT / "sd15-q4.gguf"
    if not control_net.is_file():
        managed_control_net = external_components.component_path("generation-controlnet-canny")
        control_net = managed_control_net if managed_control_net.is_file() else CONTROL_NET
    if not lcm_lora.is_file():
        managed_lcm_lora = external_components.component_path("generation-lcm-lora-sd15")
        lcm_lora = managed_lcm_lora if managed_lcm_lora.is_file() else LCM_LORA
    settings = {
        "profile": "SD 1.5",
        "executable": str(executable),
        "model": str(model),
        "llm": "", "vae": "", "llm_vision": "",
        "prompt": "", "negative": "", "width": 512, "height": 512,
        "steps": 6, "seed": -1, "strength": 0.4, "cfg": 1,
        "sampling_method": "lcm", "offload_to_cpu": False, "low_vram": None,
        "control_net": str(control_net), "control_strength": 0.85,
        "lcm_lora": str(lcm_lora), "preserve_alpha": True,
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
