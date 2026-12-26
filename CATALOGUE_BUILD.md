# Catalogue build and maintenance

Edit one `config/part_details/<OOMP ID>/working.yaml` per design. The folder and
ID must agree with the generated taxonomy. Keep the plate order unique. For a
triple header, the number of rows determines the depth at 2.54 mm pitch.
The prepared header and the original stock are the same physical item.

`working_populate.py` writes the source records. `working_oomp.py` materialises
one folder per design under `parts/`. The `working_pieces.py` stage uses the
production print layout to export each half of an inline mount and the base
and retainer of each triple header. Each numbered SCAD imports its adjacent
STL. Change the parent definition to edit the design.

## Refresh documentation

Use `python action_generate_readmes.py --markdown-only` to refresh the catalogue
from the published files. Omit the flag to refresh the numbered pieces and
guides from matching local scene caches. This stops if a view needs rendering.
Use `python -m playwright install chromium` before `python action_check_viewers.py`.
Add `--live` to check the deployed guides and both downloads.

## Rebuild

Install `requirements-catalogue.txt` in a Python environment with the OOBB and OOMP
populate libraries on its import path. Install OpenSCAD and Blender. Set
`OPENSCAD_EXE` and `BLENDER_EXE` if the executables are outside their usual locations.
Use a sibling checkout of [OOMP electronic](https://github.com/oomlout/oomp_electronic_version_5)
or set `OOMP_ELECTRONIC_ROOT` to its absolute path. The checkout supplies both the
long-header hardware and the DC-022B model. A local checkout in
`build/hardware-source/` is also recognised when the sibling is unavailable.

Run `python action_make_all.py --slice` to rebuild and slice the release. The build
populates the catalogue, exports SCAD and STL, refreshes studio views and wiring
books, checks panel-jack clearance, packages the printer files, generates the
READMEs and checks their links. Bambu Studio slices each plate with its embedded
settings. Set `BAMBU_STUDIO_EXE` if needed. G-code, reports and console logs go in
`build/slices/`. Omit `--slice` to rebuild on a machine without Bambu Studio.

Use `--filter <part-ID-substring> --populate` to include edited definitions in a focused build. Filtered builds leave the
complete print profiles in place. Run make-all again after changing printable
geometry before releasing the profiles. Legacy Roboclick actions require
`--legacy-actions`.

`python catalogue.py render` refreshes previews and docs. `python catalogue.py docs`
refreshes documentation alone; `python catalogue.py verify` checks coverage, artifact
hashes, PNGs and generated local links. `python working_navigation.py` is compatible
with older navigation callers and also refreshes the printable STL at each taxonomy leaf.

## Documentation contract

The project README leads with the assembled basic connector. Its Assembly table
links each guided design to its part folder, illustrated steps, hosted viewer and
printable book. Header guides use the four authored steps in `assembly.json`;
barrel-jack guides use their dedicated generated book manifests. Each part page
also gives the STL, per-design P1S project and a concise plate summary. Manual text
outside the generation markers is preserved.

A printable taxonomy leaf contains `README.md`, `oomp_id.txt` and a byte-for-byte copy
of the canonical `3dpr.stl`. Other assets stay in the part folder.

## Print profiles

`working_3mf.py` uses the populate order in `parts_source/catalogue.txt`.
Each P1S plate contains one whole design. Each retainer and jack half is a separate
slicer object in its production orientation. The combined files in `output/main/`
hold up to nine plates each; each design also has `parts/<part-id>/working.3mf`
and `plates.yaml`. The indexes record plate numbers, sources, print notes, checksums
and slice evidence; the combined index contains the MakerWorld draft. The older
`output/project_summary/` set remains as a reference for the A1 mini workflow. Edit project-specific
listing text in `working_makerworld.yaml`. The category and publication license are
left for the publisher to select.

The A1 mini collection keeps its original nine positions for six basic holders, one
power holder, a little spacer and a countersunk solid spacer. Both printers reuse
settings from the templates in `source_file/`. The P1S template uses the OOBB tool
holder catalogue's 0.20 mm PLA profile, with supports disabled. The A1 mini template
uses the electronics collection's original profile. The editable-object and summary
writers in `presentation/scripts/` come from the
[OOBB base print workflow](https://github.com/oomlout/oomlout_oobb_version_5/tree/main/presentation).
This project adds source checksums and a placement function for the A1 mini layout.

Run `python action_make_all.py prints` to rebuild the profiles from existing STLs.
Run `python action_make_all.py slice` to validate the published profiles independently.
A filtered build, such as `python working_3mf.py --filter <id-fragment> --slice`,
updates only matching per-design files and leaves the complete set intact.

## Rendering and validation

The vendored Blender worker uses the OOBB satin-teal, warm-background studio style
on actual STL geometry, with angled/top views and a measured envelope. It does not
invent details, alter holes or smooth away geometry. Raw views and logs stay under
ignored `build/`; final 1600×1000 sheets and a SHA256 manifest are published.
Cache identity includes geometry, renderer, Blender version, label and sheet code.
Both ASCII and binary STL are accepted. Purchased hardware records are not rendered.

For wired connectors, make-all also checks the job parameters, input mesh hashes,
Blender version, scene scripts and raw view hashes. A changed connector rerenders
its views and part thumbnails. A restarted build can reuse completed views while
it regenerates the captions, thumbnails and illustrated books.

## Barrel-jack mounts

Run `python catalogue.py build --filter barrel_jack` to export the two inline plates and four panel mounts. Each panel carrier prints plug-face down, 44 mm high and 18 mm thick in use. The 45° access window closes 3 mm before the rear face. Route leads out through an open face. All plates use the 7 mm OOBB plan radius. The stackable panel mount has square mating edges. The solid-bottom family adds a 1.5 mm floor with a 1.5 mm outside lower radius. Choose plain M3 through-holes, six underside M3 countersinks or six underside captive M3 hex-nut seats. All four carriers retain the six round M6 clearance holes.

The inline guides show the two printable halves; they explicitly identify the
jack as separately supplied because no specific hardware model is selected. The
four panel-mount guides show the actual nominal jack and its supplied nut.

The installed view uses the [OOMP DC-022B model](https://github.com/oomlout/oomp_electronic_version_5/blob/main/kicad_agents/model_dc_022b.py). Make-all and `python catalogue.py render --filter panel_mount` both seat the shoulder against the front panel, move the nut onto its inside face and check each hardware solid against the production mesh before rendering.

## Connector assemblies

Install the published [OOMP electronic catalogue](https://github.com/oomlout/oomp_electronic_version_5)
as a sibling checkout or set `OOMP_ELECTRONIC_ROOT` to its location. The build reads
the prepared long headers, housings and socket contacts directly from that checkout.
Its STEP assets require the OpenCascade Python bindings in the requirements file.

~~~powershell
python catalogue.py render
python validate_wire_catalogue.py
~~~

To refresh one connector, add `--filter <part-id-fragment>` to the catalogue render.
To recompose assembly sheets and guides from existing Blender views, run
`python render_wire_catalogue.py --reuse --no-headers` followed by `python catalogue.py docs`.
The standalone renderer also supports updating the hardware catalogue with
`python render_wire_catalogue.py` from a full writable OOMP checkout.

Each wired variant has bare-print, prepared-header, exploded, seating and assembled
views. The book renderer uses the same four assembly steps and CAD views as the
README. It writes the A4 PDF and a standalone viewer under the canonical part's
`assembly/` directory. The viewer opens on page 1, followed by project details,
the printed-parts and OOMP inventory on page 3, and the four-panel instructions
on page 4. It embeds the rendered PDF pages and their hardware links. GitHub Actions publishes the guides
to Pages when their files change on main.

The header dimensions, pin patterns and quantities are described in the
[assembly notes](presentation/wire_catalogue_notes.md).

## Storage and Git history

The initial refresh was explicitly authorised to replace history after verification.
Verified worktree archives, hash manifests and original Git bundles are retained
outside this checkout under `C:/gh/_repository_recovery/catalogue_refresh_2026-11-14/`.
They preserve old navigation-only material and uncommitted work. Ignored build and
dependency caches are local and excluded from the published tree.

Normal future updates use ordinary commits. Do not reset history on each build.
Any future reset must preserve current files, all relevant refs, dirty/index changes
and remote-only work, then validate the final tree. Create a parentless commit from
that reviewed tree and publish only with an explicit old-remote-SHA lease. Verify an
independent full clone before expiring old local reflogs or collecting objects.
Do not claim GitHub server storage is reclaimed simply because its branch changed.

[Refresh record](MAINTENANCE.md)
