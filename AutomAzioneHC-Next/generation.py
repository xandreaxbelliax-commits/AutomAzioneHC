"""Optional local image generation. No model imports or downloads at startup."""
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
import time
import uuid
import webbrowser
from PIL import Image, ImageOps, ImageTk
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from app_paths import cache_dir, model_dir, user_config_path
import external_components

ROOT = Path(__file__).resolve().parent
CONFIG = user_config_path('generation_config.json', legacy_path=ROOT / 'generation_config.json')
CATALOG = Path(os.environ.get('AUTOMAZIONEHC_AI_CATALOG')
               or os.environ.get('SCONTORNO_AI_CATALOG')
               or user_config_path('profiles.json', legacy_path=ROOT / 'profiles.json'))

PROFILES = {
    'SD 1.5': {'kind': 'sd', 'id': 'sd15', 'steps': '20', 'cfg': '7', 'multiple': 64,
               'guide': 'SD 1.5 usa la composizione iniziale e la percentuale di trasformazione.',
               'license_url': 'https://huggingface.co/spaces/CompVis/stable-diffusion-license',
               'license_note': 'CreativeML OpenRAIL-M: include restrizioni d’uso anche se il modello consente impieghi commerciali.'},
    'FLUX.2 Klein 4B': {'kind': 'flux', 'id': 'flux2_klein_4b', 'steps': '4', 'cfg': '1', 'multiple': 64,
                        'guide': 'Descrivi chiaramente soggetto, stile, inquadratura e dettagli. Con immagine usa una breve istruzione di modifica.',
                        'license_url': 'https://huggingface.co/black-forest-labs/FLUX.2-klein-4B'},
    'FLUX.3 Image Klein': {'kind': 'flux3', 'id': 'flux3_image_klein', 'steps': '16', 'cfg': '1', 'multiple': 64,
                           'guide': 'Scrivi una didascalia completa: soggetto, ambiente, composizione, luce, stile, colori e dettagli. Evita prompt brevi; non viene scaricato alcun riscrittore.',
                           'license_url': 'https://huggingface.co/black-forest-labs/flux-3-image-klein',
                           'license_note': 'FLUX Kommunity License: uso non commerciale; output commerciali consentiti solo agli utenti qualificati con ricavi annualizzati lordi sotto 5 milioni USD, alle condizioni della licenza.'},
    'Qwen-Image 2.1': {'kind': 'qwen', 'id': 'qwen_image_21', 'steps': '40', 'cfg': '6', 'multiple': 32,
                       'guide': 'Modello più pesante: su 16 GB di RAM può esaurire la memoria anche con offload. Descrivi la scena in dettaglio. Per immagini trasparenti in PNG, inizia con: “This is an RGBA image with transparency.” e descrivi il soggetto e lo sfondo trasparente.',
                       'license_url': 'https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE',
                       'license_note': 'Qwen Research License: uso non commerciale; per uso commerciale serve una licenza separata. Il profilo non è installabile dal catalogo release.'},
}
PATH_KEYS = ('executable', 'model', 'llm', 'vae', 'llm_vision')


def load_profile_catalog(path=CATALOG):
    """Read locally installed model paths; this never downloads or changes files."""
    try:
        catalog = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        catalog = {}
    if not isinstance(catalog, dict):
        catalog = {}
    items = catalog.get('profiles', [])
    if not isinstance(items, list):
        items = []
    try:
        root = Path(catalog.get('target_root') or Path(path).parent)
    except (TypeError, ValueError):
        root = Path(path).parent
    def installed_path(value):
        if not isinstance(value, str) or not value:
            return ''
        try:
            candidate = Path(value)
        except (TypeError, ValueError):
            return ''
        return str(candidate if candidate.is_absolute() else root / candidate)
    installed_engine = root / 'engine' / 'sd-cli.exe'
    result = {}
    for item in items:
        if not isinstance(item, dict) or not item.get('id'):
            continue
        status = item.get('status', 'unknown')
        runtime = item.get('runtime_defaults', {})
        result[item['id']] = {
            'paths': {
                'executable': str(installed_engine) if installed_engine.is_file() else '',
                'model': installed_path(item.get('diffusion_model', '')),
                'llm': installed_path(item.get('text_encoder', '')),
                'vae': installed_path(item.get('vae', '')),
                'llm_vision': installed_path(item.get('vision_projector', '')),
            },
            'runtime': runtime if isinstance(runtime, dict) else {},
            'status': status,
            'test_state': item.get('test_state', catalog.get('test_state', 'unknown')),
            'tested': bool(item.get('tested', False)),
            'license_note': item.get('license_acceptance_required') or item.get('license_review_required', ''),
        }
    # Managed FLUX.2 files live in the per-user model folder. Keep paths derived
    # from the pinned component catalog so users do not have to browse for each file.
    try:
        component_root = model_dir()
        managed_ids = {
            'model': 'generation-flux2-klein-4b',
            'llm': 'generation-qwen3-4b',
            'vae': 'generation-flux2-vae',
        }
        model_paths = {
            key: external_components.component_path(component_id, component_root)
            for key, component_id in managed_ids.items()
        }
        engine_id = 'generation-engine-vulkan'
        engine_root = external_components.component_path(engine_id, component_root)
        engine_files = sorted(engine_root.rglob('sd-cli.exe')) if engine_root.is_dir() else []
        executable = engine_files[0] if engine_files else None
        ready = bool(
            executable and executable.is_file()
            and all(external_components.component_status(component_id, component_root) == 'installed'
                    for component_id in (*managed_ids.values(), engine_id))
        )
        result['flux2_klein_4b'] = {
            'paths': {
                'executable': str(executable) if executable else '',
                **{key: str(value) if value.is_file() else '' for key, value in model_paths.items()},
                'llm_vision': '',
            },
            'runtime': {'steps': 4, 'cfg_scale': 1},
            'status': 'files_verified_untested' if ready else 'incomplete',
            'test_state': 'not_run',
            'tested': False,
            'license_note': (
                'FLUX.2 Klein 4B, Qwen3 4B e i file gestiti sono indicati con licenza Apache-2.0. '
                'Verifica inferenza ancora da eseguire su questo PC.'
            ),
        }
        sd15_model_id = 'generation-sd15'
        sd15_model = external_components.component_path(sd15_model_id, component_root)
        sd15_engine_id = 'generation-engine-vulkan'
        sd15_engine_root = external_components.component_path(sd15_engine_id, component_root)
        sd15_engine_files = sorted(sd15_engine_root.rglob('sd-cli.exe')) if sd15_engine_root.is_dir() else []
        sd15_executable = sd15_engine_files[0] if sd15_engine_files else None
        sd15_ready = bool(
            sd15_executable and sd15_executable.is_file() and sd15_model.is_file()
            and external_components.component_status(sd15_model_id, component_root) == 'installed'
            and external_components.component_status(sd15_engine_id, component_root) == 'installed'
        )
        result['sd15'] = {
            'paths': {
                'executable': str(sd15_executable) if sd15_executable else '',
                'model': str(sd15_model) if sd15_model.is_file() else '',
                'llm': '', 'vae': '', 'llm_vision': '',
            },
            'runtime': {'steps': 20, 'cfg_scale': 7},
            'status': 'files_verified_untested' if sd15_ready else 'incomplete',
            'test_state': 'not_run',
            'tested': False,
            'license_note': (
                'Stable Diffusion 1.5 usa la CreativeML OpenRAIL-M. Leggi i termini e le restrizioni '
                'della licenza prima dell’uso; modello ed esecuzione non sono ancora testati su un PC pulito.'
            ),
        }
    except (KeyError, ValueError, OSError):
        pass
    return result


class GenerationCancelled(Exception):
    pass


_SAMPLE_PROGRESS = re.compile(r'\b(?:sampling\s*[: ]\s*)?(\d+)\s*/\s*(\d+)\b', re.I)


def parse_progress_line(line, total_steps=None):
    """Return (phase, percent) from one sd-cli log line; percent is sampling-only."""
    text = line.strip()
    if not text:
        return None, None
    match = _SAMPLE_PROGRESS.search(text)
    is_sampling_line = bool(re.search(r'(?:s/it|it/s|\bETA\b)', text, re.I))
    if match and is_sampling_line:
        current, total = map(int, match.groups())
        # Img2img may perform fewer denoising steps than the configured maximum
        # because strength shortens the actual sampling schedule.
        if total_steps and total > int(total_steps):
            return None, None
        if total > 0 and 0 <= current <= total:
            return f'Generazione immagine: {current}/{total}', min(99, current * 100 // total)
    lowered = text.lower()
    if any(word in lowered for word in ('decode', 'decoding', 'vae decode')):
        return 'Decodifica immagine…', None
    if any(word in lowered for word in ('encode', 'encoding', 'tokeniz', 'prompt')):
        return 'Codifica prompt o immagine…', None
    if any(word in lowered for word in ('load', 'loading', 'tensor', 'model')):
        return 'Caricamento modello…', None
    return None, None


def _complete_log_lines(pending, chunk):
    lines = (pending + chunk).splitlines(keepends=True)
    pending = ''
    if lines and not lines[-1].endswith(('\n', '\r')):
        pending = lines.pop()
    return [line.rstrip('\r\n') for line in lines], pending


def _sampling_phase_transition(line, active):
    """Track actual sampling phase so VAE encode progress is not shown as denoising."""
    lowered = line.lower()
    if re.search(r'generating\s+image\s*:|sampling\s+image\b', lowered):
        return True
    if any(marker in lowered for marker in ('sampling completed', 'decoding image', 'vae decode', 'decoding')):
        return False
    return active


def _number(value, label):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'Valore non valido per {label}.')
    if not math.isfinite(result):
        raise ValueError(f'Valore non valido per {label}.')
    return result


def build_command(executable, model, prompt, negative, width, height, steps,
                  seed, strength, output, source=None, profile='SD 1.5',
                  llm='', vae='', llm_vision='', cfg=None,
                  sampling_method='euler', offload_to_cpu=True, low_vram=None,
                  control_net='', control_strength=0.85, lcm_lora='', preserve_alpha=False):
    executable, model = Path(executable), Path(model)
    if profile not in PROFILES:
        raise ValueError('Seleziona un profilo di generazione valido.')
    spec = PROFILES[profile]
    if not executable.is_file():
        raise ValueError('Seleziona il motore locale sd-cli.exe nelle impostazioni del generatore.')
    if not model.is_file() or model.suffix.lower() not in ('.safetensors', '.gguf'):
        raise ValueError('Seleziona un file modello .safetensors o .gguf.')
    if not prompt.strip():
        raise ValueError('Scrivi una descrizione dell’immagine da ottenere.')
    width, height, steps, seed = int(width), int(height), int(steps), int(seed)
    strength = _number(strength, 'trasformazione')
    cfg = _number(cfg if cfg is not None else spec['cfg'], 'CFG')
    multiple = spec['multiple']
    if any(size < 256 or size > 1024 or size % multiple for size in (width, height)):
        raise ValueError(f'Le dimensioni devono essere multipli di {multiple}, fra 256 e 1024 pixel.')
    if not 1 <= steps <= 100 or not -1 <= seed <= 2147483647:
        raise ValueError('Usa 1–100 passaggi e un seed fra -1 e 2147483647.')
    if not 0.01 <= strength <= 1:
        raise ValueError('La trasformazione deve essere fra 1 e 100%.')
    if spec['kind'] != 'sd':
        for key, label in [('llm', 'encoder testo'), ('vae', 'VAE')]:
            path = Path(locals()[key])
            if not path.is_file():
                raise ValueError(f'Seleziona il file {label} per {profile}.')
        if spec['kind'] in ('qwen', 'flux3') and source is not None and not Path(llm_vision).is_file():
            raise ValueError(f'Per modificare immagini con {profile} seleziona anche il proiettore visivo --llm_vision.')
    if spec['kind'] == 'sd':
        command = [str(executable.resolve()), '-m', str(model.resolve()), '-p', prompt,
                   '-n', negative, '-W', str(width), '-H', str(height), '--steps', str(steps),
                   '--seed', str(seed), '--cfg-scale', str(cfg), '-o', str(Path(output).resolve()),
                   '--vae-tiling']
        if source is not None:
            command += ['--init-img', str(Path(source).resolve()), '--strength', str(strength)]
        if control_net:
            control_path = Path(control_net)
            if not control_path.is_file():
                raise ValueError('Il modello ControlNet selezionato non esiste.')
            control_strength = _number(control_strength, 'intensità ControlNet')
            if not 0 <= control_strength <= 2:
                raise ValueError('L’intensità ControlNet deve essere fra 0 e 2.')
            if source is None:
                raise ValueError('ControlNet richiede un’immagine di partenza.')
            command += ['--control-net', str(control_path.resolve()), '--control-image', str(Path(output).with_suffix('.control.png').resolve()), '--control-strength', str(control_strength)]
        if lcm_lora:
            lora_path = Path(lcm_lora)
            if not lora_path.is_file():
                raise ValueError('Il modello LoRA LCM selezionato non esiste.')
            command += ['--lora-model-dir', str(lora_path.parent.resolve())]
            command[command.index('-p') + 1] += f'<lora:{lora_path.stem}:1>'
        if control_net or lcm_lora:
            command += ['--sampling-method', sampling_method]
        return command
    command = [str(executable.resolve()), '--diffusion-model', str(model.resolve()),
               '--llm', str(Path(llm).resolve()), '--vae', str(Path(vae).resolve()),
               '-p', prompt, '-W', str(width), '-H', str(height), '--steps', str(steps),
               '--seed', str(seed), '--cfg-scale', str(cfg), '--sampling-method', sampling_method,
               '-o', str(Path(output).resolve())]
    if offload_to_cpu:
        command.append('--offload-to-cpu')
    if spec['kind'] == 'qwen' and (low_vram is None or low_vram):
        command += ['--max-vram', '5', '--backend', 'diffusion=vulkan0,te=cpu,clip_vision=cpu,vae=cpu',
                    '--batched-cfg', 'off', '--vae-tiling', '--flash-attn', 'auto']
    if negative.strip():
        command += ['-n', negative]
    if spec['kind'] in ('qwen', 'flux3') and source is not None:
        if not Path(llm_vision).is_file():
            raise ValueError('Il file --llm_vision selezionato non esiste.')
        command += ['--llm_vision', str(Path(llm_vision).resolve())]
    if source is not None:
        command += ['-r', str(Path(source).resolve())]
    return command


def generate(settings, source, stop, progress):
    folder = cache_dir() / 'generated'
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / (time.strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:8] + '.png')
    profile = settings.get('profile', 'SD 1.5')
    with tempfile.TemporaryDirectory(prefix='studio-generation-') as scratch:
        input_path = None
        if source is not None:
            rgba = source.convert('RGBA')
            if PROFILES[profile]['kind'] == 'sd':
                alpha_source = ImageOps.pad(rgba.getchannel('A'), (int(settings['width']), int(settings['height'])), color=0)
                background = Image.new('RGBA', rgba.size, 'white')
                background.alpha_composite(rgba)
                prepared = ImageOps.pad(background.convert('RGB'),
                                        (int(settings['width']), int(settings['height'])), color='white')
            elif profile == 'Qwen-Image 2.1':
                prepared = ImageOps.pad(rgba, (int(settings['width']), int(settings['height'])), color=(0, 0, 0, 0))
            else:
                background = Image.new('RGBA', rgba.size, 'white')
                background.alpha_composite(rgba)
                prepared = ImageOps.pad(background.convert('RGB'),
                                        (int(settings['width']), int(settings['height'])), color='white')
            input_path = Path(scratch) / 'input.png'
            prepared.save(input_path)
        control_image = None
        if source is not None and settings.get('control_net'):
            control_image = Path(scratch) / 'control.png'
            _write_canny(prepared.convert('RGB'), control_image)
        command = build_command(**settings, output=output, source=input_path)
        if control_image is not None:
            command[command.index('--control-image') + 1] = str(control_image.resolve())
        if stop.is_set():
            raise GenerationCancelled('Generazione annullata.')
        log_path = output.with_suffix('.log')
        with log_path.open('w', encoding='utf-8') as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            log_offset = 0
            pending_line = ''
            last_update = 0.0
            last_status = ('Avvio motore locale…', None)
            sampling_active = False
            try:
                while process.poll() is None:
                    if stop.wait(.3):
                        raise GenerationCancelled('Generazione annullata; immagine originale invariata.')
                    now = time.monotonic()
                    if now - last_update >= .5:
                        last_update = now
                        try:
                            with log_path.open('r', encoding='utf-8', errors='replace') as reader:
                                reader.seek(log_offset)
                                chunk = reader.read()
                                log_offset = reader.tell()
                            lines, pending_line = _complete_log_lines(pending_line, chunk)
                            for line in lines:
                                sampling_active = _sampling_phase_transition(line, sampling_active)
                                parsed = parse_progress_line(line, settings.get('steps'))
                                if parsed[0]:
                                    if parsed[1] is None or sampling_active:
                                        last_status = (parsed[0], parsed[1])
                        except OSError:
                            pass
                        message, percent = last_status
                        if percent is not None:
                            progress(f'{message} ({percent}%)')
                        else:
                            progress(message)
                if stop.is_set():
                    raise GenerationCancelled('Generazione annullata.')
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
        if process.returncode != 0 or not output.exists():
            detail = log_path.read_text(encoding='utf-8', errors='replace')[-1800:]
            raise RuntimeError(f'Il motore non ha completato la generazione. Log: {log_path}\n\n{detail}')
        if source is not None and settings.get('preserve_alpha') and profile == 'SD 1.5':
            with Image.open(output) as generated:
                rgb = generated.convert('RGB').resize((int(settings['width']), int(settings['height'])), Image.Resampling.LANCZOS)
            aligned_alpha = alpha_source if alpha_source.size == rgb.size else alpha_source.resize(rgb.size, Image.Resampling.LANCZOS)
            rgb.putalpha(aligned_alpha)
            rgb.save(output)
        with Image.open(output) as result:
            result.verify()
        output.with_suffix('.json').write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
        from generation_history import record_generation
        record_generation(output, settings, source)
        return output


def _write_canny(image, path, low=100, high=200):
    """Write a Canny edge conditioning image; use a Pillow fallback if cv2 is absent."""
    try:
        import cv2
        import numpy as np
        edges = cv2.Canny(np.asarray(image.convert('RGB')), low, high)
        Image.fromarray(edges, mode='L').convert('RGB').save(path)
    except ImportError:
        from PIL import ImageFilter
        gray = image.convert('L').filter(ImageFilter.FIND_EDGES)
        gray.point(lambda p: 255 if p >= 64 else 0).convert('RGB').save(path)


class GenerationDialog:
    def __init__(self, studio):
        self.studio = studio
        self.window = tk.Toplevel(studio.root)
        self.window.title('Genera o trasforma immagine — IA locale')
        self.window.transient(studio.root)
        self.window.grab_set()
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.stop = threading.Event()
        self.events = queue.Queue()
        self.running = False
        self.result = None
        self.source = None
        self.profile_configs = {}
        self.catalog_profiles = load_profile_catalog()
        catalog_default = (
            'FLUX.2 Klein 4B'
            if self.catalog_profiles.get('flux2_klein_4b', {}).get('status') == 'files_verified_untested'
            else 'SD 1.5'
        )
        try:
            saved = json.loads(CONFIG.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        if isinstance(saved.get('profiles'), dict):
            self.profile_configs = saved['profiles']
        elif any(saved.get(k) for k in PATH_KEYS):
            self.profile_configs['SD 1.5'] = {k: saved.get(k, '') for k in PATH_KEYS}
        self.frame = ttk.Frame(self.window, padding=14)
        self.frame.pack(fill='both', expand=True)
        frame = self.frame
        ttk.Label(frame, text='Genera da testo oppure trasforma un’immagine', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(frame, text='Avviso: le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi.', wraplength=700).pack(anchor='w', pady=(4, 6))
        ttk.Label(frame, text='Funzione opzionale: nessun download automatico. L’editor funziona anche senza modelli.', wraplength=700).pack(anchor='w', pady=5)
        self.mode = tk.StringVar(value='Da testo')
        ttk.Combobox(frame, textvariable=self.mode, values=['Da testo', 'Trasforma immagine'], state='readonly').pack(fill='x')
        profile_row = ttk.Frame(frame)
        profile_row.pack(fill='x', pady=(8, 2))
        ttk.Label(profile_row, text='Modello').pack(side='left')
        self.profile = tk.StringVar(value=saved.get('selected_profile', catalog_default))
        if self.profile.get() not in PROFILES: self.profile.set('SD 1.5')
        ttk.Combobox(profile_row, textvariable=self.profile, values=list(PROFILES), state='readonly', width=28).pack(side='left', padx=8)
        self.profile.trace_add('write', self.profile_changed)
        source_row = ttk.Frame(frame)
        source_row.pack(fill='x', pady=5)
        ttk.Button(source_row, text='Scegli immagine…', command=self.choose_source).pack(side='left')
        ttk.Button(source_row, text='Usa composizione aperta', command=self.use_document).pack(side='left', padx=4)
        self.source_label = tk.StringVar(value='Nessuna immagine di partenza')
        ttk.Label(frame, textvariable=self.source_label, wraplength=700).pack(anchor='w')
        ttk.Label(frame, text='Descrivi il risultato desiderato (preferibilmente in inglese)').pack(anchor='w', pady=(10, 0))
        self.prompt = tk.Text(frame, height=3, width=85, wrap='word')
        self.prompt.pack(fill='x')
        ttk.Label(frame, text='Cosa evitare (facoltativo)').pack(anchor='w')
        self.negative = tk.StringVar()
        ttk.Entry(frame, textvariable=self.negative).pack(fill='x')
        options = ttk.Frame(frame)
        options.pack(fill='x', pady=8)
        self.values = {}
        for key, label, default in [('width', 'Larghezza', '512'), ('height', 'Altezza', '512'),
                                    ('steps', 'Passaggi', '20'), ('seed', 'Seed (-1 casuale)', '-1'),
                                    ('strength', 'Quanto cambiare (%)', '45'), ('cfg', 'CFG', '7')]:
            field = ttk.Frame(options)
            field.pack(side='left', padx=(0, 8))
            ttk.Label(field, text=label).pack(anchor='w')
            self.values[key] = tk.StringVar(value=default)
            ttk.Entry(field, textvariable=self.values[key], width=10).pack()
        self.strength_field = options.winfo_children()[4]
        self.low_vram = tk.BooleanVar(value=bool(saved.get('qwen_low_vram', True)))
        self.low_vram_control = ttk.Checkbutton(frame, text='Configurazione a memoria ridotta per Qwen (encoder CPU più lento)',
                                                variable=self.low_vram)
        settings = ttk.LabelFrame(frame, text='Motore e modelli su questo computer', padding=8)
        settings.pack(fill='x', pady=8)
        self.paths = {key: tk.StringVar(value='') for key in PATH_KEYS}
        self.path_rows = {}
        labels = {'executable': 'Motore sd-cli.exe', 'model': 'Modello di diffusione',
                  'llm': 'Encoder testo --llm', 'vae': 'VAE', 'llm_vision': 'Proiettore visivo --llm_vision (modifica immagini)'}
        for key in PATH_KEYS:
            row = ttk.Frame(settings)
            row.pack(fill='x', pady=1)
            ttk.Label(row, text=labels[key], width=40).pack(side='left')
            ttk.Entry(row, textvariable=self.paths[key]).pack(side='left', fill='x', expand=True)
            ttk.Button(row, text='Sfoglia…', command=lambda k=key: self.choose_path(k)).pack(side='right')
            self.path_rows[key] = row
        ttk.Label(settings, text='I modelli restano sul disco scelto. Il profilo e i percorsi sono salvati localmente ed esclusi da Git.', wraplength=680).pack(anchor='w', pady=5)
        self.guidance = tk.StringVar()
        ttk.Label(frame, textvariable=self.guidance, wraplength=700).pack(anchor='w', pady=(0, 6))
        self.profile_status = tk.StringVar()
        ttk.Label(frame, textvariable=self.profile_status, wraplength=700).pack(anchor='w', pady=(0, 6))
        controls = ttk.Frame(frame)
        controls.pack(fill='x')
        self.generate_button = ttk.Button(controls, text='Genera', command=self.start)
        self.generate_button.pack(side='left')
        self.cancel_button = ttk.Button(controls, text='Interrompi', command=self.stop.set, state='disabled')
        self.cancel_button.pack(side='left', padx=5)
        self.insert_button = ttk.Button(controls, text='Aggiungi come nuovo livello', command=self.insert, state='disabled')
        self.insert_button.pack(side='left')
        ttk.Button(controls, text='Cronologia…', command=self.open_history).pack(side='left', padx=5)
        self.license_button = ttk.Button(controls, text='Licenza profilo', command=self.open_profile_license)
        self.license_button.pack(side='left', padx=5)
        ttk.Button(controls, text='Chiudi', command=self.close).pack(side='right')
        self.status = tk.StringVar(value='Non configurato: seleziona motore e modelli solo se vuoi usare il generatore.')
        ttk.Label(frame, textvariable=self.status, wraplength=720).pack(anchor='w', pady=5)
        self.progress = ttk.Progressbar(frame, mode='indeterminate')
        self.progress.pack(fill='x')
        self.preview = ttk.Label(frame)
        self.preview.pack()
        for key in PATH_KEYS:
            self.paths[key].set(self.paths_for_profile(self.profile.get()).get(key, ''))
        self.active_profile = self.profile.get()
        self.profile_changed()
        self.window.after(100, self.poll)

    def profile_changed(self, *_):
        if not hasattr(self, 'paths'):
            return
        profile = self.profile.get()
        if hasattr(self, 'active_profile') and profile != self.active_profile:
            self.profile_configs[self.active_profile] = {key: self.paths[key].get() for key in PATH_KEYS}
        self.active_profile = profile
        for key in PATH_KEYS:
            self.paths[key].set(self.paths_for_profile(profile).get(key, ''))
        spec = PROFILES.get(profile, PROFILES['SD 1.5'])
        self.license_button.configure(state='normal' if spec.get('license_url') else 'disabled')
        catalog_profile = self.catalog_profiles.get(spec['id'], {})
        runtime = catalog_profile.get('runtime', {})
        for key, default, runtime_key in [('steps', spec['steps'], 'steps'), ('cfg', spec['cfg'], 'cfg_scale')]:
            default = str(runtime.get(runtime_key, default))
            self.values[key].set(default)
        if spec['kind'] == 'sd':
            self.path_rows['llm'].pack_forget(); self.path_rows['vae'].pack_forget(); self.path_rows['llm_vision'].pack_forget()
            self.strength_field.pack(side='left', padx=(0, 8))
        else:
            self.path_rows['llm'].pack(fill='x', pady=1); self.path_rows['vae'].pack(fill='x', pady=1)
            if spec['kind'] in ('qwen', 'flux3'): self.path_rows['llm_vision'].pack(fill='x', pady=1)
            else: self.path_rows['llm_vision'].pack_forget()
            self.strength_field.pack_forget()
        if spec['kind'] == 'qwen':
            self.low_vram_control.pack(anchor='w', pady=(0, 4))
        else:
            self.low_vram_control.pack_forget()
        self.guidance.set(spec['guide'])
        if catalog_profile:
            status = catalog_profile.get('status', 'unknown')
            test_state = catalog_profile.get('test_state', 'unknown')
            if status == 'incomplete':
                state_text = 'Catalogo incompleto: controlla che i file richiesti siano presenti prima di generare.'
            elif status == 'files_verified_untested' or test_state == 'not_run':
                state_text = 'File verificati dal catalogo; esecuzione del modello non ancora provata.'
            else:
                state_text = f'Stato catalogo: {status}; test GPU: {test_state}.'
            note = catalog_profile.get('license_note', '')
            self.profile_status.set(state_text + ((' ' + note) if note else ''))
        else:
            note = spec.get('license_note', '')
            self.profile_status.set(
                'Catalogo installazione non disponibile per questo profilo; puoi inserire i percorsi manualmente.'
                + ((' ' + note) if note else '')
            )

    def open_profile_license(self):
        spec = PROFILES.get(self.profile.get(), {})
        url = spec.get('license_url')
        if not url:
            return
        try:
            if not webbrowser.open(url):
                raise RuntimeError('Windows non ha trovato un browser disponibile.')
        except Exception as error:
            messagebox.showerror('Licenza modello', str(error), parent=self.window)

    def paths_for_profile(self, profile):
        spec = PROFILES.get(profile)
        if not spec:
            return {key: '' for key in PATH_KEYS}
        installed = self.catalog_profiles.get(spec['id'], {}).get('paths', {})
        saved = self.profile_configs.get(profile, {})
        paths = {}
        for key in PATH_KEYS:
            saved_path = saved.get(key, '')
            installed_path = installed.get(key, '')
            # Keep valid user overrides; discard paths copied from another machine.
            paths[key] = saved_path if saved_path and Path(saved_path).is_file() else installed_path
        return paths

    def choose_path(self, key):
        if self.running: return
        types = [('Motore locale', '*.exe')] if key == 'executable' else [('Modello', '*.safetensors *.gguf')]
        path = filedialog.askopenfilename(parent=self.window, title='Seleziona '+key, filetypes=types)
        if path: self.paths[key].set(path)

    def open_history(self):
        if self.running:
            return
        from generation_history_ui import HistoryDialog
        self.history_dialog = HistoryDialog(self.studio, generator=self)

    def apply_history(self, entry, use_result=False):
        """Copy saved generation settings into the dialog without starting a run."""
        if self.running or not isinstance(entry, dict):
            return False
        settings = entry.get('settings', {})
        if not isinstance(settings, dict):
            settings = {}
        profile = settings.get('profile')
        if profile not in PROFILES:
            profile = self.profile.get() if self.profile.get() in PROFILES else 'SD 1.5'
        self.profile.set(profile)  # Runs the profile trace; history values replace defaults below.
        for key in ('width', 'height', 'steps', 'seed', 'cfg'):
            if key in settings and settings[key] is not None:
                self.values[key].set(str(settings[key]))
        if 'strength' in settings and settings['strength'] is not None:
            try:
                self.values['strength'].set(str(round(float(settings['strength']) * 100)))
            except (TypeError, ValueError):
                pass
        self.negative.set(str(settings.get('negative', '')))
        self.prompt.delete('1.0', 'end')
        self.prompt.insert('1.0', str(settings.get('prompt', '')))
        if 'low_vram' in settings and profile == 'Qwen-Image 2.1':
            self.low_vram.set(bool(settings['low_vram']))
        source_path = entry.get('result_path') if use_result else entry.get('reference_path')
        self.source = None
        if source_path:
            try:
                with Image.open(source_path) as image:
                    self.source = image.convert('RGBA').copy()
                self.mode.set('Trasforma immagine')
                label = 'Risultato cronologia' if use_result else 'Riferimento cronologia'
                self.source_label.set(f'{label}: {Path(source_path).name} — copia; originale invariato')
            except (OSError, ValueError):
                self.source = None
        if self.source is None:
            self.mode.set('Da testo')
            self.source_label.set('Nessuna immagine di partenza')
        self.status.set('Impostazioni caricate dalla cronologia. Premi Genera quando vuoi avviare una nuova generazione.')
        return True

    def choose_source(self):
        if self.running: return
        path = filedialog.askopenfilename(parent=self.window, filetypes=[('Immagini', '*.png *.jpg *.jpeg *.webp *.bmp')])
        if path:
            try:
                from engine import load_image
                self.source = load_image(path)
                self.mode.set('Trasforma immagine')
                self.source_label.set(Path(path).name)
            except Exception as error:
                messagebox.showerror('Immagine', str(error), parent=self.window)

    def use_document(self):
        if self.running: return
        if self.studio.doc is None:
            self.status.set('Apri prima un’immagine nell’editor, oppure scegli un file.'); return
        self.source = self.studio.doc.composite().copy()
        self.mode.set('Trasforma immagine')
        self.source_label.set('Copia della composizione aperta — originale invariato')

    def start(self):
        if self.running: return
        try:
            settings = {key: var.get().strip() for key, var in self.paths.items()}
            settings.update({key: var.get() for key, var in self.values.items()})
            settings.update(profile=self.profile.get(), prompt=self.prompt.get('1.0', 'end').strip(), negative=self.negative.get())
            spec = PROFILES[self.profile.get()]
            runtime = self.catalog_profiles.get(spec['id'], {}).get('runtime', {})
            settings['sampling_method'] = runtime.get('sampling_method', 'euler')
            settings['offload_to_cpu'] = bool(runtime.get('offload_to_cpu', True)) if spec['kind'] != 'sd' else False
            settings['low_vram'] = self.low_vram.get() if spec['kind'] == 'qwen' else None
            settings['strength'] = _number(settings['strength'], 'trasformazione') / 100
            source = self.source.copy() if self.mode.get() == 'Trasforma immagine' and self.source is not None else None
            if self.mode.get() == 'Trasforma immagine' and source is None:
                raise ValueError('Scegli un’immagine da trasformare oppure usa la composizione aperta.')
            build_command(**settings, output=cache_dir()/'validation.png', source='input.png' if source is not None else None)
            self.profile_configs[self.profile.get()] = {key: self.paths[key].get().strip() for key in PATH_KEYS}
            CONFIG.write_text(json.dumps({'selected_profile': self.profile.get(), 'profiles': self.profile_configs,
                                          'qwen_low_vram': self.low_vram.get()}, indent=2), encoding='utf-8')
        except Exception as error:
            messagebox.showerror('Generatore locale', str(error), parent=self.window); return
        self.running = True
        self.stop.clear()
        self.generate_button.configure(state='disabled')
        self.insert_button.configure(state='disabled')
        self.cancel_button.configure(state='normal')
        self.progress.start()
        self.status.set('Avvio motore locale…')
        def worker():
            try:
                output = generate(settings, source, self.stop, lambda message: self.events.put(('progress', message)))
                self.events.put(('done', output))
            except Exception as error:
                self.events.put(('error', error))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            kind, value = self.events.get_nowait()
            if kind == 'progress':
                match = re.search(r'\((\d{1,3})%\)$', value)
                if match:
                    self.progress.stop()
                    self.progress.configure(mode='determinate', maximum=100, value=min(99, int(match.group(1))))
                else:
                    self.progress.configure(mode='indeterminate')
                    self.progress.start()
                self.status.set(value)
            else:
                self.running = False
                self.progress.stop()
                self.generate_button.configure(state='normal')
                self.cancel_button.configure(state='disabled')
            if kind == 'done':
                self.progress.configure(mode='determinate', maximum=100, value=100)
                self.result = value
                with Image.open(value) as image:
                    image.thumbnail((600, 240))
                    self.preview_image = ImageTk.PhotoImage(image)
                self.preview.configure(image=self.preview_image)
                self.insert_button.configure(state='normal')
                self.status.set('Immagine pronta. Puoi aggiungerla come livello. File: '+str(value))
            elif kind == 'error':
                self.progress.configure(mode='indeterminate', value=0)
                self.status.set(str(value))
                if not isinstance(value, GenerationCancelled):
                    messagebox.showerror('Generazione non completata', str(value), parent=self.window)
        except queue.Empty:
            pass
        if self.window.winfo_exists(): self.window.after(100, self.poll)

    def insert(self):
        if not self.result or self.running: return
        studio = self.studio
        if studio.doc is None:
            studio.open(str(self.result))
        else:
            from editor import Layer
            with Image.open(self.result) as image:
                pixels = image.convert('RGBA').copy()
            studio.doc.checkpoint()
            studio.doc.layers.insert(studio.doc.active, Layer('Immagine generata', pixels))
            studio.doc.changed()
            studio.doc.selection = None
            studio.ai_mask = studio.ai_layer = None
            studio.auto_selection = False
            studio.preview_ai.set(False)
            studio.layers_deselected = False
            studio.selected_layer_ids = {studio.doc.layer.identity}
            studio.refresh_layers()
            studio.fit()
            studio.status.set('Aggiunta immagine generata come nuovo livello. Ctrl+Z per annullare.')
        self.close()

    def close(self):
        if self.running:
            self.stop.set()
            self.status.set('Interruzione in corso… attendi prima di chiudere.')
            return
        self.window.destroy()
