"""Deterministic catalogue build, Markdown navigation and validation.

Project geometry remains in working_scad.py. Current parts_source records are the
authoritative catalogue; archives and legacy desktop automation are never scanned.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import quote, unquote

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent / 'components/print_profiles'))
from print_project_readmes import render_part_print_summary

ROOT = Path(__file__).resolve().parent
START = '<!-- oobb-presentation:start -->'
END = '<!-- oobb-presentation:end -->'
NOTICE = 'AI-generated CAD images and instructions. Errors possible.'
ORIGIN = ('This is an entirely AI-generated coding project. The source code is largely unreadable by humans, '
          'but usable generated files are included. It is published so others can use their own AI tools to '
          'understand, modify and regenerate the design.')

def config(root=ROOT):
    return json.loads((root / 'catalogue.json').read_text(encoding='utf-8'))

def electronic_root():
    configured = os.environ.get('OOMP_ELECTRONIC_ROOT')
    if configured:
        return Path(configured).resolve()
    sibling = ROOT.parent/'oomp_electronic_version_5'
    for folder in (sibling, ROOT/'build/hardware-source'):
        if (folder/'kicad_agents/header_oobb_3d.py').is_file():
            return folder
    return sibling

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def records(root=ROOT):
    result = []
    for path in sorted((root / 'parts').glob('*/working.yaml')):
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f'Linked part is not supported: {path}')
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or data.get('id', path.parent.name) != path.parent.name:
            raise ValueError(f'Invalid canonical part metadata: {path}')
        data['id'] = path.parent.name
        result.append((path.parent, data))
    if not result:
        raise ValueError('No active part metadata')
    return result

def relative(target, page):
    return quote(os.path.relpath(target, page.parent).replace('\\', '/'), safe='/.-_')

def safe_text(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')

def segment(value):
    value = str(value).replace('.', 'd')
    if value in ('', '.', '..') or re.search(r'[<>:"/\\|?*\x00-\x1f]', value) or value.endswith(' '):
        raise ValueError(f'Unsafe taxonomy: {value!r}')
    return value

def natural(path):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', path.name)]

def generated(path, body):
    block = START + '\n' + body.rstrip() + '\n' + END + '\n'
    old = path.read_text(encoding='utf-8') if path.exists() else ''
    if START in old or END in old:
        if old.count(START) != 1 or old.count(END) != 1 or old.index(START) > old.index(END):
            raise ValueError(f'Malformed generation markers: {path}')
        return old[:old.index(START)] + block.rstrip('\n') + old[old.index(END)+len(END):]
    return block + ('\n' + old if old else '')

def assembly_record(source):
    path = source / 'assembly.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

def hardware_table(assembly):
    lines = ['Hardware for one connector. Stock and prepared headers are the same items before and after modification.', '',
             '| Hardware | Quantity | State |', '| --- | ---: | --- |']
    for item in assembly['hardware']:
        lines.append(f"| [{item['name']}]({item['url']}) | {item['quantity']} | {item.get('state', 'starting hardware')} |")
    lines += [f"| Wires, sized for the crimp contacts | {assembly['wire_count']} | Cut to suit |", '']
    reference = assembly.get('header_reference')
    if reference:
        lines += [f"Header stock: [HOAUC {reference['mpn']} / LCSC {reference['lcsc']}]({reference['product_url']}) — a 40-position strip to cut to length. [Manufacturer drawing]({reference['datasheet_url']}).", '']
    return lines

def assembly_steps(assembly, source, destination):
    lines = []
    for number, step in enumerate(assembly['steps'], 1):
        view = assembly['step_views'][number-1]
        image = source / assembly['images'][view]
        thumb = image.with_name(image.stem + '_thumb.png')
        lines += [f'{number}. {step}', '',
                  f'[![AI-generated assembly stage {number}]({relative(thumb, destination)})]({relative(image, destination)})', '']
    lines += [assembly['note'], '']
    return lines

def connector_name(detail):
    if detail.get('wire_style') == 'triple_pin_header':
        return f"Triple header · {detail['multiple']} rows"
    return {'i2c': 'I²C', 'motor_stepper': 'Stepper motor'}.get(detail['wire_type'], detail['wire_type'].capitalize()) + ' wire holder'

def guide_links(source, cfg):
    directory = f"{cfg['pages_url']}/parts/{source.name}/assembly"
    return f'[Browser guide]({directory}/assembly_instructions.html)', f'[PDF]({directory}/assembly_instructions.pdf)'

def mount_label(detail):
    return {'countersunk_style': 'M3 countersunk', 'nut_style': 'M3 captive nut'}.get(detail.get('mounting_style'), '')

def part_title(part):
    detail = part.get('oobb_details') or {}
    kind = detail.get('oobb_name')
    if kind == 'wire':
        return connector_name(detail)
    if kind == 'spacer':
        name = detail['spacer_type'].capitalize() + ' spacer'
        style = detail.get('spacer_style', '')
    elif kind == 'wire_barrel_jack':
        name = '2.1 mm barrel-jack plate'
        style = detail.get('wire_style', '')
        if detail.get('bottom_solid'):
            style += ' · solid bottom'
        if mount_label(detail):
            style += ' · ' + mount_label(detail)
    else:
        return part.get('name_proper') or part['id'].replace('_', ' ').title()
    suffix = ' · ' + style.replace('_', ' ') if style else ''
    return f"{name} · {detail['width']} × {detail['height']} OOBB · {detail['depth']:g} mm{suffix}"

def plate_contents(rows, parts):
    details = [parts[row['part_id']]['oobb_details'] for row in rows]
    groups = []
    singles = sum(d['oobb_name'] == 'wire' and not d.get('multiple') for d in details)
    if singles:
        groups.append(f'{singles} single-row connector' + ('s' if singles > 1 else ''))
    stacks = sorted(d['multiple'] for d in details if d.get('wire_style') == 'triple_pin_header')
    if stacks:
        groups.append('triple headers (' + ', '.join(map(str, stacks)) + ' rows)')
    jacks = dict.fromkeys(d['wire_style'].replace('_', ' ') for d in details if d['oobb_name'] == 'wire_barrel_jack')
    if jacks:
        groups.append(' and '.join(jacks) + ' barrel-jack mounts')
    spacers = dict.fromkeys(d['spacer_type'] for d in details if d['oobb_name'] == 'spacer')
    if spacers:
        groups.append(', '.join(spacers) + ' spacers')
    return ' · '.join(groups)

def page(part, source, destination, cfg, print_profile=None):
    root = source.parent.parent
    detail = part.get('oobb_details') or {}
    purchased = not detail
    assembly = assembly_record(source)
    title = part_title(part)
    summary = assembly.get('description') or cfg['summary']
    parts_note, fitting = cfg['parts'], cfg['assembly']
    if detail.get('wire_style') == 'panel_mount' and detail.get('oobb_name') == 'wire_barrel_jack':
        hardware = 'https://github.com/oomlout/oomp_electronic_version_5/tree/main/parts/' + part['hardware_id']
        drawing = hardware.replace('/tree/', '/blob/') + '/data/datasheet.pdf'
        summary = 'A one-piece OOBB carrier for the Switch Electronics DC-022B socket, with 7 mm plan corners. The plug face prints flat on the bed. '
        if detail.get('bottom_solid'):
            summary += 'The 1.5 mm solid floor has a 1.5 mm radius around its outside lower rim. The square upper rim leaves access to the retaining nut and solder lugs.'
        else:
            summary += 'Both mating rims have square edges for stacking. The two open faces give access to the retaining nut and solder lugs.'
        if detail.get('mounting_style') == 'countersunk_style':
            summary += ' Six M3 countersinks on the underside let flat-head screws sit flush.'
        elif detail.get('mounting_style') == 'nut_style':
            summary += ' Six hexagonal pockets on the underside hold M3 nuts against rotation.'
        parts_note = f'One printed carrier and one [DC-022B 2.1 × 5.5 mm jack with its supplied M8 × 1 nut]({hardware}). The 11 mm across-flats nut is 2 mm thick. [Supplier drawing]({drawing}).'
        fitting = ('1. Print in the supplied STL orientation, with the double-D opening against the bed. The access window has straight sides followed by a 45° taper. The round M6 and M3 clearance holes print horizontally.\n'
                   '2. Insert the jack from the plug face. The opening is Ø8.4 mm with 7.2 mm across flats, allowing 0.2 mm per side around the nominal shaft. The 2.4 mm panel is below the 4 mm maximum in the hardware specification.\n'
                   '3. Start the nut from the open side, then tighten it with a slim 11 mm spanner. The tool pocket is 20 mm wide. In the OOMP model the threaded section extends 0.6 mm past the seated nut. Fit the nut before wiring the lugs.\n'
                   '4. Route the leads through an open face and solder them to the lugs. The rear wall is closed. Check the pinout on your actual jack.\n\n'
                   'The production STL sliced in Bambu Studio at 0.20 mm layer height with supports disabled. The nominal hardware model clears the carrier. Physical fit has not been tested.')
        if detail.get('mounting_style') == 'countersunk_style':
            parts_note += ' For mounting, fit M3 countersunk screws from the underside at the required positions.'
        elif detail.get('mounting_style') == 'nut_style':
            parts_note += ' Seat an M3 hex nut in each underside pocket you plan to use. Insert the mating M3 screws from the open side.'
    elif detail.get('oobb_name') == 'wire_barrel_jack':
        half = detail['depth'] / 2
        summary = f"A two-piece inline mount for a 2.1 mm barrel jack. The two {half:g} mm halves print side by side and stack to {detail['depth']:g} mm."
        parts_note = 'One print contains the lower and upper halves. Supply the barrel jack separately.'
        fitting = 'Align the two half-round channels around the jack and line up the mounting holes. Check the fit against your jack before fastening the stack.'
    elif detail.get('oobb_name') == 'spacer':
        summary = f"A {detail['depth']:g} mm spacer for stacking OOBB electronic plates on a {detail['width']} × {detail['height']} footprint."
        parts_note = 'One printable spacer plate.'
        opening = {
            'big': 'Use the larger rectangular window to clear the connector body.',
            'little': 'Check the smaller square opening clears the header and leads.',
            'hole': 'Centre the cable or component over the single M10 opening.',
            'solid': 'Use the solid plate where the stack needs a closed face.'
        }[detail['spacer_type']]
        mounting = {
            'nut_style': 'Seat the nuts in their hexagonal pockets before stacking.',
            'countersunk_style': 'Face the countersinks toward the screw heads.',
            '': 'Align the through holes with the adjoining plates.'
        }[detail.get('spacer_style','')]
        fitting = f'1. {opening}\n2. {mounting}\n3. Check clearance around the electronics and leads before tightening the stack.'
    lines = [f'# {safe_text(title)}', '', '## Summary', '',
             ('Purchased hardware referenced by this project.' if purchased else summary), '',
             NOTICE, '', ORIGIN, '']
    example = cfg.get('example_images', {}) if part['id'] == cfg.get('example_id') else {}
    if assembly:
        example = assembly['images']
    if detail.get('wire_style') == 'panel_mount':
        example = {'assembled': 'panel_mount_assembled.png'}
    preview = source / example.get('assembled', '3dpr_presentation.png')
    if not preview.is_file():
        preview = source / '3dpr_presentation.png'
    if preview.exists():
        lines += [f'[![CAD preview of {safe_text(title)}]({relative(preview, destination)})]({relative(source, destination)}/)', '']
    if (source / '3dpr.stl').exists():
        lines += [f'[Printable STL]({relative(source / "3dpr.stl", destination)})', '']
    if print_profile:
        file, plate = print_profile
        lines += [f'[P1S print profile · plate {plate}]({relative(file, destination)})', '']
    if detail.get('wire_style') == 'panel_mount' and (source/'3dpr_presentation.png').exists():
        lines += [f'[Print orientation and measured envelope]({relative(source/"3dpr_presentation.png", destination)})', '']
    lines += ['## Details', '', f"**Full OOMP ID:** `{part['id']}`", '',
              f'[Part folder]({relative(source, destination)}/) · [OOBB navigation]({relative(root / "navigation_oobb", destination)}/)', '',
              '| Field | Value |', '| --- | --- |']
    for key, value in detail.items():
        if not isinstance(value, (dict, list)) and key not in ('run_scad', 'run_solidcraft'):
            lines.append(f'| {safe_text(key.replace("_", " ").title())} | {safe_text(value)} |')
    taxonomy = [part.get(f'taxonomy_{i}') for i in range(1, 16) if part.get(f'taxonomy_{i}')]
    lines.append('| Taxonomy | ' + safe_text(' / '.join(map(str, taxonomy))) + ' |')
    metadata = yaml.safe_dump(part, sort_keys=False, allow_unicode=True).rstrip()
    fence = '`' * max(3, max((len(m[0])+1 for m in re.finditer(r'`+', metadata)), default=3))
    lines += ['', '<details>', '<summary>Full part details: all working.yaml fields</summary>', '', fence+'yaml', metadata, fence, '', '</details>', '',
              '## Parts', '', ('Purchased hardware; no printable mesh is generated for this record.' if purchased else parts_note), '',
              '## Assembly', '', ('Use the hardware specification above when sourcing this item.' if purchased else fitting), '']
    if assembly:
        split = lines.index('## Parts')
        lines = lines[:split] + [f'![AI-generated bare print]({relative(source / assembly["images"]["plate"], destination)})', '',
                                '## Parts', '', f'![AI-generated exploded connector]({relative(source / assembly["images"]["exploded"], destination)})', '',
                                *hardware_table(assembly), '## Assembly', '', ' · '.join((*guide_links(source, cfg),
                                f'[Download offline HTML](https://github.com/oomlout/oomlout_oobb_electronic_version_5/raw/refs/heads/main/parts/{source.name}/assembly/assembly_instructions.html)')), '',
                                *assembly_steps(assembly, source, destination)]
    book = source/'assembly'
    if (book/'assembly_manifest.json').is_file():
        data = json.loads((book/'assembly_manifest.json').read_text(encoding='utf-8'))
        index = lines.index('## Assembly')
        viewer, pdf = guide_links(source, cfg)
        if (source/'pieces.json').is_file():
            links = ['### Individual printed pieces', '', 'The P numbers match the parts sheet and the steps below.', '']
            for row in json.loads((source/'pieces.json').read_bytes()):
                leaf = source / row['folder']
                links.append(f'- P{row["index"]} [{row["name"]}]({relative(leaf, destination)}/) · [STL]({relative(leaf/"3dpr.stl", destination)})')
            lines[index:index] = links + ['']
            index = lines.index('## Assembly')
        lines = lines[:index] + ['## Assembly', '', ' · '.join((viewer, pdf,
            f'[Parts CSV]({relative(book/"parts.csv", destination)})',
            f'[Download offline HTML]({relative(book/"assembly_instructions.html", destination)})')), '']
        if not assembly:
            lines += [fitting, '']
        lines += ['### Illustrated steps', '']
        for number, step in enumerate(data['steps'], 1):
            image = book/'cards'/f'step_{number:02d}.png'
            thumb = book/'thumbnails'/f'step_{number:02d}.png'
            lines += [f"{number}. {step['action']}", '',
                      f"   [![Assembly step {number}]({relative(thumb, destination)})]({relative(image, destination)})", '']
        if assembly:
            lines += [assembly['note'], '']
    if not purchased:
        print_summary = render_part_print_summary(source, destination.parent, root)
        if print_summary:
            index = lines.index('## Assembly')
            lines[index:index] = ['', print_summary, '']
    if (root/'PROJECT_GUIDE.md').exists():
        lines += [f'[Project guide and existing assembly notes]({relative(root / "PROJECT_GUIDE.md", destination)})', '']
    return '\n'.join(lines)

def navigation(root=ROOT):
    root = Path(root).resolve(); cfg = config(root); nav = root/'navigation_oobb'
    if nav.is_symlink() or (hasattr(nav,'is_junction') and nav.is_junction()):
        raise ValueError('Navigation must be an ordinary directory')
    if nav.exists():
        for p in nav.rglob('*'):
            if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()):raise ValueError(f'Linked navigation: {p}')
            if p.is_file() and p.name not in ('README.md','oomp_id.txt','3dpr.stl'):
                raise ValueError('Unknown navigation file: '+str(p))
    leaves={}; dirs={Path('.')}; pages={}; meshes={}
    active=records(root)
    index = root/'output/main/plates.yaml'
    inventory = yaml.safe_load(index.read_text(encoding='utf-8')) if index.is_file() else {}
    profiles = {row['part_id']: (index.parent/volume['file'], row['plate'])
                for volume in inventory.get('files', []) for row in volume['plates']}
    taxonomy_paths={part['id']:Path(*[segment(part[f'taxonomy_{i}']) for i in range(1,16) if part.get(f'taxonomy_{i}') not in (None,'','default')]) for _,part in active}
    prefix_ids={identity for identity,path in taxonomy_paths.items() if any(path != other and path in other.parents for other in taxonomy_paths.values())}
    for source, part in active:
        pieces = [segment(part[f'taxonomy_{i}']) for i in range(1,16) if part.get(f'taxonomy_{i}') not in (None,'','default')]
        # Full IDs live in the two leaf files; repeating them in deep directory
        # names exceeded Windows path limits in bearing/electronics catalogues.
        leaf=Path(*pieces) if pieces else Path(part['id'])
        if part['id'] in prefix_ids:leaf=leaf/'_part'
        if leaf in leaves:raise ValueError('Duplicate navigation identity')
        leaves[leaf]=(source,part); dirs.add(leaf); dirs.update(leaf.parents)
        target=nav/leaf/'README.md'
        profile = (source/'working.3mf', 1) if (source/'working.3mf').is_file() else profiles.get(part['id'])
        pages[target]=generated(target,page(part,source,target,cfg,profile))
        pages[nav/leaf/'oomp_id.txt']=part['id']+'\n'
        if part.get('oobb_details') and (source/'3dpr.stl').is_file():
            meshes[nav/leaf/'3dpr.stl'] = source/'3dpr.stl'
        canonical=source/'README.md';pages[canonical]=generated(canonical,page(part,source,canonical,cfg,profile))
    if any(a != b and a in b.parents for a in leaves for b in leaves):
        raise ValueError('A part taxonomy cannot also be a category')
    relocated_meshes = set()
    for mesh in nav.rglob('3dpr.stl'):
        if mesh in meshes:
            continue
        # A new variant can turn an existing leaf into a category. Its former
        # part and STL then live in the category's generated _part leaf.
        owner = mesh.with_name('oomp_id.txt')
        new_mesh = mesh.parent/'_part'/mesh.name
        if new_mesh in meshes and owner.is_file() and owner.read_text().strip() == meshes[new_mesh].parent.name:
            relocated_meshes.add(mesh)
        else:
            raise ValueError(f'Unrecognised navigation STL: {mesh}')
    def collapse(child):
        while child not in leaves:
            children=[p for p in dirs if p!=Path('.') and p.parent==child]
            if len(children)!=1:break
            child=children[0]
        return leaves[child][0] if child in leaves else nav/child
    for d in sorted(dirs,key=str):
        if d in leaves:continue
        dest=nav/d/'README.md'
        lines=['# '+('OOBB navigation' if d==Path('.') else d.name.replace('_',' ')), '',f'[Canonical parts]({relative(root/"parts",dest)}/)', '']
        if d!=Path('.'):lines+=['[Parent category](../)', '']
        for child in sorted((p for p in dirs if p!=Path('.') and p.parent==d),key=natural):
            lines.append(f'- [{safe_text(child.name)}]({relative(collapse(child),dest)}/)')
        pages[dest]=generated(dest,'\n'.join(lines))
    dest=root/'README.md';discovery=collapse(Path('.'))
    hero = []
    for source, part in sorted(active, key=lambda item: item[1]['id'] != cfg.get('example_id')):
        assembly = assembly_record(source)
        main_image = source / assembly.get('images', {}).get('assembled', '3dpr_presentation.png')
        if main_image.is_file():
            hero = [f'[![Assembled {part_title(part)} CAD render]({relative(main_image, dest)})]({relative(source, dest)}/)', '']
            break
    guided = sorted(((source, part, assembly_record(source)) for source, part in active if (source/'assembly/assembly_manifest.json').is_file()),
                    key=lambda a: (a[1]['id'] != cfg.get('example_id'), a[1]['oobb_details'].get('multiple', 0), a[1]['id']))
    versions = []
    if guided:
        versions = ['## Versions', '', '| CAD view | Design | Part folder | Hosted guide | PDF |', '| --- | --- | --- | --- | --- |']
        for source, part, assembly in guided:
            name = part_title(part); folder = relative(source, dest) + '/'
            thumbnail = relative(source/'assembly/thumbnail.png', dest)
            viewer, pdf = guide_links(source, cfg)
            versions.append(f'| [![{name}]({thumbnail})]({folder}) | {safe_text(name)} | [Files]({folder}) | {viewer} | {pdf} |')
        versions.append('')
    lines=['# '+cfg['title'],'','## Summary','',cfg.get('overview', cfg['summary']),'',*cfg.get('credits', []),'',ORIGIN,'',NOTICE,'',*hero,*versions,'## Details','',
           f'This catalogue contains **{len(leaves)} records**. [Browse OOBB navigation]({relative(discovery,dest)}/).','',
           '[Build and maintenance guide](CATALOGUE_BUILD.md)','']
    if inventory:
        lines += ['## 3D Print', '', '[Combined print projects](output/main/) · [Plate details](output/main/plates.yaml). Each design also has its own printer files in `parts/<part-id>/`.', '',
                  'Open a P1S print profile and select the named plate for your design. '
                  'Each plate contains the printed pieces for one assembly.', '',
                  '| Catalogue plates | Designs | Print profile |', '| --- | --- | --- |']
        by_id = {part['id']: part for _, part in active}
        for volume in inventory['files']:
            rows = volume['plates']
            span = f"{rows[0]['catalogue_plate']}–{rows[-1]['catalogue_plate']}"
            lines.append(f"| {span} | {plate_contents(rows, by_id)} | [{volume['file']}]({relative(index.parent/volume['file'], dest)}) |")
        lines += ['', f'[Plate index and print settings]({relative(index, dest)})', '']
        mini = root/'output/plate_collection_1/working_mini.3mf'
        if mini.is_file():
            lines += [f'[A1 mini collection]({relative(mini, dest)}) · Six basic holders, one power holder and two spacers on one plate.', '']
    lines += ['## Parts', '']
    if guided:
        lines += ['[Spacer plates](navigation_oobb/oobb/part/electronic/spacer/)', '', '### Barrel-jack mounts', '',
                  '| Style | Mount and fitting notes |', '| --- | --- |']
        for folder, part in active:
            details = part.get('oobb_details') or {}
            if details.get('oobb_name') == 'wire_barrel_jack':
                style = details['wire_style'].replace('_', ' ') + (' · solid bottom' if details.get('bottom_solid') else '')
                if mount_label(details):
                    style += ' · ' + mount_label(details)
                description = ('A solid lower half closes the underside of the inline mount.' if details.get('bottom_solid')
                               else 'Two 6 mm halves stack around the inline jack.')
                if details['wire_style'] == 'panel_mount':
                    description = ('DC-022B carrier with a 1.5 mm floor and rounded lower rim.' if details.get('bottom_solid')
                                   else 'Open DC-022B carrier with square mating edges for stacking.')
                    if mount_label(details):
                        description = ('Six underside seats for M3 countersunk screws.' if details['mounting_style'] == 'countersunk_style'
                                       else 'Six underside pockets for captive M3 hex nuts.')
                lines.append(f'| [{style[:1].upper() + style[1:]}]({relative(folder, dest)}/) | {description} |')
        lines += ['', '### Keyed wire connectors', '',
                  'Feed the leads through the rear opening, crimp the sockets and insert them into the housings. '
                  'Seat each housing on the prepared long header. Its empty plastic cells locate it in the plate. '
                  'The stacked versions use three vertical strips and a printed top retainer.', '',
                  'Physical connector fit has not been tested.', '']
    else:
        lines += [cfg['parts']]
    lines += ['', '## Assembly', '']
    if (root/'PROJECT_GUIDE.md').exists():
        lines += ['[Project guide and existing assembly notes](PROJECT_GUIDE.md)', '']
    if guided:
        lines += ['Choose a design for its hardware quantities and fitting sequence.', '',
                  '| CAD view | Design | Contacts | Illustrated steps | Hosted guide | PDF |',
                  '| --- | --- | ---: | --- | --- | --- |']
        for folder, part, assembly in guided:
            name = part_title(part)
            readme = relative(folder, dest) + '/'
            thumb = relative(folder/'assembly/thumbnail.png', dest)
            viewer, pdf = guide_links(folder, cfg)
            count = assembly.get('wire_count', '—')
            lines.append(f'| [<img src="{thumb}" width="144" alt="{name}">]({readme}) | [{name}]({readme}) | {count} | [Assembly]({readme}#assembly) | {viewer} | {pdf} |')
    else:
        lines += [cfg['assembly'], '']
    if guided:
        lines[lines.index("## Summary"):lines.index("## Summary")] = [
            "[Illustrated guides](#versions) · [Print projects](output/main/) · [All designs](navigation_oobb/)", ""]
        pages[root/"README_AI.md"] = (
            "# Electronic plates and connectors\n\nEdit one [design definition](config/part_details/) per taxonomy ID. "
            "Keep the catalogue order unique and check header pitch, row count and prepared stock against the guide. "
            "Run `python action_make_all.py --slice` for the full build. See the [build instructions](CATALOGUE_BUILD.md).\n")
        for folder, part in active:
            ident = part["id"]
            detail = part["oobb_details"]
            note = "Use the opening type and fastening style to choose a spacer."
            if detail.get("oobb_name") == "wire":
                note = "Prepared header sections use the original stock. Count each strip once."
                if detail.get("multiple"):
                    note += f' The {detail["multiple"]} rows use three vertical strips and {detail["multiple"]*3} contacts. The top retainer prints on the same plate.'
            elif detail.get("oobb_name") == "wire_barrel_jack":
                note = ("The DC-022B retaining nut comes with the jack. Preserve access to the lugs."
                        if detail.get("wire_style") == "panel_mount" else "Supply a compatible jack separately and check both channel halves.")
            pages[folder/"README_AI.md"] = (
                f"# {part_title(part)}\n\n[Definition](../../config/part_details/{ident}/working.yaml) · [Record](working.yaml) · [Plate](plates.yaml) · [Instructions](README.md)\n\n"
                + note + " Check physical fit separately. See the [rebuild workflow](../../README_AI.md).\n")
    pages[dest]=generated(dest,'\n'.join(lines))
    # Compute and validate every page before replacing anything.
    for p,content in pages.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(content,encoding='utf-8')
        for attempt in range(20):
            try:
                os.replace(tmp,p)
                break
            except PermissionError:
                if attempt==19:raise
                time.sleep(0.1)
    if nav.exists():
        for p in nav.rglob('*'):
            if p.is_file() and p not in pages and p not in meshes:
                old='' if p in relocated_meshes else p.read_text(encoding='utf-8')
                if p.name=='README.md' and (START not in old or old.split(START)[0].strip() or old.split(END)[-1].strip()):
                    raise ValueError(f'Preserve manual notes before retiring navigation: {p}')
                p.unlink()
        for p in sorted((x for x in nav.rglob('*') if x.is_dir()),key=lambda x:len(x.parts),reverse=True):
            if not any(p.iterdir()):p.rmdir()
    for target, original in meshes.items():
        if not target.exists() or sha(target) != sha(original):
            temporary = target.with_suffix('.stl.tmp')
            shutil.copyfile(original, temporary)
            os.replace(temporary, target)
    return {'records':len(leaves),'navigation_files':sum(p.is_file() for p in nav.rglob('*'))}

def sources(root=ROOT, part_filter=''):
    result=[]
    for source,part in records(root):
        if part_filter not in part['id'] or not part.get('oobb_details'):continue
        preferred=config(root).get('native_primary',False)
        main=source/('3dpr_solidcraft.stl' if preferred else '3dpr.stl')
        if not main.exists():raise ValueError(f'Missing production mesh: {main}')
        result.append((source,part,'3dpr',main))
        nominal=source/('true_solidcraft.stl' if preferred else 'true.stl')
        if nominal.exists():result.append((source,part,'true',nominal))
    return result

def sync_sources(root=ROOT, part_filter=''):
    # Merge deterministic metadata directly, without launching queued GUI jobs.
    paths=sorted((root/'parts_source').glob('*/working.yaml'))
    if not paths:raise ValueError('Missing parts_source catalogue')
    for p in paths:
        if part_filter not in p.parent.name:continue
        data=yaml.safe_load(p.read_text(encoding='utf-8'))
        if not isinstance(data,dict):raise ValueError(f'Invalid source: {p}')
        if data.get('id',p.parent.name)!=p.parent.name:raise ValueError(f'Source ID mismatch: {p}')
        target=root/'parts'/p.parent.name/'working.yaml';target.parent.mkdir(parents=True,exist_ok=True)
        existing=yaml.safe_load(target.read_text(encoding='utf-8')) if target.exists() else {}
        existing.update(data);existing['id']=p.parent.name
        existing.setdefault('name_proper',p.parent.name.replace('_',' ').title())
        target.write_text(yaml.safe_dump(existing,sort_keys=False,allow_unicode=True),encoding='utf-8')

def openscad():
    exe=os.environ.get('OPENSCAD_EXE') or shutil.which('openscad.com') or shutil.which('openscad')
    if not exe:raise FileNotFoundError('Set OPENSCAD_EXE or add OpenSCAD to PATH')
    return exe

def print_previews(executable, scad):
    from PIL import Image
    detail = yaml.safe_load((scad.parent/'working.yaml').read_text(encoding='utf-8'))['oobb_details']
    stacked = detail.get('wire_style') == 'triple_pin_header'
    normal = scad.with_suffix('.png')
    bottom = scad.with_name(scad.stem+'_bottom.png')
    views = [(normal, (1000, 800) if stacked else (512, 512))]
    if stacked and detail['multiple'] == 3:
        views.append((bottom, (800, 800)))
    for target, size in views:
        camera = ['--camera=0,0,0,180,0,0,100'] if target == bottom else []
        temporary = target.with_suffix('.building.png')
        subprocess.run([executable, '--hardwarnings', '--render', *camera, '--autocenter', '--viewall',
                        '--projection=o', f'--imgsize={size[0]},{size[1]}', '-o', str(temporary), str(scad)],
                       check=True, capture_output=True)
        with Image.open(temporary) as image:
            image.verify()
        os.replace(temporary, target)

def run_printer_projects(part_filter='', slice_profiles=False):
    command = [sys.executable, '-B', str(ROOT/'working_3mf.py')]
    if part_filter:
        command += ['--filter', part_filter]
    if slice_profiles:
        command.append('--slice')
    subprocess.run(command, cwd=ROOT, check=True)


def build(part_filter='', workers=2, native=False, legacy_actions=False, populate=None):
    root=ROOT
    os.chdir(root)
    if populate or (populate is None and not part_filter):
        import working_populate
        working_populate.main(filter=part_filter)
    import working_oomp
    working_oomp.main(catalogue_only=True, root=root, filter=part_filter)
    import working_scad
    modes=config(root).get('modes',['3dpr'])
    working_scad.main(filter=part_filter,typ='fast',save_type='none',navigation=False,overwrite=True,modes=modes,oomp_run=False,generate_stl=False)
    if native or config(root).get('native_primary'):
        import working_solidcraft
        context={'part_filter':part_filter,'modes':['3dpr','true'],'export_stl':True,'export_extras':True,'verify_solidcraft':False}
        if config(root).get('native_recipe'):context['recipe_source']=config(root)['native_recipe']
        working_solidcraft.main(solidcraft_context=context)
    exe=openscad();jobs=[]
    for source,part in records(root):
        if part_filter not in part['id'] or not part.get('oobb_details'):continue
        if config(root).get('native_primary'):continue
        for mode in modes:
            scad=source/(mode+'.scad')
            if not scad.exists():raise ValueError(f'CAD generation failed to produce {scad}')
            jobs.append(scad)
    logs=root/'build/catalogue';logs.mkdir(parents=True,exist_ok=True)
    def export(scad):
        output=scad.with_suffix('.stl');temporary=scad.with_name(scad.stem+'.building.stl')
        log=logs/(scad.parent.name+'_'+scad.stem+'.log')
        with log.open('w',encoding='utf-8') as stream:
            result=subprocess.run([exe,'--hardwarnings','--export-format','binstl','-o',str(temporary),str(scad)],stdout=stream,stderr=subprocess.STDOUT)
        diagnostics=log.read_text(encoding='utf-8',errors='replace')
        if result.returncode or 'ERROR:' in diagnostics or 'WARNING:' in diagnostics or not temporary.exists() or temporary.stat().st_size<84:
            raise RuntimeError(f'OpenSCAD export failed: {scad}; see {log}')
        from render_parts import dimensions
        dimensions(temporary)
        os.replace(temporary,output)
        print_previews(exe, scad)
        print('Exported '+str(output.relative_to(root)),flush=True)
    with ThreadPoolExecutor(max_workers=max(1,min(workers,4))) as pool:list(pool.map(export,jobs))
    if legacy_actions:
        import working_action
        working_action.main(filter=part_filter)
    render_catalogue(part_filter, workers)
    if not part_filter:
        import working_project_summary
        working_project_summary.main()
    run_printer_projects(part_filter)
    navigation(root)
    if not part_filter:
        import validate_wire_catalogue
        validate_wire_catalogue.main()
        working_project_summary.verify_profiles()
    return verify(root)

def render_catalogue(part_filter, workers):
    import working_pieces
    working_pieces.main(filter=part_filter)
    import render_parts
    render_parts.main(part_filter=part_filter, workers=min(workers, 2))
    if any(part_filter in part['id'] and (part.get('oobb_details') or {}).get('oobb_name') == 'wire'
           for _, part in records()):
        import render_wire_catalogue
        render_wire_catalogue.main(part_filter=part_filter, include_headers=False)
    from render_panel_mount import publish
    hardware_root = electronic_root()
    for folder, part in records():
        if part_filter in part['id'] and part.get('oobb_details', {}).get('wire_style') == 'panel_mount':
            publish(folder, hardware_root)
    import barrel_booklet
    barrel_booklet.main(filter=part_filter)

def verify(root=ROOT):
    root=Path(root).resolve();parts=records(root);expected={p['id'] for _,p in parts}
    txt=list((root/'navigation_oobb').rglob('oomp_id.txt'))
    if len(txt)!=len(expected) or {p.read_text().strip() for p in txt}!=expected:raise ValueError('Navigation coverage mismatch')
    meshes = {}
    for leaf in txt:
        original = root/'parts'/leaf.read_text().strip()/'3dpr.stl'
        if original.exists():
            meshes[leaf.with_name('3dpr.stl')] = original
    for p in (root/'navigation_oobb').rglob('*'):
        if p.is_file() and p.name not in ('README.md','oomp_id.txt') and p not in meshes:
            raise ValueError(f'Unexpected navigation asset: {p}')
    for target, original in meshes.items():
        if not target.is_file() or sha(original) != sha(target):
            raise ValueError(f'Navigation STL mismatch: {target}')
    manifest=json.loads((root/'presentation/catalogue.json').read_text())
    rendered={r['id'] for r in manifest['renders'] if r['variant']=='3dpr'}
    printable={p['id'] for _,p in parts if p.get('oobb_details')}
    if rendered!=printable:raise ValueError(f'Render coverage mismatch: {printable-rendered}, {rendered-printable}')
    from render_parts import valid_png
    for source, part in parts:
        if (part.get('oobb_details') or {}).get('wire_style') == 'panel_mount':
            if not valid_png(source/'panel_mount_assembled.png', (1600, 900)):
                raise ValueError(f'Missing or damaged installed-jack view: {source}')
    for r in manifest['renders']:
        for pathkey,hashkey in [('source','source_sha256'),('image','image_sha256')]:
            if sha(root/r[pathkey])!=r[hashkey]:raise ValueError('Stale artifact: '+r[pathkey])
        if not valid_png(root/r['image'],(1600,1000)):raise ValueError('Invalid PNG')
    pages=[root/'README.md',*(s/'README.md' for s,_ in parts),*(root/'navigation_oobb').rglob('README.md')]
    pages.extend((root/"parts").glob("*/part_*/README.md"))
    pages.extend((root/"parts").glob("*/README_AI.md"))
    if (root/"README_AI.md").exists():
        pages.append(root/"README_AI.md")
    links=0
    for p in pages:
        content=p.read_text(encoding='utf-8')
        block=content.split(START,1)[-1].split(END,1)[0]
        # YAML metadata can contain arbitrary Markdown-like strings; it is not navigation.
        block=re.sub(r'^`{3,}yaml\n.*?^`{3,}$','',block,flags=re.S|re.M)
        destinations = re.findall(r'\]\(([^)]+)\)', block) + re.findall(r'<img\s+src="([^"]+)"', block)
        for destination in destinations:
            url=unquote(destination).split('#',1)[0]
            if not url or '://' in url:continue
            target=(p.parent/url).resolve()
            if not target.is_relative_to(root) or not target.exists():raise ValueError(f'Broken link: {p}: {url}')
            links+=1
    result={'records':len(parts),'printable_parts':len(printable),'render_sheets':len(manifest['renders']),'navigation_files':sum(p.is_file() for p in (root/'navigation_oobb').rglob('*')),'checked_links':links}
    (root/'presentation/validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)
    return result

def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['build','docs','render','verify','prints','slice'],nargs='?',default='build')
    parser.add_argument('--filter',default='')
    parser.add_argument('--workers',type=int,default=2,choices=[1,2,3,4])
    parser.add_argument('--native',action='store_true')
    parser.add_argument('--legacy-actions',action='store_true')
    parser.add_argument('--slice',action='store_true',help='Slice all print profiles after a complete build')
    parser.add_argument('--populate',action='store_true',default=None,help='Also populate source definitions during a filtered build')
    a=parser.parse_args()
    if a.slice and a.command != 'build':
        parser.error('--slice applies to build; use the slice command otherwise')
    if a.command=='build':
        build(a.filter,a.workers,a.native,a.legacy_actions,a.populate)
        if a.slice:
            run_printer_projects(a.filter, slice_profiles=True)
            if not a.filter:
                import working_project_summary
                working_project_summary.slice_profiles()
    elif a.command=='prints':
        if not a.filter:
            import working_project_summary
            working_project_summary.main()
        run_printer_projects(a.filter)
        navigation()
        verify()
    elif a.command=='slice':
        run_printer_projects(a.filter, slice_profiles=True)
        if not a.filter:
            import working_project_summary
            working_project_summary.slice_profiles()
    elif a.command=='docs':navigation()
    elif a.command=='verify':
        verify()
        import working_project_summary
        working_project_summary.verify_profiles()
    else:
        render_catalogue(a.filter, a.workers)
        navigation()
        verify()

if __name__=='__main__':cli()
