# 2.1 mm barrel-jack plate · 3 × 3 OOBB · 18 mm · panel mount · solid bottom · M3 countersunk

<!-- workshop:start -->
## Recreate this design

[Design](README.md) · [Edit inputs](../../config/part_details/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style/working.yaml) · [Resolved record](working.yaml) · [Populated record](../../parts_source/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style/working.yaml) · [Project workflow](../../README_AI.md)

Full ID `oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style`

Input | Value
---|---
`design.part_category` | `wire`
`design.part_type` | `power`
`design.part_style` | `panel_mount`
`design.oobb_name` | `wire_barrel_jack`
`design.width` | `3`
`design.height` | `3`
`design.depth` | `18`
`design.hardware_id` | `electronic_connector_dc_power_jack_2_1_mm_x_5_5_mm_panel_mount_solder_lug_switch_electronics_dc_022b`
`design.bottom_solid` | `True`
`design.mounting_style` | `countersunk_style`

Run from the repository root with Python 3.12 and OpenSCAD on PATH. The output goes to `build/recreate/` under this ID. This exports the committed geometry. Use the source workflow below after changing parameters.

```python
from pathlib import Path
import subprocess
import shutil

part = Path("parts") / "oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style"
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

To rebuild from the editable definition, run `python action_make_all.py --filter oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style` from the repository root. This updates published files and can also refresh shared indexes.

**Check the result** — Compare retained contacts and the connector key against the assembly record. Check which side the wires leave and preserve the housing clearance.

[Layout SCAD](3dpr.scad) · [Layout STL](3dpr.stl) · [Printer project](working.3mf) · [Plate assignments](plates.yaml) · [Assembly PDF](assembly/assembly_instructions.pdf)
<!-- workshop:end -->

[Definition](../../config/part_details/oobb_part_electronic_wire_power_barrel_jack_2_1_mm_plate_3_width_3_height_18_depth_panel_mount_bottom_solid_countersunk_style/working.yaml) · [Record](working.yaml) · [Plate](plates.yaml) · [Instructions](README.md)

The DC-022B retaining nut comes with the jack. Preserve access to the lugs. Check physical fit separately. See the [rebuild workflow](../../README_AI.md).
