# Electronic plates and connectors

<!-- workshop:start -->
## Recreate the featured design

[Design](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/README.md) · [Part notes](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/README_AI.md) · [Edit inputs](config/part_details/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/working.yaml) · [Resolved record](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/working.yaml) · [Populated record](parts_source/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/working.yaml)

Full ID `oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth`

Input | Value
---|---
`design.part_category` | `wire`
`design.part_type` | `basic`
`design.width` | `3`
`design.height` | `3`
`design.depth` | `4`

Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters.

```python
from pathlib import Path
import subprocess
import shutil

part = Path("parts") / "oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth"
output = Path("build") / "recreate" / part.name
output.mkdir(parents=True, exist_ok=True)
cad = shutil.which("openscad")
if not cad:
    raise FileNotFoundError("OpenSCAD")
files = ['3dpr.scad']
for name in files:
    dst = output / Path(name).with_suffix(".stl")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([cad, "-o", str(dst), str(part / name)], check=True)
    assert dst.stat().st_size > 84, dst
```

To rebuild from the editable definition, run `python action_make_all.py --filter oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth` from the repository root. This updates published files and can also refresh shared indexes.

**Check the result** — Compare retained contacts and the connector key against the assembly record. Check which side the wires leave and preserve the housing clearance. For this 6-position strip, remove pins 1, 2 and 6 from the key side. Keep the empty plastic cells in place.

[Layout SCAD](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/3dpr.scad) · [Layout STL](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/3dpr.stl) · [Printer project](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/working.3mf) · [Plate assignments](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/plates.yaml) · [Assembly PDF](parts/oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth/assembly/assembly_instructions.pdf)

## Rebuild the documentation

Edit the full-ID YAML in `config/part_details/` and preserve its taxonomy.

Edit [working_ai.yaml](working_ai.yaml) for descriptions, links and individual design notes. The [templates](showcase/templates/) control the layout. Install the documentation dependencies with `python -m pip install -r showcase/requirements.txt`.

Each design has its own `parts/<full-id>/README_AI.md`. Run `python working_showcase.py` to refresh the workshop sections and `python working_showcase.py --check` to detect drift. Run `python working_showcase.py --render` to rebuild the [Blender scene](showcase/workshop.blend).
<!-- workshop:end -->

Edit one [design definition](config/part_details/) per taxonomy ID. Keep the catalogue order unique and check header pitch, row count and prepared stock against the guide. Run `python action_make_all.py --slice` for the full build. See the [build instructions](CATALOGUE_BUILD.md).
