# 2.1 mm barrel-jack plate · 3 × 3 OOBB · 12 mm · inline · solid bottom

<!-- workshop:start -->
## Recreate this design

[Design](README.md) · [Edit inputs](../../config/part_details/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid/working.yaml) · [Resolved record](working.yaml) · [Populated record](../../parts_source/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid/working.yaml) · [Project workflow](../../README_AI.md)

Full ID `oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid`

Input | Value
---|---
`design.part_category` | `wire`
`design.part_type` | `power`
`design.part_style` | `inline`
`design.bottom_solid` | `True`
`design.oobb_name` | `wire_barrel_jack`
`design.width` | `3`
`design.height` | `3`
`design.depth` | `12`

Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters.

```python
from pathlib import Path
import subprocess
import shutil

part = Path("parts") / "oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid"
output = Path("build") / "recreate" / part.name
output.mkdir(parents=True, exist_ok=True)
cad = shutil.which("openscad")
if not cad:
    raise FileNotFoundError("OpenSCAD")
files = ['3dpr.scad', 'part_1/3dpr.scad', 'part_2/3dpr.scad']
for name in files:
    dst = output / Path(name).with_suffix(".stl")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([cad, "-o", str(dst), str(part / name)], check=True)
    assert dst.stat().st_size > 84, dst
```

To rebuild from the editable definition, run `python action_make_all.py --filter oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid` from the repository root. This updates published files and can also refresh shared indexes.

**Check the result** — Compare retained contacts and the connector key against the assembly record. Check which side the wires leave and preserve the housing clearance.

[Layout SCAD](3dpr.scad) · [Layout STL](3dpr.stl) · [Printer project](working.3mf) · [Plate assignments](plates.yaml) · [Assembly PDF](assembly/assembly_instructions.pdf) · [First of 2 indexed pieces](part_1/)
<!-- workshop:end -->

[Definition](../../config/part_details/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_12_depth_inline_bottom_solid/working.yaml) · [Record](working.yaml) · [Plate](plates.yaml) · [Instructions](README.md)

Supply a compatible jack separately and check both channel halves. Check physical fit separately. See the [rebuild workflow](../../README_AI.md).
