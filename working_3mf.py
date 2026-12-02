"""Publish the reviewed project-summary BOM in the main and per-design formats."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "components/print_profiles"))
from print_projects import publish_print_projects, slice_print_projects
from project_summary import SummaryPlate
from working_project_summary import build_plates


def main(**kwargs):
    kwargs.setdefault("filter", "")
    kwargs.setdefault("slice_profiles", False)
    plates = [plate for plate in build_plates(plate_class=SummaryPlate) if kwargs["filter"] in plate.part_id]
    indexes = publish_print_projects(
        plates=plates, template=ROOT / "source_file/default.3mf",
        repo_root=ROOT, title="OOBB electronic parts", full_catalogue=not kwargs["filter"],
    )
    if kwargs["slice_profiles"]:
        slice_print_projects(indexes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--filter", default="")
    parser.add_argument("--slice", action="store_true", dest="slice_profiles")
    main(**vars(parser.parse_args()))
