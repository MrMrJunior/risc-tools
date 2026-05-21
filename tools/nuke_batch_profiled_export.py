"""Profile-driven Nuke batch exporter for multi-output EXR workflows.

This engine keeps filename parsing and node naming in a project profile so
different products can share the same batch runner.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import nuke

from profiled_export_profiles import available_profiles, get_profile

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
_PYTHON_DIR = _REPO_ROOT / "python"
if _PYTHON_DIR.exists():
    python_dir_text = str(_PYTHON_DIR)
    if python_dir_text not in sys.path:
        sys.path.insert(0, python_dir_text)

try:
    from pipeline_tools import filter_switch as _filter_switch
except Exception:
    _filter_switch = None


def as_nuke_path(path: Path) -> str:
    return str(path).replace("\\", "/")


def iter_exr_files(src_root: Path):
    return sorted(path for path in src_root.rglob("*.exr") if path.is_file())


def refresh_filter_switches() -> None:
    if _filter_switch is None:
        return

    try:
        _filter_switch.register_callbacks()
    except Exception:
        pass

    try:
        _filter_switch.refresh_all_nodes()
    except Exception as exc:
        nuke.tprint("[warn] Filter Switch refresh failed: {0}".format(exc))


def resolve_frame_range(read_node, frame_mode: str, frame_override: int | None) -> tuple[int, int]:
    first = int(read_node["first"].value())
    last = int(read_node["last"].value())
    if last < first:
        first, last = last, first

    if frame_mode == "single":
        frame = frame_override if frame_override is not None else first
        return int(frame), int(frame)

    return first, last


def validate_profile_nodes(profile):
    missing: list[str] = []
    nodes: dict[str, object] = {}

    for node_name in profile.read_node_names() + profile.write_node_names():
        node = nuke.toNode(node_name)
        if node is None:
            missing.append(node_name)
            continue
        nodes[node_name] = node

    if missing:
        raise RuntimeError(
            "Template is missing required nodes for profile '{0}': {1}".format(
                profile.name,
                ", ".join(missing),
            )
        )

    return nodes


def configure_write_nodes(profile, nodes: dict[str, object], file_ext: str) -> None:
    for node_name in profile.write_node_names():
        write_node = nodes[node_name]
        file_type_knob = write_node.knob("file_type")
        if file_type_knob is not None:
            file_type_knob.setValue(file_ext)

        create_dirs_knob = write_node.knob("create_directories")
        if create_dirs_knob is not None:
            create_dirs_knob.setValue(True)


def prepare_read_node(read_node, source_file: Path) -> None:
    if not source_file.exists():
        raise FileNotFoundError("Source EXR not found: {0}".format(source_file))

    read_node["file"].setValue(as_nuke_path(source_file))
    reload_knob = read_node.knob("reload")
    if reload_knob is not None:
        reload_knob.execute()


def prepare_read_assignments(job, nodes: dict[str, object]) -> None:
    for read_assignment in job.read_assignments:
        read_node = nodes[read_assignment.node_name]
        prepare_read_node(read_node, read_assignment.source_file)


def render_write(
    read_node,
    write_node,
    output_file: Path,
    frame_mode: str,
    frame_override: int | None,
) -> None:
    write_node["file"].setValue(as_nuke_path(output_file))
    refresh_filter_switches()

    first, last = resolve_frame_range(read_node, frame_mode=frame_mode, frame_override=frame_override)
    nuke.execute(write_node.name(), first, last)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Process EXR files through a profile-driven Nuke template.",
    )
    parser.add_argument("--template", required=True, help="Path to template .nk script")
    parser.add_argument("--src", required=True, help="Source EXR root folder")
    parser.add_argument("--dst", required=True, help="Output root folder")
    parser.add_argument(
        "--profile",
        default="switch_configurator",
        choices=available_profiles(),
        help="Export profile to use.",
    )
    parser.add_argument(
        "--ext",
        default="png",
        help="Output file extension and write file_type knob value.",
    )
    parser.add_argument(
        "--frame-mode",
        choices=("single", "range"),
        default="single",
        help="Render one frame per file or the full read-node frame range.",
    )
    parser.add_argument(
        "--frame",
        type=int,
        default=None,
        help="When --frame-mode single, force a specific frame number.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing outputs. Default is to skip them.",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop immediately on the first failed source file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])

    template_path = Path(args.template).expanduser().resolve()
    src_root = Path(args.src).expanduser().resolve()
    dst_root = Path(args.dst).expanduser().resolve()
    profile = get_profile(args.profile)
    file_ext = args.ext.lstrip(".")

    if not template_path.exists():
        raise FileNotFoundError("Template script not found: {0}".format(template_path))
    if not src_root.exists():
        raise FileNotFoundError("Source root not found: {0}".format(src_root))

    dst_root.mkdir(parents=True, exist_ok=True)

    nuke.scriptOpen(as_nuke_path(template_path))
    nodes = validate_profile_nodes(profile)
    configure_write_nodes(profile, nodes, file_ext=file_ext)
    refresh_filter_switches()

    files = iter_exr_files(src_root)
    total_files = len(files)
    if total_files == 0:
        nuke.tprint("No EXR files found under: {0}".format(src_root))
        return 0

    files_rendered = 0
    files_skipped = 0
    files_failed = 0
    files_unmatched = 0
    outputs_rendered = 0
    outputs_skipped = 0

    for index, source_file in enumerate(files, start=1):
        job = profile.resolve_source(source_file)
        if job is None:
            files_unmatched += 1
            nuke.tprint("[unmatched {0}/{1}] {2}".format(index, total_files, source_file))
            if args.stop_on_error:
                return 2
            continue

        read_node = nodes[job.primary_read_node]
        pending_outputs = []

        for resolved_output in job.outputs:
            output_file = (
                dst_root
                / resolved_output.category_dir
                / "{0}.{1}".format(resolved_output.filename_stem, file_ext)
            )

            if output_file.exists() and not args.overwrite:
                outputs_skipped += 1
                nuke.tprint(
                    "[skip-output {0}/{1}] {2} -> {3}".format(
                        index,
                        total_files,
                        source_file.name,
                        output_file,
                    )
                )
                continue

            output_file.parent.mkdir(parents=True, exist_ok=True)
            pending_outputs.append((resolved_output, output_file))

        if not pending_outputs:
            files_skipped += 1
            continue

        try:
            prepare_read_assignments(job, nodes)
            for resolved_output, output_file in pending_outputs:
                write_node = nodes[resolved_output.write_node]
                render_write(
                    read_node,
                    write_node,
                    output_file,
                    frame_mode=args.frame_mode,
                    frame_override=args.frame,
                )
                outputs_rendered += 1
                nuke.tprint(
                    "[rendered {0}/{1}] {2} ({3}) -> {4}".format(
                        index,
                        total_files,
                        source_file.name,
                        job.rule_name,
                        output_file,
                    )
                )

            files_rendered += 1
        except Exception as exc:
            files_failed += 1
            nuke.tprint("[fail {0}/{1}] {2} ({3})".format(index, total_files, source_file, exc))
            if args.stop_on_error:
                raise

    nuke.tprint(
        "Finished. files_rendered={0}, files_skipped={1}, files_failed={2}, files_unmatched={3}, "
        "outputs_rendered={4}, outputs_skipped={5}, total_files={6}".format(
            files_rendered,
            files_skipped,
            files_failed,
            files_unmatched,
            outputs_rendered,
            outputs_skipped,
            total_files,
        )
    )

    if files_failed or files_unmatched:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
