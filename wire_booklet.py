"""Publish checked connector books from the same CAD scenes as the catalogue."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys

from PIL import Image, ImageDraw
import yaml
from catalogue import NOTICE, connector_name

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "components"))
from electronic_book import assembly_booklet, assembly_viewer

TOOLS = ROOT / "components/electronic_book"
REPO = "https://github.com/oomlout/oomlout_oobb_electronic_version_5"


def publish(part, scratch, assembly, detail, hardware_root):
    """Build inventory and cumulative steps without double-counting prepared stock."""
    rows = detail.get("multiple", 0) if detail.get("wire_style") == "triple_pin_header" else 0
    output = part / "assembly"; raw = output / "render/raw"; raw.mkdir(parents=True, exist_ok=True)
    views = {"step_01": "keyed", "step_02": "book_parts", "step_03": "seating",
             "step_04": "book_capfit" if rows else "assembled", "book_cover": "assembled",
             "part_base": "book_base", "part_stock": "book_stock", "part_housing": "book_housing", "part_socket": "book_contact"}
    if rows: views["part_cap"] = "book_cap"
    for target, source in views.items():
        path = scratch / (source + ".png")
        if not path.is_file(): raise FileNotFoundError(f"Render {source} before publishing {part.name}")
        shutil.copyfile(path, raw / (target + ".png"))
    wire = Image.new("RGBA", (320, 120), (255, 255, 255, 0))
    ImageDraw.Draw(wire).line([(28, 94), (292, 26)], fill=(160, 42, 36, 255), width=14)
    wire.save(raw / "part_wire.png")
    stock, prepared, housing, socket = assembly["hardware"]
    if prepared.get("state") != "after modification" or prepared["quantity"] != stock["quantity"]:
        raise ValueError("Prepared header must describe the same physical stock")
    parts = {
        "base": dict(key="base", id=part.name, name="Printed base", quantity=1),
        "wire": dict(key="wire", id=part.name+"_wire", name="Wire, length to suit", quantity=assembly["wire_count"]),
    }
    if rows: parts["cap"] = dict(key="cap", id=part.name, name="Top retainer", quantity=1)
    checks = json.loads((ROOT / "source_file/oomlt_links_verified.json").read_bytes())
    for key, record, name in [("stock", stock, "Long header section"), ("housing", housing, "Socket housing"), ("socket", socket, "Crimp socket")]:
        identity = record["id"]
        metadata = yaml.safe_load((hardware_root / "parts" / identity / "working.yaml").read_bytes())
        code = str(metadata["md5_6_alpha"])
        verified = checks.get(code, {})
        if verified.get("id") != identity or verified.get("status") != 200 or not verified.get("identity_present"):
            raise ValueError(f"Verify the OOMP short link for {identity}")
        parts[key] = dict(key=key, id=identity, name=name, quantity=record["quantity"],
                          md5=hashlib.md5(identity.encode("utf-8")).hexdigest(), md5_6_alpha=code,
                          short_url="https://oom.lt/a/"+code, identity_source=record["url"])
    groups = [{"stock": stock["quantity"]},
              {"base": 1, "housing": housing["quantity"], "socket": socket["quantity"], "wire": assembly["wire_count"]},
              {}, {"cap": 1} if rows else {}]
    introduced = Counter()
    for group in groups: introduced.update(group)
    if introduced != Counter({key: value["quantity"] for key, value in parts.items()}):
        raise ValueError(f"Connector inventory mismatch: {part.name}")
    steps = [dict(key=f"step_{n:02d}", title=action, action=action, loose_parts=group)
             for n, (action, group) in enumerate(zip(assembly["steps"], groups), 1)]
    title = connector_name(detail)
    book = dict(cover_title=title, cover_subtitle=f"{assembly['wire_count']} contacts / 2.54 mm pitch / {detail['depth']:g} mm base",
                logo_svg="source_file/assembly/oomlout-logo.svg", logo_symbol_subpaths=3, project_url=REPO,
                project_name=part.name, details_title="Print and assembly",
                details=[assembly["description"], *assembly["steps"], assembly["note"],
                         "Physical connector fit has not been tested. " + NOTICE],
                summary_title="Printed parts", hardware_title="Connector and wire", summary_step=True,
                summary_view="book_cover", signature_pages=4, viewer_layout="a4-landscape-four-step", viewer_start="page-01")
    paths = [part/"3dpr.stl", part/"assembly.json", ROOT/"wire_booklet.py", ROOT/"render_wire_catalogue.py", ROOT/"catalogue.py",
             ROOT/"presentation/scripts/render_basic_wire_scene.py", ROOT/"source_file/assembly/oomlout-logo.svg",
             ROOT/"source_file/oomlt_links_verified.json", *(TOOLS/name for name in ("style.json", "assembly_booklet.py", "assembly_book_sheets.py", "assembly_book_pages.py", "assembly_viewer.py", "assembly_viewer.html", "layout.py"))]
    sources = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    data = dict(style=json.loads((TOOLS/"style.json").read_bytes()), parts=parts,
                printed_keys=["base", "cap"] if rows else ["base"], configuration_title=title,
                steps=steps, physical_item_count=sum(item["quantity"] for item in parts.values()),
                source_sha256=hashlib.sha256((part/"3dpr.stl").read_bytes()).hexdigest(),
                source_hashes=sources, hardware_source_sha256=assembly["source_sha256"], book=book)
    assembly_booklet.publish(output=output, data=data)
    assembly_booklet.review_outputs(output=output, data=data)
    assembly_viewer.publish(output=output, data=data)
    with (output/"parts.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream); writer.writerow(["part", "quantity", "identity", "md5", "md5_6_alpha", "short_url", "identity_source"])
        for item in parts.values():
            writer.writerow([item["name"], item["quantity"], item["id"], item.get("md5", ""), item.get("md5_6_alpha", ""), item.get("short_url", ""), item.get("identity_source", "")])
    thumbs = output/"thumbnails"; thumbs.mkdir(exist_ok=True)
    for number in range(1, len(steps)+1):
        with Image.open(output/"cards"/f"step_{number:02d}.png") as image:
            image = image.convert("RGB"); image.thumbnail((480,480), Image.Resampling.LANCZOS)
            image.save(thumbs/f"step_{number:02d}.png")
    with Image.open(raw/"book_cover.png") as image:
        image = image.convert("RGBA"); image.thumbnail((360,360), Image.Resampling.LANCZOS)
        paper = Image.new("RGB", image.size, "white"); paper.paste(image, mask=image.getchannel("A")); paper.save(output/"thumbnail.png")
