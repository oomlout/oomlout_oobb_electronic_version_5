"""Check the plan outline of each printable plate, including separate retainers."""
import unittest

import numpy as np
import trimesh

import catalogue


class PlateOutlineTests(unittest.TestCase):
    def test_all_plate_corners_follow_the_seven_mm_radius(self):
        for folder, part in catalogue.records():
            detail = part.get('oobb_details', {})
            if detail.get('oobb_name') not in ('wire', 'wire_barrel_jack', 'spacer'):
                continue
            axes = [0, 2] if detail.get('wire_style') == 'panel_mount' else [0, 1]
            mesh = trimesh.load_mesh(folder/'3dpr.stl')
            with self.subTest(part=folder.name):
                for piece in mesh.split(only_watertight=False):
                    points = piece.vertices[:, axes]
                    low, high = points.min(axis=0), points.max(axis=0)
                    half_size = (high-low)/2
                    centered = points-(high+low)/2
                    for angle in range(30, 360, 30):
                        radians = np.deg2rad(angle)
                        direction = np.array([np.cos(radians), np.sin(radians)])
                        # A rounded rectangle projects as the inset rectangle plus its radius.
                        expected = (half_size-7) @ np.abs(direction) + 7
                        self.assertAlmostEqual((centered @ direction).max(), expected, delta=.04)
