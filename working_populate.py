"""Build the electronic catalogue from one editable record per taxonomy ID."""
import yaml
import copy
from pathlib import Path

from oomp_populate_helper import build_oomp_id, write_extras

# OOEB (OOBB Electronic) wire connector plates.
#
# Migrated from old_version/part/WI/* (20 mm OOEB grid) to the OOBB version 5
# 15 mm grid.  Each part is a 4 mm plate that holds 2.54 mm header chunks
# (with pins removed for holding and keying) in m3 holes, with m6 mounting
# holes on the OOBB grid and a 2.8 mm deep wire routing channel exiting
# through the front edge.  One part per wire connector type, old type codes
# map to the more verbose new names:
#
#   baw              -> basic           (replaces baw outright)
#   hv / bahv        -> power
#   mot              -> motor           (2 wire)
#   stm              -> motor_stepper   (4 wire)
#   i2c              -> i2c             (4 wire grove)
#
# removed because they did not fit the new system: ba2, bamt, bast
# (the old WI-ATXF/WI-ATXM/WI-I01 sheets are multi panel composites and are
#  not migrated either)
#
# taxonomy: oobb, part, electronic, wire, <type>, plate, <width>_width,
#           <height>_height, <depth>_depth
# barrel-jack plates use <jack>, plate, then the same three dimensions.
# A barrel-jack plate style follows the dimensions when one is set.
# spacers add the pin style after depth when set:
#           oobb, part, electronic, spacer, <type>, plate, <width>_width,
#           <height>_height, <depth>_depth, <style>

WIRE_WIDTH_DEFAULT = 3
WIRE_HEIGHT_DEFAULT = 3
WIRE_DEPTH_DEFAULT = 4
WIRE_HEADER_PITCH = 2.54
WIRE_TRIPLE_PIN_HEADER_MULTIPLES = [3, 2, *range(4, 11)]

WIRE_CONNECTOR_TYPES = [
    "basic",
    "power",
    "motor",
    "motor_stepper",
    "i2c",
]

# spacers stack with the wire plates to hold 2.54 mm header chunks at
# height; big and little are frames (the old HL-SPBC 31x45 window, the
# bigger one, is big; the old HL-SPAC 27x27 one is little), hole is solid
# with a single m10 hole and solid is plain; each comes in the three pin
# styles that replace the m3 pin holes
SPACER_TYPES = ["big", "little", "hole", "solid"]
SPACER_STYLES = ["", "countersunk_style", "nut_style"]


def apply_taxonomy(option):
    part_type = option["part_type"]
    part_style = option.get("part_style", "")
    taxonomy_6 = option.get("taxonomy_6", "plate")
    taxonomy_7 = option.get("taxonomy_7", "")
    oobb_name = option.pop("oobb_name", option["part_category"])
    width = option["width"]
    height = option["height"]
    depth = option["depth"]

    if taxonomy_6 == "plate":
        width_taxonomy_slot = 7
    else:
        taxonomy_7 = taxonomy_7 or "plate"
        width_taxonomy_slot = 8

    option["taxonomy_1"] = "oobb"
    option["taxonomy_2"] = "part"
    option["taxonomy_3"] = "electronic"
    option["taxonomy_4"] = option["part_category"]
    option["taxonomy_5"] = part_type
    option["taxonomy_6"] = taxonomy_6
    if taxonomy_7:
        option["taxonomy_7"] = taxonomy_7
    option[f"taxonomy_{width_taxonomy_slot}"] = f"{width}_width"
    option[f"taxonomy_{width_taxonomy_slot + 1}"] = f"{height}_height"
    option[f"taxonomy_{width_taxonomy_slot + 2}"] = f"{depth}_depth".replace(".", "_")
    if part_style:
        option[f"taxonomy_{width_taxonomy_slot + 3}"] = part_style
    if "multiple" in option:
        option[f"taxonomy_{width_taxonomy_slot + 4}"] = f"{option['multiple']}_multiple"

    option["oobb_details"] = {
        "oobb_name": oobb_name,
        f"{option['part_category']}_type": part_type,
        f"{option['part_category']}_style": part_style,
        "width": width,
        "height": height,
        "depth": depth,
    }
    if "multiple" in option:
        option["oobb_details"]["multiple"] = option["multiple"]
    if option.get("bottom_solid"):
        option[f"taxonomy_{width_taxonomy_slot + 4}"] = "bottom_solid"
        option["oobb_details"]["bottom_solid"] = True
    if "mounting_style" in option:
        option[f"taxonomy_{width_taxonomy_slot + 5}"] = option["mounting_style"]
        option["oobb_details"]["mounting_style"] = option["mounting_style"]



ROOT = Path(__file__).resolve().parent


def definition(ident):
    path = ROOT / "config/part_details" / ident / "working.yaml"
    row = yaml.safe_load(path.read_bytes())
    if row["id"] != ident:
        raise ValueError(f"Wrong ID in {path}")
    return row


def get_options(**kwargs):
    kwargs.setdefault("filter", "")
    records = []
    for path in (ROOT / "config/part_details").glob("*/working.yaml"):
        records.append(definition(path.parent.name))
    if not records or len({r["order"] for r in records}) != len(records):
        raise ValueError("Assign a unique plate order to every design")
    options = []
    for record in sorted(records, key=lambda row: row["order"]):
        option = record["design"]
        if option.get("part_style") == "triple_pin_header":
            pitch = option.pop("pitch_mm", WIRE_HEADER_PITCH)
            if pitch != WIRE_HEADER_PITCH:
                raise ValueError("These contacts require the 2.54 mm pitch")
            option["depth"] = round(pitch * (option["multiple"] + 1), 2)
        apply_taxonomy(option)
        if build_oomp_id(option) != record["id"]:
            raise ValueError(f"Taxonomy mismatch for {record['id']}")
        if kwargs["filter"] in record["id"]:
            options.append(option)
    return options


def main(**kwargs):
    kwargs.setdefault("filter", "")
    kwargs.setdefault("writer", write_extras)
    import working_oomp_populate_extra_detail
    options = get_options()
    working_oomp_populate_extra_detail.main(extras=options)
    identifiers = [build_oomp_id(option) for option in options]
    selected = []
    for ident, option in zip(identifiers, options, strict=True):
        if kwargs["filter"] in ident:
            selected.append(option)
    if not selected:
        raise ValueError("No electronic designs match the filter")
    kwargs["writer"](selected)
    if not kwargs["filter"]:
        Path("parts_source/catalogue.txt").write_text("\n".join(identifiers) + "\n", encoding="utf-8")
    return selected


if __name__ == "__main__":
    main()
