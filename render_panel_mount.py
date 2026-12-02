"""Render the installed DC-022B using the OOMP hardware model and production STL."""
import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def studio_views(plate, scratch, second_view):
    import bpy
    sys.path.insert(0, str(ROOT / 'presentation/scripts'))
    from render_basic_wire_scene import studio, frame, load, material

    second = (second_view, (.55, 1.4, -3 if second_view == 'underside' else 3))
    for view, direction in [('front', (-1, -2.5, 1.5)), second]:
        scene = studio()
        teal = material('Satin teal PLA', (0, 177, 183))
        plastic = material('DC-022B PBT', (22, 22, 22))
        metal = material('Nickel plated hardware', (192, 196, 200), .28)
        metal.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = .8
        objects = [load(plate, 'OOBB carrier', teal),
                   load(scratch/'coating.stl', 'Socket body', plastic),
                   load(scratch/'termination.stl', 'Nut, contacts and bezel', metal)]
        for obj in objects:
            obj.rotation_euler.x = -math.pi/2
        frame(scene, objects, direction)
        scene.render.filepath = str(scratch/(view+'.png'))
        bpy.ops.render.render(write_still=True)


def publish(part, hardware_root):
    import cadquery as cq
    import subprocess
    import trimesh
    from PIL import Image, ImageDraw
    from render_parts import font, find_blender, publish_image
    sys.path.insert(0, str(hardware_root.resolve()))
    from kicad_agents.model_dc_022b import build

    plate = part/'3dpr.stl'
    scratch = ROOT/'build/panel-mount'/part.name
    scratch.mkdir(parents=True, exist_ok=True)
    carrier = trimesh.load_mesh(plate)
    nuts = 0
    for role, solids in build().items():
        placed = []
        for index, solid in enumerate(solids):
            # Hardware uses +X along the shaft and Z across its two flats.
            # Seat its shoulder on the bed face, and the nut on the panel inside.
            offset = -4
            bounds = solid.BoundingBox()
            if role == 'termination' and bounds.ylen > 12 and abs(bounds.xlen-2) < .01:
                offset = 2.4 - bounds.xmin
                nuts += 1
            solid = solid.translate((offset, 0, 0)).rotate((0, 0, 0), (0, 1, 0), -90)
            placed.append(solid)
            reference = scratch/f'{role}-{index}.stl'
            solid.exportStl(str(reference), tolerance=.015)
            mesh = trimesh.load_mesh(reference)
            collision = trimesh.boolean.intersection([carrier, mesh], engine='manifold')
            # Touching faces have zero volume and no defined centre of mass.
            volume = trimesh.triangles.mass_properties(
                collision.triangles, center_mass=(0, 0, 0), skip_inertia=True
            ).volume
            if volume > .001:
                raise ValueError(f'{role} solid {index} intersects the carrier by {volume:g} mm³')
        cq.Compound.makeCompound(placed).exportStl(str(scratch/(role+'.stl')), tolerance=.015)
    if nuts != 1:
        raise ValueError('Expected one 11 mm AF × 2 mm retaining nut in the hardware model')
    sheet = Image.new('RGB', (1600, 900), '#f6f4ef')
    pen = ImageDraw.Draw(sheet)
    import yaml
    from catalogue import mount_label
    detail = yaml.safe_load((part/'working.yaml').read_text(encoding='utf-8'))['oobb_details']
    style = 'solid bottom' if detail.get('bottom_solid') else 'stackable'
    second = ('access', 'Tool access · 11 mm retaining nut')
    if mount_label(detail):
        style += ' · ' + mount_label(detail)
        second = ('underside', 'Underside · ' + mount_label(detail) + ' seats')
    with (scratch/'blender.log').open('w') as log:
        subprocess.run([find_blender(), '--background', '--python-exit-code', '1', '--python', __file__,
                        '--', str(plate), str(scratch), second[0]], stdout=log, stderr=subprocess.STDOUT, check=True)
    pen.text((48, 26), 'DC-022B panel mount · '+style, font=font(45), fill='#243a3b')
    for i, (view, caption) in enumerate([('front', 'Plug face · keyed double-D opening'),
                                         second]):
        with Image.open(scratch/(view+'.png')) as raw:
            pic = raw.crop(raw.getbbox())
            pic.thumbnail((715, 585), Image.Resampling.LANCZOS)
            sheet.paste(pic, (i*800+(800-pic.width)//2, 120+(585-pic.height)//2), pic)
        pen.text((48+i*800, 738), caption, font=font(28), fill='#243a3b')
    pen.line((48, 805, 1552, 805), fill='#bdc7bf', width=2)
    pen.text((48, 831), 'AI-generated CAD illustration. Errors possible.', font=font(22), fill='#4f6160')
    pen.text((1552, 831), 'Teal · printed carrier', anchor='ra', font=font(22), fill='#4f6160')
    publish_image(sheet, part/'panel_mount_assembled.png', optimize=True)


if __name__ == '__main__':
    if '--' in sys.argv:
        plate, scratch, view = sys.argv[sys.argv.index('--')+1:]
        studio_views(Path(plate), Path(scratch), view)
    else:
        from catalogue import electronic_root
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--hardware-root', type=Path, default=electronic_root())
        hardware_root = parser.parse_args().hardware_root
        for record in sorted((ROOT/'parts').glob('*barrel_jack*panel_mount*/working.yaml')):
            publish(record.parent, hardware_root)
