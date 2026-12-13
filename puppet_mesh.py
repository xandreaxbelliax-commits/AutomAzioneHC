"""Shared inverse warp map and its forward mesh projection for Marionetta.

The rasterizer samples a destination-to-source map.  The visible mesh is made
from that same map by numerically solving for destination coordinates, so it
cannot drift away from the pixels through a second, independent warp.
"""

from __future__ import annotations

import math
from functools import lru_cache
from contextvars import ContextVar
from concurrent.futures import CancelledError

warp_cancel_event = ContextVar('warp_cancel_event', default=None)

def check_warp_cancelled():
    event = warp_cancel_event.get()
    if event is not None and event.is_set():
        raise CancelledError()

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


def default_puppet_rotation_radius(pivot, other_pins, size):
    """Return a bounded local radius for a Puppet Warp pin rotation."""
    width, height = map(float, size)
    limit = max(18.0, min(width, height) * 0.15)
    others = np.asarray(other_pins, dtype=np.float64).reshape((-1, 2))
    if not len(others):
        return limit
    nearest = float(np.min(np.linalg.norm(others - np.asarray(pivot, dtype=np.float64), axis=1)))
    return min(limit, max(1e-3, nearest * 0.9))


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


class ArapWarpMap:
    """Piecewise-affine as-rigid-as-possible warp over the visible layer mesh.

    Pins constrain barycentric points in the source triangulation. The local
    step fits a rotation per triangle; the global step solves one sparse system
    per coordinate. This keeps local shapes more stable than a global TPS field.
    """

    def __init__(self, size, pins, destinations, alpha_mask, max_cells=20, strength=1.0,
                 pin_rotations=()):
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import factorized

        self.width, self.height = map(int, size)
        self.size = (self.width, self.height)
        source_pins = np.asarray(pins, dtype=np.float64).reshape((-1, 2))
        target_pins = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
        if len(source_pins) != len(target_pins):
            raise ValueError('Pins and destinations must have matching lengths.')
        self.pin_sources = source_pins.copy()
        self.pin_targets = target_pins.copy()
        self.strength = float(strength)
        self.max_cells = max(1, int(max_cells))
        alpha = np.asarray(alpha_mask, dtype=np.uint8)
        if alpha.shape != (self.height, self.width):
            raise ValueError('Alpha mesh mask must match the layer dimensions.')
        self.alpha_signature = hash(alpha.tobytes())
        spacing = max(2, int(math.ceil(max(self.width, self.height) / self.max_cells)))
        self.vertices, self.edges, self.triangles = _alpha_mesh_topology(
            self.width, self.height, spacing, alpha.tobytes())
        if len(self.vertices) < 3 or len(self.triangles) == 0:
            raise ValueError('Il livello non contiene un’area opaca sufficiente per la mesh Marionetta.')
        triangles = np.asarray(self.triangles, dtype=np.int32)
        rest = np.asarray(self.vertices, dtype=np.float64)
        # Alpha-conforming triangulation can emit nearly collinear boundary
        # triangles. They have no visible area, but their unstable orientation
        # can stop the global no-fold line search for the entire puppet mesh.
        twice_area = ((rest[triangles[:, 1], 0] - rest[triangles[:, 0], 0]) *
                      (rest[triangles[:, 2], 1] - rest[triangles[:, 0], 1]) -
                      (rest[triangles[:, 1], 1] - rest[triangles[:, 0], 1]) *
                      (rest[triangles[:, 2], 0] - rest[triangles[:, 0], 0]))
        min_twice_area = max(1e-8, float(spacing * spacing) * 1e-4)
        triangles = triangles[np.abs(twice_area) > min_twice_area]
        self.triangles = tuple(tuple(map(int, tri)) for tri in triangles)
        if len(triangles) == 0:
            raise ValueError('Il livello non contiene un’area opaca sufficiente per la mesh Marionetta.')
        self.source_vertices = rest
        self.triangles_array = triangles
        self.spacing = float(spacing)
        triangle_points = rest[triangles]
        self.edge_pairs = np.asarray([((tri[(k + 1) % 3], tri[(k + 2) % 3]))
                                      for tri in triangles for k in range(3)], dtype=np.int32)
        self.edge_rest = rest[self.edge_pairs[:, 0]] - rest[self.edge_pairs[:, 1]]
        self.edge_left = self.edge_pairs[:, 0]
        self.edge_right = self.edge_pairs[:, 1]
        self.rest_orientation = ((rest[triangles[:, 1], 0] - rest[triangles[:, 0], 0]) *
                                 (rest[triangles[:, 2], 1] - rest[triangles[:, 0], 1]) -
                                 (rest[triangles[:, 1], 1] - rest[triangles[:, 0], 1]) *
                                 (rest[triangles[:, 2], 0] - rest[triangles[:, 0], 0]))

        # Barycentric pin constraints remain valid if a pin falls between mesh
        # vertices. Pins placed just outside the silhouette bind to its nearest
        # mesh vertex, as a useful edge handle.
        self.pin_bounds = []
        for point in source_pins:
            indices, bary = self._locate(point, rest, triangles, triangle_points)
            self.pin_bounds.append((indices, bary))
        self.pin_triangles = []
        for point, (indices, _) in zip(source_pins, self.pin_bounds):
            nearest = int(indices[np.argmin(np.sum((rest[indices] - point) ** 2, axis=1))])
            self.pin_triangles.append(np.flatnonzero(np.any(triangles == nearest, axis=1)))
        self.triangle_centers = rest[triangles].mean(axis=1)

        parent = np.arange(len(rest), dtype=np.int32)

        def find(index):
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = int(parent[index])
            return int(index)

        for tri in triangles:
            root = find(int(tri[0]))
            for value in tri[1:]:
                other = find(int(value))
                if root != other:
                    parent[other] = root
        self.triangle_components = np.asarray([find(int(tri[0])) for tri in triangles], dtype=np.int32)
        self.pin_components = []
        for point, (indices, _) in zip(source_pins, self.pin_bounds):
            nearest = int(indices[np.argmin(np.sum((rest[indices] - point) ** 2, axis=1))])
            self.pin_components.append(find(nearest))
        roots_with_pins = {find(int(index)) for indices, _ in self.pin_bounds for index in indices}
        anchored = np.asarray([find(index) not in roots_with_pins for index in range(len(rest))], dtype=bool)
        self.anchored_vertices = anchored

        # Cotangent weights give the triangle mesh a scale-aware local rigidity
        # energy. Clamp pathological boundary slivers before assembling the SPD
        # system; the regular interior lattice keeps most weights well behaved.
        self.weights = np.zeros((len(triangles), 3), dtype=np.float64)
        rows, cols, data = [], [], []
        diagonal_scale = 0.0
        for tri_index, tri in enumerate(triangles):
            a, b, c = rest[tri]
            for opposite, (u, v, pivot) in enumerate(((b, c, a), (c, a, b), (a, b, c))):
                left = u - pivot
                right = v - pivot
                cross = abs(float(left[0] * right[1] - left[1] * right[0]))
                cotangent = float(np.dot(left, right) / max(cross, 1e-8))
                # The alpha-conforming boundary mesh is not guaranteed to be
                # Delaunay. Negative cotangent weights make the ARAP system
                # indefinite on obtuse/sliver boundary triangles and can send
                # the global solve far away from its pins. Keep a positive,
                # bounded edge energy so the solve stays stable on silhouettes.
                weight = float(np.clip(0.5 * cotangent, 0.05, 8.0))
                self.weights[tri_index, opposite] = weight
                i, j = int(tri[(opposite + 1) % 3]), int(tri[(opposite + 2) % 3])
                rows.extend((i, j, i, j)); cols.extend((i, j, j, i))
                data.extend((weight, weight, -weight, -weight))
                diagonal_scale += 2.0 * abs(weight)

        count = len(rest)
        self.pin_weight = 1e4 * max(diagonal_scale / max(1, count), 1.0)
        for indices, bary in self.pin_bounds:
            for row, left in zip(indices, bary):
                for col, right in zip(indices, bary):
                    rows.append(int(row)); cols.append(int(col))
                    data.append(self.pin_weight * float(left * right))
        for index in np.flatnonzero(anchored):
            rows.append(int(index)); cols.append(int(index)); data.append(self.pin_weight)
        matrix = coo_matrix((data, (rows, cols)), shape=(count, count)).tocsc()
        matrix.sum_duplicates()
        self._solve = factorized(matrix)
        self.pin_targets = source_pins.copy()
        self.pin_rotations = np.zeros(len(source_pins), dtype=np.float64)
        self.pin_rotation_radii = self._rotation_radius_vector(pin_rotations)
        requested_rotations = self._rotation_vector(pin_rotations)
        self.deformed_vertices = self._solve_pins(
            target_pins, requested_rotations, start_destinations=source_pins,
            start_rotations=self.pin_rotations)
        self.pin_targets = target_pins.copy()
        self.pin_rotations = requested_rotations
        self.mesh_edges = tuple(sorted({tuple(sorted((int(tri[i]), int(tri[(i + 1) % 3]))))
                                        for tri in triangles for i in range(3)}))
        self._source_bins = self._build_bins(self.source_vertices)
        self._target_bins = self._build_bins(self.deformed_vertices, prefer_anchored=True)
        self._target_triangle_map = self._rasterize_target_triangles()

    def matches(self, size, pins, alpha_mask, max_cells, strength):
        """Whether the expensive mesh topology and sparse factorization can be reused."""
        alpha = np.asarray(alpha_mask, dtype=np.uint8)
        return (tuple(map(int, size)) == self.size and
                max(1, int(max_cells)) == self.max_cells and
                float(strength) == self.strength and
                alpha.shape == (self.height, self.width) and
                hash(alpha.tobytes()) == self.alpha_signature and
                np.array_equal(np.asarray(pins, dtype=np.float64).reshape((-1, 2)), self.pin_sources))

    def update_destinations(self, destinations, pin_rotations=()):
        targets = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
        if targets.shape != self.pin_sources.shape:
            raise ValueError('Pins and destinations must have matching lengths.')
        self.pin_rotation_radii = self._rotation_radius_vector(pin_rotations)
        rotations = self._rotation_vector(pin_rotations)
        # Reuse the factorization, but solve from rest just like a fresh commit.
        self.deformed_vertices = self._solve_pins(targets, rotations)
        self.pin_targets = targets.copy()
        self.pin_rotations = rotations
        self._target_bins = self._build_bins(self.deformed_vertices, prefer_anchored=True)
        self._target_triangle_map = self._rasterize_target_triangles()

    def _rotation_vector(self, operations):
        if isinstance(operations, np.ndarray):
            values = np.asarray(operations, dtype=np.float64).reshape((-1,))
            if len(values) == len(self.pin_sources) and np.isfinite(values).all():
                return values.copy()
        result = np.zeros(len(self.pin_sources), dtype=np.float64)
        for operation in (() if operations is None else operations):
            if not isinstance(operation, dict):
                continue
            index = operation.get('pin_index')
            if index is None:
                continue
            try:
                index = int(index)
                angle = float(operation['angle'])
            except (KeyError, TypeError, ValueError):
                continue
            if 0 <= index < len(result) and math.isfinite(angle):
                result[index] += angle
        return result

    def _rotation_radius_vector(self, operations):
        if isinstance(operations, np.ndarray):
            return getattr(self, 'pin_rotation_radii', np.zeros(len(self.pin_sources))).copy()
        result = np.zeros(len(self.pin_sources), dtype=np.float64)
        for operation in (() if operations is None else operations):
            if not isinstance(operation, dict):
                continue
            try:
                index = int(operation['pin_index'])
            except (KeyError, TypeError, ValueError):
                continue
            radius = _rotation_radius(operation)
            if 0 <= index < len(result) and radius is not None:
                result[index] = radius
        return result

    @staticmethod
    def _locate(point, vertices, triangles, triangle_points=None):
        points = vertices[triangles] if triangle_points is None else triangle_points
        a = points[:, 0]
        ab = points[:, 1] - a
        ac = points[:, 2] - a
        ap = np.asarray(point, dtype=np.float64) - a
        determinant = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
        usable = np.abs(determinant) > 1e-10
        v = np.zeros(len(points), dtype=np.float64)
        w = np.zeros(len(points), dtype=np.float64)
        v[usable] = (ap[usable, 0] * ac[usable, 1] - ap[usable, 1] * ac[usable, 0]) / determinant[usable]
        w[usable] = (ab[usable, 0] * ap[usable, 1] - ab[usable, 1] * ap[usable, 0]) / determinant[usable]
        found = np.flatnonzero(usable & (v >= -1e-8) & (w >= -1e-8) & (v + w <= 1.0 + 1e-8))
        if len(found):
            index = int(found[0]);return triangles[index].copy(), np.asarray((1.0-v[index]-w[index],v[index],w[index]))
        nearest = int(np.argmin(np.sum((vertices - point) ** 2, axis=1)))
        return np.asarray((nearest, nearest, nearest), dtype=np.int32), np.asarray((1.0, 0.0, 0.0))

    @staticmethod
    def _rotation(rest_edges, current_edges, weights):
        covariance = np.einsum('e,ei,ej->ij', weights, current_edges, rest_edges)
        angle = math.atan2(float(covariance[1, 0] - covariance[0, 1]),
                           float(covariance[0, 0] + covariance[1, 1]))
        cosine, sine = math.cos(angle), math.sin(angle)
        return np.asarray(((cosine, -sine), (sine, cosine)), dtype=np.float64)

    def _solve_pins(self, destinations, pin_rotations=(), initial_vertices=None,
                    start_destinations=None, start_rotations=None):
        destinations = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
        pin_rotations = self._rotation_vector(pin_rotations)
        start_destinations = (self.pin_sources if start_destinations is None else
                              np.asarray(start_destinations, dtype=np.float64).reshape((-1, 2)))
        start_rotations = (np.zeros(len(self.pin_sources), dtype=np.float64) if start_rotations is None else
                           np.asarray(start_rotations, dtype=np.float64).reshape((-1,)))
        max_distance = float(np.max(np.linalg.norm(destinations - start_destinations, axis=1))) if len(destinations) else 0.0
        max_angle = float(np.max(np.abs(pin_rotations - start_rotations))) if len(pin_rotations) else 0.0
        step_distance = max(8.0, self.spacing * 2.0)
        step_count = max(1, int(math.ceil(max_distance / step_distance)),
                         int(math.ceil(max_angle / (math.pi / 6.0))))
        step_count = min(step_count, 24)
        current = (self.source_vertices.copy() if initial_vertices is None else
                   np.asarray(initial_vertices, dtype=np.float64).copy())
        for step in range(1, step_count + 1):
            check_warp_cancelled()
            fraction = step / step_count
            stage_destinations = start_destinations + (destinations - start_destinations) * fraction
            stage_rotations = start_rotations + (pin_rotations - start_rotations) * fraction
            current = self._solve_pins_once(stage_destinations, stage_rotations, current,
                                            40 if step == step_count else 7)
        return current

    def _solve_pins_once(self, destinations, pin_rotations, current, iterations=40):
        rest = self.source_vertices
        triangles = self.triangles_array
        destinations = np.asarray(destinations, dtype=np.float64)
        targets = self.pin_sources + (destinations - self.pin_sources) * self.strength
        current = np.asarray(current, dtype=np.float64).copy()
        edge_pairs = self.edge_pairs
        edge_rest = self.edge_rest
        weights = self.weights
        edge_left=self.edge_left;edge_right=self.edge_right
        rest_orientation = self.rest_orientation

        rest_edges=edge_rest.reshape((-1,3,2))
        norm=np.maximum(np.einsum('te,tei,tei->t',weights,rest_edges,rest_edges),1e-12)
        for _ in range(iterations):
            check_warp_cancelled()
            current_edges=(current[edge_pairs[:,0]]-current[edge_pairs[:,1]]).reshape((-1,3,2))
            dot=np.einsum('te,tei,tei->t',weights,current_edges,rest_edges)
            cross=np.einsum('te,te->t',weights,current_edges[:,:,1]*rest_edges[:,:,0]-
                            current_edges[:,:,0]*rest_edges[:,:,1])
            angles=np.arctan2(cross,dot)
            # Normal warp permits partial local stretch, unlike rigid ARAP.
            scale=np.sqrt(np.hypot(dot,cross)/norm)
            scale[~np.isfinite(scale) | (scale<=0)]=1.0
            for pin_index, angle in enumerate(pin_rotations):
                if abs(float(angle)) > 1e-12:
                    scale[self.pin_triangles[pin_index]]=1.0
                    radius = float(self.pin_rotation_radii[pin_index])
                    if radius > 0:
                        distance = np.linalg.norm(
                            self.triangle_centers - self.pin_sources[pin_index], axis=1)
                        amount = np.clip(distance / radius, 0.0, 1.0)
                        influence = 1.0 - (6.0 * amount**5 - 15.0 * amount**4 + 10.0 * amount**3)
                        influence *= self.triangle_components == self.pin_components[pin_index]
                        influence[self.pin_triangles[pin_index]] = 1.0
                        delta = np.arctan2(np.sin(float(angle) - angles),
                                           np.cos(float(angle) - angles))
                        angles += delta * influence
                    else:
                        angles[self.pin_triangles[pin_index]] = float(angle)
            cosine=np.cos(angles)*scale;sine=np.sin(angles)*scale
            rotated_edges=np.empty_like(rest_edges)
            rotated_edges[:,:,0]=cosine[:,None]*rest_edges[:,:,0]-sine[:,None]*rest_edges[:,:,1]
            rotated_edges[:,:,1]=sine[:,None]*rest_edges[:,:,0]+cosine[:,None]*rest_edges[:,:,1]
            weighted_edges=(weights[:,:,None]*rotated_edges).reshape((-1,2))
            rhs=np.column_stack((
                np.bincount(edge_left,weights=weighted_edges[:,0],minlength=len(rest))-
                np.bincount(edge_right,weights=weighted_edges[:,0],minlength=len(rest)),
                np.bincount(edge_left,weights=weighted_edges[:,1],minlength=len(rest))-
                np.bincount(edge_right,weights=weighted_edges[:,1],minlength=len(rest))))
            for (indices, bary), target in zip(self.pin_bounds, targets):
                rhs[indices] += self.pin_weight * bary[:, None] * target[None, :]

            # Every unpinned connected component has a rest-pose anchor, so
            # isolated objects do not drift when another component is moved.
            rhs[self.anchored_vertices] += self.pin_weight * rest[self.anchored_vertices]
            candidate = np.column_stack((self._solve(rhs[:, 0]), self._solve(rhs[:, 1])))
            if not np.isfinite(candidate).all():
                raise ValueError('La soluzione Marionetta contiene coordinate non finite.')

            # A large single drag can ask a sparse pin layout to fold over. Back
            # off the global step until every triangle keeps its orientation.
            converged=np.max(np.abs(candidate-current)) < 0.001
            blend = 1.0
            while blend >= 1.0 / 64.0:
                proposal = current + (candidate - current) * blend
                deformed_orientation = ((proposal[triangles[:, 1], 0] - proposal[triangles[:, 0], 0]) *
                                        (proposal[triangles[:, 2], 1] - proposal[triangles[:, 0], 1]) -
                                        (proposal[triangles[:, 1], 1] - proposal[triangles[:, 0], 1]) *
                                        (proposal[triangles[:, 2], 0] - proposal[triangles[:, 0], 0]))
                signed_ratio = deformed_orientation / rest_orientation
                folded = signed_ratio <= 1e-8
                # A tiny fold at a moving joint is safer than freezing its pin;
                # PhotoCraft also resolves mesh overlap by pin depth when rendering.
                allow_small_fold = (
                    np.count_nonzero(folded) <= max(1, int(math.ceil(len(signed_ratio) * 0.10))) and
                    float(np.min(signed_ratio)) >= -0.75)
                if np.all(signed_ratio > 1e-8) or allow_small_fold:
                    current = proposal
                    break
                blend *= 0.5
            else:
                break
            if converged:
                break
        return current

    def _build_bins(self, vertices, prefer_anchored=False):
        cell = max(8, int(math.ceil(self.spacing * 2)))
        columns = max(1, int(math.ceil(self.width / cell)))
        bins = {}
        points = vertices[self.triangles_array]
        order = np.arange(len(points))
        if prefer_anchored:
            pinned_components = set(self.pin_components)
            priority = np.asarray([0 if component not in pinned_components else 1
                                   for component in self.triangle_components])
            order = np.argsort(priority, kind='stable')
        for index in order:
            triangle = points[index]
            x0, y0 = np.floor(triangle.min(axis=0) / cell).astype(int)
            x1, y1 = np.floor(triangle.max(axis=0) / cell).astype(int)
            x0=max(0,x0);y0=max(0,y0)
            x1=min(columns-1,x1);y1=min(int(math.ceil(self.height/cell))-1,y1)
            for gy in range(y0,y1+1):
                for gx in range(x0,x1+1):bins.setdefault(gy*columns+gx,[]).append(index)
        return cell, columns, bins

    def _rasterize_target_triangles(self):
        """Cache the destination triangle for each integer canvas pixel."""
        import cv2
        triangle_map = np.full((self.height, self.width), -1, dtype=np.int32)
        triangles = self.triangles_array
        vertices = self.deformed_vertices
        pinned_components = set(self.pin_components)
        # When a moved component overlaps a stationary one, keep the stationary
        # component visible instead of letting the later mesh triangles erase it.
        order = np.argsort([0 if component in pinned_components else 1
                            for component in self.triangle_components], kind='stable')
        for index in order:
            ids = triangles[index]
            triangle = vertices[ids]
            ab=triangle[1]-triangle[0];ac=triangle[2]-triangle[0]
            if abs(float(ab[0]*ac[1]-ab[1]*ac[0]))<1e-10:continue
            fixed_points=np.rint(triangle*16.0).astype(np.int32)
            cv2.fillConvexPoly(triangle_map,fixed_points,int(index),lineType=cv2.LINE_8,shift=4)
        return triangle_map

    def destination_grid_to_source(self, x, y, width, height):
        """Fast inverse mapping for integer pixel grids used by image previews."""
        x=int(x);y=int(y);width=max(0,int(width));height=max(0,int(height))
        ids=self._target_triangle_map[y:y+height,x:x+width]
        result=np.full((height,width,2),-1e6,dtype=np.float32)
        rows,cols=np.nonzero(ids>=0)
        if not len(rows):return result
        triangle_indices=ids[rows,cols]
        triangle_ids=self.triangles_array[triangle_indices]
        destination=self.deformed_vertices[triangle_ids]
        source=self.source_vertices[triangle_ids]
        a=destination[:,0];ab=destination[:,1]-a;ac=destination[:,2]-a
        px=cols+x-a[:,0];py=rows+y-a[:,1]
        determinant=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        usable=np.abs(determinant)>1e-10
        v=np.zeros(len(rows),dtype=np.float64);w=np.zeros(len(rows),dtype=np.float64)
        v[usable]=(px[usable]*ac[usable,1]-py[usable]*ac[usable,0])/determinant[usable]
        w[usable]=(ab[usable,0]*py[usable]-ab[usable,1]*px[usable])/determinant[usable]
        usable &= (v>=-1e-7)&(w>=-1e-7)&(v+w<=1.0+1e-7)
        bary=np.column_stack((1.0-v-w,v,w))
        result[rows[usable],cols[usable]]=np.einsum('ni,nij->nj',bary[usable],source[usable])
        # OpenCV's fixed-point triangle fill is fast but can assign a boundary
        # pixel to a neighboring triangle. Resolve those few ambiguous pixels
        # with the exact barycentric search used by the reference mapper.
        fallback=~usable
        if fallback.any():
            points=np.column_stack((cols[fallback]+x,rows[fallback]+y))
            result[rows[fallback],cols[fallback]]=self.destination_to_source(points)
        return result

    def _map_points(self, points, source_vertices, target_vertices, bins, outside_identity):
        values = np.asarray(points, dtype=np.float64)
        shape = values.shape
        flat = values.reshape((-1, 2))
        mapped = flat.copy() if outside_identity else np.full_like(flat, -1e6)
        cell, columns, index = bins
        rows = np.floor(flat[:, 1] / cell).astype(np.int64)
        cols = np.floor(flat[:, 0] / cell).astype(np.int64)
        cell_ids = rows * columns + cols
        in_bounds = ((flat[:, 0] >= 0) & (flat[:, 1] >= 0) &
                     (flat[:, 0] < self.width) & (flat[:, 1] < self.height))
        # Group query points by spatial bin once. The previous loop rescanned
        # the full pixel array for every occupied cell, making each preview
        # approach O(pixel_count * mesh_cell_count).
        in_bound_indices = np.flatnonzero(in_bounds)
        if not len(in_bound_indices):
            return mapped.reshape(shape)
        order = np.argsort(cell_ids[in_bound_indices], kind='stable')
        sorted_ids = cell_ids[in_bound_indices[order]]
        starts = np.r_[0, np.flatnonzero(sorted_ids[1:] != sorted_ids[:-1]) + 1]
        ends = np.r_[starts[1:], len(order)]
        for start, end in zip(starts, ends):
            cell_id = int(sorted_ids[start])
            candidates = index.get(int(cell_id))
            if not candidates:continue
            selected = in_bound_indices[order[start:end]]
            # Test a bin's triangles together. Keep the first hit on shared
            # edges, bounding temporary arrays even for dense silhouettes.
            ids=self.triangles_array[np.asarray(candidates)]
            triangle=target_vertices[ids]
            a=triangle[:,0];ab=triangle[:,1]-a;ac=triangle[:,2]-a
            det=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
            valid=np.abs(det)>=1e-10
            det[~valid]=1
            batch=max(1,65536//len(ids))
            for offset in range(0,len(selected),batch):
                check_warp_cancelled()
                indices=selected[offset:offset+batch]
                dx=flat[indices,0,None]-a[:,0]
                dy=flat[indices,1,None]-a[:,1]
                v=(dx*ac[:,1]-dy*ac[:,0])/det
                w=(ab[:,0]*dy-ab[:,1]*dx)/det
                inside=valid&(v>=-1e-7)&(w>=-1e-7)&(v+w<=1.0+1e-7)
                hits=np.flatnonzero(inside.any(axis=1))
                if not len(hits):continue
                first=inside[hits].argmax(axis=1)
                v=v[hits,first];w=w[hits,first]
                bary=np.column_stack((1.0-v-w,v,w))
                mapped[indices[hits]]=np.einsum('ni,nij->nj',bary,source_vertices[ids[first]])
        return mapped.reshape(shape)

    def destination_to_source(self, points):
        return self._map_points(points,self.source_vertices,self.deformed_vertices,
                                self._target_bins,outside_identity=False)

    def source_to_destination(self, points, iterations=1, tolerance=0.5):
        values=np.asarray(points,dtype=np.float64)
        mapped=self._map_points(values,self.deformed_vertices,self.source_vertices,
                                self._source_bins,outside_identity=True)
        return mapped,np.ones(values.shape[:-1],dtype=bool)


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


def make_warp_map(size, pins=(), destinations=(), strength=1.0, rotations=(),
                  alpha_mask=None, max_cells=20, previous_map=None):
    width, height = map(int, size)
    source = np.asarray(pins, dtype=np.float64).reshape((-1, 2))
    target = np.asarray(destinations, dtype=np.float64).reshape((-1, 2))
    if len(source) != len(target):
        raise ValueError('Pins and destinations must have matching lengths.')
    active_rotations = tuple(operation for operation in rotations
                             if abs(_rotation_values(operation)[1]) > 1e-12)
    has_alpha_mesh = alpha_mask is not None
    def has_valid_pin_index(operation):
        if not isinstance(operation, dict) or operation.get('pin_index') is None:
            return False
        try:
            return 0 <= int(operation['pin_index']) < len(source)
        except (TypeError, ValueError):
            return False

    pin_rotations = (tuple(operation for operation in active_rotations
                           if has_valid_pin_index(operation)) if has_alpha_mesh else ())
    radial_rotations = tuple(operation for operation in active_rotations
                             if not (has_alpha_mesh and has_valid_pin_index(operation)))
    previous_base = previous_map.base_map if isinstance(previous_map, RotatedWarpMap) else previous_map
    reusable = (previous_base if isinstance(previous_base, ArapWarpMap) and alpha_mask is not None and
                previous_base.matches((width, height), source, alpha_mask, max_cells, strength) else None)
    if reusable is not None:
        reusable.update_destinations(target, pin_rotations)
        base_map = reusable
    elif width < 4 or height < 4 or len(source) == 0:
        base_map = IdentityWarpMap((width, height))
    elif (np.all(np.linalg.norm(source - target, axis=1) <= 1e-12) and
          not pin_rotations):
        base_map = IdentityWarpMap((width, height))
    elif alpha_mask is not None:
        try:
            alpha = np.asarray(alpha_mask, dtype=np.uint8)
            base_map = ArapWarpMap((width,height),source,target,alpha,
                                   max_cells=max_cells,strength=strength,
                                   pin_rotations=pin_rotations)
        except ValueError as error:
            if 'non contiene un’area opaca sufficiente' in str(error):
                base_map = IdentityWarpMap((width,height))
            else:
                raise
    else:
        try:
            base_map = RBFWarpMap((width, height), source, target, strength)
        except (ValueError, np.linalg.LinAlgError):
            # Tiny or nearly collinear control sets cannot define a stable TPS field.
            base_map = IdentityWarpMap((width, height))
    if radial_rotations:
        return RotatedWarpMap(base_map, radial_rotations, source, target)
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


# Keeps the low-alpha Lanczos fringe inside the deformable mesh.
_ALPHA_MESH_EXPANSION_PX = 3.0


@lru_cache(maxsize=8)
def _alpha_mesh_topology(width, height, spacing, alpha_bytes):
    """Build a cached mesh with a small margin for soft alpha edges."""
    import cv2
    from scipy.spatial import Delaunay, QhullError

    alpha = np.frombuffer(alpha_bytes, dtype=np.uint8).reshape((height, width))
    coverage = (alpha >= 13).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(coverage, connectivity=8)
    step = max(2.0, float(spacing))
    rise = step * math.sqrt(3.0) / 2.0
    vertices = []
    edges = set()
    triangles_all = []

    def add_vertex(point, lookup):
        key = (round(float(point[0]), 3), round(float(point[1]), 3))
        index = lookup.get(key)
        if index is None:
            index = len(vertices)
            lookup[key] = index
            vertices.append(key)
        return index

    # Separate components prevent Delaunay edges from joining disconnected
    # objects. The margin keeps low-alpha fringe pixels inside the mesh.
    for component_id in range(1, count):
        check_warp_cancelled()
        component_x, component_y, component_width, component_height, area = stats[component_id]
        if area < 2:
            continue
        padding = int(math.ceil(_ALPHA_MESH_EXPANSION_PX))
        x = max(0, int(component_x) - padding)
        y = max(0, int(component_y) - padding)
        right = min(width, int(component_x + component_width) + padding)
        bottom = min(height, int(component_y + component_height) + padding)
        component_width, component_height = right - x, bottom - y
        component = (labels[y:bottom, x:right] == component_id).astype(np.uint8)
        outside_distance = cv2.distanceTransform(1 - component, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        local = ((component != 0) | (outside_distance <= _ALPHA_MESH_EXPANSION_PX)).astype(np.uint8)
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
            boundary_step = step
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

        # Leave half a lattice step between the outline and interior vertices.
        # Padding also represents the outer edge of fully opaque layers.
        clearance = cv2.distanceTransform(np.pad(local, 1), cv2.DIST_L2,
                                          cv2.DIST_MASK_PRECISE)[1:-1, 1:-1]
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
                if 0 <= local_x < component_width and clearance[local_y, local_x] > step * 0.5:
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
        silhouette_local = set(silhouette_edges)
        valid_edges = set(silhouette_edges)
        edge_inside_cache = {}

        def edge_is_inside(a, b):
            check_warp_cancelled()
            edge=(a,b) if a<b else (b,a)
            cached=edge_inside_cache.get(edge)
            if cached is not None:return cached
            if edge in silhouette_local:
                edge_inside_cache[edge]=True
                return True
            ax, ay = vertices[a];bx, by = vertices[b]
            length = math.hypot(bx - ax, by - ay)
            samples = max(1, int(math.ceil(length / 2.0)))
            # Match linspace's inclusive endpoints and nearest-even rounding.
            # Short edges dominate detailed silhouettes. Avoid six small arrays.
            if samples <= 64:
                x0,y0=float(ax-x),float(ay-y)
                x1,y1=float(bx-x),float(by-y)
                sx,sy=(x1-x0)/samples,(y1-y0)/samples
                result=True
                for i in range(samples+1):
                    px=round(x1 if i==samples else x0+i*sx)
                    py=round(y1 if i==samples else y0+i*sy)
                    if not (0<=px<component_width and 0<=py<component_height and local[py,px]):
                        result=False
                        break
                edge_inside_cache[edge]=result
                return result
            xs = np.rint(np.linspace(ax - x, bx - x, samples + 1)).astype(np.int32)
            ys = np.rint(np.linspace(ay - y, by - y, samples + 1)).astype(np.int32)
            inside = ((xs >= 0) & (ys >= 0) & (xs < component_width) & (ys < component_height))
            covered = np.zeros(samples + 1, dtype=bool)
            covered[inside] = local[ys[inside], xs[inside]] != 0
            result=bool(covered.all())
            edge_inside_cache[edge]=result
            return result

        for triangle in triangles:
            tri = tuple(local_ids[int(index)] for index in triangle)
            center = np.mean(np.asarray([vertices[index] for index in tri]), axis=0)
            cx, cy = int(round(center[0] - x)), int(round(center[1] - y))
            if not (0 <= cx < component_width and 0 <= cy < component_height and local[cy, cx]):
                continue
            tri_edges = (tuple(sorted((tri[0], tri[1]))),
                         tuple(sorted((tri[1], tri[2]))),
                         tuple(sorted((tri[2], tri[0]))))
            if not all(edge_is_inside(a, b) for a, b in tri_edges):
                continue
            triangles_all.append(tri)
            valid_edges.update(tri_edges)
        edges.update(valid_edges)

    if not vertices:
        return np.empty((0, 2), dtype=np.float64), (), ()
    return np.asarray(vertices, dtype=np.float64), tuple(sorted(edges)), tuple(triangles_all)


def mesh_segments(warp_map, size, spacing=24, max_cells=32, alpha_mask=None):
    """Return deformed triangular mesh edges.

    Transparent layers use an alpha-fitted triangular mesh; opaque input keeps
    the cached regular lattice. Both are projected through the same inverse map
    used by raster sampling.
    """
    width, height = map(int, size)
    if width < 2 or height < 2:
        return []
    arap = warp_map.base_map if isinstance(warp_map, RotatedWarpMap) else warp_map
    if isinstance(arap, ArapWarpMap):
        destination = arap.deformed_vertices
        if isinstance(warp_map, RotatedWarpMap):
            destination = apply_rotation_chain(destination, warp_map.rotations)
        segments=[]
        margin_x,margin_y=width*.2,height*.2
        for a,b in arap.mesh_edges:
            p,q=destination[a],destination[b]
            if (np.isfinite(p).all() and np.isfinite(q).all() and
                    -margin_x<=p[0]<=width-1+margin_x and -margin_y<=p[1]<=height-1+margin_y and
                    -margin_x<=q[0]<=width-1+margin_x and -margin_y<=q[1]<=height-1+margin_y):
                segments.append((tuple(p),tuple(q)))
        return segments
    if alpha_mask is None:
        effective_spacing = max(int(spacing), int(math.ceil(max(width, height) / max(1, max_cells))))
        vertices, edges = _triangular_mesh_topology(width, height, effective_spacing)
    else:
        effective_spacing = max(2, int(math.ceil(max(width, height) / max(1, max_cells))))
        alpha = np.asarray(alpha_mask, dtype=np.uint8)
        if alpha.shape != (height, width):
            raise ValueError('Alpha mesh mask must match the preview dimensions.')
        vertices, edges, _ = _alpha_mesh_topology(width, height, effective_spacing, alpha.tobytes())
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
    # Most edges stay entirely inside the subject. Check their bounding
    # rectangles together, keeping exact subpixel sampling at the silhouette.
    points = np.asarray(segments, dtype=np.float64)
    lo = np.floor(points.min(axis=1)).astype(np.int64)
    hi = np.ceil(points.max(axis=1)).astype(np.int64) + 1
    interior = np.zeros(len(segments), dtype=bool)
    valid = np.flatnonzero((lo >= 0).all(axis=1) & (hi[:, 0] <= width) & (hi[:, 1] <= height))
    if len(valid) and coverage.size <= 4096 * 4096:
        holes = np.zeros((height + 1, width + 1), dtype=np.int32)
        np.cumsum(coverage == 0, axis=1, dtype=np.int32, out=holes[1:, 1:])
        np.cumsum(holes, axis=0, out=holes)
        x, y = lo[valid].T
        u, v = hi[valid].T
        interior[valid] = (holes[v, u] - holes[y, u] - holes[v, x] + holes[y, x]) == 0
    samples = {}
    for edge_index, (a, b) in enumerate(segments):
        if interior[edge_index]:
            visible.append((a, b))
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        steps = max(1, int(math.ceil(math.hypot(dx, dy) * samples_per_pixel)))
        t = samples.get(steps)
        if t is None:
            t = np.linspace(0.0, 1.0, steps + 1)
            if len(samples) < 256:
                samples[steps] = t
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
