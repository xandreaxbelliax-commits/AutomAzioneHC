"""Optional Vulkan compute kernels with an exact NumPy fallback.

The module imports wgpu lazily so the application remains usable when the
optional Vulkan runtime or a compatible driver is absent.
"""
from __future__ import annotations

import threading

import numpy as np

MIN_ACCEL_PIXELS = 512 * 512
MAX_CHUNK_PIXELS = 4 * 1024 * 1024
MIN_CHUNK_PIXELS = 64 * 1024

_SHADER = r"""
struct Params { pixel_count: u32, erase: u32, nearest: u32 };
@group(0) @binding(0) var<storage, read> source: array<u32>;
@group(0) @binding(1) var<storage, read> selection: array<u32>;
@group(0) @binding(2) var<storage, read_write> output: array<u32>;
@group(0) @binding(3) var<storage, read_write> changed_count: atomic<u32>;
@group(0) @binding(4) var<uniform> params: Params;
var<workgroup> workgroup_changed: atomic<u32>;

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id: vec3<u32>,
        @builtin(local_invocation_index) local_index: u32) {
    if (local_index == 0u) { atomicStore(&workgroup_changed, 0u); }
    workgroupBarrier();
    let group = id.x;
    let group_count = (params.pixel_count + 3u) / 4u;
    if (group < group_count) {
        let packed_selection = selection[group];
        var local_changed = 0u;
        for (var channel: u32 = 0u; channel < 4u; channel = channel + 1u) {
            let index = group * 4u + channel;
            if (index >= params.pixel_count) { break; }
            let pixel = source[index];
            let alpha = (pixel >> 24u) & 255u;
            let selected = (packed_selection >> (channel * 8u)) & 255u;
            let retained = select(selected, 255u - selected, params.erase != 0u);
            let rounding = select(0u, 127u, params.nearest != 0u);
            let result_alpha = (alpha * retained + rounding) / 255u;
            if (params.erase != 0u) {
                if (result_alpha != alpha || (selected == 255u && pixel != 0u)) {
                    local_changed = local_changed + 1u;
                }
            } else if (result_alpha != alpha ||
                       (result_alpha == 0u && (pixel & 0x00ffffffu) != 0u)) {
                local_changed = local_changed + 1u;
            }
            output[index] = select((pixel & 0x00ffffffu) | (result_alpha << 24u),
                                   result_alpha << 24u, result_alpha == 0u);
        }
        atomicAdd(&workgroup_changed, local_changed);
    }
    workgroupBarrier();
    if (local_index == 0u) {
        atomicAdd(&changed_count, atomicLoad(&workgroup_changed));
    }
}
"""

_init_lock = threading.Lock()
_queue_lock = threading.Lock()
_device = None
_pipeline = None
_backend_info = None
_last_error = None
_warmup_thread = None
_buffer_sets = {}
_max_chunk_pixels = MAX_CHUNK_PIXELS


def _buffer_capacity(limits):
    """Return a safe RGBA pixel capacity for all storage-buffer bindings."""
    max_buffer = min(
        int(limits.get("max-buffer-size", 0)),
        int(limits.get("max-storage-buffer-binding-size", 0)),
    )
    capacity = min(MAX_CHUNK_PIXELS, max_buffer // 4)
    capacity -= capacity % 4
    return capacity if capacity >= MIN_CHUNK_PIXELS else 0


def _create_buffer_set(device, pipeline, capacity):
    import wgpu

    usage = wgpu.BufferUsage
    source_buffer = device.create_buffer(
        size=capacity * 4, usage=usage.STORAGE | usage.COPY_DST)
    selection_buffer = device.create_buffer(
        size=capacity, usage=usage.STORAGE | usage.COPY_DST)
    output_buffer = device.create_buffer(
        size=capacity * 4, usage=usage.STORAGE | usage.COPY_SRC)
    count_buffer = device.create_buffer(
        size=4, usage=usage.STORAGE | usage.COPY_SRC | usage.COPY_DST)
    params_buffer = device.create_buffer(
        size=12, usage=usage.UNIFORM | usage.COPY_DST)
    bind_group = device.create_bind_group(
        layout=pipeline.get_bind_group_layout(0),
        entries=[
            {"binding": 0, "resource": {"buffer": source_buffer}},
            {"binding": 1, "resource": {"buffer": selection_buffer}},
            {"binding": 2, "resource": {"buffer": output_buffer}},
            {"binding": 3, "resource": {"buffer": count_buffer}},
            {"binding": 4, "resource": {"buffer": params_buffer}},
        ])
    return (source_buffer, selection_buffer, output_buffer,
            count_buffer, params_buffer, bind_group)


def _validate(pixels, mask):
    rgba = np.asarray(pixels)
    coverage = np.asarray(mask)
    if rgba.dtype != np.uint8 or rgba.ndim != 3 or rgba.shape[2] != 4:
        raise ValueError("I pixel devono essere un array RGBA uint8.")
    if coverage.dtype != np.uint8 or coverage.shape != rgba.shape[:2]:
        raise ValueError("La maschera deve essere uint8 e corrispondere ai pixel.")
    return np.ascontiguousarray(rgba), np.ascontiguousarray(coverage)


def apply_alpha_mask_cpu(pixels, mask, *, erase=False, rounding="nearest"):
    """Apply selection coverage to alpha using the editor's existing rounding."""
    rgba, coverage = _validate(pixels, mask)
    alpha = rgba[:, :, 3].astype(np.uint16)
    selected = coverage.astype(np.uint16)
    retained = 255 - selected if erase else selected
    if rounding not in ("nearest", "floor"):
        raise ValueError("La modalità di arrotondamento deve essere nearest o floor.")
    numerator = alpha * retained
    if rounding == "nearest":
        numerator += 127
    result_alpha = (numerator // 255).astype(np.uint8)
    changed = (result_alpha != rgba[:, :, 3])
    if erase:
        changed |= (coverage == 255) & np.any(rgba != 0, axis=2)
    else:
        changed |= (result_alpha == 0) & np.any(rgba[:, :, :3] != 0, axis=2)
    result = rgba.copy()
    result[:, :, 3] = result_alpha
    result[result[:, :, 3] == 0] = 0
    return result, int(np.count_nonzero(changed))


def initialize():
    """Create and compile the Vulkan device once; return False on any failure."""
    global _device, _pipeline, _backend_info, _last_error, _buffer_sets, _max_chunk_pixels
    if _pipeline is not None:
        return True
    with _init_lock:
        if _pipeline is not None:
            return True
        try:
            import wgpu

            adapters = wgpu.gpu.enumerate_adapters_sync()
            adapter = next((item for item in adapters
                            if str(item.info.get("backend_type", "")).lower() == "vulkan"), None)
            if adapter is None:
                _last_error = "Nessun adapter Vulkan disponibile."
                return False
            capacity = _buffer_capacity(adapter.limits)
            if not capacity:
                _last_error = "I limiti dell'adapter Vulkan sono troppo bassi per il kernel immagini."
                return False
            device = adapter.request_device_sync()
            module = device.create_shader_module(code=_SHADER)
            pipeline = device.create_compute_pipeline(
                layout="auto", compute={"module": module, "entry_point": "main"})
            buffers = _create_buffer_set(device, pipeline, capacity)
            source_buffer, selection_buffer, output_buffer, count_buffer, params_buffer, _ = buffers
            device.queue.write_buffer(source_buffer, 0, np.zeros(4, dtype="<u4"))
            device.queue.write_buffer(selection_buffer, 0, np.zeros(1, dtype="<u4"))
            device.queue.write_buffer(count_buffer, 0, np.zeros(1, dtype="<u4"))
            device.queue.write_buffer(params_buffer, 0, np.asarray([4, 0, 1], dtype="<u4"))
            encoder = device.create_command_encoder()
            compute = encoder.begin_compute_pass()
            compute.set_pipeline(pipeline)
            compute.set_bind_group(0, buffers[5])
            compute.dispatch_workgroups(1)
            compute.end()
            device.queue.submit([encoder.finish()])
            device.queue.on_submitted_work_done_sync()
            _device = device
            _pipeline = pipeline
            _backend_info = dict(adapter.info)
            _max_chunk_pixels = capacity
            _buffer_sets = {capacity: buffers}
            _last_error = None
            return True
        except Exception as error:
            _last_error = f"{type(error).__name__}: {error}"
            return False


def start_warmup():
    """Initialize Vulkan away from Tk's event loop; CPU remains available meanwhile."""
    global _warmup_thread
    if _pipeline is not None:
        return _warmup_thread
    with _init_lock:
        if _pipeline is not None:
            return _warmup_thread
        if _warmup_thread is None or not _warmup_thread.is_alive():
            _warmup_thread = threading.Thread(target=initialize,
                                              name="automazionehc-vulkan-warmup", daemon=True)
            _warmup_thread.start()
    return _warmup_thread


def status():
    return {"available": _pipeline is not None, "backend": "Vulkan",
            "adapter": _backend_info, "error": _last_error}


def apply_alpha_mask_vulkan(pixels, mask, *, erase=False, rounding="nearest"):
    """Run alpha masking on Vulkan and return ``(rgba, changed_count)``.

    Inputs and the resulting image are contiguous RGBA/gray uint8 arrays. The
    whole transfer and readback are included in this operation's latency.
    """
    global _last_error
    rgba, coverage = _validate(pixels, mask)
    if rounding not in ("nearest", "floor"):
        raise ValueError("La modalità di arrotondamento deve essere nearest o floor.")
    if not initialize():
        return None
    if not np.little_endian:
        _last_error = "Il packing Vulkan richiede un host little-endian."
        return None

    height, width = coverage.shape
    pixel_count = width * height
    source_words = rgba.reshape(-1, 4).view("<u4").reshape(-1)
    selection_flat = coverage.reshape(-1)
    result_words = np.empty(pixel_count, dtype="<u4")
    changed_total = 0

    try:
        import wgpu

        device = _device
        pipeline = _pipeline
        usage = wgpu.BufferUsage
        with _queue_lock:
            chunk_capacity = _max_chunk_pixels
            for start in range(0, pixel_count, chunk_capacity):
                end = min(pixel_count, start + chunk_capacity)
                length = end - start
                groups = (length + 3) // 4
                padded_length = groups * 4
                if padded_length == length:
                    source_chunk = source_words[start:end]
                    selected_chunk = selection_flat[start:end]
                else:
                    source_chunk = np.zeros(padded_length, dtype="<u4")
                    source_chunk[:length] = source_words[start:end]
                    selected_chunk = np.zeros(padded_length, dtype=np.uint8)
                    selected_chunk[:length] = selection_flat[start:end]
                packed_selection = selected_chunk.view("<u4")
                capacity = chunk_capacity
                buffers = _buffer_sets.get(capacity)
                if buffers is None:
                    buffers = _create_buffer_set(device, pipeline, capacity)
                    _buffer_sets[capacity] = buffers
                source_buffer, selection_buffer, output_buffer, count_buffer, params_buffer, bind_group = buffers
                device.queue.write_buffer(source_buffer, 0, source_chunk)
                device.queue.write_buffer(selection_buffer, 0, packed_selection)
                device.queue.write_buffer(count_buffer, 0, np.zeros(1, dtype="<u4"))
                device.queue.write_buffer(
                    params_buffer, 0,
                    np.asarray([length, 1 if erase else 0,
                                1 if rounding == "nearest" else 0], dtype="<u4"))
                encoder = device.create_command_encoder()
                compute = encoder.begin_compute_pass()
                compute.set_pipeline(pipeline)
                compute.set_bind_group(0, bind_group)
                compute.dispatch_workgroups((groups + 63) // 64)
                compute.end()
                device.queue.submit([encoder.finish()])
                output = device.queue.read_buffer(output_buffer, size=padded_length * 4)
                count = device.queue.read_buffer(count_buffer)
                result_words[start:end] = np.frombuffer(output, dtype="<u4", count=length)
                changed_total += int(np.frombuffer(count, dtype="<u4", count=1)[0])
        _last_error = None
        result = result_words.view(np.uint8).reshape(height, width, 4).copy()
        return result, changed_total
    except Exception as error:
        _last_error = f"{type(error).__name__}: {error}"
        return None


def apply_alpha_mask(pixels, mask, *, erase=False, rounding="nearest"):
    """Use a ready Vulkan adapter for large masks; otherwise let CPU handle it."""
    rgba, coverage = _validate(pixels, mask)
    if rgba.shape[0] * rgba.shape[1] < MIN_ACCEL_PIXELS or _pipeline is None:
        return None
    return apply_alpha_mask_vulkan(rgba, coverage, erase=erase, rounding=rounding)
