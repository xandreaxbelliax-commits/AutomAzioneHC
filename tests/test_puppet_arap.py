import unittest

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from advanced_editing import pin_warp, pin_warp_preview
from puppet_mesh import (ArapWarpMap, IdentityWarpMap, apply_rotation_chain,
                         default_puppet_rotation_radius, make_warp_map)


class PuppetArapTests(unittest.TestCase):
    def test_default_rotation_has_finite_local_influence(self):
        pivot = np.asarray((60.0, 60.0))
        radius = default_puppet_rotation_radius(pivot, (), (240, 180))
        self.assertAlmostEqual(radius, 27.0)
        points = np.asarray(((60.0, 60.0), (70.0, 60.0), (90.0, 60.0)))

        rotated = apply_rotation_chain(points, (dict(pivot=pivot, angle=np.pi / 2, radius=radius),))

        np.testing.assert_allclose(rotated[0], pivot, atol=1e-8)
        self.assertGreater(np.linalg.norm(rotated[1] - points[1]), 1.0)
        np.testing.assert_allclose(rotated[2], points[2], atol=1e-8)

    def test_dragged_pin_tracks_target_after_passing_another_pin(self):
        width, height = 240, 180
        silhouette = Image.new('L', (width, height), 0)
        ImageDraw.Draw(silhouette).polygon(
            ((25, 145), (45, 160), (105, 125), (142, 92), (170, 55),
             (180, 34), (158, 28), (142, 53), (120, 80), (90, 103), (40, 132)),
            fill=255)
        alpha = np.asarray(silhouette)
        pins = np.asarray(((45.0, 142.0), (104.0, 112.0), (160.0, 55.0)))
        targets = pins.copy()
        targets[2] = (60.0, 40.0)

        warp = make_warp_map((width, height), pins, targets, alpha_mask=alpha, max_cells=24)

        indices, barycentric = warp.pin_bounds[2]
        actual = np.sum(warp.deformed_vertices[indices] * barycentric[:, None], axis=0)
        np.testing.assert_allclose(
            actual, targets[2], atol=1.5,
            err_msg='A dragged pin should keep following the pointer after crossing a fixed pin.')

    def test_dragged_pin_keeps_tracking_after_large_move(self):
        width, height = 240, 180
        silhouette = Image.new('L', (width, height), 0)
        ImageDraw.Draw(silhouette).polygon(
            ((25, 145), (45, 160), (105, 125), (142, 92), (170, 55),
             (180, 34), (158, 28), (142, 53), (120, 80), (90, 103), (40, 132)),
            fill=255)
        alpha = np.asarray(silhouette)
        pins = np.asarray(((45.0, 142.0), (104.0, 112.0), (160.0, 55.0)))
        targets = pins.copy()
        targets[2] = (20.0, 40.0)

        warp = make_warp_map((width, height), pins, targets, alpha_mask=alpha, max_cells=24)

        indices, barycentric = warp.pin_bounds[2]
        actual = np.sum(warp.deformed_vertices[indices] * barycentric[:, None], axis=0)
        np.testing.assert_allclose(
            actual, targets[2], atol=1.5,
            err_msg='A large pin drag must not silently stop at the no-fold line-search limit.')

        image = Image.new('RGBA', (width, height), (45, 175, 215, 0))
        image.putalpha(silhouette)
        applied = pin_warp(image, pins, targets, max_cells=24)
        preview, _, _, _ = pin_warp_preview(
            image, pins, targets, max_side=width, include_map=True,
            upscale=False, max_cells=24)
        self.assertIsNone(ImageChops.difference(applied, preview).getbbox())

    def test_dragged_pin_keeps_tracking_when_path_needs_a_small_mesh_fold(self):
        width, height = 240, 180
        silhouette = Image.new('L', (width, height), 0)
        ImageDraw.Draw(silhouette).polygon(
            ((25, 145), (45, 160), (105, 125), (142, 92), (170, 55),
             (180, 34), (158, 28), (142, 53), (120, 80), (90, 103), (40, 132)),
            fill=255)
        alpha = np.asarray(silhouette)
        pins = np.asarray(((45.0, 142.0), (104.0, 112.0), (160.0, 55.0)))
        warp = make_warp_map((width, height), pins, pins, alpha_mask=alpha, max_cells=24)

        for step in range(1, 21):
            targets = pins.copy()
            targets[2] = pins[2] + ((20.0, 160.0) - pins[2]) * step / 20
            warp = make_warp_map((width, height), pins, targets, alpha_mask=alpha,
                                max_cells=24, previous_map=warp)
            indices, barycentric = warp.pin_bounds[2]
            actual = np.sum(warp.deformed_vertices[indices] * barycentric[:, None], axis=0)
            np.testing.assert_allclose(
                actual, targets[2], atol=1.5,
                err_msg='A pin should keep tracking after a local mesh pinch instead of freezing.')

        # Applying the same endpoint from the original mesh must also keep the
        # pin on target at both the normal and dense mesh settings.
        targets = pins.copy()
        targets[2] = (20.0, 160.0)
        for mesh_cells in (20, 32):
            direct = make_warp_map((width, height), pins, targets, alpha_mask=alpha,
                                   max_cells=mesh_cells)
            indices, barycentric = direct.pin_bounds[2]
            actual = np.sum(direct.deformed_vertices[indices] * barycentric[:, None], axis=0)
            np.testing.assert_allclose(actual, targets[2], atol=1.5)
            triangle = direct.triangles_array
            vertices = direct.deformed_vertices
            area = ((vertices[triangle[:, 1], 0] - vertices[triangle[:, 0], 0]) *
                    (vertices[triangle[:, 2], 1] - vertices[triangle[:, 0], 1]) -
                    (vertices[triangle[:, 1], 1] - vertices[triangle[:, 0], 1]) *
                    (vertices[triangle[:, 2], 0] - vertices[triangle[:, 0], 0]))
            folded = area / direct.rest_orientation <= 1e-8
            self.assertLessEqual(
                int(np.count_nonzero(folded)), max(1, int(np.ceil(len(area) * 0.02))),
                'Only a small neighborhood around the pin may fold while following the target.')

        image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        image.putalpha(silhouette)
        ImageDraw.Draw(image).line(
            ((30, 145), (105, 120), (145, 90), (168, 55)),
            fill=(30, 160, 230, 255), width=10, joint='curve')
        applied = pin_warp(image, pins, targets, max_cells=24)
        preview, _, _, _ = pin_warp_preview(
            image, pins, targets, max_side=width, include_map=True,
            upscale=False, max_cells=24, previous_map=warp)
        np.testing.assert_array_equal(
            np.asarray(applied), np.asarray(preview),
            err_msg='A pin dragged in stages must render the same when applied from the source image.')

    def test_pin_rotation_does_not_rotate_a_separate_nearby_object(self):
        alpha = np.zeros((96, 128), dtype=np.uint8)
        alpha[25:70, 8:52] = 255
        alpha[25:70, 60:112] = 255
        pin = np.asarray(((46.0, 45.0),))
        probe_in_other_object = np.asarray(((67.0, 45.0),))
        rotation = dict(pivot=tuple(pin[0]), angle=np.pi / 2, radius=30.0, pin_index=0)

        warp = make_warp_map((128, 96), pin, pin, rotations=(rotation,),
                             alpha_mask=alpha, max_cells=12)

        mapped_pinned_object, valid = warp.source_to_destination(np.asarray(((48.0, 45.0),)))
        self.assertTrue(valid.all())
        self.assertGreater(
            float(np.linalg.norm(mapped_pinned_object[0] - (48.0, 45.0))), 1.0,
            'The selected component should respond to the pin rotation.')
        mapped, valid = warp.source_to_destination(probe_in_other_object)
        self.assertTrue(valid.all())
        np.testing.assert_allclose(
            mapped, probe_in_other_object, atol=1e-5,
            err_msg='A rotation pin must not affect a separate alpha component nearby.')

        image = Image.new('RGBA', (128, 96), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((8, 25, 51, 69), fill=(220, 70, 90, 255))
        draw.rectangle((60, 25, 111, 69), fill=(60, 150, 210, 255))
        applied = pin_warp(image, pin, pin, rotations=(rotation,), max_cells=12)
        preview, _, _, _ = pin_warp_preview(
            image, pin, pin, max_side=128, include_map=True, rotations=(rotation,),
            upscale=False, max_cells=12)
        self.assertIsNone(ImageChops.difference(applied, preview).getbbox())
        self.assertIsNone(ImageChops.difference(
            applied.crop((68, 30, 108, 65)), image.crop((68, 30, 108, 65))).getbbox())

    def test_pin_rotation_radius_limits_influence_inside_one_connected_object(self):
        alpha = np.full((128, 160), 255, dtype=np.uint8)
        pin = np.asarray(((40.0, 64.0),))
        probe_far_from_pin = np.asarray(((120.0, 64.0),))

        def displacement(radius):
            rotation = dict(pivot=tuple(pin[0]), angle=np.pi / 2,
                            radius=radius, pin_index=0)
            warp = make_warp_map((160, 128), pin, pin, rotations=(rotation,),
                                 alpha_mask=alpha, max_cells=16)
            mapped, valid = warp.source_to_destination(probe_far_from_pin)
            self.assertTrue(valid.all())
            return float(np.linalg.norm(mapped[0] - probe_far_from_pin[0]))

        local_effect = displacement(24.0)
        broad_effect = displacement(80.0)
        self.assertGreater(
            broad_effect, local_effect + 1.0,
            'The configured rotation radius must change how much distant pixels rotate.')

    def test_pin_positions_are_honored_by_local_arap_solver(self):
        alpha = np.full((96, 128), 255, dtype=np.uint8)
        pins = np.asarray(((32.0, 48.0), (96.0, 48.0)))
        targets = np.asarray(((32.0, 48.0), (104.0, 50.0)))

        warp = make_warp_map((128, 96), pins, targets, alpha_mask=alpha, max_cells=12)

        self.assertIsInstance(warp, ArapWarpMap)
        mapped, valid = warp.source_to_destination(pins)
        self.assertTrue(valid.all())
        np.testing.assert_allclose(mapped, targets, atol=0.15)
        recovered = warp.destination_to_source(targets)
        np.testing.assert_allclose(recovered, pins, atol=0.5)
        triangles = warp.triangles_array
        rest = warp.source_vertices
        moved = warp.deformed_vertices
        rest_area = ((rest[triangles[:, 1], 0] - rest[triangles[:, 0], 0]) *
                     (rest[triangles[:, 2], 1] - rest[triangles[:, 0], 1]) -
                     (rest[triangles[:, 1], 1] - rest[triangles[:, 0], 1]) *
                     (rest[triangles[:, 2], 0] - rest[triangles[:, 0], 0]))
        moved_area = ((moved[triangles[:, 1], 0] - moved[triangles[:, 0], 0]) *
                      (moved[triangles[:, 2], 1] - moved[triangles[:, 0], 1]) -
                      (moved[triangles[:, 1], 1] - moved[triangles[:, 0], 1]) *
                      (moved[triangles[:, 2], 0] - moved[triangles[:, 0], 0]))
        self.assertTrue(np.all(rest_area * moved_area > 0), 'The local mesh must not fold over itself.')

    def test_disconnected_unpinned_component_stays_fixed(self):
        alpha = np.zeros((96, 160), dtype=np.uint8)
        alpha[15:80, 10:65] = 255
        alpha[15:80, 95:150] = 255
        pin = np.asarray(((38.0, 48.0),))
        target = np.asarray(((38.0, 60.0),))
        probe = np.asarray(((120.0, 45.0),))

        warp = make_warp_map((160, 96), pin, target, alpha_mask=alpha, max_cells=10)

        mapped, valid = warp.source_to_destination(probe)
        self.assertTrue(valid.all())
        np.testing.assert_allclose(mapped, probe, atol=1e-5)

    def test_polygon_density_changes_the_deformation_mesh(self):
        alpha = np.full((80, 120), 255, dtype=np.uint8)
        pins = np.asarray(((25.0, 40.0), (90.0, 40.0)))
        targets = np.asarray(((25.0, 40.0), (94.0, 41.0)))

        coarse = make_warp_map((120, 80), pins, targets, alpha_mask=alpha, max_cells=8)
        fine = make_warp_map((120, 80), pins, targets, alpha_mask=alpha, max_cells=20)

        self.assertGreater(coarse.spacing, fine.spacing)
        self.assertGreater(len(fine.triangles_array), len(coarse.triangles_array))

    def test_drag_updates_reuse_mesh_and_sparse_factorization(self):
        alpha = np.full((96, 128), 255, dtype=np.uint8)
        pins = np.asarray(((32.0, 48.0), (96.0, 48.0)))
        first_targets = np.asarray(((32.0, 48.0), (100.0, 49.0)))
        second_targets = np.asarray(((32.0, 48.0), (106.0, 52.0)))

        first = make_warp_map((128, 96), pins, first_targets, alpha_mask=alpha, max_cells=12)
        factorized_solver = first._solve
        first_vertices = first.deformed_vertices.copy()
        updated = make_warp_map((128, 96), pins, second_targets, alpha_mask=alpha,
                                max_cells=12, previous_map=first)
        fresh = make_warp_map((128, 96), pins, second_targets, alpha_mask=alpha, max_cells=12)

        self.assertIs(updated, first)
        self.assertIs(updated._solve, factorized_solver)
        for warp in (updated, fresh):
            indices, barycentric = warp.pin_bounds[1]
            actual = np.sum(warp.deformed_vertices[indices] * barycentric[:, None], axis=0)
            np.testing.assert_allclose(actual, second_targets[1], atol=0.15)
        self.assertFalse(np.allclose(updated.deformed_vertices, first_vertices))

    def test_preview_can_reuse_previous_map_for_pointer_updates(self):
        image = Image.new('RGBA', (128, 96), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((18, 8, 110, 88), fill=(70, 180, 210, 255))
        pins = ((32.0, 48.0), (96.0, 48.0))
        first, _, first_map, _ = pin_warp_preview(
            image, pins, ((32.0, 48.0), (101.0, 50.0)), max_side=96,
            include_map=True, upscale=False)
        updated, _, updated_map, _ = pin_warp_preview(
            image, pins, ((32.0, 48.0), (106.0, 52.0)), max_side=96,
            include_map=True, upscale=False, previous_map=first_map)

        self.assertIs(updated_map, first_map)
        self.assertNotEqual(ImageChops.difference(first, updated).getbbox(), None)

    def test_fast_preview_map_matches_generic_inverse_inside_mesh(self):
        width, height = 96, 80
        alpha = np.zeros((height, width), dtype=np.uint8)
        alpha[8:72, 8:88] = 255
        pins = np.asarray(((25.0, 40.0), (70.0, 40.0)))
        targets = np.asarray(((22.0, 35.0), (75.0, 43.0)))
        warp = make_warp_map((width, height), pins, targets, alpha_mask=alpha, max_cells=10)
        y, x = np.mgrid[:height, :width]
        fast = warp.destination_grid_to_source(0, 0, width, height)
        generic = warp.destination_to_source(np.stack((x, y), axis=-1))
        self.assertEqual(fast.dtype,np.float32)
        fast_valid = fast[:, :, 0] > -1e5
        generic_valid = generic[:, :, 0] > -1e5

        self.assertFalse(np.any(fast_valid & ~generic_valid), 'Rasterized preview must not invent pixels outside the mesh.')
        common = fast_valid & generic_valid
        self.assertGreater(int(common.sum()), 5000)
        np.testing.assert_allclose(fast[common], generic[common], atol=0.1)

    def test_apply_and_preview_render_the_same_alpha_aware_puppet_model(self):
        image = Image.new('RGBA', (128, 96), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((18, 10, 110, 86), fill=(45, 175, 215, 255))
        draw.rectangle((45, 25, 78, 75), fill=(220, 90, 120, 255))
        pins = ((38.0, 48.0), (92.0, 48.0), (65.0, 24.0))
        targets = ((38.0, 48.0), (99.0, 50.0), (65.0, 24.0))

        applied = pin_warp(image, pins, targets, max_cells=12)
        preview, proxy, warp_map, proxy_size = pin_warp_preview(
            image, pins, targets, max_side=96, include_map=True, max_cells=12)

        self.assertEqual(applied.size, image.size)
        self.assertEqual(preview.size, image.size)
        self.assertLess(proxy.width, image.width)
        self.assertEqual(proxy_size, proxy.size)
        self.assertGreater(len(warp_map.triangles_array), 0)
        self.assertEqual(applied.getchannel('A').getextrema()[0], 0)
        self.assertIsNotNone(ImageChops.difference(image, applied).getbbox())

    def test_translation_keeps_semitransparent_alpha_fringe(self):
        width, height, scale = 256, 192, 4
        high_res_alpha = Image.new('L', (width * scale, height * scale), 0)
        ImageDraw.Draw(high_res_alpha).ellipse(
            (48 * scale, 22 * scale, 210 * scale, 170 * scale), fill=255)
        alpha = high_res_alpha.resize((width, height), Image.Resampling.LANCZOS)
        image = Image.new('RGBA', (width, height), (64, 170, 210, 0))
        image.putalpha(alpha)
        pins = ((70.0, 90.0), (180.0, 100.0))
        dx, dy = 12, 8

        translated = pin_warp(image, pins, ((82.0, 98.0), (192.0, 108.0)), max_cells=16)
        alpha_values = np.asarray(alpha, dtype=np.uint8)
        expected_edge = (alpha_values > 0) & (alpha_values < 255)
        actual_alpha = np.asarray(translated.getchannel('A'))[dy:, dx:]
        surviving = actual_alpha[expected_edge[:-dy, :-dx]]

        self.assertGreater(len(surviving), 500)
        self.assertGreaterEqual(
            int(np.count_nonzero(surviving)) / len(surviving), 0.95,
            'A rigid move must preserve the visible semi-transparent silhouette fringe.')
        self.assertGreaterEqual(
            int(np.count_nonzero((surviving > 0) & (surviving < 255))) / len(surviving), 0.90,
            'The transformed fringe must remain anti-aliased instead of becoming a hard edge.')

    def test_preview_alpha_shape_tracks_full_resolution_apply(self):
        width, height = 512, 435
        image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((width * 0.14, height * 0.10, width * 0.86, height * 0.90),
                     fill=(45, 175, 215, 255))
        draw.rectangle((width * 0.35, height * 0.25, width * 0.65, height * 0.78),
                       fill=(220, 90, 120, 255))
        pins = ((width * 0.30, height * 0.50), (width * 0.70, height * 0.50),
                (width * 0.50, height * 0.25))
        targets = ((width * 0.30, height * 0.50), (width * 0.77, height * 0.53),
                   (width * 0.50, height * 0.25))

        applied = pin_warp(image, pins, targets, max_cells=12)
        preview, _, _, proxy_size = pin_warp_preview(
            image, pins, targets, max_side=144, include_map=True, max_cells=12)
        applied_alpha = np.asarray(applied.getchannel('A')) > 8
        preview_alpha = np.asarray(preview.getchannel('A')) > 8
        intersection = int(np.count_nonzero(applied_alpha & preview_alpha))
        union = int(np.count_nonzero(applied_alpha | preview_alpha))

        self.assertEqual(proxy_size, (144, 122))
        self.assertGreaterEqual(intersection / union, 0.94)

    def test_empty_alpha_or_no_pins_does_not_create_deformation(self):
        empty = np.zeros((40, 60), dtype=np.uint8)
        warp = make_warp_map((60, 40), (), (), alpha_mask=empty)
        self.assertIsInstance(warp, IdentityWarpMap)

        opaque = np.full((40, 60), 255, dtype=np.uint8)
        warp = make_warp_map((60, 40), (), (), alpha_mask=opaque)
        self.assertIsInstance(warp, IdentityWarpMap)


if __name__ == '__main__':
    unittest.main()
