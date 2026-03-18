"""Batch-process EXRs through a Nuke template and write PNGs with preserved folder layout.

Template requirements:
- A Read node named SRC_READ (or pass --read-node)
- A Write node named OUT_PNG (or pass --write-node)

Example:
"C:/Program Files/Nuke15.0v5/Nuke15.0.exe" -t tools/nuke_batch_exr_to_png.py \
  --template "D:/nuke/templates/exr_to_png_template.nk" \
  --src "D:/renders/exr" \
  --dst "D:/renders/final_png"
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import nuke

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


def resolve_frame_range(read_node, frame_mode: str, frame_override: int | None) -> tuple[int, int]:
    first = int(read_node["first"].value())
    last = int(read_node["last"].value())
    if last < first:
        first, last = last, first

    if frame_mode == "single":
        frame = frame_override if frame_override is not None else first
        return int(frame), int(frame)

    return first, last


def render_single(
    read_node,
    write_node,
    source_file: Path,
    output_file: Path,
    frame_mode: str,
    frame_override: int | None,
) -> None:
    read_node["file"].setValue(as_nuke_path(source_file))
    write_node["file"].setValue(as_nuke_path(output_file))

    if _filter_switch is not None:
        try:
            _filter_switch.register_callbacks()
        except Exception:
            pass
        try:
            _filter_switch.refresh_all_nodes()
        except Exception as exc:
            nuke.tprint("[warn] Filter Switch refresh failed: {0}".format(exc))

    reload_knob = read_node.knob("reload")
    if reload_knob is not None:
        reload_knob.execute()

    first, last = resolve_frame_range(read_node, frame_mode=frame_mode, frame_override=frame_override)
    nuke.execute(write_node.name(), first, last)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Process EXR files through a Nuke template and output PNG files.",
    )
    parser.add_argument("--template", required=True, help="Path to template .nk script")
    parser.add_argument("--src", required=True, help="Source EXR root folder")
    parser.add_argument("--dst", required=True, help="Output PNG root folder")
    parser.add_argument("--read-node", default="SRC_READ", help="Read node name in template")
    parser.add_argument("--write-node", default="OUT_PNG", help="Write node name in template")
    parser.add_argument(
        "--frame-mode",
        choices=("single", "range"),
        default="single",
        help=(
            "Frame execution mode: 'single' renders one frame per input file "
            "(default, best for still EXRs); 'range' renders read node first-last."
        ),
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
        help="Overwrite existing PNGs (default: skip existing)",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop immediately on first failed file",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])

    template_path = Path(args.template).expanduser().resolve()
    src_root = Path(args.src).expanduser().resolve()
    dst_root = Path(args.dst).expanduser().resolve()

    if not template_path.exists():
        raise FileNotFoundError("Template script not found: {0}".format(template_path))
    if not src_root.exists():
        raise FileNotFoundError("Source root not found: {0}".format(src_root))

    dst_root.mkdir(parents=True, exist_ok=True)

    nuke.scriptOpen(as_nuke_path(template_path))

    read_node = nuke.toNode(args.read_node)
    if read_node is None:
        raise RuntimeError("Read node not found in template: {0}".format(args.read_node))

    write_node = nuke.toNode(args.write_node)
    if write_node is None:
        raise RuntimeError("Write node not found in template: {0}".format(args.write_node))

    files = iter_exr_files(src_root)
    total = len(files)
    if total == 0:
        nuke.tprint("No EXR files found under: {0}".format(src_root))
        return 0

    file_type_knob = write_node.knob("file_type")
    if file_type_knob is not None:
        file_type_knob.setValue("png")

    processed = 0
    skipped = 0
    failed = 0

    for index, source_file in enumerate(files, start=1):
        relative = source_file.relative_to(src_root)
        output_file = (dst_root / relative).with_suffix(".png")
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if output_file.exists() and not args.overwrite:
            skipped += 1
            nuke.tprint("[skip {0}/{1}] {2}".format(index, total, output_file))
            continue

        try:
            render_single(
                read_node,
                write_node,
                source_file,
                output_file,
                frame_mode=args.frame_mode,
                frame_override=args.frame,
            )
            processed += 1
            nuke.tprint("[ok {0}/{1}] {2} -> {3}".format(index, total, source_file, output_file))
        except Exception as exc:
            failed += 1
            nuke.tprint("[fail {0}/{1}] {2} ({3})".format(index, total, source_file, exc))
            if args.stop_on_error:
                raise

    nuke.tprint(
        "Finished. processed={0}, skipped={1}, failed={2}, total={3}".format(
            processed,
            skipped,
            failed,
            total,
        )
    )
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
