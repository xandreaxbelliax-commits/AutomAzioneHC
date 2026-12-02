"""Shared inverse warp map and its forward mesh projection for Marionetta.

The rasterizer samples a destination-to-source map.  The visible mesh is made
from that same map by numerically solving for destination coordinates, so it
cannot drift away from the pixels through a second, independent warp.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np


def _rotation_values(operation):
    if isinstance(operation, dict):
        return np.asarray(operation['pivot'], dtype=np.float64), float(operation['angle'])
    pivot, angle = operation
    return np.asarray(pivot, dtype=np.float64), float(angle)


def _rotation_radius(operation):
    if not isinstance(operation, dict):
        return None
    radius = operation.get('radius')
    if radius is None:
        return None
    radius = float(radius)
    return radius if math.isfinite(radius) and radius > 0 else None


def apply_rotation_chain(points, rotations=(), inverse=False):
    """Apply ordered rigid rotations to points in canvas coordinates."""
    values = np.asarray(points, dtype=np.float64).copy()
    operations = list(rotations)
    if inverse:
        operations = list(reversed(operations))
    for operation in operations:
        pivot, angle = _rotation_values(operation)
        if inverse:
            angle = -angle
        offset = values - pivot
        radius = _rotation_radius(operation)
        if radius is not None:
            distance = np.linalg.norm(offset, axis=-1) / radius
            t = np.clip(distance, 0.0, 1.0)
            # A smooth local rotation keeps the pivot fixed and fades out at the
            # nearest other pin instead of turning the whole layer as one rigid card.
            weight = 1.0 - (6.0 * t**5 - 15.0 * t**4 + 10.0 * t**3)
            angle = angle * weight
        cosine, sine = np.cos(angle), np.sin(angle)
        values = pivot + np.stack((cosine * offset[..., 0] - sine * offset[..., 1],
                                   sine * offset[..., 0] + cosine * offset[..., 1]), axis=-1)
    return values


class IdentityWarpMap:
    def __init__(self, size):
        self.width, self.height = map(int, size)

    def destination_to_source(self, points):
        values = np.asarray(points, dtype=np.float64)
        return values.copy()

    def source_to_destination(self, points, iterations=1, tolerance=0.5):
        values = np.asarray(points, dtype=np.float64)
        return values.copy(), np.ones(values.shape[:-1], dtype=bool)


class RBFWarpMap:
    """Thin-plate RBF inverse map used by both image sampling and mesh display."""

    def __init__(self, size, pins, destinations, strength=1.0):
        from scipy.interpolate import RBFInterpolator

        self.width, self.height = map(int, size)
        source = np.asarray(pins, dtype=np.float64).reshape((-1, 2))
        target = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
        if len(source) != len(target):
            raise ValueError('Pins and destinations must have matching lengths.')
        self.pin_sources = source.copy()
        self.pin_targets = target.copy()

        # Fixed boundary anchors keep the unpinned canvas edges in place.
        for corner in ((0, 0), (self.width - 1, 0),
                       (self.width - 1, self.height - 1), (0, self.height - 1)):
            if len(target) == 0 or np.min(np.linalg.norm(target - corner, axis=1)) > 2:
                source = np.vstack((source, corner))
                target = np.vstack((target, corner))

        # Coincident target controls are ambiguous. Merge only exact duplicates;
        # averaging their source coordinates avoids a singular RBF system when
        # a user drags two pins onto the same pixel.
        unique_target = []
        unique_source = []
        for point, origin in zip(target, source):
            match = next((i for i, other in enumerate(unique_target)
                          if float(np.linalg.norm(point - other)) < 1e-6), None)
            if match is None:
                unique_target.append(point.copy())
                unique_source.append(origin.copy())
            else:
                unique_source[match] = (unique_source[match] + origin) / 2
        target = np.asarray(unique_target, dtype=np.float64)
        source = np.asarray(unique_source, dtype=np.float64)
        self.controls = target
        self.displacements = (source - target) * float(strength)
        self.interpolator = RBFInterpolator(
            target, self.displacements, kernel='thin_plate_spline', smoothing=0.0
        )

    def destination_to_source(self, points):
        values = np.asarray(points, dtype=np.float64)
        shape = values.shape
        flat = values.reshape((-1, 2))
        mapped = flat + self.interpolator(flat)
        return mapped.reshape(shape)

    def source_to_destination(self, points, iterations=16, tolerance=0.5):
        """Invert the raster map with damped Newton steps.

        Strong folds can make the inverse ambiguous.  In that case the returned
        validity mask marks points whose final forward residual is too large;
        mesh drawing omits triangles that depend on those points.
        """
        source = np.asarray(points, dtype=np.float64)
        shape = source.shape
        wanted = source.reshape((-1, 2))
        current = wanted.copy()
        if len(self.pin_sources):
            distance = np.linalg.norm(wanted[:, None, :] - self.pin_sources[None, :, :], axis=2)
            nearest = np.argmin(distance, axis=1)
            sigma = max(8.0, max(self.width, self.height) * 0.15)
            weight = np.exp(-distance[np.arange(len(wanted)), nearest] / sigma)
            pin_guess = wanted + (self.pin_targets[nearest] - self.pin_sources[nearest])
            current = current * (1 - weight[:, None]) + pin_guess * weight[:, None]
        epsilon = 0.5
        max_step = max(4.0, min(max(self.width, self.height) * 0.2, 64.0))

        for _ in range(max(1, int(iterations))):
            mapped = self.destination_to_source(current)
            error = mapped - wanted
            residual = np.linalg.norm(error, axis=1)
            active = residual > tolerance * 0.35
            if not np.any(active):
                break

            dx = (self.destination_to_source(current + (epsilon, 0)) - mapped) / epsilon
            dy = (self.destination_to_source(current + (0, epsilon)) - mapped) / epsilon
            a, b = dx[:, 0], dy[:, 0]
            c, d = dx[:, 1], dy[:, 1]
            determinant = a * d - b * c
            usable = active & (np.abs(determinant) > 1e-7)
            step = error.copy()
            step[usable, 0] = (d[usable] * error[usable, 0] - b[usable] * error[usable, 1]) / determinant[usable]
            step[usable, 1] = (-c[usable] * error[usable, 0] + a[usable] * error[usable, 1]) / determinant[usable]
            step[active & ~usable] *= 0.5

            lengths = np.linalg.norm(step, axis=1)
            too_large = lengths > max_step
            if np.any(too_large):
                step[too_large] *= (max_step / lengths[too_large])[:, None]

            candidate = current - step
            candidate_error = np.linalg.norm(self.destination_to_source(candidate) - wanted, axis=1)
            worse = active & (candidate_error > residual)
            if np.any(worse):
                candidate[worse] = current[worse] - error[worse] * 0.25
            current[active] = candidate[active]

        final_residual = np.linalg.norm(self.destination_to_source(current) - wanted, axis=1)
        valid = np.isfinite(current).all(axis=1) & (final_residual <= tolerance)
        return current.reshape(shape), valid.reshape(shape[:-1])


class RotatedWarpMap:
    """Compose output-space rotations with the same map used by the raster."""

    def __init__(self, base_map, rotations, pin_sources=(), pin_targets=()):
        self.base_map = base_map
        self.rotations = tuple(dict(pivot=tuple(_rotation_values(operation)[0]),
                                    angle=float(_rotation_values(operation)[1]),
                                    radius=_rotation_radius(operation))
                               for operation in rotations)
        self.width, self.height = base_map.width, base_map.height
        sources = pin_sources if len(pin_sources) else getattr(base_map, 'pin_sources', ())
        targets = pin_targets if len(pin_targets) else getattr(base_map, 'pin_targets', ())
        self.pin_sources = np.asarray(sources, dtype=np.float64).reshape((-1, 2))
        self.pin_targets = np.asarray(targets, dtype=np.float64).reshape((-1, 2))

    def destination_to_source(self, points):
        base_destination = apply_rotation_chain(points, self.rotations, inverse=True)
        return self.base_map.destination_to_source(base_destination)

    def source_to_destination(self, points, iterations=16, tolerance=0.5):
        destination, valid = self.base_map.source_to_destination(points, iterations=iterations, tolerance=tolerance)
        return apply_rotation_chain(destination, self.rotations), valid


def make_warp_map(size, pins=(), destinations=(), strength=1.0, rotations=()):
    width, height = map(int, size)
    source = np.asarray(pins, dtype=np.float64).reshape((-1, 2))
    target = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
    if len(source) != len(target):
        raise ValueError('Pins and destinations must have matching lengths.')
    if width < 4 or height < 4 or len(source) == 0:
        base_map = IdentityWarpMap((width, height))
    elif np.all(np.linalg.norm(source - target, axis=1) <= 1e-12):
        base_map = IdentityWarpMap((width, height))
    else:
        try:
            base_map = RBFWarpMap((width, height), source, target, strength)
        except (ValueError, np.linalg.LinAlgError):
            # Tiny or nearly collinear control sets cannot define a stable TPS field.
            base_map = IdentityWarpMap((width, height))
    active_rotations = tuple(operation for operation in rotations if abs(_rotation_values(operation)[1]) > 1e-12)
    if active_rotations:
        return RotatedWarpMap(base_map, active_rotations, source, target)
    return base_map


@lru_cache(maxsize=16)
def _triangular_mesh_topology(width, height, spacing):
    from scipy.spatial import Delaunay

    step = float(spacing)
    row_step = step * math.sqrt(3.0) / 2.0
    points = set()
    rows = max(1, int(math.ceil((height - 1) / row_step)))
    for row in range(rows + 1):
        y = min(height - 1.0, row * row_step)
        offset = (row % 2) * step * 0.5
        columns = int(math.ceil((width - 1) / step)) + 2
        for column in range(-1, columns):
            x = offset + column * step
            if 0.0 <= x <= width - 1:
                points.add((round(x, 5), round(y, 5)))
    for x in np.linspace(0, width - 1, max(2, int(math.ceil((width - 1) / step)) + 1)):
        points.add((round(float(x), 5), 0.0))
        points.add((round(float(x), 5), round(height - 1.0, 5)))
    for y in np.linspace(0, height - 1, max(2, int(math.ceil((height - 1) / row_step)) + 1)):
        points.add((0.0, round(float(y), 5)))
        points.add((round(width - 1.0, 5), round(float(y), 5)))
    vertices = np.asarray(sorted(points, key=lambda point: (point[1], point[0])), dtype=np.float64)
    if len(vertices) < 3:
        return vertices, ()
    triangles = Delaunay(vertices).simplices
    edges = set()
    for triangle in triangles:
        for a, b in ((triangle[0], triangle[1]), (triangle[1], triangle[2]), (triangle[2], triangle[0])):
            edges.add(tuple(sorted((int(a), int(b)))))
    return vertices, tuple(sorted(edges))


@lru_cache(maxsize=8)
def _alpha_mesh_topology(width, height, spacing, alpha_bytes):
    """Build a cached triangular mesh over the non-transparent image shape."""
    import cv2
    from scipy.spatial import Delaunay, QhullError

    alpha = np.frombuffer(alpha_bytes, dtype=np.uint8).reshape((height, width))
    coverage = (alpha >= 13).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(coverage, connectivity=8)
    step = max(2.0, float(spacing))
    rise = step * math.sqrt(3.0) / 2.0
    vertices = []
    edges = set()

    def add_vertex(point, lookup):
        key = (round(float(point[0]), 3), round(float(point[1]), 3))
        index = lookup.get(key)
        if index is None:
            index = len(vertices)
            lookup[key] = index
            vertices.append(key)
        return index

    # Separate components prevent Delaunay edges from joining disconnected
    # objects. Contour samples make the outer mesh edge follow the alpha shape.
    for component_id in range(1, count):
        x, y, component_width, component_height, area = stats[component_id]
        if area < 2:
            continue
        local = (labels[y:y + component_height, x:x + component_width] == component_id).astype(np.uint8)
        contours, _ = cv2.findContours(local, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        component_edges = set()
        silhouette_edges = set()
        lookup = {}

        for contour in contours:
            if len(contour) < 2:
                continue
            epsilon = 0.5
            contour = cv2.approxPolyDP(contour, epsilon, True).reshape((-1, 2))
            if len(contour) < 2:
                continue
            ring = []
            boundary_step = max(2.0, step * 0.75)
            for index, point in enumerate(contour):
                following = contour[(index + 1) % len(contour)]
                length = float(np.linalg.norm(following - point))
                subdivisions = max(1, int(math.ceil(length / boundary_step)))
                for subdivision in range(subdivisions):
                    t = subdivision / subdivisions
                    sample = (x + float(point[0] * (1.0 - t) + following[0] * t),
                              y + float(point[1] * (1.0 - t) + following[1] * t))
                    ring.append(add_vertex(sample, lookup))
            if len(ring) >= 2:
                for a, b in zip(ring, ring[1:] + ring[:1]):
                    if a != b:
                        edge = tuple(sorted((a, b)))
                        component_edges.add(edge)
                        silhouette_edges.add(edge)

        # Fill the component with a staggered lattice at the selected density.
        row_start = max(0, int(math.floor(y / rise)))
        row_end = int(math.ceil((y + component_height - 1) / rise))
        for row in range(row_start, row_end + 1):
            py = row * rise
            local_y = int(round(py - y))
            if local_y < 0 or local_y >= component_height:
                continue
            offset = (row % 2) * step * 0.5
            col_start = max(0, int(math.floor((x - offset) / step)))
            col_end = int(math.ceil((x + component_width - 1 - offset) / step))
            for column in range(col_start, col_end + 1):
                px = offset + column * step
                local_x = int(round(px - x))
                if 0 <= local_x < component_width and local[local_y, local_x] == 1:
                    add_vertex((px, py), lookup)

        component_points = np.asarray([vertices[index] for index in lookup.values()], dtype=np.float64)
        if len(component_points) >= 3:
            try:
                triangles = Delaunay(component_points).simplices
            except QhullError:
                triangles = ()
            # `lookup` indices were allocated globally; recover them from the
            # component points' insertion order without assuming contiguous IDs.
            local_ids = list(lookup.values())
            for triangle in triangles:
                for ia, ib in ((triangle[0], triangle[1]),
                               (triangle[1], triangle[2]), (triangle[2], triangle[0])):
                    component_edges.add(tuple(sorted((local_ids[int(ia)], local_ids[int(ib)]))))

        # Keep interior edges only when they stay inside this component; contour
        # edges are retained explicitly to close the mesh around the silhouette.
        valid_edges = set(silhouette_edges)
        for a, b in component_edges:
            if (a, b) in silhouette_edges:
                continue
            ax, ay = vertices[a]
            bx, by = vertices[b]
            length = math.hypot(bx - ax, by - ay)
            samples = max(1, int(math.ceil(length / 2.0)))
            xs = np.rint(np.linspace(ax - x, bx - x, samples + 1)).astype(np.int32)
            ys = np.rint(np.linspace(ay - y, by - y, samples + 1)).astype(np.int32)
            inside = ((xs >= 0) & (ys >= 0) & (xs < component_width) & (ys < component_height))
            covered = np.zeros(samples + 1, dtype=bool)
            covered[inside] = local[ys[inside], xs[inside]] != 0
            if covered.all():
                valid_edges.add((a, b))
        edges.update(valid_edges)

    if not vertices:
        return np.empty((0, 2), dtype=np.float64), ()
    return np.asarray(vertices, dtype=np.float64), tuple(sorted(edges))


def mesh_segments(warp_map, size, spacing=24, max_cells=32, alpha_mask=None):
    """Return deformed triangular mesh edges.

    Transparent layers use an alpha-fitted triangular mesh; opaque input keeps
    the cached regular lattice. Both are projected through the same inverse map
    used by raster sampling.
    """
    width, height = map(int, size)
    if width < 2 or height < 2:
        return []
    if alpha_mask is None:
        effective_spacing = max(int(spacing), int(math.ceil(max(width, height) / max(1, max_cells))))
        vertices, edges = _triangular_mesh_topology(width, height, effective_spacing)
    else:
        effective_spacing = max(2, int(math.ceil(max(width, height) / max(1, max_cells))))
        alpha = np.asarray(alpha_mask, dtype=np.uint8)
        if alpha.shape != (height, width):
            raise ValueError('Alpha mesh mask must match the preview dimensions.')
        vertices, edges = _alpha_mesh_topology(width, height, effective_spacing, alpha.tobytes())
    destination_grid, valid = warp_map.source_to_destination(vertices, iterations=5, tolerance=1.0)
    segments = []
    margin_x, margin_y = width * 0.2, height * 0.2
    for a, b in edges:
        if not (valid[a] and valid[b]):
            continue
        dest_a, dest_b = destination_grid[a], destination_grid[b]
        if (np.isfinite(dest_a).all() and np.isfinite(dest_b).all() and
                -margin_x <= dest_a[0] <= width - 1 + margin_x and
                -margin_y <= dest_a[1] <= height - 1 + margin_y and
                -margin_x <= dest_b[0] <= width - 1 + margin_x and
                -margin_y <= dest_b[1] <= height - 1 + margin_y):
            segments.append((tuple(dest_a), tuple(dest_b)))
    return segments


def clip_mesh_segments_to_alpha(segments, alpha, samples_per_pixel=4.0):
    """Clip projected mesh lines to the warped preview's visible coverage."""
    coverage = np.asarray(alpha, dtype=np.uint8)
    if coverage.ndim != 2 or not len(segments) or coverage.min(initial=255) == 255:
        return tuple(segments)
    height, width = coverage.shape
    visible = []
    for a, b in segments:
        dx, dy = b[0] - a[0], b[1] - a[1]
        steps = max(1, int(math.ceil(math.hypot(dx, dy) * samples_per_pixel)))
        t = np.linspace(0.0, 1.0, steps + 1)
        xs = np.rint(a[0] + dx * t).astype(np.int32)
        ys = np.rint(a[1] + dy * t).astype(np.int32)
        inside = (xs >= 0) & (ys >= 0) & (xs < width) & (ys < height)
        covered = np.zeros(steps + 1, dtype=bool)
        covered[inside] = coverage[ys[inside], xs[inside]] > 0
        if covered.all():
            visible.append((a, b))
            continue
        run_start = None
        for index, is_covered in enumerate(covered):
            if is_covered and run_start is None:
                run_start = index
            if run_start is not None and (not is_covered or index == steps):
                run_end = index if is_covered else index - 1
                if run_end > run_start:
                    visible.append(((a[0] + dx * t[run_start], a[1] + dy * t[run_start]),
                                    (a[0] + dx * t[run_end], a[1] + dy * t[run_end])))
                run_start = None
    return tuple(visible)
