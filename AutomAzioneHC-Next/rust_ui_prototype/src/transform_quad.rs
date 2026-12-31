use super::*;

// Map the unit square to the four corners, in frame-local coordinates.
// Keeping them normalized lets the existing scale/rotate controls work after distortion.
#[derive(Clone, Copy)]
pub(super) struct Projection {
    a: Vec2,
    b: Vec2,
    c: Vec2,
    g: f32,
    h: f32,
}
fn cross(a: Vec2, b: Vec2) -> f32 {
    a.x * b.y - a.y * b.x
}
const UNIT: [Vec2; 4] = [
    Vec2::ZERO,
    Vec2::new(1., 0.),
    Vec2::new(1., 1.),
    Vec2::new(0., 1.),
];
impl Projection {
    pub(super) fn new(q: [Vec2; 4]) -> Option<Self> {
        for i in 0..4 {
            let d = cross(q[(i + 1) % 4] - q[i], q[(i + 2) % 4] - q[(i + 1) % 4]);
            if !d.is_finite() || d < 0.00001 {
                return None;
            }
        }
        let [p, r, s, t] = q;
        let u = r - s;
        let v = t - s;
        let z = p - r + s - t;
        let g = cross(z, v) / cross(u, v);
        let h = cross(u, z) / cross(u, v);
        Some(Self {
            a: r * (1. + g) - p,
            b: t * (1. + h) - p,
            c: p,
            g,
            h,
        })
    }
    pub(super) fn forward(self, p: Vec2) -> Vec2 {
        (self.a * p.x + self.b * p.y + self.c) / (1. + self.g * p.x + self.h * p.y)
    }
    pub(super) fn inverse(self, p: Vec2) -> Vec2 {
        let a = self.a - p * self.g;
        let b = self.b - p * self.h;
        let v = p - self.c;
        Vec2::new(cross(v, b), cross(a, v)) / cross(a, b)
    }
}
impl TransformFrame {
    pub(super) fn corners(self) -> [Vec2; 4] {
        self.quad.unwrap_or(UNIT).map(|p| {
            transform_local_point(
                self,
                (p - Vec2::splat(0.5)) * Vec2::new(self.width, self.height),
            )
        })
    }
    pub(super) fn distort(
        self,
        gesture: TransformGesture,
        mut delta: Vec2,
        shift: bool,
        alt: bool,
    ) -> Self {
        let TransformGesture::Resize {
            horizontal: x,
            vertical: y,
        } = gesture
        else {
            return self;
        };
        if shift {
            if x != 0 {
                delta.x = 0.;
            } else {
                delta.y = 0.;
            }
        }
        let d = rotate_vector(delta, -self.angle_degrees) / Vec2::new(self.width, self.height);
        let mut q = self.quad.unwrap_or(UNIT);
        for (i, (sx, sy)) in [(-1, -1), (1, -1), (1, 1), (-1, 1)].into_iter().enumerate() {
            if (x == 0 || x == sx) && (y == 0 || y == sy) {
                q[i] += d;
            }
            if shift && alt && x == -sx && y == -sy {
                q[i] -= d;
            }
        }
        if Projection::new(q).is_none() {
            return self;
        }
        Self {
            quad: Some(q),
            ..self
        }
    }
}
pub(super) fn hit(frame: TransformFrame, p: Vec2, r: f32) -> Option<TransformGesture> {
    let q = frame.corners();
    let mut inside = true;
    let mut nearest = f32::INFINITY;
    let mut edge = 0;
    for i in 0..4 {
        let a = q[i];
        let d = q[(i + 1) % 4] - a;
        let t = ((p - a).dot(d) / d.length_sq().max(1e-8)).clamp(0., 1.);
        let dist = (p - a - d * t).length();
        if dist < nearest {
            nearest = dist;
            edge = i;
        }
        inside &= cross(d, p - a) >= 0.;
    }
    if nearest <= r {
        let (horizontal, vertical) = [(0, -1), (1, 0), (0, 1), (-1, 0)][edge];
        Some(TransformGesture::Resize {
            horizontal,
            vertical,
        })
    } else if inside {
        Some(TransformGesture::Move)
    } else {
        None
    }
}
pub(super) fn cursor(
    painter: &egui::Painter,
    pos: Pos2,
    frame: TransformFrame,
    hit: TransformGesture,
) {
    let mut lines = Vec::new();
    let mut arrow = |a: Vec2, b: Vec2| {
        let dir = (b - a).normalized();
        let normal = Vec2::new(-dir.y, dir.x);
        lines.push([pos + a, pos + b]);
        for sign in [-1., 1.] {
            lines.push([pos + b, pos + b - dir * 4.5 + normal * 3.5 * sign]);
        }
    };
    match hit {
        TransformGesture::Resize {
            horizontal,
            vertical,
        } => {
            let q = frame.corners();
            let d = match (horizontal, vertical) {
                (-1, 0) => q[3] - q[0],
                (1, 0) => q[2] - q[1],
                (0, -1) => q[1] - q[0],
                (0, 1) => q[2] - q[3],
                _ => Vec2::ZERO,
            };
            let axis = if d == Vec2::ZERO {
                rotate_vector(
                    Vec2::new(horizontal as f32, vertical as f32),
                    frame.angle_degrees,
                )
            } else {
                Vec2::new(-d.y, d.x)
            };
            let v = axis.normalized() * 12.;
            arrow(-v, v);
            arrow(v, -v);
        }
        TransformGesture::Move => {
            for v in [Vec2::X, Vec2::Y, -Vec2::X, -Vec2::Y] {
                arrow(Vec2::ZERO, v * 11.);
            }
        }
        TransformGesture::Rotate => {
            let arc = |i: i32| rotate_vector(Vec2::new(10., 0.), i as f32 * 15.);
            arrow(arc(16), arc(18));
            arrow(arc(4), arc(2));
            for i in 4..16 {
                lines.push([pos + arc(i), pos + arc(i + 1)]);
            }
        }
    }
    for (width, color) in [(4., Color32::BLACK), (1.8, Color32::WHITE)] {
        for &line in &lines {
            painter.line_segment(line, egui::Stroke::new(width, color));
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn distorted_corner_matches_inverse_and_edge_hit() {
        let base = TransformFrame {
            center: Vec2::splat(50.),
            width: 100.,
            height: 100.,
            angle_degrees: 0.,
            quad: None,
        };
        let gesture = TransformGesture::Resize {
            horizontal: 1,
            vertical: -1,
        };
        let f = base.distort(gesture, Vec2::new(-12., 15.), false, false);
        let q = f.corners();
        assert_eq!(q[0], Vec2::ZERO);
        assert!((q[1] - Vec2::new(88., 15.)).length() < 0.001);
        assert_eq!(
            transform_hit(f, (q[0] + q[1]) * 0.5, 1., 6.),
            Some(TransformGesture::Resize {
                horizontal: 0,
                vertical: -1
            })
        );
        let map = Projection::new(f.quad.unwrap()).unwrap();
        for p in UNIT.into_iter().chain([Vec2::new(0.3, 0.7)]) {
            assert!((map.inverse(map.forward(p)) - p).length() < 0.0001);
        }
        let pix = image::RgbaImage::from_pixel(100, 100, image::Rgba([255, 0, 0, 255]));
        let (result, _) = free_transform_layer_pixels(&pix, Vec2::ZERO, base, f).unwrap();
        assert_eq!(result.get_pixel(90, 3)[3], 0);
        assert_eq!(result.get_pixel(50, 50)[3], 255);
        let limited = base
            .distort(gesture, Vec2::new(-12., 15.), true, true)
            .corners();
        assert!((limited[1] - Vec2::new(100., 15.)).length() < 0.001);
        assert!((limited[3] - Vec2::new(0., 85.)).length() < 0.001);
    }
}
