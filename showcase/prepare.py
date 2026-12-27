"""Rebuild the positioned scene geometry in build/showcase."""
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
part_id = "oobb_part_electronic_wire_basic_plate_3_width_3_height_4_depth"
folder = root / "parts"/part_id
cache = root/"build/showcase"
cache.mkdir(parents=True,exist_ok=True)
import yaml,shutil
from render_wire_catalogue import prepare
detail = yaml.safe_load((folder/"working.yaml").read_bytes())["oobb_details"]
job, specs, manifest = prepare(folder,detail,cache)
for component in ("body","pins"):
    filename = "model_3d_"+component+".stl"
    shutil.copyfile(Path(job["header"])/filename,cache/filename)
