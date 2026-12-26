"""Check editable definitions, numbered parts and assembly downloads."""
import csv
import hashlib
import json
from pathlib import Path

import fitz
import yaml

import catalogue
import working_oomp
import working_populate

ROOT = catalogue.ROOT


def test_fresh_publication_records(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    options = working_populate.main()
    working_oomp.main(catalogue_only=True, root=tmp_path)
    expected = (ROOT/"parts_source/catalogue.txt").read_bytes().splitlines()
    assert (tmp_path/"parts_source/catalogue.txt").read_bytes().splitlines() == expected
    assert len(options) == len(expected) == len(catalogue.records())
    for folder, part in catalogue.records(tmp_path):
        source = Path("parts_source") / folder.name / "working.yaml"
        assert yaml.safe_load(source.read_bytes()) == yaml.safe_load((ROOT/source).read_bytes())
        assert part["oobb_details"] == yaml.safe_load((ROOT/"parts"/folder.name/"working.yaml").read_bytes())["oobb_details"]


def test_filtered_build_preserves_catalogue_order(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path/"parts_source"
    folder.mkdir()
    (folder/"catalogue.txt").write_text("keep")
    working_populate.main(filter="triple_pin_header_10_multiple")
    assert len(list(folder.glob("*/working.yaml"))) == 1
    assert (folder/"catalogue.txt").read_text() == "keep"


def test_assembly_files():
    for folder, part in catalogue.records():
        book = folder/"assembly"
        if part["oobb_details"]["oobb_name"] == "spacer":
            assert not (folder/"pieces.json").exists()
            continue
        data = json.loads((book/"assembly_manifest.json").read_bytes())
        hardware = working_populate.definition(folder.name)["hardware"]
        assert set(data["parts"]) - set(data["printed_keys"]) == set(hardware)
        for key, expected in hardware.items():
            assert {field:data["parts"][key][field] for field in expected} == expected
        if len(data["printed_keys"]) == 1:
            assert not (folder/"pieces.json").exists()
            continue
        rows = json.loads((folder/"pieces.json").read_bytes())
        project = yaml.safe_load((folder/"plates.yaml").read_bytes())
        labels = [obj["name"] for plate in project["files"][0]["plates"] for obj in plate["objects"]]
        assert [r["name"] for r in rows] == labels
        with fitz.open(book/"assembly_instructions.pdf") as pdf:
            links = [{link.get("uri") for link in page.get_links()} for page in pdf]
        with (book/"parts.csv").open(encoding="utf-8",newline="") as stream:
            csv_rows = {r["identity"]:r for r in csv.DictReader(stream)}
        for row in rows:
            leaf = folder / row["folder"]
            assert yaml.safe_load((leaf/"piece.yaml").read_bytes()) == row
            assert hashlib.sha256((leaf/"3dpr.stl").read_bytes()).hexdigest() == row["stl_sha256"]
            assert hashlib.sha256((ROOT/row["source"]).read_bytes()).hexdigest() == row["source_sha256"]
            key = row["bom_key"]
            ref, = data["parts"][key]["pieces"]
            assert ref["index"] == row["index"]
            assert [ref] == [r for step in data["steps"] for r in step["pieces"].get(key, [])]
            assert ref["url"] == csv_rows[ref["id"]]["identity_source"]
            assert ref["url"] in links[2]
            assert ref["url"] in set.union(*links[3:])
