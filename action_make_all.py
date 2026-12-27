"""Rebuild the complete active catalogue, previews and documentation."""
from catalogue import build, cli
def main(**kwargs):
    part_filter = kwargs.get("filter", "")
    result = build(part_filter=part_filter, workers=kwargs.get("workers", 2),
                 native=kwargs.get("run_solidcraft", False), legacy_actions=kwargs.get("run_action", False),
                 populate=kwargs.get("run_oomp_populate", not kwargs.get("filter")))
    if kwargs.get("slice"):
        from catalogue import run_printer_projects
        run_printer_projects(part_filter, slice_profiles=True)
        if not part_filter:
            from working_project_summary import slice_profiles
            slice_profiles()
    return result
if __name__ == "__main__":
    cli()
    import working_showcase
    working_showcase.main(render=True)
