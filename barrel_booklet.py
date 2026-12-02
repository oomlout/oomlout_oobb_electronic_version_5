"""Publish the inline and DC-022B barrel-jack assembly guides."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image
import trimesh
import yaml
import catalogue

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"components"))
from electronic_book import assembly_booklet, assembly_viewer
TOOLS = ROOT/"components/electronic_book"
CACHE = ROOT/"build/barrel_books"
REPO = "https://github.com/oomlout/oomlout_oobb_electronic_version_5"


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(folder, part, hardware_root):
    detail = part["oobb_details"]
    panel = detail.get("wire_style") == "panel_mount"
    output = folder/"assembly"; raw = output/"render/raw"; raw.mkdir(parents=True, exist_ok=True)
    work = CACHE/folder.name; work.mkdir(parents=True, exist_ok=True)
    def obj(path, colour, delta=(0,0,0)):
        return [str(Path(path).resolve()), colour, list(delta), [0,0,0]]
    jobs=[]
    def job(name, objects):
        jobs.append(dict(target=str((raw/(name+".png")).resolve()), objects=objects, eye=[1.15,-1.55,1.35], size=820))
    sources=[folder/"3dpr.stl",folder/"working.yaml",ROOT/"barrel_booklet.py",ROOT/"catalogue.py",ROOT/"source_file/assembly/oomlout-logo.svg",
             *(TOOLS/name for name in ("render.py","style.json","assembly_booklet.py","assembly_book_sheets.py","assembly_book_pages.py","assembly_viewer.py","assembly_viewer.html","layout.py"))]
    if panel:
        scratch=ROOT/"build/panel-mount"/folder.name
        coating=sorted(scratch.glob("coating-[0-9]*.stl"));terms=sorted(scratch.glob("termination-[0-9]*.stl"))
        if not coating or not terms:raise ValueError(f"Run the panel hardware renderer first: {folder.name}")
        nuts=[]
        for path in terms:
            x,y,z=trimesh.load_mesh(path).extents
            if x>10 and y>10 and abs(z-2)<.02:nuts.append(path)
        if len(nuts)!=1:raise ValueError(f"Expected one modelled M8 retaining nut: {folder.name}")
        nut=nuts[0];metal=[path for path in terms if path!=nut]
        def jack(delta=(0,0,0)):
            return [obj(path,"black",delta) for path in coating]+[obj(path,"steel",delta) for path in metal]
        base=[obj(folder/"3dpr.stl","teal")]
        installed=base+jack()
        job("step_01",base)
        job("step_02",base+jack((0,0,-27)))
        job("step_03",installed+[obj(nut,"steel",(0,0,20))])
        job("book_cover",installed+[obj(nut,"steel")])
        job("part_base",base);job("part_jack",jack());job("part_nut",[obj(nut,"steel")])
        identity=part["hardware_id"]
        metadata=yaml.safe_load((hardware_root/"parts"/identity/"working.yaml").read_bytes())
        code=str(metadata["md5_6_alpha"]);checked=json.loads((ROOT/"source_file/oomlt_links_verified.json").read_bytes()).get(code,{})
        if checked.get("id")!=identity or checked.get("status")!=200 or not checked.get("identity_present"):
            raise ValueError(f"Verify the OOMP short link for {identity}")
        parts={"base":dict(key="base",id=folder.name,name="Printed carrier",quantity=1),
               "jack":dict(key="jack",id=identity,name="DC-022B jack",quantity=1,md5=hashlib.md5(identity.encode()).hexdigest(),
                           md5_6_alpha=code,short_url="https://oom.lt/a/"+code,
                           identity_source="https://github.com/oomlout/oomp_electronic_version_5/tree/main/parts/"+identity),
               "nut":dict(key="nut",id=identity+"_supplied_nut",name="Supplied M8 nut",quantity=1)}
        groups=[{"base":1},{"jack":1},{"nut":1}]
        actions=["Place the printed carrier with the keyed plug opening accessible.",
                 "Insert the DC-022B jack through the double-D opening from the plug face.",
                 "Fit its supplied retaining nut from the access window and tighten before wiring the lugs."]
        title="DC-022B panel mount";subtitle="2.1 × 5.5 mm jack / 3 × 3 OOBB"
        details=[*actions,"The retaining nut is supplied with the jack. Select mounting screws or captive nuts for the installation.",
                 "Nominal hardware clearance was checked digitally; physical fit and wiring remain untested.",catalogue.NOTICE]
        external={"hardware_identity":identity,"model_generator_sha256":digest(hardware_root/"kicad_agents/model_dc_022b.py"),
                  "metadata_sha256":digest(hardware_root/"parts"/identity/"working.yaml")}
        sources += [ROOT/"render_panel_mount.py", ROOT/"source_file/oomlt_links_verified.json"]
        printed=["base"]
    else:
        mesh=trimesh.load_mesh(folder/"3dpr.stl")
        bodies=sorted(mesh.split(only_watertight=False),key=lambda item:item.bounds[0,0])
        if len(bodies)!=2 or any(not item.is_volume for item in bodies):raise ValueError(f"Expected two closed inline halves: {folder.name}")
        half=detail["depth"]/2;paths=[]
        for index,body in enumerate(bodies):
            body=body.copy();body.apply_translation([25 if index==0 else -25,0,0 if index==0 else half])
            path=work/f"half_{index}.stl";body.export(path);paths.append(path)
        base=[obj(paths[0],"teal")];top=[obj(paths[1],"teal")]
        job("step_01",base);job("step_02",base+[obj(paths[1],"teal",(0,0,20))]);job("book_cover",base+top)
        job("part_base",base);job("part_top",top)
        parts={"base":dict(key="base",id=folder.name,name="Lower half",quantity=1),
               "top":dict(key="top",id=folder.name,name="Upper half",quantity=1)}
        groups=[{"base":1},{"top":1}]
        actions=["Place the lower half with its channel accessible.",
                 "Check the separately supplied jack against the 7 mm channel, then align the upper half and mounting holes."]
        title="Inline barrel-jack mount";subtitle=f"Two printed halves / {detail['depth']:g} mm assembled depth"
        details=[*actions,"The jack is not illustrated because no specific model is selected. Supply the jack and mounting hardware separately.",
                 "Physical fit has not been tested.",catalogue.NOTICE]
        external={};printed=["base","top"]
    steps=[dict(key=f"step_{i:02d}",title=action,action=action,loose_parts=group) for i,(action,group) in enumerate(zip(actions,groups),1)]
    introduced=Counter()
    for group in groups:introduced.update(group)
    if introduced!=Counter({key:value["quantity"] for key,value in parts.items()}):raise ValueError("Barrel assembly inventory mismatch")
    book=dict(cover_title=title,cover_subtitle=subtitle,logo_svg="source_file/assembly/oomlout-logo.svg",logo_symbol_subpaths=3,
              project_url=REPO,project_name=folder.name,details_title="Print and assembly",details=details,
              summary_title="Printed pieces",hardware_title="Jack and hardware",summary_step=True,summary_view="book_cover",
              signature_pages=4,viewer_layout="a4-landscape-four-step",viewer_start="page-01")
    data=dict(style=json.loads((TOOLS/"style.json").read_bytes()),parts=parts,printed_keys=printed,configuration_title=title,
              steps=steps,physical_item_count=sum(item["quantity"] for item in parts.values()),source_sha256=digest(folder/"3dpr.stl"),
              source_hashes={p.relative_to(ROOT).as_posix():digest(p) for p in sources},hardware_source=external,book=book)
    return output,data,jobs


def main(**kwargs):
    selected=kwargs.get("filter","");hardware_root=catalogue.electronic_root();books=[];jobs=[]
    for folder,part in catalogue.records():
        if selected not in folder.name or part["oobb_details"].get("oobb_name")!="wire_barrel_jack":continue
        output,data,items=prepare(folder,part,hardware_root);books.append((output,data));jobs.extend(items)
    if not books: return
    exe=shutil.which("blender")
    if not exe:raise FileNotFoundError("Blender is required")
    cache_file=CACHE/"render_hashes.json";previous=json.loads(cache_file.read_bytes()) if cache_file.exists() else {}
    worker=digest(TOOLS/"render.py")
    def signature(job):
        content=worker+json.dumps(job,sort_keys=True)+"".join(digest(Path(i[0])) for i in job["objects"])
        return hashlib.sha256(content.encode()).hexdigest()
    hashes={job["target"]:signature(job) for job in jobs}
    pending=[job for job in jobs if previous.get(job["target"])!=hashes[job["target"]] or not Path(job["target"]).is_file()]
    def run(index):
        batch=pending[index::2]
        if not batch:return
        file=CACHE/f"jobs_{index}.json";file.write_text(json.dumps(batch),encoding="utf-8")
        with (CACHE/f"blender_{index}.log").open("w",encoding="utf-8") as log:
            subprocess.run([exe,"--background","--python-exit-code","1","--python",str(TOOLS/"render.py"),"--",str(file)],stdout=log,stderr=subprocess.STDOUT,check=True)
    with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(run,range(2)))
    previous.update(hashes);cache_file.write_text(json.dumps(previous,indent=2),encoding="utf-8")
    for output,data in books:
        assembly_booklet.publish(output=output,data=data);assembly_booklet.review_outputs(output=output,data=data);assembly_viewer.publish(output=output,data=data)
        with (output/"parts.csv").open("w",encoding="utf-8",newline="") as stream:
            writer=csv.writer(stream);writer.writerow(["part","quantity","identity","md5","md5_6_alpha","short_url","identity_source"])
            for item in data["parts"].values():writer.writerow([item["name"],item["quantity"],item["id"],item.get("md5",""),item.get("md5_6_alpha",""),item.get("short_url",""),item.get("identity_source","")])
        thumbnails=output/"thumbnails";thumbnails.mkdir(exist_ok=True)
        for n in range(1,len(data["steps"])+1):
            with Image.open(output/"cards"/f"step_{n:02d}.png") as image:
                image=image.convert("RGB");image.thumbnail((480,480),Image.Resampling.LANCZOS);image.save(thumbnails/f"step_{n:02d}.png")
        with Image.open(output/"render/raw/book_cover.png") as image:
            image=image.convert("RGBA");image.thumbnail((360,360),Image.Resampling.LANCZOS)
            paper=Image.new("RGB",image.size,"white");paper.paste(image,mask=image.getchannel("A"));paper.save(output/"thumbnail.png")
    print(f"Published {len(books)} barrel-jack books")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--filter",default="");main(**vars(parser.parse_args()))
