"""Rebuild the electronics publication without queuing CAD or Blender exports."""
import argparse
import json
import catalogue


def refresh_books(**kwargs):
    kwargs.setdefault("filter", "")
    kwargs.setdefault("pieces", True)
    import barrel_booklet
    import render_wire_catalogue as wire
    import wire_booklet
    import working_pieces
    scratch = catalogue.ROOT / "build/presentation/wire_catalogue"
    assemblies = []
    for folder, part in catalogue.records():
        detail = part["oobb_details"]
        if kwargs["filter"] not in folder.name or detail["oobb_name"] != "wire":
            continue
        job, _, manifest = wire.prepare(folder, detail, scratch / folder.name)
        if json.loads(json.dumps(manifest)) != json.loads((folder / "assembly.json").read_bytes()):
            raise ValueError(f"Assembly data changed for {folder.name}. Rebuild this design with make-all.")
        assemblies.append((folder, detail, job, manifest))
    if assemblies:
        wire.render_jobs(scratch, [row[2] for row in assemblies], reuse_views=True)
    if kwargs["pieces"]:
        working_pieces.main(filter=kwargs["filter"])
    barrel_booklet.main(filter=kwargs["filter"], reuse_views=True)
    for folder, detail, job, manifest in assemblies:
        wire_booklet.publish(folder, scratch / folder.name, manifest, detail, wire.OOMP)
        print("Published", folder.name, flush=True)


def main(**kwargs):
    kwargs.setdefault("markdown_only", False)
    if not kwargs["markdown_only"]:
        refresh_books(**kwargs)
    catalogue.navigation()
    return catalogue.verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filter", default="")
    parser.add_argument("--markdown-only", action="store_true")
    main(**vars(parser.parse_args()))
    import working_showcase
    working_showcase.main()
