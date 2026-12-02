"""Publish one complete electronics design per editable Bambu Studio plate."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
import yaml

from catalogue import ROOT, part_title, records, sha


def mini_layout(pieces, bed, excluded, height):
    """Keep the nine centres of the original 3-by-3 A1 mini collection."""
    centres = [(137, 137), (137, 90), (90, 137), (90, 90), (137, 43),
               (90, 43), (43, 137), (43, 90), (43, 43)]
    boxes = []
    for (_, mesh), centre in zip(pieces, centres, strict=True):
        size = mesh.extents[:2]
        low = centre - size / 2
        high = low + size
        if mesh.extents[2] > height or (low < 3).any() or (high > bed - 3).any():
            raise ValueError("A1 mini collection exceeds the printable area")
        if any(np.all(high > a) and np.all(low < b) for a, b in [*excluded, *boxes]):
            raise ValueError("A1 mini collection overlaps another piece or excluded area")
        boxes.append((low, high))
    return [low for low, _ in boxes]


def build_plates(plate_class=None):
    if plate_class is None:
        from presentation.scripts.project_summary import SummaryPlate
        plate_class = SummaryPlate

    active = {folder.name: (folder, part) for folder, part in records() if part.get("oobb_details")}
    order = (ROOT / "parts_source/catalogue.txt").read_text(encoding="utf-8").splitlines()
    if set(order) != active.keys() or len(order) != len(active):
        raise ValueError("The populate inventory and canonical printable parts differ")
    plates = []
    for identifier in order:
        folder, part = active[identifier]
        detail = part["oobb_details"]
        style = detail.get("wire_style")
        name = part_title(part)
        source = folder / "3dpr.stl"
        bodies = sorted(trimesh.load_mesh(source).split(only_watertight=False),
                        key=lambda body: body.bounds[0, 0])
        if style == "triple_pin_header":
            labels = ["Base", "Top retainer"]
            notes = "Print the base and top retainer together. Fit the retainer over the three vertical header strips."
        elif style == "inline":
            labels = ["Lower half", "Upper half"]
            notes = "Print both channel halves and stack them around the inline jack."
        else:
            labels = [name]
            notes = ("Print the carrier plug-face down. Install the socket and retaining nut after printing."
                     if style == "panel_mount" else "Print one plate in the supplied orientation.")
        pieces = list(zip(labels, bodies, strict=True))
        plates.append(plate_class(part_id=identifier, name=name, pieces=pieces,
                                   source_stls=[source.relative_to(ROOT).as_posix()], notes=notes))
    return plates


def main():
    from presentation.scripts.project_summary import publish_summary, write_summary
    plates = build_plates()
    publish_summary(plates=plates, template=ROOT / "source_file/default.3mf",
                    folder=ROOT / "output/project_summary", title="OOBB electronic parts", repo_root=ROOT)
    by_id = {plate.part_id: plate for plate in plates}
    mini = []
    for suffix, quantity in [
        ("spacer_solid_plate_3_width_3_height_4_depth_countersunk_style", 1),
        ("spacer_little_plate_3_width_3_height_4_depth", 1),
        ("wire_power_plate_3_width_3_height_4_depth", 1),
        ("wire_basic_plate_3_width_3_height_4_depth", 6),
    ]:
        plate = by_id["oobb_part_electronic_" + suffix]
        (_, mesh), = plate.pieces
        for number in range(1, quantity + 1):
            label = f"{plate.name} {number}" if quantity > 1 else plate.name
            mini.append((label, mesh))
    mini_file = ROOT / "output/plate_collection_1/working_mini.3mf"
    mini_file.parent.mkdir(parents=True, exist_ok=True)
    write_summary(plates=[("Wire holders and spacers", mini)], layout=mini_layout,
                  template=ROOT / "source_file/default_mini.3mf", output=mini_file,
                  title="OOBB electronic A1 mini collection")


def verify_profiles():
    from presentation.scripts.p1s_print_kit import validate_kit_archive

    folder = ROOT / "output/project_summary"
    inventory = yaml.safe_load((folder / "plates.yaml").read_text(encoding="utf-8"))
    order = (ROOT / "parts_source/catalogue.txt").read_text(encoding="utf-8").splitlines()
    ids = []
    total = 0
    for volume in inventory["files"]:
        profile = folder / volume["file"]
        rows = volume["plates"]
        if not 1 <= len(rows) <= 9 or sha(profile) != volume["sha256"]:
            raise ValueError(f"Invalid print profile: {profile}")
        for number, row in enumerate(rows, 1):
            ids.append(row["part_id"])
            sources = [sha(ROOT / p) for p in row["source_stls"]]
            if (row["plate"], row["catalogue_plate"], sources) != (number, len(ids), row["source_sha256"]):
                raise ValueError(f"Stale plate {number} in {profile.name}")
        count = sum(row["printed_pieces"] for row in rows)
        validate_kit_archive(profile, count=count)
        total += count
    if ids != order:
        raise ValueError("Print profiles differ from the populated catalogue order")
    validate_kit_archive(ROOT / "output/plate_collection_1/working_mini.3mf", count=9)
    print(f"Verified {len(ids)} catalogue plates, {total} editable pieces and the nine-piece A1 mini collection.")


def slice_profiles():
    executable = os.environ.get("BAMBU_STUDIO_EXE") or shutil.which("bambu-studio")
    if not executable:
        executable = Path("C:/Program Files/Bambu Studio/bambu-studio.exe")
    summary = ROOT / "output/project_summary"
    inventory = yaml.safe_load((summary / "plates.yaml").read_text(encoding="utf-8"))
    profiles = [(summary / v["file"], len(v["plates"])) for v in inventory["files"]]
    profiles.append((ROOT / "output/plate_collection_1/working_mini.3mf", 1))
    scratch = ROOT / "build/slices"
    scratch.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(dir=scratch))
    for path, count in profiles:
        folder = run / path.stem
        folder.mkdir()
        with (folder / "studio.log").open("w", encoding="utf-8") as log:
            subprocess.run([executable, "--slice", "0", "--outputdir", folder, path],
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        plates = result["sliced_plates"]
        warnings = [p["warning_message"] for p in plates if p["warning_message"]]
        gcodes = {p.name for p in folder.glob("*.gcode") if p.stat().st_size}
        expected = {f"plate_{i}.gcode" for i in range(1, count + 1)}
        if result["return_code"] or len(plates) != count or gcodes != expected or warnings:
            raise ValueError(f"Inspect slice results for {path.name} in {folder}: {warnings}")
        print(f"{path.name}: sliced {count} plates without warnings", flush=True)


if __name__ == "__main__":
    main()
