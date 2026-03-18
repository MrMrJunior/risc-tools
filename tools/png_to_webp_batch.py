"""Batch convert PNG files to WebP while preserving folder structure."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

try:
    from PIL import Image
except Exception as exc:  # pragma: no cover - runtime dependency guard
    raise SystemExit(
        "Pillow is required. Install with: py -3 -m pip install pillow"
    ) from exc


def iter_png_files(src_root: Path):
    return sorted(
        path
        for path in src_root.rglob("*")
        if path.is_file() and path.suffix.lower() == ".png"
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Recursively convert PNG files to WebP and mirror source folder "
            "structure under the destination folder."
        )
    )
    parser.add_argument("--src", required=True, help="Source PNG root folder")
    parser.add_argument("--dst", required=True, help="Destination WEBP root folder")
    parser.add_argument(
        "--quality",
        type=int,
        default=85,
        help="WebP quality for lossy output (1-100, default: 85)",
    )
    parser.add_argument(
        "--lossless",
        action="store_true",
        help="Use lossless WebP encoding",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing .webp files (default: skip existing)",
    )
    return parser.parse_args(argv)


def convert_png_to_webp(
    source_file: Path,
    output_file: Path,
    quality: int,
    lossless: bool,
) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source_file) as image:
        has_alpha = (
            image.mode in {"RGBA", "LA"}
            or (image.mode == "P" and "transparency" in image.info)
        )

        if has_alpha:
            image = image.convert("RGBA")
        else:
            image = image.convert("RGB")

        save_kwargs = {
            "format": "WEBP",
            "method": 6,
            "lossless": lossless,
        }
        if not lossless:
            save_kwargs["quality"] = quality

        image.save(output_file, **save_kwargs)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])

    src_root = Path(args.src).expanduser().resolve()
    dst_root = Path(args.dst).expanduser().resolve()
    quality = max(1, min(100, int(args.quality)))

    if not src_root.exists() or not src_root.is_dir():
        raise FileNotFoundError("Source folder not found: {0}".format(src_root))

    dst_root.mkdir(parents=True, exist_ok=True)

    files = iter_png_files(src_root)
    total = len(files)
    if total == 0:
        print("No PNG files found under: {0}".format(src_root))
        return 0

    converted = 0
    skipped = 0
    failed = 0

    for index, source_file in enumerate(files, start=1):
        relative = source_file.relative_to(src_root)
        output_file = (dst_root / relative).with_suffix(".webp")

        if output_file.exists() and not args.overwrite:
            skipped += 1
            print("[skip {0}/{1}] {2}".format(index, total, output_file))
            continue

        try:
            convert_png_to_webp(
                source_file=source_file,
                output_file=output_file,
                quality=quality,
                lossless=args.lossless,
            )
            converted += 1
            print("[ok {0}/{1}] {2} -> {3}".format(index, total, source_file, output_file))
        except Exception as exc:
            failed += 1
            print("[fail {0}/{1}] {2} ({3})".format(index, total, source_file, exc))

    print(
        "Finished. converted={0}, skipped={1}, failed={2}, total={3}".format(
            converted,
            skipped,
            failed,
            total,
        )
    )
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
