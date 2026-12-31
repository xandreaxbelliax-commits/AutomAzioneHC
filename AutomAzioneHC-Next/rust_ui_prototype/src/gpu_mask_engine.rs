use std::sync::{Mutex, OnceLock, mpsc};
use std::time::Duration;

use image::{GrayImage, RgbaImage};

const MIN_VULKAN_PIXELS: usize = 512 * 512;
const MAX_DISPATCH_GROUPS: usize = 65_535;
const WORKGROUP_SIZE: usize = 64;
const MAX_CHUNK_PIXELS: usize = MAX_DISPATCH_GROUPS * WORKGROUP_SIZE;
const PARAMETER_BYTES: u64 = 32;

const MASK_SHADER: &str = r#"
struct Params {
    width: u32,
    height: u32,
    mask_width: u32,
    mask_height: u32,
    offset_x: f32,
    offset_y: f32,
    pixel_count: u32,
    _padding: u32,
};

@group(0) @binding(0) var<storage, read> source: array<u32>;
@group(0) @binding(1) var<storage, read> mask_words: array<u32>;
@group(0) @binding(2) var<storage, read_write> output: array<u32>;
@group(0) @binding(3) var<uniform> params: Params;

fn mask_value(x: i32, y: i32) -> f32 {
    if (x < 0 || y < 0 || x >= i32(params.mask_width) || y >= i32(params.mask_height)) {
        return 0.0;
    }
    let index = u32(y) * params.mask_width + u32(x);
    let packed = mask_words[index / 4u];
    let value = (packed >> ((index % 4u) * 8u)) & 255u;
    return f32(value);
}

fn mask_coverage(document_x: f32, document_y: f32) -> u32 {
    let left = floor(document_x);
    let top = floor(document_y);
    let horizontal = document_x - left;
    let vertical = document_y - top;
    let x = i32(left);
    let y = i32(top);
    let upper = mask_value(x, y) * (1.0 - horizontal) + mask_value(x + 1, y) * horizontal;
    let lower = mask_value(x, y + 1) * (1.0 - horizontal) + mask_value(x + 1, y + 1) * horizontal;
    let value = upper * (1.0 - vertical) + lower * vertical;
    return u32(clamp(floor(value + 0.5), 0.0, 255.0));
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id: vec3<u32>) {
    let index = id.x;
    if (index >= params.pixel_count) {
        return;
    }
    let x = index % params.width;
    let y = index / params.width;
    let coverage = mask_coverage(
        params.offset_x + f32(x),
        params.offset_y + f32(y),
    );
    let pixel = source[index];
    let alpha = pixel >> 24u;
    let next_alpha = (alpha * coverage + 127u) / 255u;
    var rgb = pixel & 0x00ffffffu;
    if (next_alpha != alpha && next_alpha == 0u) {
        rgb = 0u;
    }
    output[index] = rgb | (next_alpha << 24u);
}
"#;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum MaskApplyBackend {
    Cpu,
    CpuFallback(String),
    Vulkan(String),
}

impl MaskApplyBackend {
    pub fn status_label(&self) -> String {
        match self {
            Self::Cpu => "CPU".to_owned(),
            Self::CpuFallback(reason) => format!("CPU (fallback Vulkan: {reason})"),
            Self::Vulkan(adapter) => format!("Vulkan · {adapter}"),
        }
    }
}

struct VulkanMaskState {
    device: eframe::wgpu::Device,
    queue: eframe::wgpu::Queue,
    pipeline: eframe::wgpu::ComputePipeline,
    adapter_name: String,
    max_storage_binding: usize,
}

static VULKAN_STATE: OnceLock<Result<Mutex<VulkanMaskState>, String>> = OnceLock::new();

/// Apply the AI mask on Vulkan for sufficiently large layers. Any unavailable
/// adapter or GPU error falls back to the exact CPU implementation.
pub fn apply_mask_with_fallback(
    source: &RgbaImage,
    mask: &GrayImage,
    offset: (f32, f32),
) -> Result<(Option<RgbaImage>, MaskApplyBackend), String> {
    if source.width() == 0 || source.height() == 0 || mask.width() == 0 || mask.height() == 0 {
        return Err("Immagine o maschera IA vuota.".to_owned());
    }
    if !offset.0.is_finite() || !offset.1.is_finite() {
        return Err("La posizione del livello non è valida.".to_owned());
    }

    if source.width() as usize * (source.height() as usize) < MIN_VULKAN_PIXELS {
        return cpu_apply(source, mask, offset, MaskApplyBackend::Cpu);
    }

    match vulkan_apply(source, mask, offset) {
        Ok((result, adapter)) => Ok((result, MaskApplyBackend::Vulkan(adapter))),
        Err(gpu_error) => cpu_apply(
            source,
            mask,
            offset,
            MaskApplyBackend::CpuFallback(gpu_error),
        ),
    }
}

fn cpu_apply(
    source: &RgbaImage,
    mask: &GrayImage,
    offset: (f32, f32),
    backend: MaskApplyBackend,
) -> Result<(Option<RgbaImage>, MaskApplyBackend), String> {
    Ok((
        crate::ai_mask_engine::apply_mask(source, mask, offset)?,
        backend,
    ))
}

fn vulkan_state() -> Result<&'static Mutex<VulkanMaskState>, String> {
    match VULKAN_STATE.get_or_init(create_vulkan_state) {
        Ok(state) => Ok(state),
        Err(error) => Err(error.clone()),
    }
}

fn create_vulkan_state() -> Result<Mutex<VulkanMaskState>, String> {
    use eframe::wgpu;

    let instance = wgpu::Instance::new(wgpu::InstanceDescriptor {
        backends: wgpu::Backends::VULKAN,
        ..wgpu::InstanceDescriptor::new_without_display_handle()
    });
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
        power_preference: wgpu::PowerPreference::HighPerformance,
        force_fallback_adapter: false,
        compatible_surface: None,
        ..Default::default()
    }))
    .map_err(|error| format!("adapter Vulkan non disponibile: {error}"))?;
    let adapter_name = adapter.get_info().name;
    let (device, queue) = pollster::block_on(adapter.request_device(&wgpu::DeviceDescriptor {
        label: Some("AutomAzioneHC AI mask Vulkan"),
        required_features: wgpu::Features::empty(),
        required_limits: wgpu::Limits::downlevel_defaults(),
        memory_hints: wgpu::MemoryHints::Performance,
        ..Default::default()
    }))
    .map_err(|error| format!("device Vulkan non disponibile: {error}"))?;

    let error_scope = device.push_error_scope(wgpu::ErrorFilter::Validation);
    let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("AutomAzioneHC AI mask WGSL"),
        source: wgpu::ShaderSource::Wgsl(MASK_SHADER.into()),
    });
    let pipeline = device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
        label: Some("AutomAzioneHC AI mask pipeline"),
        layout: None,
        module: &shader,
        entry_point: Some("main"),
        compilation_options: Default::default(),
        cache: None,
    });
    if let Some(error) = pollster::block_on(error_scope.pop()) {
        return Err(format!(
            "compilazione shader maschera non riuscita: {error}"
        ));
    }
    let max_storage_binding = device.limits().max_storage_buffer_binding_size as usize;
    Ok(Mutex::new(VulkanMaskState {
        device,
        queue,
        pipeline,
        adapter_name,
        max_storage_binding,
    }))
}

fn vulkan_apply(
    source: &RgbaImage,
    mask: &GrayImage,
    offset: (f32, f32),
) -> Result<(Option<RgbaImage>, String), String> {
    if !cfg!(target_endian = "little") {
        return Err("il packing Vulkan richiede un host little-endian".to_owned());
    }
    if offset.0.abs() > 1_000_000_000.0 || offset.1.abs() > 1_000_000_000.0 {
        return Err("offset troppo grande per la conversione WGSL".to_owned());
    }
    let mask_len = mask.as_raw().len();
    let padded_mask_len = mask_len.saturating_add(3) & !3;
    let mask_padded = padded_mask_len.max(4);
    let state = vulkan_state()?;
    let state = state
        .lock()
        .map_err(|_| "lock del motore Vulkan non disponibile".to_owned())?;
    if mask_padded > state.max_storage_binding {
        return Err("la maschera supera il limite del buffer Vulkan".to_owned());
    }
    let width = source.width() as usize;
    let height = source.height() as usize;
    let rows_per_chunk = (MAX_CHUNK_PIXELS / width).max(1);
    if width > MAX_CHUNK_PIXELS {
        return Err("la riga del livello supera la dimensione massima Vulkan".to_owned());
    }
    let chunk_bytes = width.min(MAX_CHUNK_PIXELS) * 4 * rows_per_chunk.min(height);
    if chunk_bytes > state.max_storage_binding {
        return Err("il livello supera il limite del buffer Vulkan".to_owned());
    }

    let device = &state.device;
    let queue = &state.queue;
    let source_buffer = device.create_buffer(&eframe::wgpu::BufferDescriptor {
        label: Some("AI mask source"),
        size: chunk_bytes as u64,
        usage: eframe::wgpu::BufferUsages::STORAGE | eframe::wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    });
    let mask_buffer = device.create_buffer(&eframe::wgpu::BufferDescriptor {
        label: Some("AI mask coverage"),
        size: mask_padded as u64,
        usage: eframe::wgpu::BufferUsages::STORAGE | eframe::wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    });
    let output_buffer = device.create_buffer(&eframe::wgpu::BufferDescriptor {
        label: Some("AI mask output"),
        size: chunk_bytes as u64,
        usage: eframe::wgpu::BufferUsages::STORAGE | eframe::wgpu::BufferUsages::COPY_SRC,
        mapped_at_creation: false,
    });
    let readback_buffer = device.create_buffer(&eframe::wgpu::BufferDescriptor {
        label: Some("AI mask readback"),
        size: chunk_bytes as u64,
        usage: eframe::wgpu::BufferUsages::COPY_DST | eframe::wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let params_buffer = device.create_buffer(&eframe::wgpu::BufferDescriptor {
        label: Some("AI mask parameters"),
        size: PARAMETER_BYTES,
        usage: eframe::wgpu::BufferUsages::UNIFORM | eframe::wgpu::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    });
    let bind_group = device.create_bind_group(&eframe::wgpu::BindGroupDescriptor {
        label: Some("AI mask buffers"),
        layout: &state.pipeline.get_bind_group_layout(0),
        entries: &[
            eframe::wgpu::BindGroupEntry {
                binding: 0,
                resource: source_buffer.as_entire_binding(),
            },
            eframe::wgpu::BindGroupEntry {
                binding: 1,
                resource: mask_buffer.as_entire_binding(),
            },
            eframe::wgpu::BindGroupEntry {
                binding: 2,
                resource: output_buffer.as_entire_binding(),
            },
            eframe::wgpu::BindGroupEntry {
                binding: 3,
                resource: params_buffer.as_entire_binding(),
            },
        ],
    });

    let mut padded_mask = vec![0_u8; mask_padded];
    padded_mask[..mask_len].copy_from_slice(mask.as_raw());
    queue.write_buffer(&mask_buffer, 0, &padded_mask);
    let mut output = source.clone();
    let mut start_y = 0_usize;
    while start_y < height {
        let rows = rows_per_chunk.min(height - start_y);
        let pixel_count = width * rows;
        let byte_start = start_y * width * 4;
        let byte_end = byte_start + pixel_count * 4;
        let source_bytes = &source.as_raw()[byte_start..byte_end];
        queue.write_buffer(&source_buffer, 0, source_bytes);
        let parameter_words = [
            source.width(),
            rows as u32,
            mask.width(),
            mask.height(),
            offset.0.to_bits(),
            (offset.1 + start_y as f32).to_bits(),
            pixel_count as u32,
            0,
        ];
        let mut parameter_bytes = [0_u8; PARAMETER_BYTES as usize];
        for (index, word) in parameter_words.into_iter().enumerate() {
            parameter_bytes[index * 4..index * 4 + 4].copy_from_slice(&word.to_le_bytes());
        }
        queue.write_buffer(&params_buffer, 0, &parameter_bytes);

        let mut encoder = device.create_command_encoder(&eframe::wgpu::CommandEncoderDescriptor {
            label: Some("AI mask compute"),
        });
        {
            let mut compute = encoder.begin_compute_pass(&eframe::wgpu::ComputePassDescriptor {
                label: Some("AI mask compute pass"),
                timestamp_writes: None,
            });
            compute.set_pipeline(&state.pipeline);
            compute.set_bind_group(0, &bind_group, &[]);
            compute.dispatch_workgroups(pixel_count.div_ceil(WORKGROUP_SIZE) as u32, 1, 1);
        }
        encoder.copy_buffer_to_buffer(
            &output_buffer,
            0,
            &readback_buffer,
            0,
            (pixel_count * 4) as u64,
        );
        queue.submit([encoder.finish()]);
        let readback_slice = readback_buffer.slice(..(pixel_count * 4) as u64);
        let (sender, receiver) = mpsc::channel();
        readback_slice.map_async(eframe::wgpu::MapMode::Read, move |result| {
            let _ = sender.send(result);
        });
        device
            .poll(eframe::wgpu::PollType::Wait {
                submission_index: None,
                timeout: Some(Duration::from_secs(60)),
            })
            .map_err(|error| format!("attesa del calcolo Vulkan non riuscita: {error}"))?;
        receiver
            .recv_timeout(Duration::from_secs(5))
            .map_err(|error| format!("lettura del risultato Vulkan non riuscita: {error}"))?
            .map_err(|error| format!("mappatura del risultato Vulkan non riuscita: {error}"))?;
        {
            let mapped = readback_slice
                .get_mapped_range()
                .map_err(|error| format!("accesso al risultato Vulkan non riuscito: {error}"))?;
            output.as_mut()[byte_start..byte_end].copy_from_slice(&mapped);
        }
        readback_buffer.unmap();
        start_y += rows;
    }

    let changed = (output != *source).then_some(output);
    Ok((changed, state.adapter_name.clone()))
}

#[cfg(test)]
mod tests {
    use super::{MaskApplyBackend, apply_mask_with_fallback};
    use crate::ai_mask_engine;
    use image::{GrayImage, Luma, Rgba, RgbaImage};

    #[test]
    fn small_mask_uses_the_cpu_fallback_with_matching_pixel_semantics() {
        let source = RgbaImage::from_fn(3, 1, |x, _| match x {
            0 => Rgba([90, 120, 150, 200]),
            1 => Rgba([40, 50, 60, 255]),
            _ => Rgba([1, 2, 3, 0]),
        });
        let mask = GrayImage::from_fn(3, 1, |x, _| {
            Luma([match x {
                0 => 128,
                1 => 0,
                _ => 255,
            }])
        });

        let (result, backend) = apply_mask_with_fallback(&source, &mask, (0.0, 0.0)).unwrap();
        assert_eq!(backend, MaskApplyBackend::Cpu);
        assert_eq!(
            result,
            ai_mask_engine::apply_mask(&source, &mask, (0.0, 0.0)).unwrap()
        );
    }

    #[test]
    fn vulkan_result_matches_cpu_on_a_fractional_offset_when_adapter_exists() {
        let source = RgbaImage::from_fn(768, 684, |x, y| {
            Rgba([
                (x % 251) as u8,
                (y % 239) as u8,
                ((x + y) % 253) as u8,
                ((x * 3 + y * 5) % 256) as u8,
            ])
        });
        let mask = GrayImage::from_fn(768, 684, |x, y| Luma([((x * 7 + y * 11) % 256) as u8]));
        let offset = (0.5, -0.25);
        let (result, backend) = apply_mask_with_fallback(&source, &mask, offset).unwrap();
        if matches!(backend, MaskApplyBackend::Vulkan(_)) {
            let expected = ai_mask_engine::apply_mask(&source, &mask, offset).unwrap();
            assert_eq!(
                result, expected,
                "Vulkan output must match the CPU pixel-for-pixel"
            );
            eprintln!("VULKAN_MASK_TEST_OK: {}", backend.status_label());
        } else {
            eprintln!("VULKAN_MASK_TEST_FALLBACK: {}", backend.status_label());
        }
    }
}
