"""Audit the released print projects and assembly books against their source records."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest
import yaml
import catalogue

ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


class PublicationRolloutTests(unittest.TestCase):
    def test_print_projects_cover_and_slice_every_active_design(self):
        active=catalogue.records(); expected={folder.name for folder,_ in active}
        main=ROOT/'output/main/plates.yaml'
        indexes=[main,*(folder/'plates.yaml' for folder,_ in active)]
        data=yaml.safe_load(main.read_bytes())
        self.assertEqual({row['part_id'] for volume in data['files'] for row in volume['plates']},expected)
        for index in indexes:
            with self.subTest(index=index):
                data=yaml.safe_load(index.read_bytes())
                self.assertEqual(len(data['files']),len(data['slice_validation']))
                for volume,report in zip(data['files'],data['slice_validation'],strict=True):
                    self.assertLessEqual(len(volume['plates']),9)
                    self.assertEqual(digest(index.parent/volume['file']),volume['sha256'])
                    self.assertEqual(report['sha256'],volume['sha256'])
                    self.assertEqual(len(report['plates']),len(volume['plates']))
                    for plate in report['plates']:
                        self.assertFalse(plate['warnings']);self.assertGreater(plate['gcode_bytes'],0)
                    for plate in volume['plates']:
                        self.assertEqual([digest(ROOT/p) for p in plate['source_stls']],plate['source_sha256'])
        self.assertFalse(list((ROOT/'output').glob('*_main/plates.yaml')))

    def test_rebuilt_representative_meshes_match_the_published_geometry(self):
        import shutil, subprocess, tempfile
        import numpy as np
        import trimesh, oobb, working_scad
        fragments = ['wire_basic_plate_3_width_3_height_4_depth', 'triple_pin_header_10_multiple',
                     '12_depth_inline_bottom_solid', '18_depth_panel_mount_bottom_solid']
        executable = shutil.which('openscad.com') or shutil.which('openscad')
        self.assertIsNotNone(executable, 'OpenSCAD is required for the source-mesh comparison')
        for fragment in fragments:
            folder, part = next((f,p) for f,p in catalogue.records() if fragment in f.name)
            detail = dict(part['oobb_details'], mode='3dpr')
            thing = oobb.get_default_thing(type='publication_geometry_check')
            getattr(working_scad, 'get_'+detail['oobb_name'])(thing, **detail)
            with tempfile.TemporaryDirectory(dir=ROOT/'build') as temporary:
                path = Path(temporary)/'3dpr.scad'
                oobb.opsc_make_object(str(path), thing['components'], mode='3dpr', save_type='none')
                subprocess.run([executable, '--hardwarnings', '--export-format', 'binstl', '-o',
                                str(path.with_suffix('.stl')), str(path)], capture_output=True, text=True, check=True)
                rebuilt = trimesh.load_mesh(path.with_suffix('.stl'))
                published = trimesh.load_mesh(folder/'3dpr.stl')
                np.testing.assert_allclose(rebuilt.bounds, published.bounds, atol=1e-5)
                self.assertAlmostEqual(rebuilt.volume / published.volume, 1, places=6)

    def test_books_cover_each_connector_and_reconcile_physical_quantities(self):
        active=catalogue.records();guided=0
        for folder,part in active:
            detail=part['oobb_details'];requires=detail['oobb_name'] in ('wire','wire_barrel_jack')
            path=folder/'assembly/assembly_manifest.json'
            if not requires:
                self.assertFalse(path.exists(),folder.name);continue
            guided+=1
            with self.subTest(part=folder.name):
                data=json.loads(path.read_bytes());parts=data['parts'];counts=Counter()
                for step in data['steps']:
                    self.assertLessEqual(len(step['loose_parts']),4);counts.update(step['loose_parts'])
                self.assertEqual(counts,Counter({key:value['quantity'] for key,value in parts.items()}))
                self.assertEqual(data['physical_item_count'],sum(item['quantity'] for item in parts.values()))
                self.assertEqual(data['source_sha256'],digest(folder/'3dpr.stl'))
                for name,checksum in data['source_hashes'].items():self.assertEqual(digest(ROOT/name),checksum,name)
                self.assertEqual(data['book']['viewer_start'],'page-01')
                self.assertEqual([p['kind'] for p in data['book_pages'][:4]],['cover','details','parts','instructions'])
                self.assertEqual(len(data['book_pages'])%4,0);self.assertEqual(data['book_pages'][-1]['kind'],'back')
                for key in data['printed_keys']:
                    self.assertNotIn('short_url',parts[key]);self.assertNotIn('md5_6_alpha',parts[key])
                if detail['oobb_name']=='wire':
                    original=json.loads((folder/'assembly.json').read_bytes())
                    self.assertEqual(parts['stock']['id'],original['hardware'][0]['id'])
                    self.assertEqual(parts['stock']['quantity'],original['hardware'][0]['quantity'])
                    self.assertEqual(parts['housing']['quantity'],original['hardware'][2]['quantity'])
                    self.assertEqual(parts['socket']['quantity'],original['hardware'][3]['quantity'])
                result=json.loads((folder/'assembly/validation.json').read_bytes())
                self.assertEqual(result['pdf_sha256'],digest(folder/'assembly/assembly_instructions.pdf'))
                self.assertEqual(result['html_sha256'],digest(folder/'assembly/assembly_instructions.html'))
                for n in range(1,len(data['steps'])+1):
                    self.assertTrue((folder/'assembly/thumbnails'/f'step_{n:02d}.png').is_file())
        self.assertEqual(guided,20)


if __name__=='__main__':unittest.main()
