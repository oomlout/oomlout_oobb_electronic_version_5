# Triple header · 10 rows

<!-- workshop:start -->
## Recreate this design

[Design](README.md) · [Edit inputs](../../config/part_details/oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple/working.yaml) · [Resolved record](working.yaml) · [Populated record](../../parts_source/oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple/working.yaml) · [Project workflow](../../README_AI.md)

Full ID `oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple`

Input | Value
---|---
`design.part_category` | `wire`
`design.part_type` | `basic`
`design.part_style` | `triple_pin_header`
`design.multiple` | `10`
`design.width` | `3`
`design.height` | `3`
`design.pitch_mm` | `2.54`

Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters.

```python
from pathlib import Path
import subprocess
import shutil

part = Path("parts") / "oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple"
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

To rebuild from the editable definition, run `python action_make_all.py --filter oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple` from the repository root. This updates published files and can also refresh shared indexes.

**Check the result** — Compare retained contacts and the connector key against the assembly record. Check which side the wires leave and preserve the housing clearance.

[Layout SCAD](3dpr.scad) · [Layout STL](3dpr.stl) · [Printer project](working.3mf) · [Plate assignments](plates.yaml) · [Assembly PDF](assembly/assembly_instructions.pdf) · [First of 2 indexed pieces](part_1/)
<!-- workshop:end -->

[Definition](../../config/part_details/oobb_part_electronic_wire_basic_plate_3_width_3_height_27_94_depth_triple_pin_header_10_multiple/working.yaml) · [Record](working.yaml) · [Plate](plates.yaml) · [Instructions](README.md)

Prepared header sections use the original stock. Count each strip once. The 10 rows use three vertical strips and 30 contacts. The top retainer prints on the same plate. Check physical fit separately. See the [rebuild workflow](../../README_AI.md).
