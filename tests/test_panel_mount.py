"""Mechanical contracts of the released DC-022B carrier, in its print orientation."""
from pathlib import Path
import unittest

import numpy as np
import trimesh


class PanelMountTests(unittest.TestCase):
    part_suffix = 'panel_mount'

    @classmethod
    def setUpClass(cls):
        parts = Path(__file__).resolve().parents[1] / 'parts'
        path, = parts.glob(f'*barrel_jack*{cls.part_suffix}/3dpr.stl')
        cls.mesh = trimesh.load_mesh(path)

    def outlines(self, z):
        return self.mesh.section(plane_normal=[0, 0, 1], plane_origin=[0, 0, z]).discrete

    def crossings(self, z, axis):
        """Cuts across the centre of a print layer, measured on the other axis."""
        hits = []
        for loop in self.outlines(z):
            for a, b in zip(loop, loop[1:]):
                if (a[axis] > 0) != (b[axis] > 0):
                    hit = a + (b-a)*(-a[axis]/(b[axis]-a[axis]))
                    hits.append(hit[1-axis])
        return sorted(hits)

    def test_flat_front_and_keyed_bore_through_panel(self):
        self.assertTrue(self.mesh.is_volume)
        self.assertEqual(len(self.mesh.split()), 1)
        np.testing.assert_allclose(self.mesh.bounds[:, 2], [0, 44], atol=.01)
        for z in [.01, 2.39]:
            contours = self.outlines(z)
            self.assertEqual(len(contours), 2)
            opening = min(contours, key=lambda p: np.ptp(p[:, 0]))
            np.testing.assert_allclose(np.ptp(opening[:, :2], axis=0), [7.2, 8.4], atol=.01)

    def test_tool_pocket_tapers_to_a_closed_rear_wall(self):
        for z, half_width in [(2.41, 10), (29, 10), (33, 8), (35, 6)]:
            x = self.crossings(z, axis=1)
            self.assertAlmostEqual(np.min(np.abs(x)), half_width, places=2)
        for z in (41.1, 42.5, 43.9):
            self.assertEqual(len(self.outlines(z)), 1)
            left, right = self.crossings(z, axis=0)
            self.assertAlmostEqual(left, -9, places=2)
            self.assertGreaterEqual(right, 7.5)  # The solid floor has a 1.5 mm exterior fillet.

    def test_transverse_mounting_holes_are_round_and_clear_through(self):
        holes = [(x, z, 3.25) for x in (-15, 15) for z in (7, 22, 37)]
        holes += [(x, z, 1.8) for x in (-15, 15) for z in (14.5, 29.5)]
        holes += [(x, 37, 1.8) for x in (-7.5, 7.5)]
        for y in (-8.9, 0, 6.49, 6.51, 7.49, 7.51, 8.99):
            section = self.mesh.section(plane_normal=[0, 1, 0], plane_origin=[0, y, 0])
            profiles = [path[:, [0, 2]] for path in section.discrete]
            for x, z, radius in holes:
                rings = [p for p in profiles if np.allclose((p.min(axis=0)+p.max(axis=0))/2, [x, z], atol=.02)]
                self.assertEqual(len(rings), 1, (x, y, z))
                if radius == 1.8 and self.part_suffix.endswith('nut_style') and y > 6.5:
                    np.testing.assert_allclose(np.ptp(rings[0], axis=0), [6.924, 6.0], atol=.02)
                else:
                    expected = radius
                    if radius == 1.8 and self.part_suffix.endswith('countersunk_style') and y > 7.1:
                        expected += (y-7.1) * 1.8/1.9
                    np.testing.assert_allclose(np.linalg.norm(rings[0]-[x, z], axis=1), expected, atol=.02)

    def test_opening_and_outer_rim(self):
        solid = 'bottom_solid' in self.part_suffix
        np.testing.assert_allclose(self.crossings(20, axis=0), [7.5, 9] if solid else [], atol=.01)
        for y in (-8.95, 7.49, 8.55, 8.95):
            path = self.mesh.section(plane_normal=[0, 1, 0], plane_origin=[0, y, 0])
            half_width = np.max(np.concatenate(path.discrete)[:, 0])
            expected = 22
            if solid and y > 7.5:
                expected = 20.5 + np.sqrt(1.5**2 - (y-7.5)**2)
            self.assertAlmostEqual(half_width, expected, delta=.04)


class SolidPanelMountTests(PanelMountTests):
    part_suffix = 'panel_mount_bottom_solid'


class CountersunkPanelMountTests(PanelMountTests):
    part_suffix = 'panel_mount_bottom_solid_countersunk_style'


class CaptiveNutPanelMountTests(PanelMountTests):
    part_suffix = 'panel_mount_bottom_solid_nut_style'
