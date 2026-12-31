//! Alpha-aware geometry primitives for Puppet Warp.
//!
//! The first stage labels disconnected opaque regions and samples their
//! silhouettes. Keeping regions separate prevents a later triangulation from
//! connecting unrelated objects across transparent gaps.

use std::collections::{HashMap, HashSet, VecDeque};

use image::{GrayImage, Rgba, RgbaImage};

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AlphaComponent {
    /// Stable row-major component ID, starting at 1 (zero means transparent).
    pub id: u32,
    /// Bounding rectangle as `(x, y, width, height)`.
    pub bounds: [u32; 4],
    pub pixels: usize,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AlphaRegions {
    pub width: u32,
    pub height: u32,
    /// One label per alpha pixel. Zero is below the opacity threshold.
    pub labels: Vec<u32>,
    pub components: Vec<AlphaComponent>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct PuppetMesh {
    pub component_id: u32,
    pub spacing: f32,
    pub vertices: Vec<[f32; 2]>,
    pub triangles: Vec<[usize; 3]>,
    pub edges: Vec<[usize; 2]>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PuppetPinBinding {
    pub triangle: [usize; 3],
    pub barycentric: [f32; 3],
    pub source: [f32; 2],
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct PuppetPin {
    pub binding: PuppetPinBinding,
    pub destination: [f32; 2],
    /// Local rotation around the bound pin, in radians.
    pub rotation_radians: f32,
    /// Influence radius in layer pixels; zero derives it from neighboring pins.
    pub rotation_radius: f32,
}

#[derive(Clone, Copy)]
struct WeightedEdge {
    left: usize,
    right: usize,
    weight: f32,
}

impl PuppetMesh {
    /// Binds a pin to its containing face, or to the nearest vertex when the
    /// user places it just outside the alpha silhouette.
    pub fn bind_pin(&self, source: [f32; 2]) -> Option<PuppetPinBinding> {
        if !source[0].is_finite() || !source[1].is_finite() {
            return None;
        }
        for triangle in &self.triangles {
            let a = self.vertices[triangle[0]];
            let b = self.vertices[triangle[1]];
            let c = self.vertices[triangle[2]];
            if let Some(barycentric) = barycentric(source, a, b, c) {
                if barycentric.iter().all(|weight| *weight >= -1e-5) {
                    return Some(PuppetPinBinding {
                        triangle: *triangle,
                        barycentric,
                        source,
                    });
                }
            }
        }

        self.vertices
            .iter()
            .enumerate()
            .min_by(|(_, a), (_, b)| {
                distance_squared(**a, source).total_cmp(&distance_squared(**b, source))
            })
            .map(|(index, _)| PuppetPinBinding {
                triangle: [index; 3],
                barycentric: [1.0, 0.0, 0.0],
                source,
            })
    }

    /// Rasterizes this mesh by mapping destination pixels back into the source.
    /// Sampling is bilinear in premultiplied-alpha space to avoid dark fringes.
    pub fn warp_rgba(
        &self,
        source: &RgbaImage,
        deformed_vertices: &[[f32; 2]],
    ) -> Result<RgbaImage, &'static str> {
        let mut output = RgbaImage::new(source.width(), source.height());
        self.warp_into(source, deformed_vertices, &mut output, None)?;
        Ok(output)
    }

    pub fn warp_into(
        &self,
        source: &RgbaImage,
        deformed_vertices: &[[f32; 2]],
        output: &mut RgbaImage,
        regions: Option<&AlphaRegions>,
    ) -> Result<(), &'static str> {
        if deformed_vertices.len() != self.vertices.len()
            || deformed_vertices
                .iter()
                .flatten()
                .any(|value| !value.is_finite())
        {
            return Err("Puppet output mesh does not match the source mesh");
        }
        let (width, height) = source.dimensions();

        if width == 0 || height == 0 {
            return Ok(());
        }
        for triangle in &self.triangles {
            let destination = triangle.map(|index| deformed_vertices[index]);
            if triangle_area(destination[0], destination[1], destination[2]).abs() < 1e-8 {
                continue;
            }
            let min_x = destination
                .iter()
                .map(|point| point[0])
                .fold(f32::INFINITY, f32::min);
            let max_x = destination
                .iter()
                .map(|point| point[0])
                .fold(f32::NEG_INFINITY, f32::max);
            let min_y = destination
                .iter()
                .map(|point| point[1])
                .fold(f32::INFINITY, f32::min);
            let max_y = destination
                .iter()
                .map(|point| point[1])
                .fold(f32::NEG_INFINITY, f32::max);
            let x0 = ((min_x - 0.5).ceil() as i32).clamp(0, width as i32);
            let x1 = ((max_x - 0.5).floor() as i32).clamp(-1, width as i32 - 1);
            let y0 = ((min_y - 0.5).ceil() as i32).clamp(0, height as i32);
            let y1 = ((max_y - 0.5).floor() as i32).clamp(-1, height as i32 - 1);
            if x0 > x1 || y0 > y1 {
                continue;
            }
            let source_triangle = triangle.map(|index| self.vertices[index]);
            for y in y0..=y1 {
                for x in x0..=x1 {
                    let point = [x as f32 + 0.5, y as f32 + 0.5];
                    let Some(weights) =
                        barycentric(point, destination[0], destination[1], destination[2])
                    else {
                        continue;
                    };
                    if weights.iter().any(|weight| *weight < -1e-5) {
                        continue;
                    }
                    let source_point = [
                        source_triangle[0][0] * weights[0]
                            + source_triangle[1][0] * weights[1]
                            + source_triangle[2][0] * weights[2],
                        source_triangle[0][1] * weights[0]
                            + source_triangle[1][1] * weights[1]
                            + source_triangle[2][1] * weights[2],
                    ];
                    let sample = sample_bilinear_premultiplied(
                        source,
                        source_point,
                        regions.map(|r| (r, self.component_id)),
                    );
                    if sample[3] != 0 {
                        output.put_pixel(x as u32, y as u32, sample);
                    }
                }
            }
        }
        Ok(())
    }

    /// Runs a local/global as-rigid-as-possible solve with soft barycentric
    /// pin constraints. The returned coordinates are in layer-local pixels.
    pub fn deform(
        &self,
        pins: &[PuppetPin],
        strength: f32,
        iterations: usize,
    ) -> Result<Vec<[f32; 2]>, &'static str> {
        if self.vertices.is_empty() || self.triangles.is_empty() {
            return Err("Puppet mesh is empty");
        }
        if !strength.is_finite() || !(0.0..=1.0).contains(&strength) {
            return Err("Puppet strength must be between zero and one");
        }
        if pins.iter().any(|pin| {
            !pin.destination[0].is_finite()
                || !pin.destination[1].is_finite()
                || !pin.rotation_radians.is_finite()
                || !pin.rotation_radius.is_finite()
                || pin.rotation_radius < 0.0
                || pin
                    .binding
                    .triangle
                    .iter()
                    .any(|index| *index >= self.vertices.len())
        }) {
            return Err("Puppet pin contains invalid coordinates");
        }
        if pins.is_empty() || strength == 0.0 {
            return Ok(self.vertices.clone());
        }

        if pins.len() == 1 && pins[0].rotation_radians.abs() <= 1e-6 {
            let pin = pins[0];
            let pivot = pin
                .binding
                .position_in(&self.vertices)
                .ok_or("Invalid pin")?;
            let shift = [0, 1].map(|i| (pin.destination[i] - pivot[i]) * strength);
            return Ok(self
                .vertices
                .iter()
                .map(|p| [p[0] + shift[0], p[1] + shift[1]])
                .collect());
        }
        let edges = self.weighted_edges();
        if edges.is_empty() {
            return Err("Puppet mesh has no usable edges");
        }
        let mut diagonal = vec![0.0f32; self.vertices.len()];
        for edge in &edges {
            diagonal[edge.left] += edge.weight;
            diagonal[edge.right] += edge.weight;
        }
        let mean_diagonal = diagonal.iter().sum::<f32>() / diagonal.len() as f32;
        let pin_weight = 1.0e4 * mean_diagonal.max(1.0);
        let target_specs: Vec<_> = pins
            .iter()
            .map(|pin| {
                let source = pin
                    .binding
                    .position_in(&self.vertices)
                    .unwrap_or(pin.binding.source);
                let destination = [
                    source[0] + (pin.destination[0] - source[0]) * strength,
                    source[1] + (pin.destination[1] - source[1]) * strength,
                ];
                (
                    pin.binding.triangle,
                    pin.binding.barycentric,
                    source,
                    destination,
                )
            })
            .collect();
        let rotation_specs: Vec<_> = pins
            .iter()
            .enumerate()
            .filter_map(|(index, pin)| {
                if pin.rotation_radians.abs() <= 1e-6 {
                    return None;
                }
                let pivot = pin.destination;
                let nearest = pins
                    .iter()
                    .enumerate()
                    .filter(|(other, _)| *other != index)
                    .map(|(_, other)| distance_squared(pivot, other.destination).sqrt())
                    .fold(f32::INFINITY, f32::min);
                let automatic_radius = if nearest.is_finite() {
                    (nearest * 0.9).max(self.spacing * 2.0)
                } else {
                    self.spacing * 4.0
                };
                let radius = if pin.rotation_radius > 0.0 {
                    pin.rotation_radius
                } else {
                    automatic_radius
                };
                Some((pivot, pin.rotation_radians, radius.max(1.0)))
            })
            .collect();
        for (indices, weights, _, _) in &target_specs {
            for slot in 0..3 {
                diagonal[indices[slot]] += pin_weight * weights[slot] * weights[slot];
            }
        }
        for value in &mut diagonal {
            *value = value.max(1e-8);
        }

        let rest = &self.vertices;
        let mut current = rest.clone();
        let iteration_count = iterations.clamp(1, 80);
        let max_distance = target_specs
            .iter()
            .map(|(_, _, source, target)| distance_squared(*source, *target).sqrt())
            .fold(0.0f32, f32::max);
        let step_distance = (self.spacing * 2.0).max(8.0);
        let step_count = (max_distance / step_distance).ceil().clamp(1.0, 24.0) as usize;
        let mut stalled = false;
        for step in 1..=step_count {
            let fraction = step as f32 / step_count as f32;
            let constraints: Vec<_> = target_specs
                .iter()
                .map(|(indices, weights, source, target)| {
                    (
                        *indices,
                        *weights,
                        [
                            source[0] + (target[0] - source[0]) * fraction,
                            source[1] + (target[1] - source[1]) * fraction,
                        ],
                    )
                })
                .collect();
            let stage_iterations = if step == step_count {
                iteration_count
            } else {
                iteration_count.min(7)
            };
            for _ in 0..stage_iterations {
                let rotations = local_rotations(rest, &current, &edges, &rotation_specs);
                let mut rhs = vec![[0.0f32; 2]; rest.len()];
                for edge in &edges {
                    let (left_rotation, right_rotation) =
                        (rotations[edge.left], rotations[edge.right]);
                    let cosine = left_rotation[0] + right_rotation[0];
                    let sine = left_rotation[1] + right_rotation[1];
                    let magnitude = cosine.hypot(sine).max(1e-8);
                    let cosine = cosine / magnitude;
                    let sine = sine / magnitude;
                    let source = [
                        rest[edge.left][0] - rest[edge.right][0],
                        rest[edge.left][1] - rest[edge.right][1],
                    ];
                    let rotated = [
                        edge.weight * (cosine * source[0] - sine * source[1]),
                        edge.weight * (sine * source[0] + cosine * source[1]),
                    ];
                    rhs[edge.left][0] += rotated[0];
                    rhs[edge.left][1] += rotated[1];
                    rhs[edge.right][0] -= rotated[0];
                    rhs[edge.right][1] -= rotated[1];
                }
                for (indices, weights, destination) in &constraints {
                    for slot in 0..3 {
                        rhs[indices[slot]][0] += pin_weight * weights[slot] * destination[0];
                        rhs[indices[slot]][1] += pin_weight * weights[slot] * destination[1];
                    }
                }
                let candidate = [0, 1].map(|axis| {
                    let b: Vec<_> = rhs.iter().map(|value| value[axis]).collect();
                    let initial: Vec<_> = current.iter().map(|value| value[axis]).collect();
                    conjugate_gradient(&edges, &constraints, pin_weight, &diagonal, &b, &initial)
                });
                let proposal: Vec<_> = (0..rest.len())
                    .map(|index| [candidate[0][index], candidate[1][index]])
                    .collect();
                if proposal.iter().flatten().any(|value| !value.is_finite()) {
                    return Err("Puppet solve produced non-finite coordinates");
                }

                let mut blend = 1.0f32;
                while blend >= 1.0 / 64.0 {
                    let blended: Vec<_> = current
                        .iter()
                        .zip(&proposal)
                        .map(|(from, to)| {
                            [
                                from[0] + (to[0] - from[0]) * blend,
                                from[1] + (to[1] - from[1]) * blend,
                            ]
                        })
                        .collect();
                    if preserves_mesh_orientation(rest, &blended, &self.triangles) {
                        current = blended;
                        break;
                    }
                    blend *= 0.5;
                }
                if blend < 1.0 / 64.0 {
                    stalled = true;
                    break;
                }
            }
            if stalled {
                break;
            }
        }
        Ok(current)
    }

    fn weighted_edges(&self) -> Vec<WeightedEdge> {
        let mut weights = HashMap::<[usize; 2], f32>::new();
        for triangle in &self.triangles {
            let [a, b, c] = triangle.map(|index| self.vertices[index]);
            for (left, right, pivot) in [
                (triangle[1], triangle[2], a),
                (triangle[2], triangle[0], b),
                (triangle[0], triangle[1], c),
            ] {
                let u = [
                    self.vertices[left][0] - pivot[0],
                    self.vertices[left][1] - pivot[1],
                ];
                let v = [
                    self.vertices[right][0] - pivot[0],
                    self.vertices[right][1] - pivot[1],
                ];
                let cross = (u[0] * v[1] - u[1] * v[0]).abs().max(1e-8);
                let cotangent = (u[0] * v[0] + u[1] * v[1]) / cross;
                let weight = (0.5 * cotangent).clamp(0.05, 8.0);
                let edge = [left.min(right), left.max(right)];
                *weights.entry(edge).or_default() += weight;
            }
        }
        let mut edges: Vec<_> = weights
            .into_iter()
            .filter_map(|([left, right], weight)| {
                (weight.is_finite() && weight > 0.0).then_some(WeightedEdge {
                    left,
                    right,
                    weight,
                })
            })
            .collect();
        edges.sort_by_key(|edge| (edge.left, edge.right));
        edges
    }
}

impl PuppetPinBinding {
    pub fn position_in(&self, vertices: &[[f32; 2]]) -> Option<[f32; 2]> {
        let points = [
            *vertices.get(self.triangle[0])?,
            *vertices.get(self.triangle[1])?,
            *vertices.get(self.triangle[2])?,
        ];
        Some([
            points[0][0] * self.barycentric[0]
                + points[1][0] * self.barycentric[1]
                + points[2][0] * self.barycentric[2],
            points[0][1] * self.barycentric[0]
                + points[1][1] * self.barycentric[1]
                + points[2][1] * self.barycentric[2],
        ])
    }
}

impl AlphaRegions {
    pub fn label(alpha: &GrayImage, threshold: u8) -> Self {
        let (width, height) = alpha.dimensions();
        let mut labels = vec![0; (width as usize).saturating_mul(height as usize)];
        let mut components = Vec::new();
        let mut queue = VecDeque::new();
        let mut next_id = 1u32;

        for y in 0..height {
            for x in 0..width {
                let offset = y as usize * width as usize + x as usize;
                if labels[offset] != 0 || alpha.get_pixel(x, y).0[0] < threshold {
                    continue;
                }

                let id = next_id;
                next_id = next_id.saturating_add(1);
                labels[offset] = id;
                queue.push_back((x, y));
                let (mut min_x, mut min_y, mut max_x, mut max_y) = (x, y, x, y);
                let mut pixels = 0usize;

                while let Some((cx, cy)) = queue.pop_front() {
                    pixels += 1;
                    min_x = min_x.min(cx);
                    min_y = min_y.min(cy);
                    max_x = max_x.max(cx);
                    max_y = max_y.max(cy);
                    let y0 = cy.saturating_sub(1);
                    let y1 = (cy + 1).min(height.saturating_sub(1));
                    let x0 = cx.saturating_sub(1);
                    let x1 = (cx + 1).min(width.saturating_sub(1));
                    for ny in y0..=y1 {
                        for nx in x0..=x1 {
                            let neighbor = ny as usize * width as usize + nx as usize;
                            if labels[neighbor] == 0 && alpha.get_pixel(nx, ny).0[0] >= threshold {
                                labels[neighbor] = id;
                                queue.push_back((nx, ny));
                            }
                        }
                    }
                }

                components.push(AlphaComponent {
                    id,
                    bounds: [min_x, min_y, max_x - min_x + 1, max_y - min_y + 1],
                    pixels,
                });
            }
        }

        Self {
            width,
            height,
            labels,
            components,
        }
    }

    pub fn component_at(&self, x: u32, y: u32) -> Option<u32> {
        if x >= self.width || y >= self.height {
            return None;
        }
        let id = self.labels[y as usize * self.width as usize + x as usize];
        (id != 0).then_some(id)
    }

    /// Returns silhouette samples separated by at least half the mesh spacing.
    /// Pixel centers are used so every sample remains on the source silhouette.
    pub fn sample_boundary(&self, component_id: u32, spacing: f32) -> Vec<[f32; 2]> {
        if component_id == 0 || spacing <= 0.0 || !spacing.is_finite() {
            return Vec::new();
        }
        let Some(component) = self
            .components
            .iter()
            .find(|component| component.id == component_id)
        else {
            return Vec::new();
        };
        let minimum_distance = (spacing * 0.5).max(1.0);
        let cell_size = minimum_distance;
        let mut bins: HashMap<(i32, i32), Vec<[f32; 2]>> = HashMap::new();
        let mut points = Vec::new();

        let [left, top, width, height] = component.bounds;
        for y in top..top + height {
            for x in left..left + width {
                if self.component_at(x, y) != Some(component_id) {
                    continue;
                }
                if !self.is_boundary_pixel(component_id, x, y) {
                    continue;
                }
                let point = [x as f32 + 0.5, y as f32 + 0.5];
                let cell = (
                    (point[0] / cell_size).floor() as i32,
                    (point[1] / cell_size).floor() as i32,
                );
                let min_distance_squared = minimum_distance * minimum_distance;
                let close = (-1..=1).any(|dy| {
                    (-1..=1).any(|dx| {
                        bins.get(&(cell.0 + dx, cell.1 + dy)).is_some_and(|bucket| {
                            bucket.iter().any(|other| {
                                let x = point[0] - other[0];
                                let y = point[1] - other[1];
                                x * x + y * y < min_distance_squared
                            })
                        })
                    })
                });
                if !close {
                    bins.entry(cell).or_default().push(point);
                    points.push(point);
                }
            }
        }

        points
    }

    /// Builds one alpha-conforming, roughly equilateral mesh per opaque island.
    /// The small dilation leaves room for antialiased edge pixels during warp.
    pub fn build_meshes(&self, spacing: f32) -> Vec<PuppetMesh> {
        if !spacing.is_finite() || spacing < 2.0 {
            return Vec::new();
        }
        self.components
            .iter()
            .filter_map(|component| self.build_component_mesh(component, spacing))
            .collect()
    }

    fn build_component_mesh(&self, component: &AlphaComponent, spacing: f32) -> Option<PuppetMesh> {
        // A cell touching the silhouette must cover the entire pixel, including
        // narrow tips between boundary samples. Shared corners prevent cracks.
        let [left, top, width, height] = component.bounds;
        let cols = (width as f32 / spacing).ceil().max(1.0) as u32;
        let rows = (height as f32 / spacing).ceil().max(1.0) as u32;
        let mut points = Vec::new();
        let mut corners = HashMap::new();
        let mut triangles = Vec::new();
        let edge = |origin: u32, length: u32, i: u32, n: u32| {
            origin + (length as u64 * i as u64 / n as u64) as u32
        };
        for row in 0..rows {
            let y0 = edge(top, height, row, rows);
            let y1 = edge(top, height, row + 1, rows);
            for col in 0..cols {
                let x0 = edge(left, width, col, cols);
                let x1 = edge(left, width, col + 1, cols);
                if !(y0..y1).any(|y| {
                    let start = y as usize * self.width as usize;
                    self.labels[start + x0 as usize..start + x1 as usize].contains(&component.id)
                }) {
                    continue;
                }
                let [a, b, c, d] = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)].map(|(x, y)| {
                    *corners.entry((x, y)).or_insert_with(|| {
                        points.push([x as f32, y as f32]);
                        points.len() - 1
                    })
                });
                if (row + col) % 2 == 0 {
                    triangles.extend([[a, b, c], [a, c, d]]);
                } else {
                    triangles.extend([[a, b, d], [b, c, d]]);
                }
            }
        }
        if triangles.is_empty() {
            return None;
        }
        let mut edges = HashSet::new();
        for triangle in &triangles {
            for (a, b) in [
                (triangle[0], triangle[1]),
                (triangle[1], triangle[2]),
                (triangle[2], triangle[0]),
            ] {
                edges.insert([a.min(b), a.max(b)]);
            }
        }
        let mut edges: Vec<_> = edges.into_iter().collect();
        edges.sort_unstable();
        Some(PuppetMesh {
            component_id: component.id,
            spacing,
            vertices: points,
            triangles,
            edges,
        })
    }

    fn is_boundary_pixel(&self, id: u32, x: u32, y: u32) -> bool {
        let x0 = x.saturating_sub(1);
        let y0 = y.saturating_sub(1);
        let x1 = (x + 1).min(self.width.saturating_sub(1));
        let y1 = (y + 1).min(self.height.saturating_sub(1));
        for ny in y0..=y1 {
            for nx in x0..=x1 {
                if self.component_at(nx, ny) != Some(id) {
                    return true;
                }
            }
        }
        false
    }
}

fn triangle_area(a: [f32; 2], b: [f32; 2], c: [f32; 2]) -> f32 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

fn barycentric(point: [f32; 2], a: [f32; 2], b: [f32; 2], c: [f32; 2]) -> Option<[f32; 3]> {
    let ab = [b[0] - a[0], b[1] - a[1]];
    let ac = [c[0] - a[0], c[1] - a[1]];
    let ap = [point[0] - a[0], point[1] - a[1]];
    let determinant = ab[0] * ac[1] - ab[1] * ac[0];
    if determinant.abs() < 1e-8 {
        return None;
    }
    let v = (ap[0] * ac[1] - ap[1] * ac[0]) / determinant;
    let w = (ab[0] * ap[1] - ab[1] * ap[0]) / determinant;
    Some([1.0 - v - w, v, w])
}

fn distance_squared(a: [f32; 2], b: [f32; 2]) -> f32 {
    let dx = a[0] - b[0];
    let dy = a[1] - b[1];
    dx * dx + dy * dy
}

fn sample_bilinear_premultiplied(
    image: &RgbaImage,
    point: [f32; 2],
    mask: Option<(&AlphaRegions, u32)>,
) -> Rgba<u8> {
    let x = point[0] - 0.5;
    let y = point[1] - 0.5;
    if !x.is_finite() || !y.is_finite() {
        return Rgba([0, 0, 0, 0]);
    }
    let x0 = x.floor() as i32;
    let y0 = y.floor() as i32;
    let tx = x - x.floor();
    let ty = y - y.floor();
    let mut premultiplied = [0.0f32; 4];
    for (dx, dy, weight) in [
        (0, 0, (1.0 - tx) * (1.0 - ty)),
        (1, 0, tx * (1.0 - ty)),
        (0, 1, (1.0 - tx) * ty),
        (1, 1, tx * ty),
    ] {
        let sx = x0 + dx;
        let sy = y0 + dy;
        if sx < 0 || sy < 0 || sx >= image.width() as i32 || sy >= image.height() as i32 {
            continue;
        }
        if let Some((regions, id)) = mask {
            if regions.component_at(sx as u32, sy as u32) != Some(id) {
                continue;
            }
        }
        let pixel = image.get_pixel(sx as u32, sy as u32).0;
        let alpha = pixel[3] as f32 / 255.0;
        for channel in 0..3 {
            premultiplied[channel] += pixel[channel] as f32 * alpha * weight;
        }
        premultiplied[3] += pixel[3] as f32 * weight;
    }
    let alpha = premultiplied[3].clamp(0.0, 255.0);
    if alpha <= 1e-6 {
        return Rgba([0, 0, 0, 0]);
    }
    let alpha_fraction = alpha / 255.0;
    let mut result = [0u8; 4];
    for channel in 0..3 {
        result[channel] = (premultiplied[channel] / alpha_fraction)
            .round()
            .clamp(0.0, 255.0) as u8;
    }
    result[3] = alpha.round().clamp(0.0, 255.0) as u8;
    Rgba(result)
}

fn local_rotations(
    rest: &[[f32; 2]],
    current: &[[f32; 2]],
    edges: &[WeightedEdge],
    requested: &[([f32; 2], f32, f32)],
) -> Vec<[f32; 2]> {
    let mut covariance = vec![[0.0f32; 2]; rest.len()];
    for edge in edges {
        let rest_edge = [
            rest[edge.left][0] - rest[edge.right][0],
            rest[edge.left][1] - rest[edge.right][1],
        ];
        let current_edge = [
            current[edge.left][0] - current[edge.right][0],
            current[edge.left][1] - current[edge.right][1],
        ];
        let dot = current_edge[0] * rest_edge[0] + current_edge[1] * rest_edge[1];
        let cross = current_edge[1] * rest_edge[0] - current_edge[0] * rest_edge[1];
        for index in [edge.left, edge.right] {
            covariance[index][0] += edge.weight * dot;
            covariance[index][1] += edge.weight * cross;
        }
    }
    let mut rotations = Vec::with_capacity(rest.len());
    for (index, value) in covariance.iter().enumerate() {
        let magnitude = value[0].hypot(value[1]);
        let mut angle = if magnitude > 1e-10 {
            value[1].atan2(value[0])
        } else {
            0.0
        };
        for (pivot, requested_angle, radius) in requested {
            let distance = distance_squared(rest[index], *pivot).sqrt();
            let amount = (distance / radius).clamp(0.0, 1.0);
            let smooth = amount * amount * amount * (amount * (amount * 6.0 - 15.0) + 10.0);
            angle += requested_angle * (1.0 - smooth);
        }
        rotations.push([angle.cos(), angle.sin()]);
    }
    rotations
}

fn conjugate_gradient(
    edges: &[WeightedEdge],
    constraints: &[([usize; 3], [f32; 3], [f32; 2])],
    pin_weight: f32,
    diagonal: &[f32],
    rhs: &[f32],
    initial: &[f32],
) -> Vec<f32> {
    let mut solution = initial.to_vec();
    let mut residual = apply_matrix(edges, constraints, pin_weight, &solution);
    for (value, target) in residual.iter_mut().zip(rhs) {
        *value = target - *value;
    }
    let mut preconditioned: Vec<_> = residual
        .iter()
        .zip(diagonal)
        .map(|(value, diagonal)| value / diagonal)
        .collect();
    let mut direction = preconditioned.clone();
    let mut residual_dot = dot(&residual, &preconditioned);
    let initial_residual_norm = dot(&residual, &residual).sqrt();
    let tolerance = initial_residual_norm * 1e-5 + 1e-7;
    let max_iterations = (rhs.len().saturating_mul(4)).clamp(32, 4000);

    for _ in 0..max_iterations {
        if dot(&residual, &residual).sqrt() <= tolerance {
            break;
        }
        let product = apply_matrix(edges, constraints, pin_weight, &direction);
        let denominator = dot(&direction, &product);
        if !denominator.is_finite() || denominator <= 1e-20 {
            break;
        }
        let alpha = residual_dot / denominator;
        for index in 0..solution.len() {
            solution[index] += alpha * direction[index];
            residual[index] -= alpha * product[index];
        }
        preconditioned = residual
            .iter()
            .zip(diagonal)
            .map(|(value, diagonal)| value / diagonal)
            .collect();
        let next_dot = dot(&residual, &preconditioned);
        if !next_dot.is_finite() || residual_dot.abs() < 1e-30 {
            break;
        }
        let beta = next_dot / residual_dot;
        for index in 0..direction.len() {
            direction[index] = preconditioned[index] + beta * direction[index];
        }
        residual_dot = next_dot;
    }
    solution
}

fn apply_matrix(
    edges: &[WeightedEdge],
    constraints: &[([usize; 3], [f32; 3], [f32; 2])],
    pin_weight: f32,
    input: &[f32],
) -> Vec<f32> {
    let mut output = vec![0.0f32; input.len()];
    for edge in edges {
        let difference = edge.weight * (input[edge.left] - input[edge.right]);
        output[edge.left] += difference;
        output[edge.right] -= difference;
    }
    for (indices, weights, _) in constraints {
        let projected = (0..3)
            .map(|slot| weights[slot] * input[indices[slot]])
            .sum::<f32>();
        for slot in 0..3 {
            output[indices[slot]] += pin_weight * weights[slot] * projected;
        }
    }
    output
}

fn dot(left: &[f32], right: &[f32]) -> f32 {
    left.iter().zip(right).map(|(a, b)| a * b).sum()
}

fn preserves_mesh_orientation(
    rest: &[[f32; 2]],
    current: &[[f32; 2]],
    triangles: &[[usize; 3]],
) -> bool {
    let mut folded = 0usize;
    let mut minimum_ratio = f32::INFINITY;
    for triangle in triangles {
        let before = triangle_area(rest[triangle[0]], rest[triangle[1]], rest[triangle[2]]);
        let after = triangle_area(
            current[triangle[0]],
            current[triangle[1]],
            current[triangle[2]],
        );
        let ratio = after / before;
        minimum_ratio = minimum_ratio.min(ratio);
        if ratio <= 1e-8 {
            folded += 1;
        }
    }
    folded == 0
        || (folded <= ((triangles.len() as f32 * 0.1).ceil() as usize).max(1)
            && minimum_ratio >= -0.75)
}

/// Deterministic Bowyer-Watson triangulation for the modest control mesh.
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn labels_separate_disconnected_alpha_islands_and_keep_bounds() {
        let mut alpha = GrayImage::new(12, 9);
        for y in 2..5 {
            for x in 1..4 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        for y in 3..7 {
            for x in 8..11 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }

        let regions = AlphaRegions::label(&alpha, 13);
        assert_eq!(regions.components.len(), 2);
        assert_eq!(regions.components[0].bounds, [1, 2, 3, 3]);
        assert_eq!(regions.components[0].pixels, 9);
        assert_eq!(regions.components[1].bounds, [8, 3, 3, 4]);
        assert_ne!(regions.component_at(2, 3), regions.component_at(9, 4));
        assert_eq!(regions.component_at(5, 4), None);
    }

    #[test]
    fn alpha_threshold_ignores_low_coverage_fringe() {
        let mut alpha = GrayImage::new(4, 3);
        alpha.put_pixel(1, 1, image::Luma([12]));
        alpha.put_pixel(2, 1, image::Luma([13]));
        let regions = AlphaRegions::label(&alpha, 13);
        assert_eq!(regions.components.len(), 1);
        assert_eq!(regions.component_at(1, 1), None);
        assert_eq!(regions.component_at(2, 1), Some(1));
    }

    #[test]
    fn boundary_sampling_is_spacing_aware_and_component_local() {
        let mut alpha = GrayImage::new(32, 24);
        for y in 5..19 {
            for x in 4..28 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        alpha.put_pixel(31, 23, image::Luma([255]));
        let regions = AlphaRegions::label(&alpha, 13);
        let samples = regions.sample_boundary(1, 8.0);
        let dense_samples = regions.sample_boundary(1, 2.0);
        assert!(samples.len() >= 4);
        assert!(samples.len() < dense_samples.len());
        assert!(samples.iter().all(|point| {
            point[0] < 30.0 && point[1] < 22.0 && point[0] >= 4.0 && point[1] >= 5.0
        }));
        assert!(regions.sample_boundary(0, 8.0).is_empty());
        assert!(regions.sample_boundary(1, f32::NAN).is_empty());
    }

    #[test]
    fn mesh_triangulates_each_alpha_island_without_connecting_islands() {
        let mut alpha = GrayImage::new(48, 32);
        for y in 4..27 {
            for x in 3..20 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
            for x in 29..45 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }

        let regions = AlphaRegions::label(&alpha, 13);
        let meshes = regions.build_meshes(7.0);
        assert_eq!(meshes.len(), 2);
        assert!(meshes.iter().all(|mesh| {
            !mesh.vertices.is_empty()
                && !mesh.triangles.is_empty()
                && mesh.triangles.iter().all(|triangle| {
                    triangle.iter().all(|index| *index < mesh.vertices.len())
                        && triangle_area(
                            mesh.vertices[triangle[0]],
                            mesh.vertices[triangle[1]],
                            mesh.vertices[triangle[2]],
                        ) > 0.0
                })
        }));
        assert!(meshes[0].vertices.iter().all(|point| point[0] < 23.0));
        assert!(meshes[1].vertices.iter().all(|point| point[0] > 25.0));

        let mesh = &meshes[0];
        let face = mesh.triangles[0];
        let a = mesh.vertices[face[0]];
        let b = mesh.vertices[face[1]];
        let c = mesh.vertices[face[2]];
        let source = [(a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0];
        let binding = mesh.bind_pin(source).unwrap();
        let mapped = binding.position_in(&mesh.vertices).unwrap();
        assert!((mapped[0] - source[0]).abs() < 1e-4);
        assert!((mapped[1] - source[1]).abs() < 1e-4);
        assert!((binding.barycentric.iter().sum::<f32>() - 1.0).abs() < 1e-5);
    }

    #[test]
    fn pins_outside_the_silhouette_bind_to_the_nearest_mesh_vertex() {
        let mut alpha = GrayImage::new(24, 24);
        for y in 4..20 {
            for x in 4..20 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(5.0).remove(0);
        let source = [-20.0, -30.0];
        let binding = mesh.bind_pin(source).unwrap();
        assert_eq!(binding.barycentric, [1.0, 0.0, 0.0]);
        let nearest = mesh.vertices[binding.triangle[0]];
        assert_eq!(binding.position_in(&mesh.vertices), Some(nearest));
        assert!(mesh.bind_pin([f32::NAN, 1.0]).is_none());
    }

    #[test]
    fn arap_drag_moves_one_pin_and_keeps_the_anchor_pin_fixed() {
        let mut alpha = GrayImage::new(36, 28);
        for y in 4..24 {
            for x in 3..33 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(6.0).remove(0);
        let anchor = mesh.bind_pin([8.5, 13.5]).unwrap();
        let moving = mesh.bind_pin([27.5, 13.5]).unwrap();
        let pins = [
            PuppetPin {
                binding: anchor,
                destination: anchor.source,
                rotation_radians: 0.0,
                rotation_radius: 0.0,
            },
            PuppetPin {
                binding: moving,
                destination: [39.5, 17.5],
                rotation_radians: 0.0,
                rotation_radius: 0.0,
            },
        ];

        let deformed = mesh.deform(&pins, 1.0, 12).unwrap();
        let anchor_after = anchor.position_in(&deformed).unwrap();
        let moving_after = moving.position_in(&deformed).unwrap();
        assert!((anchor_after[0] - anchor.source[0]).abs() < 0.05);
        assert!((anchor_after[1] - anchor.source[1]).abs() < 0.05);
        assert!((moving_after[0] - 39.5).abs() < 0.05);
        assert!((moving_after[1] - 17.5).abs() < 0.05);
        assert!(deformed.iter().flatten().all(|value| value.is_finite()));
        assert!(mesh.triangles.iter().all(|triangle| triangle_area(
            deformed[triangle[0]],
            deformed[triangle[1]],
            deformed[triangle[2]]
        ) > 0.0));
    }

    #[test]
    fn pin_rotation_is_local_and_keeps_the_rotation_pivot_fixed() {
        let mut alpha = GrayImage::new(40, 30);
        for y in 4..26 {
            for x in 3..37 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(5.0).remove(0);
        let anchor = mesh.bind_pin([8.5, 14.5]).unwrap();
        let pivot = mesh.bind_pin([19.5, 14.5]).unwrap();
        let pins = [
            PuppetPin {
                binding: anchor,
                destination: anchor.source,
                rotation_radians: 0.0,
                rotation_radius: 0.0,
            },
            PuppetPin {
                binding: pivot,
                destination: pivot.source,
                rotation_radians: std::f32::consts::FRAC_PI_4,
                rotation_radius: 12.0,
            },
        ];
        let deformed = mesh.deform(&pins, 1.0, 16).unwrap();
        let pivot_after = pivot.position_in(&deformed).unwrap();
        let anchor_after = anchor.position_in(&deformed).unwrap();
        assert!((pivot_after[0] - pivot.source[0]).abs() < 0.05);
        assert!((pivot_after[1] - pivot.source[1]).abs() < 0.05);
        assert!((anchor_after[0] - anchor.source[0]).abs() < 0.05);
        assert!((anchor_after[1] - anchor.source[1]).abs() < 0.05);
        let nearby = mesh
            .vertices
            .iter()
            .enumerate()
            .filter(|(_, point)| {
                point[0] > pivot.source[0] + 2.0 && point[0] < pivot.source[0] + 7.0
            })
            .max_by(|(_, a), (_, b)| a[0].total_cmp(&b[0]))
            .unwrap()
            .0;
        assert!(
            distance_squared(deformed[nearby], mesh.vertices[nearby]) > 0.25,
            "rotation produced no local movement: before={:?}, after={:?}, pivot={:?}",
            mesh.vertices[nearby],
            deformed[nearby],
            pivot.source
        );
        assert!(deformed.iter().flatten().all(|value| value.is_finite()));
    }

    #[test]
    fn arap_rejects_bad_strength_and_leaves_unpinned_mesh_unchanged() {
        let mut alpha = GrayImage::new(20, 20);
        for y in 3..17 {
            for x in 3..17 {
                alpha.put_pixel(x, y, image::Luma([255]));
            }
        }
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(5.0).remove(0);
        assert_eq!(mesh.deform(&[], 1.0, 10).unwrap(), mesh.vertices);
        assert!(mesh.deform(&[], 1.5, 10).is_err());
    }

    #[test]
    fn identity_rasterization_preserves_rgba_edges_without_dark_halos() {
        let mut source = RgbaImage::new(32, 24);
        for y in 4..20 {
            for x in 5..27 {
                let alpha = if x == 5 || x == 26 || y == 4 || y == 19 {
                    128
                } else {
                    255
                };
                source.put_pixel(x, y, Rgba([210, 80, 35, alpha]));
            }
        }
        let alpha = GrayImage::from_fn(32, 24, |x, y| image::Luma([source.get_pixel(x, y).0[3]]));
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(5.0).remove(0);
        let output = mesh.warp_rgba(&source, &mesh.vertices).unwrap();
        let mut covered = 0usize;
        for y in 0..source.height() {
            for x in 0..source.width() {
                if source.get_pixel(x, y).0[3] > 0 {
                    assert_eq!(
                        output.get_pixel(x, y),
                        source.get_pixel(x, y),
                        "pixel ({x},{y})"
                    );
                    covered += 1;
                }
            }
        }
        assert_eq!(covered, 22 * 16);
    }

    #[test]
    fn raster_warp_translates_content_and_clips_at_canvas_edges() {
        let mut source = RgbaImage::new(36, 24);
        for y in 4..20 {
            for x in 3..31 {
                source.put_pixel(x, y, Rgba([x as u8 * 5, y as u8 * 7, 91, 255]));
            }
        }
        let alpha = GrayImage::from_fn(36, 24, |x, y| image::Luma([source.get_pixel(x, y).0[3]]));
        let regions = AlphaRegions::label(&alpha, 13);
        let mesh = regions.build_meshes(6.0).remove(0);
        let pin = mesh.bind_pin([17.5, 11.5]).unwrap();
        let deformed = mesh
            .deform(
                &[PuppetPin {
                    binding: pin,
                    destination: [22.5, 11.5],
                    rotation_radians: 0.0,
                    rotation_radius: 0.0,
                }],
                1.0,
                12,
            )
            .unwrap();
        let output = mesh.warp_rgba(&source, &deformed).unwrap();
        assert_eq!(output.get_pixel(4, 11).0[3], 0);
        assert_eq!(output.get_pixel(22, 11), &Rgba([85, 77, 91, 255]));
        assert!(mesh
            .warp_rgba(&source, &deformed[..deformed.len() - 1])
            .is_err());
    }

    #[test]
    fn alpha_mesh_does_not_span_a_wide_transparent_hole() {
        let mut alpha = GrayImage::new(40, 40);
        for y in 4..36 {
            for x in 4..36 {
                if !(14..26).contains(&x) || !(14..26).contains(&y) {
                    alpha.put_pixel(x, y, image::Luma([255]));
                }
            }
        }
        let regions = AlphaRegions::label(&alpha, 13);
        let meshes = regions.build_meshes(6.0);
        assert_eq!(meshes.len(), 1);
        for triangle in &meshes[0].triangles {
            let a = meshes[0].vertices[triangle[0]];
            let b = meshes[0].vertices[triangle[1]];
            let c = meshes[0].vertices[triangle[2]];
            let center = [(a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0];
            assert!(
                !(center[0] > 17.0 && center[0] < 23.0 && center[1] > 17.0 && center[1] < 23.0)
            );
        }
    }
}
#[test]
fn irregular_silhouette_translation() {
    let mut src = RgbaImage::new(480, 360);
    for y in 40..300i32 {
        for x in 40..400i32 {
            if (x - 200).pow(2) + (y - 170).pow(2) < 120 * 120
                || (x >= 300 && x < 350 && (y - 180).abs() < (350 - x) / 2)
            {
                src.put_pixel(x as u32, y as u32, Rgba([40, 90, 120, 255]));
            }
        }
    }
    let alpha = GrayImage::from_fn(480, 360, |x, y| image::Luma([src.get_pixel(x, y)[3]]));
    let t = std::time::Instant::now();
    let mesh = AlphaRegions::label(&alpha, 8).build_meshes(28.).remove(0);
    let init = t.elapsed();
    let v: Vec<_> = mesh
        .vertices
        .iter()
        .map(|p| [p[0] + 5., p[1] + 3.])
        .collect();
    let t = std::time::Instant::now();
    let out = mesh.warp_rgba(&src, &v).unwrap();
    let elapsed = t.elapsed();
    let lost = src
        .enumerate_pixels()
        .filter(|(x, y, p)| p[3] > 0 && out.get_pixel(x + 5, y + 3)[3] < 254)
        .count();
    println!("lost={lost} init={init:?} render={elapsed:?}");
    assert_eq!(lost, 0);
}

#[test]
fn rotated_face_has_no_interior_cracks() {
    let source = RgbaImage::from_fn(240, 240, |x, y| {
        let inside = (x as i32 - 120).pow(2) + (y as i32 - 120).pow(2) < 80 * 80;
        Rgba([200, 90, 50, if inside { 255 } else { 0 }])
    });
    let alpha = GrayImage::from_fn(240, 240, |x, y| image::Luma([source.get_pixel(x, y)[3]]));
    let regions = AlphaRegions::label(&alpha, 8);
    for spacing in [18., 28., 46.] {
        let mesh = regions.build_meshes(spacing).remove(0);
        let mut output = RgbaImage::new(240, 240);
        let vertices: Vec<_> = mesh
            .vertices
            .iter()
            .map(|[x, y]| {
                [
                    120. + 0.8 * (x - 120.) - 0.6 * (y - 120.),
                    120. + 0.6 * (x - 120.) + 0.8 * (y - 120.),
                ]
            })
            .collect();
        mesh.warp_into(&source, &vertices, &mut output, Some(&regions))
            .unwrap();
        for (x, y, p) in output.enumerate_pixels() {
            if (x as i32 - 120).pow(2) + (y as i32 - 120).pow(2) < 76 * 76 {
                assert_eq!(p[3], 255, "hole at {x},{y}, spacing={spacing}");
            }
        }
    }
}
