"""Map the production print coordinates back to the assembly inventory."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import numpy as np
import trimesh
import yaml
from working_piece_views import view
import working_printed_pieces as printed
from working_3mf import SummaryPlate, build_plates
import working_populate

ROOT = Path(__file__).resolve().parent
GITHUB = "https://github.com/oomlout/oomlout_oobb_electronic_version_5"
TEAL = (0, 177/255, 183/255)


def export(folder, group):
    source = folder / "3dpr.stl"
    if len(group.pieces)==1:
        if (folder/"pieces.json").exists():
            raise ValueError(f"Review retired pieces for {folder}")
        return
    specs = []
    items = []
    keys = {"Base":"base","Top retainer":"cap","Lower half":"base","Upper half":"top"}
    for label,mesh in group.pieces:
        key=keys[label]
        specs.append(dict(role=key,index=len(specs)+1,name=label,plate=1))
        items.append((key,mesh))
    rows=printed.describe(folder,specs)
    for row,(key,mesh) in zip(rows,items,strict=True):
        leaf=folder/row["folder"]
        leaf.mkdir(exist_ok=True)
        origin=mesh.bounds.mean(axis=0)
        origin[2]=mesh.bounds[0,2]
        mesh.apply_translation(-origin)
        mesh.export(leaf/"3dpr.stl")
        check=trimesh.load_mesh(leaf/"3dpr.stl")
        if not check.is_volume or not np.allclose(check.triangles,mesh.triangles,atol=.00001):
            raise ValueError(f"Changed geometry for {leaf}")
        row.update(bom_key=key,origin_mm=origin.tolist(),source=source.relative_to(ROOT).as_posix(),
                   source_sha256=printed.digest(source),stl_sha256=printed.digest(leaf/"3dpr.stl"))
        (leaf/"piece.yaml").write_text(yaml.safe_dump(row,sort_keys=False),encoding="utf-8")
        (leaf/"3dpr.scad").write_text('// Print coordinates in mm. Change the parent design to edit geometry.\nimport("3dpr.stl");\n',encoding="utf-8")
        view(objects=[(mesh,TEAL)],eye=(.52,.7,1.15),size=600,path=leaf/"3dpr.png")
    printed.write_exports(folder,rows)


def main(**kwargs):
    kwargs.setdefault("filter","")
    for group in build_plates(plate_class=SummaryPlate):
        if kwargs["filter"] in group.part_id:
            export(ROOT/"parts"/group.part_id,group)


def index_book(**kwargs):
    """Keep grouped quantities and link only the copies introduced at each operation."""
    folder=kwargs["folder"]
    data=kwargs["data"]
    url=GITHUB+"/tree/main/parts/"+folder.name
    data["book"]["holder_url"]=url
    refs=defaultdict(list)
    if sum(data["parts"][k]["quantity"] for k in data["printed_keys"]) > 1:
        for row in json.loads((folder/"pieces.json").read_bytes()):
            if row["source_sha256"]!=printed.digest(ROOT/row["source"]):
                raise ValueError(f"Rebuild indexed pieces for {folder.name}")
            refs[row["bom_key"]].append(dict(index=row["index"],id=folder.name+"/"+row["folder"],
                name=row["name"],url=url+"/"+row["folder"],code=row["links"]["a"]))
    used=Counter()
    for key,items in refs.items():
        data["parts"][key]["pieces"]=items
    for step in data["steps"]:
        step["pieces"]={}
        for key,count in step["loose_parts"].items():
            if key in refs:
                step["pieces"][key]=refs[key][used[key]:used[key]+count]
                used[key]+=count
    if used!={key:len(items) for key,items in refs.items()}:
        raise ValueError(f"Printed quantities mismatch for {folder.name}")
    record=working_populate.definition(folder.name)
    for key,item in data["parts"].items():
        if key not in data["printed_keys"]:
            expected=record["hardware"][key]
            if expected != {field:item[field] for field in ("id","name","quantity")}:
                raise ValueError(f"Review hardware {key} for {folder.name}")
    if set(record["hardware"])!=set(data["parts"])-set(data["printed_keys"]):
        raise ValueError(f"Review connector hardware for {folder.name}")
    names=["working_pieces.py","working_populate.py","working_3mf.py","working_project_summary.py",
           f"config/part_details/{folder.name}/working.yaml","presentation/scripts/lib/assembly_offline.py",
                 "presentation/templates/assembly_page_viewer.html"]
    for name in names:
        data["source_hashes"][name]=printed.digest(ROOT/name)



def publish(output, data):
    import csv
    from electronic_book import assembly_booklet, assembly_viewer
    index_book(folder=output.parent, data=data)
    assembly_booklet.publish(output=output,data=data)
    assembly_booklet.review_outputs(output=output,data=data)
    with (output / "parts.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream); writer.writerow(["part", "quantity", "identity", "md5", "md5_6_alpha", "short_url", "identity_source"])
        for item in data["parts"].values():
            if "pieces" in item:
                for piece in item["pieces"]:
                    writer.writerow([f'P{piece["index"]} {piece["name"]}',1,piece["id"],"","",piece.get("code",""),piece["url"]])
            else:
                writer.writerow([item["name"],item["quantity"],item["id"],item.get("md5",""),item.get("md5_6_alpha",""),item.get("short_url",""),item.get("identity_source","")])
    assembly_viewer.publish(output=output,data=data)


if __name__=="__main__":
    main()
