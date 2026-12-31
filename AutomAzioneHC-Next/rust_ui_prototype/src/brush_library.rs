//! Built-in raster brush tips. Masks are generated locally so the gallery
//! does not depend on bundled artwork or external brush files.

use image::{Rgba, RgbaImage};

#[derive(Clone, Copy, Debug)]
pub struct BrushPreset {
    pub name: &'static str,
    pub group: &'static str,
    pub size: f32,
    pub spacing: f32,
    pub hardness: f32,
    pub flow: f32,
    kind: TipKind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum TipKind {
    SoftRound,
    HardRound,
    Calligraphy,
    Chalk,
    Charcoal,
    Pastel,
    Wax,
    Bristle,
    Rake,
    WatercolorEdge,
    WatercolorWash,
    Spatter,
    Stipple,
    Confetti,
    Foliage,
    Grass,
    Sparkle,
    Sponge,
    Canvas,
    Halftone,
}

pub const PRESETS: [BrushPreset; 30] = [
    preset(
        "Soft Round",
        "Generali",
        45.0,
        0.25,
        0.0,
        1.0,
        TipKind::SoftRound,
    ),
    preset(
        "Hard Round",
        "Generali",
        30.0,
        0.25,
        1.0,
        1.0,
        TipKind::HardRound,
    ),
    preset(
        "Hard Round Fine",
        "Generali",
        5.0,
        0.25,
        1.0,
        1.0,
        TipKind::HardRound,
    ),
    preset(
        "Soft Round Large",
        "Generali",
        150.0,
        0.15,
        0.0,
        1.0,
        TipKind::SoftRound,
    ),
    preset(
        "Airbrush Soft",
        "Generali",
        80.0,
        0.10,
        0.0,
        0.10,
        TipKind::SoftRound,
    ),
    preset(
        "Calligraphy Flat",
        "Generali",
        28.0,
        0.05,
        1.0,
        1.0,
        TipKind::Calligraphy,
    ),
    preset(
        "Hard Pencil",
        "Tecniche secche",
        3.0,
        0.10,
        1.0,
        1.0,
        TipKind::HardRound,
    ),
    preset(
        "Soft Pencil",
        "Tecniche secche",
        6.0,
        0.08,
        0.60,
        1.0,
        TipKind::SoftRound,
    ),
    preset(
        "Chalk",
        "Tecniche secche",
        40.0,
        0.20,
        0.90,
        1.0,
        TipKind::Chalk,
    ),
    preset(
        "Charcoal",
        "Tecniche secche",
        45.0,
        0.12,
        0.70,
        1.0,
        TipKind::Charcoal,
    ),
    preset(
        "Pastel",
        "Tecniche secche",
        50.0,
        0.15,
        0.85,
        1.0,
        TipKind::Pastel,
    ),
    preset(
        "Wax Crayon",
        "Tecniche secche",
        22.0,
        0.08,
        0.85,
        1.0,
        TipKind::Wax,
    ),
    preset(
        "Dry Bristle",
        "Tecniche secche",
        50.0,
        0.04,
        1.0,
        1.0,
        TipKind::Bristle,
    ),
    preset(
        "Rake",
        "Tecniche secche",
        60.0,
        0.03,
        1.0,
        1.0,
        TipKind::Rake,
    ),
    preset(
        "Watercolor Wet Edges",
        "Tecniche umide",
        60.0,
        0.25,
        0.30,
        1.0,
        TipKind::WatercolorEdge,
    ),
    preset(
        "Watercolor Wash",
        "Tecniche umide",
        140.0,
        0.12,
        0.0,
        0.35,
        TipKind::WatercolorWash,
    ),
    preset(
        "Ink Pen",
        "Tecniche umide",
        8.0,
        0.05,
        1.0,
        1.0,
        TipKind::HardRound,
    ),
    preset(
        "Oil Bristle",
        "Tecniche umide",
        70.0,
        0.03,
        1.0,
        1.0,
        TipKind::Bristle,
    ),
    preset(
        "Gouache Flat",
        "Tecniche umide",
        40.0,
        0.05,
        0.90,
        1.0,
        TipKind::Bristle,
    ),
    preset(
        "Ink Wash Sponge",
        "Tecniche umide",
        70.0,
        0.30,
        0.80,
        0.60,
        TipKind::Sponge,
    ),
    preset(
        "Spatter",
        "Effetti speciali",
        60.0,
        0.60,
        1.0,
        1.0,
        TipKind::Spatter,
    ),
    preset(
        "Stipple",
        "Effetti speciali",
        40.0,
        0.50,
        1.0,
        1.0,
        TipKind::Stipple,
    ),
    preset(
        "Confetti",
        "Effetti speciali",
        24.0,
        1.20,
        1.0,
        1.0,
        TipKind::Confetti,
    ),
    preset(
        "Foliage",
        "Effetti speciali",
        50.0,
        0.35,
        1.0,
        1.0,
        TipKind::Foliage,
    ),
    preset(
        "Grass",
        "Effetti speciali",
        70.0,
        0.25,
        1.0,
        1.0,
        TipKind::Grass,
    ),
    preset(
        "Sparkle",
        "Effetti speciali",
        40.0,
        1.50,
        1.0,
        1.0,
        TipKind::Sparkle,
    ),
    preset(
        "Sponge Texture",
        "Effetti speciali",
        60.0,
        0.45,
        0.95,
        1.0,
        TipKind::Sponge,
    ),
    preset(
        "Canvas Texture",
        "Effetti speciali",
        50.0,
        0.25,
        0.80,
        1.0,
        TipKind::Canvas,
    ),
    preset(
        "Halftone Dots",
        "Effetti speciali",
        80.0,
        0.25,
        0.50,
        1.0,
        TipKind::Halftone,
    ),
    preset(
        "Dual Grain",
        "Effetti speciali",
        50.0,
        0.25,
        0.60,
        1.0,
        TipKind::Charcoal,
    ),
];

const fn preset(
    name: &'static str,
    group: &'static str,
    size: f32,
    spacing: f32,
    hardness: f32,
    flow: f32,
    kind: TipKind,
) -> BrushPreset {
    BrushPreset {
        name,
        group,
        size,
        spacing,
        hardness,
        flow,
        kind,
    }
}

pub fn render_tip(kind: &str) -> Option<RgbaImage> {
    let preset = PRESETS.iter().find(|preset| preset.name == kind)?;
    let side = 128_u32;
    let mut image = RgbaImage::new(side, side);
    for y in 0..side {
        for x in 0..side {
            let nx = (x as f32 + 0.5) / side as f32 * 2.0 - 1.0;
            let ny = (y as f32 + 0.5) / side as f32 * 2.0 - 1.0;
            let radius = nx.hypot(ny);
            let alpha = match preset.kind {
                TipKind::SoftRound => ((1.0 - radius) / 0.27).clamp(0.0, 1.0),
                TipKind::HardRound => {
                    if radius <= 0.96 {
                        1.0
                    } else {
                        0.0
                    }
                }
                TipKind::Calligraphy => {
                    let (sin, cos) = std::f32::consts::FRAC_PI_4.sin_cos();
                    let u = (nx * cos + ny * sin).abs();
                    let v = (-nx * sin + ny * cos).abs();
                    if u <= 0.96 && v <= 0.24 { 1.0 } else { 0.0 }
                }
                TipKind::Chalk | TipKind::Charcoal | TipKind::Pastel | TipKind::Wax => {
                    let density = match preset.kind {
                        TipKind::Chalk => 0.55,
                        TipKind::Charcoal => 0.74,
                        TipKind::Pastel => 0.38,
                        _ => 0.26,
                    };
                    if radius <= 0.96 && noise(x, y, 42) > density {
                        let grain = if matches!(preset.kind, TipKind::Charcoal) {
                            (noise(x / 8, y / 8, 77) * 0.55 + 0.45).clamp(0.0, 1.0)
                        } else {
                            1.0
                        };
                        grain
                            * if matches!(preset.kind, TipKind::Pastel) {
                                0.8 + 0.2 * (nx * 38.0).cos()
                            } else {
                                1.0
                            }
                    } else {
                        0.0
                    }
                }
                TipKind::Bristle => {
                    if radius <= 0.96 {
                        if matches!(preset.name, "Gouache Flat") {
                            1.0
                        } else if (ny * 33.0).cos() > 0.2 {
                            1.0
                        } else {
                            0.0
                        }
                    } else {
                        0.0
                    }
                }
                TipKind::Rake => {
                    if nx.abs() < 0.10 && radius <= 0.96 && (ny * 17.0).cos() > 0.2 {
                        1.0
                    } else {
                        0.0
                    }
                }
                TipKind::WatercolorEdge => {
                    (0.20 + 0.76 * (-((radius - 0.88) / 0.08).powi(2)).exp())
                        * (radius <= 0.98) as u8 as f32
                }
                TipKind::WatercolorWash => {
                    (1.0 - radius * radius).max(0.0) * (0.82 + 0.18 * noise(x, y, 42))
                }
                TipKind::Canvas => {
                    (0.50 + 0.24 * (nx * 42.0).cos() + 0.24 * (ny * 42.0).cos()).clamp(0.0, 1.0)
                        * (radius <= 0.96) as u8 as f32
                }
                TipKind::Halftone => {
                    let dx = (nx * 20.0).rem_euclid(1.0) - 0.5;
                    let dy = (ny * 20.0).rem_euclid(1.0) - 0.5;
                    if dx.hypot(dy) < 0.30 && radius <= 0.96 {
                        1.0
                    } else {
                        0.0
                    }
                }
                TipKind::Sponge => {
                    if radius <= 0.96 && noise(x, y, 93) > 0.32 {
                        noise(x, y, 42)
                    } else {
                        0.0
                    }
                }
                TipKind::Sparkle => {
                    (1.0 - (nx * ny).abs() * 18.0).clamp(0.0, 1.0) * (1.0 - radius).max(0.0)
                }
                TipKind::Spatter
                | TipKind::Stipple
                | TipKind::Confetti
                | TipKind::Foliage
                | TipKind::Grass => procedural_shape(preset.kind, x, y, nx, ny),
            };
            image.put_pixel(
                x,
                y,
                Rgba([255, 255, 255, (alpha.clamp(0.0, 1.0) * 255.0).round() as u8]),
            );
        }
    }
    Some(image)
}

fn noise(x: u32, y: u32, seed: u32) -> f32 {
    let mut value = x.wrapping_mul(0x9E37_79B9) ^ y.wrapping_mul(0x85EB_CA6B) ^ seed;
    value ^= value >> 16;
    value = value.wrapping_mul(0x7FEB_352D);
    value ^= value >> 15;
    (value & 0x00FF_FFFF) as f32 / 16_777_215.0
}

fn procedural_shape(kind: TipKind, x: u32, y: u32, nx: f32, ny: f32) -> f32 {
    let count = match kind {
        TipKind::Spatter => 22,
        TipKind::Stipple => 34,
        TipKind::Confetti => 8,
        TipKind::Foliage => 9,
        TipKind::Grass => 15,
        _ => 0,
    };
    let mut coverage: f32 = 0.0;
    for index in 0..count {
        let salt = index * 3 + 101;
        let cx = noise(salt, 1, 23) * 1.48 - 0.74;
        let cy = noise(salt, 2, 41) * 1.48 - 0.74;
        let radius = if kind == TipKind::Stipple {
            0.025
        } else {
            0.025 + noise(salt, 3, 73) * 0.09
        };
        let alpha = match kind {
            TipKind::Grass => {
                let height = ((ny - (cy * 0.45 - 0.58)) / (1.32 - cy * 0.45)).clamp(0.0, 1.0);
                let axis = cx * 0.73 + (noise(salt, 4, 17) - 0.5) * (1.0 - height).powi(2) * 0.55;
                if (nx - axis).abs() < 0.065 * height.powf(0.75) && ny < 0.83 {
                    ((0.83 - ny) * 5.0).clamp(0.0, 1.0)
                } else {
                    0.0
                }
            }
            TipKind::Foliage => {
                if ((nx - cx) / 0.15).abs() + ((ny - cy) / 0.34).abs() < 1.0 {
                    1.0
                } else {
                    0.0
                }
            }
            TipKind::Confetti => {
                if (nx - cx).abs() < 0.15 && (ny - cy).abs() < 0.09 {
                    1.0
                } else {
                    0.0
                }
            }
            _ => {
                let distance = (nx - cx).hypot(ny - cy);
                if distance < radius { 1.0 } else { 0.0 }
            }
        };
        coverage = coverage.max(alpha);
    }
    if matches!(kind, TipKind::Spatter | TipKind::Stipple) && noise(x, y, 91) > 0.997 {
        1.0
    } else {
        coverage
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_stable_gallery_preset_renders_a_visible_tip() {
        assert_eq!(PRESETS.len(), 30);
        for preset in PRESETS {
            let tip = render_tip(preset.name).expect("preset tip");
            assert_eq!(tip.dimensions(), (128, 128), "{}", preset.name);
            assert!(tip.pixels().any(|pixel| pixel[3] > 0), "{}", preset.name);
        }
    }
}


// Keep the stable preset IDs separate from the localized display names.
pub fn label_key(id: &str) -> &str {
    match id {
        "Soft Round" => "Tondo morbido",
        "Hard Round" => "Tondo duro",
        "Hard Round Fine" => "Tondo duro fine",
        "Soft Round Large" => "Tondo morbido grande",
        "Airbrush Soft" => "Aerografo morbido",
        "Calligraphy Flat" => "Calligrafico piatto",
        "Hard Pencil" => "Matita dura",
        "Soft Pencil" => "Matita morbida",
        "Chalk" => "Gesso",
        "Charcoal" => "Carboncino",
        "Pastel" => "Pastello",
        "Wax Crayon" => "Pastello a cera",
        "Dry Bristle" => "Setole asciutte",
        "Rake" => "Rastrello",
        "Watercolor Wet Edges" => "Acquerello a bordi bagnati",
        "Watercolor Wash" => "Velatura ad acquerello",
        "Ink Pen" => "Penna a inchiostro",
        "Oil Bristle" => "Setole per olio",
        "Gouache Flat" => "Guazzo piatto",
        "Ink Wash Sponge" => "Spugna a inchiostro",
        "Spatter" => "Schizzi",
        "Stipple" => "Puntinismo",
        "Confetti" => "Coriandoli",
        "Foliage" => "Fogliame",
        "Grass" => "Erba",
        "Sparkle" => "Scintille",
        "Sponge Texture" => "Trama spugna",
        "Canvas Texture" => "Trama tela",
        "Halftone Dots" => "Retino a punti",
        "Dual Grain" => "Doppia grana",
        _ => id,
    }
}
