use std::sync::atomic::{AtomicBool, Ordering};

use image::{GrayImage, Rgba, RgbaImage};

macro_rules! fill_choice {
    ($name:ident, $default:ident, {$($variant:ident => $label:literal),+ $(,)?}) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        pub enum $name { $($variant),+ }
        impl Default for $name { fn default() -> Self { Self::$default } }
        impl $name {
            pub const ALL: &'static [Self] = &[$(Self::$variant),+];
            pub fn label(self) -> &'static str {
                match self { $(Self::$variant => $label),+ }
            }
        }
    };
}

fill_choice!(FillEngine, Contextual, {
    Automatic => "Automatico", Standard => "Standard", PatchMatch => "PatchMatch",
    Contextual => "Riempimento contestuale"
});
fill_choice!(FillMethod, Texture, {
    Texture => "Texture e dettagli", Smooth => "Superfici uniformi",
    NavierStokes => "Navier–Stokes · linee e sfumature"
});
fill_choice!(FillSampling, Rectangular, {
    Auto => "Auto", SimilarEdge => "Auto simile al bordo", Rectangular => "Rettangolare",
    Custom => "Personalizzata"
});
fill_choice!(FillAdaptation, Default, {
    None => "Nessuno", Default => "Predefinito", High => "Alto", VeryHigh => "Molto alto"
});

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ContentFillConfig {
    /// Radius, in pixels, of the context patches used to compare donors.
    pub patch_radius: u8,
    /// Number of alternating propagation/random-search passes.
    pub iterations: u8,
    /// Distance from the selection bounds used to choose donor pixels. Zero
    /// selects an automatic window based on the selection size.
    pub sampling_radius: u32,
    /// Fixed seed keeps the same project and settings reproducible.
    pub random_seed: u64,
    pub engine: FillEngine,
    pub method: FillMethod,
    pub sampling: FillSampling,
    pub adaptation: FillAdaptation,
    /// Boundary blending in half-pixel increments.
    pub blend_half_px: u8,
    pub sample_visible: bool,
}

impl Default for ContentFillConfig {
    fn default() -> Self {
        Self {
            patch_radius: 3,
            iterations: 5,
            sampling_radius: 0,
            random_seed: 0xA4C1_7E29_63D0_51B3,
            engine: FillEngine::default(),
            method: FillMethod::default(),
            sampling: FillSampling::default(),
            adaptation: FillAdaptation::default(),
            blend_half_px: 0,
            sample_visible: true,
        }
    }
}

#[derive(Clone, Copy, Debug, Default)]
struct Match {
    x: u32,
    y: u32,
}

/// Fills the selected region by matching surrounding image patches.
///
/// The mask marks pixels to reconstruct. Donor patches are always taken from
/// outside that mask. The optional clip controls how strongly the result is
/// applied, preserving antialiased/soft selection edges.
pub fn content_aware_fill(
    source: &RgbaImage,
    remove_mask: &GrayImage,
    clip: Option<&GrayImage>,
    config: ContentFillConfig,
    cancelled: &AtomicBool,
) -> Result<RgbaImage, String> {
    if source.dimensions() != remove_mask.dimensions()
        || clip.is_some_and(|mask| mask.dimensions() != source.dimensions())
    {
        return Err("La selezione del riempimento non corrisponde al livello.".to_owned());
    }
    if cancelled.load(Ordering::Relaxed) {
        return Err("Riempimento annullato.".to_owned());
    }

    let (width, height) = source.dimensions();
    let Some(bounds) = mask_bounds(remove_mask) else {
        return Err("La selezione non contiene pixel da riempire.".to_owned());
    };
    if remove_mask.pixels().all(|pixel| pixel[0] > 0) {
        return Err("Non ci sono pixel esterni alla selezione da usare come sorgente.".to_owned());
    }

    let selection_width = bounds.2 - bounds.0;
    let selection_height = bounds.3 - bounds.1;
    let automatic_radius = selection_width.max(selection_height).max(16);
    let sampling_radius = if config.sampling_radius == 0 {
        automatic_radius
    } else {
        config.sampling_radius
    };
    let sample_bounds = expand_bounds(bounds, sampling_radius, width, height);

    // Keep the NNF compact on very large selections. The final fill is still
    // rendered at source resolution; only patch correspondence is sampled.
    let target_area = u64::from(selection_width) * u64::from(selection_height);
    let grid_step = ((target_area as f64 / 90_000.0).sqrt().ceil() as u32).max(1);
    let grid_width = selection_width.div_ceil(grid_step).max(1);
    let grid_height = selection_height.div_ceil(grid_step).max(1);
    let radius = effective_patch_radius(
        grid_width,
        grid_height,
        i32::from(config.patch_radius.clamp(1, 6)),
    );
    let patch_offsets = patch_sample_offsets(radius);

    let mut donors = collect_donors(remove_mask, sample_bounds, grid_step);
    if donors.is_empty() {
        donors = collect_donors(remove_mask, (0, 0, width, height), grid_step);
    }
    if donors.is_empty() {
        return Err("Non sono disponibili pixel esterni alla selezione da campionare.".to_owned());
    }
    let mut rng = config.random_seed.max(1);
    let mut field = vec![Match::default(); (grid_width * grid_height) as usize];
    let mut target_cells = vec![false; field.len()];
    let exact_initialization =
        (field.len() as u64).saturating_mul(donors.len() as u64) <= 1_000_000;
    for gy in 0..grid_height {
        for gx in 0..grid_width {
            let index = (gy * grid_width + gx) as usize;
            let x = (bounds.0 + gx * grid_step).min(bounds.2 - 1);
            let y = (bounds.1 + gy * grid_step).min(bounds.3 - 1);
            let cell_right = (x + grid_step).min(bounds.2);
            let cell_bottom = (y + grid_step).min(bounds.3);
            let has_hole = mask_region_nonempty(remove_mask, x, y, cell_right, cell_bottom);
            target_cells[index] = has_hole;
            field[index] = if has_hole {
                if exact_initialization {
                    donors
                        .iter()
                        .copied()
                        .min_by(|left, right| {
                            patch_cost(
                                source,
                                remove_mask,
                                (x, y),
                                (left.x, left.y),
                                &patch_offsets,
                                grid_step,
                            )
                            .total_cmp(&patch_cost(
                                source,
                                remove_mask,
                                (x, y),
                                (right.x, right.y),
                                &patch_offsets,
                                grid_step,
                            ))
                        })
                        .unwrap_or_else(|| donors[(next_random(&mut rng) as usize) % donors.len()])
                } else {
                    donors[(next_random(&mut rng) as usize) % donors.len()]
                }
            } else {
                Match { x, y }
            };
        }
    }

    let iterations = config.iterations.clamp(1, 10);
    for iteration in 0..iterations {
        let reverse = iteration % 2 == 1;
        for row in 0..grid_height {
            if cancelled.load(Ordering::Relaxed) {
                return Err("Riempimento annullato.".to_owned());
            }
            let gy = if reverse { grid_height - 1 - row } else { row };
            for column in 0..grid_width {
                let gx = if reverse {
                    grid_width - 1 - column
                } else {
                    column
                };
                let index = (gy * grid_width + gx) as usize;
                if !target_cells[index] {
                    continue;
                }
                let target_x = (bounds.0 + gx * grid_step).min(bounds.2 - 1);
                let target_y = (bounds.1 + gy * grid_step).min(bounds.3 - 1);
                let mut best = field[index];
                let mut best_cost = patch_cost(
                    source,
                    remove_mask,
                    (target_x, target_y),
                    (best.x, best.y),
                    &patch_offsets,
                    grid_step,
                );

                let directions: [(i32, i32); 2] = if reverse {
                    [(1, 0), (0, 1)]
                } else {
                    [(-1, 0), (0, -1)]
                };
                for (dx, dy) in directions {
                    let nx = gx as i32 + dx;
                    let ny = gy as i32 + dy;
                    if nx < 0 || ny < 0 || nx >= grid_width as i32 || ny >= grid_height as i32 {
                        continue;
                    }
                    let neighbor = field[(ny as u32 * grid_width + nx as u32) as usize];
                    // Standard PatchMatch propagation shifts with the target;
                    // the unshifted candidate also lets a boundary donor flow
                    // into a large, textureless interior without copying from
                    // a pixel that is itself being removed.
                    for candidate in [
                        Match {
                            x: (neighbor.x as i64 - i64::from(dx) * i64::from(grid_step))
                                .clamp(0, i64::from(width - 1))
                                as u32,
                            y: (neighbor.y as i64 - i64::from(dy) * i64::from(grid_step))
                                .clamp(0, i64::from(height - 1))
                                as u32,
                        },
                        neighbor,
                    ] {
                        if remove_mask.get_pixel(candidate.x, candidate.y)[0] > 0 {
                            continue;
                        }
                        let cost = patch_cost(
                            source,
                            remove_mask,
                            (target_x, target_y),
                            (candidate.x, candidate.y),
                            &patch_offsets,
                            grid_step,
                        );
                        if cost <= best_cost {
                            best = candidate;
                            best_cost = cost;
                        }
                    }
                }

                let mut search_radius = width.max(height).max(1);
                for _ in 0..iteration {
                    search_radius = (search_radius / 2).max(1);
                }
                for _ in 0..3 {
                    let candidate = Match {
                        x: (best.x as i64 + random_offset(&mut rng, search_radius) as i64)
                            .clamp(0, i64::from(width - 1)) as u32,
                        y: (best.y as i64 + random_offset(&mut rng, search_radius) as i64)
                            .clamp(0, i64::from(height - 1)) as u32,
                    };
                    if remove_mask.get_pixel(candidate.x, candidate.y)[0] > 0 {
                        continue;
                    }
                    let cost = patch_cost(
                        source,
                        remove_mask,
                        (target_x, target_y),
                        (candidate.x, candidate.y),
                        &patch_offsets,
                        grid_step,
                    );
                    if cost < best_cost {
                        best = candidate;
                        best_cost = cost;
                    }
                    search_radius = (search_radius / 2).max(1);
                }
                field[index] = best;
            }
        }
    }

    let mut output = source.clone();
    let vote_radius = u32::from(config.patch_radius.clamp(1, 6));
    for y in bounds.1..bounds.3 {
        if y % 32 == 0 && cancelled.load(Ordering::Relaxed) {
            return Err("Riempimento annullato.".to_owned());
        }
        for x in bounds.0..bounds.2 {
            if remove_mask.get_pixel(x, y)[0] == 0 {
                continue;
            }
            let gx = ((x - bounds.0) / grid_step).min(grid_width - 1);
            let gy = ((y - bounds.1) / grid_step).min(grid_height - 1);
            // Reconstruct from every overlapping matched patch instead of
            // copying only the nearest field entry. Single-patch copying
            // creates visible cell seams when adjacent matches select
            // different donors, especially in foliage and other textures.
            let mut vote = [0.0_f32; 4];
            let mut vote_weight = 0.0_f32;
            let left_gx = gx.saturating_sub(vote_radius);
            let right_gx = gx.saturating_add(vote_radius).min(grid_width - 1);
            let top_gy = gy.saturating_sub(vote_radius);
            let bottom_gy = gy.saturating_add(vote_radius).min(grid_height - 1);
            for patch_gy in top_gy..=bottom_gy {
                for patch_gx in left_gx..=right_gx {
                    let patch_x = bounds.0 + patch_gx * grid_step;
                    let patch_y = bounds.1 + patch_gy * grid_step;
                    let offset_x = i64::from(x) - i64::from(patch_x);
                    let offset_y = i64::from(y) - i64::from(patch_y);
                    if offset_x.unsigned_abs() > u64::from(vote_radius * grid_step)
                        || offset_y.unsigned_abs() > u64::from(vote_radius * grid_step)
                    {
                        continue;
                    }
                    let donor = field[(patch_gy * grid_width + patch_gx) as usize];
                    let sample_x = i64::from(donor.x) + offset_x;
                    let sample_y = i64::from(donor.y) + offset_y;
                    if sample_x < 0
                        || sample_y < 0
                        || sample_x >= i64::from(width)
                        || sample_y >= i64::from(height)
                        || remove_mask.get_pixel(sample_x as u32, sample_y as u32)[0] > 0
                    {
                        continue;
                    }
                    let distance_sq = (offset_x * offset_x + offset_y * offset_y) as f32;
                    let weight = 1.0 / (1.0 + distance_sq * 0.15);
                    let sample = source.get_pixel(sample_x as u32, sample_y as u32);
                    let alpha = f32::from(sample[3]) / 255.0;
                    for channel in 0..3 {
                        vote[channel] += f32::from(sample[channel]) * alpha * weight;
                    }
                    vote[3] += alpha * weight;
                    vote_weight += weight;
                }
            }
            let replacement = if vote_weight > 0.0 {
                let alpha = (vote[3] / vote_weight).clamp(0.0, 1.0);
                if alpha > f32::EPSILON {
                    let mut pixel = [0; 4];
                    for channel in 0..3 {
                        pixel[channel] = (vote[channel] / vote[3]).round().clamp(0.0, 255.0) as u8;
                    }
                    pixel[3] = (alpha * 255.0).round() as u8;
                    Rgba(pixel)
                } else {
                    Rgba([0, 0, 0, 0])
                }
            } else {
                let donor = field[(gy * grid_width + gx) as usize];
                let sample_x = (donor.x as i64 + i64::from(x)
                    - i64::from(bounds.0 + gx * grid_step))
                .clamp(0, i64::from(width - 1)) as u32;
                let sample_y = (donor.y as i64 + i64::from(y)
                    - i64::from(bounds.1 + gy * grid_step))
                .clamp(0, i64::from(height - 1)) as u32;
                *source.get_pixel(sample_x, sample_y)
            };
            let coverage = clip.map_or(255, |mask| mask.get_pixel(x, y)[0]);
            let original = *source.get_pixel(x, y);
            output.put_pixel(x, y, blend_replacement(original, replacement, coverage));
        }
    }
    Ok(output)
}

fn mask_bounds(mask: &GrayImage) -> Option<(u32, u32, u32, u32)> {
    let mut bounds: Option<(u32, u32, u32, u32)> = None;
    for (x, y, pixel) in mask.enumerate_pixels() {
        if pixel[0] == 0 {
            continue;
        }
        bounds = Some(
            bounds.map_or((x, y, x + 1, y + 1), |(left, top, right, bottom)| {
                (left.min(x), top.min(y), right.max(x + 1), bottom.max(y + 1))
            }),
        );
    }
    bounds
}

fn expand_bounds(
    bounds: (u32, u32, u32, u32),
    radius: u32,
    width: u32,
    height: u32,
) -> (u32, u32, u32, u32) {
    (
        bounds.0.saturating_sub(radius),
        bounds.1.saturating_sub(radius),
        bounds.2.saturating_add(radius).min(width),
        bounds.3.saturating_add(radius).min(height),
    )
}

fn mask_region_nonempty(mask: &GrayImage, left: u32, top: u32, right: u32, bottom: u32) -> bool {
    (top..bottom).any(|y| (left..right).any(|x| mask.get_pixel(x, y)[0] > 0))
}

fn collect_donors(
    remove_mask: &GrayImage,
    bounds: (u32, u32, u32, u32),
    target_step: u32,
) -> Vec<Match> {
    let area = u64::from(bounds.2 - bounds.0) * u64::from(bounds.3 - bounds.1);
    let cap = 160_000_u64;
    let stride = ((area as f64 / cap as f64).sqrt().ceil() as u32)
        .max(target_step / 2)
        .max(1);
    let mut donors = Vec::new();
    for y in (bounds.1..bounds.3).step_by(stride as usize) {
        for x in (bounds.0..bounds.2).step_by(stride as usize) {
            if remove_mask.get_pixel(x, y)[0] == 0 {
                donors.push(Match { x, y });
            }
        }
    }
    // A very thin sampling ring can fall between coarse sample points.
    if donors.len() < 32 && stride > 1 {
        for y in bounds.1..bounds.3 {
            for x in bounds.0..bounds.2 {
                if remove_mask.get_pixel(x, y)[0] == 0 {
                    donors.push(Match { x, y });
                    if donors.len() >= 512 {
                        return donors;
                    }
                }
            }
        }
    }
    donors
}

fn effective_patch_radius(grid_width: u32, grid_height: u32, configured_radius: i32) -> i32 {
    let context_radius = grid_width.max(grid_height).div_ceil(2);
    configured_radius.max(i32::try_from(context_radius).unwrap_or(i32::MAX))
}

fn patch_sample_offsets(radius: i32) -> Vec<i32> {
    let radius = radius.max(1);
    let sample_count = radius.saturating_mul(2).saturating_add(1).min(17) as usize;
    let span = i64::from(radius) * 2;
    (0..sample_count)
        .map(|index| (-i64::from(radius) + span * index as i64 / (sample_count - 1) as i64) as i32)
        .collect()
}

fn patch_cost(
    source: &RgbaImage,
    remove_mask: &GrayImage,
    target: (u32, u32),
    candidate: (u32, u32),
    patch_offsets: &[i32],
    sample_step: u32,
) -> f32 {
    let (width, height) = source.dimensions();
    let mut total = 0.0_f32;
    let mut weight_sum = 0.0_f32;
    for &dy in patch_offsets {
        for &dx in patch_offsets {
            let tx = target.0 as i64 + i64::from(dx) * i64::from(sample_step);
            let ty = target.1 as i64 + i64::from(dy) * i64::from(sample_step);
            let sx = candidate.0 as i64 + i64::from(dx) * i64::from(sample_step);
            let sy = candidate.1 as i64 + i64::from(dy) * i64::from(sample_step);
            if tx < 0
                || ty < 0
                || sx < 0
                || sy < 0
                || tx >= i64::from(width)
                || ty >= i64::from(height)
                || sx >= i64::from(width)
                || sy >= i64::from(height)
                || remove_mask.get_pixel(tx as u32, ty as u32)[0] > 0
                || remove_mask.get_pixel(sx as u32, sy as u32)[0] > 0
            {
                continue;
            }
            let a = source.get_pixel(tx as u32, ty as u32).0;
            let b = source.get_pixel(sx as u32, sy as u32).0;
            let distance = (dx as f32).powi(2) + (dy as f32).powi(2);
            let weight = 1.0 / (1.0 + distance * 0.15);
            let color_error = (0..3)
                .map(|channel| {
                    let delta = f32::from(a[channel]) - f32::from(b[channel]);
                    delta * delta
                })
                .sum::<f32>()
                / 3.0;
            total += color_error * weight;
            weight_sum += weight;
        }
    }
    let color_cost = if weight_sum > 0.0 {
        total / weight_sum
    } else {
        0.0
    };
    let dx = candidate.0 as f32 - target.0 as f32;
    let dy = candidate.1 as f32 - target.1 as f32;
    color_cost + (dx * dx + dy * dy) * 0.0005
}

fn blend_replacement(destination: Rgba<u8>, replacement: Rgba<u8>, coverage: u8) -> Rgba<u8> {
    if coverage == 0 {
        return destination;
    }
    if coverage == 255 {
        return replacement;
    }
    let amount = f32::from(coverage) / 255.0;
    let destination_alpha = f32::from(destination[3]) / 255.0;
    let replacement_alpha = f32::from(replacement[3]) / 255.0;
    let alpha = destination_alpha * (1.0 - amount) + replacement_alpha * amount;
    if alpha <= f32::EPSILON {
        return Rgba([0, 0, 0, 0]);
    }
    let mut pixel = [0; 4];
    for channel in 0..3 {
        let premultiplied = f32::from(destination[channel]) * destination_alpha * (1.0 - amount)
            + f32::from(replacement[channel]) * replacement_alpha * amount;
        pixel[channel] = (premultiplied / alpha).round().clamp(0.0, 255.0) as u8;
    }
    pixel[3] = (alpha * 255.0).round().clamp(0.0, 255.0) as u8;
    Rgba(pixel)
}

fn next_random(state: &mut u64) -> u64 {
    let mut value = *state;
    value ^= value << 13;
    value ^= value >> 7;
    value ^= value << 17;
    *state = value;
    value
}

fn random_offset(state: &mut u64, radius: u32) -> i32 {
    let span = u64::from(radius).saturating_mul(2).saturating_add(1);
    (next_random(state) % span) as i32 - radius as i32
}

#[cfg(test)]
mod tests {
    use std::sync::atomic::AtomicBool;

    use super::*;

    fn config() -> ContentFillConfig {
        ContentFillConfig {
            patch_radius: 2,
            iterations: 4,
            sampling_radius: 0,
            random_seed: 42,
            ..ContentFillConfig::default()
        }
    }

    fn patterned_image() -> RgbaImage {
        let mut image = RgbaImage::new(32, 24);
        for y in 0..24 {
            for x in 0..32 {
                let stripe = if (x / 4) % 2 == 0 { 35 } else { 185 };
                let shade = (x * 3 + y * 2) as u8;
                image.put_pixel(x, y, Rgba([stripe, shade, 255 - shade, 255]));
            }
        }
        image
    }

    fn rectangle_mask(width: u32, height: u32, rect: (u32, u32, u32, u32)) -> GrayImage {
        let mut mask = GrayImage::new(width, height);
        for y in rect.1..rect.3 {
            for x in rect.0..rect.2 {
                mask.put_pixel(x, y, image::Luma([255]));
            }
        }
        mask
    }

    fn damaged_patterned_image(mask: &GrayImage) -> RgbaImage {
        let mut image = patterned_image();
        for (x, y, pixel) in mask.enumerate_pixels() {
            if pixel[0] > 0 {
                image.put_pixel(x, y, Rgba([255, 0, 255, 255]));
            }
        }
        image
    }

    #[test]
    fn adaptive_patch_context_reaches_the_center_of_a_medium_hole() {
        let mask = rectangle_mask(64, 64, (15, 15, 49, 49));
        let radius = effective_patch_radius(34, 34, 3);
        let offsets = patch_sample_offsets(radius);
        assert_eq!(radius, 17);
        assert!(offsets.len() <= 17);
        assert!(offsets.contains(&0));

        let center = (32_i32, 32_i32);
        assert!(offsets.iter().any(|dy| {
            offsets.iter().any(|dx| {
                let x = center.0 + dx;
                let y = center.1 + dy;
                x >= 0 && y >= 0 && x < 64 && y < 64 && mask.get_pixel(x as u32, y as u32)[0] == 0
            })
        }));
    }

    #[test]
    fn reconstructs_a_hole_from_nearby_valid_patches_deterministically() {
        let mask = rectangle_mask(32, 24, (14, 8, 18, 16));
        let expected = patterned_image();
        let source = damaged_patterned_image(&mask);
        let cancelled = AtomicBool::new(false);
        let first = content_aware_fill(&source, &mask, None, config(), &cancelled).unwrap();
        let second = content_aware_fill(&source, &mask, None, config(), &cancelled).unwrap();
        assert_eq!(first, second);
        assert_ne!(first, source);
        assert_eq!(first.get_pixel(0, 0), source.get_pixel(0, 0));
        assert_eq!(first.get_pixel(31, 23), source.get_pixel(31, 23));
        assert!(mask.enumerate_pixels().any(|(x, y, pixel)| {
            pixel[0] > 0 && first.get_pixel(x, y) != source.get_pixel(x, y)
        }));
        let mut absolute_error = 0_u64;
        let mut compared_channels = 0_u64;
        for (x, y, _) in mask.enumerate_pixels().filter(|(_, _, pixel)| pixel[0] > 0) {
            let actual = first.get_pixel(x, y);
            let expected_pixel = expected.get_pixel(x, y);
            for channel in 0..3 {
                absolute_error += u64::from(actual[channel].abs_diff(expected_pixel[channel]));
                compared_channels += 1;
            }
        }
        let mean_error = absolute_error as f32 / compared_channels as f32;
        assert!(
            mean_error < 55.0,
            "synthetic patch reconstruction MAE {mean_error:.1}"
        );
    }

    #[test]
    fn soft_clip_preserves_pixels_outside_selection_and_blends_edges() {
        let mask = rectangle_mask(32, 24, (14, 8, 18, 16));
        let source = damaged_patterned_image(&mask);
        let cancelled = AtomicBool::new(false);
        let full = content_aware_fill(&source, &mask, None, config(), &cancelled).unwrap();
        let (soft_x, soft_y, _) = mask
            .enumerate_pixels()
            .find(|(x, y, selected)| {
                selected[0] > 0 && full.get_pixel(*x, *y) != source.get_pixel(*x, *y)
            })
            .expect("synthetic patch should alter at least one selected pixel");
        let mut clip = mask.clone();
        clip.put_pixel(soft_x, soft_y, image::Luma([128]));
        clip.put_pixel(13, 8, image::Luma([0]));
        let output = content_aware_fill(&source, &mask, Some(&clip), config(), &cancelled).unwrap();
        assert_eq!(output.get_pixel(13, 8), source.get_pixel(13, 8));
        let source_pixel = source.get_pixel(soft_x, soft_y);
        let full_pixel = full.get_pixel(soft_x, soft_y);
        let soft_pixel = output.get_pixel(soft_x, soft_y);
        for channel in 0..4 {
            let midpoint =
                (u16::from(source_pixel[channel]) + u16::from(full_pixel[channel]) + 1) / 2;
            assert!(u16::from(soft_pixel[channel]).abs_diff(midpoint) <= 1);
        }
    }

    #[test]
    fn rejects_dimension_mismatches_and_masks_without_donors() {
        let source = patterned_image();
        let cancelled = AtomicBool::new(false);
        assert!(
            content_aware_fill(&source, &GrayImage::new(2, 2), None, config(), &cancelled).is_err()
        );
        let all_selected = GrayImage::from_pixel(32, 24, image::Luma([255]));
        assert!(content_aware_fill(&source, &all_selected, None, config(), &cancelled).is_err());
    }

    #[test]
    fn cancellation_is_reported_without_returning_a_partial_result() {
        let source = patterned_image();
        let mask = rectangle_mask(32, 24, (14, 8, 18, 16));
        let cancelled = AtomicBool::new(true);
        assert_eq!(
            content_aware_fill(&source, &mask, None, config(), &cancelled).unwrap_err(),
            "Riempimento annullato."
        );
    }
}
