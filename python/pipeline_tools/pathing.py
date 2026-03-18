from pathlib import Path
import re
from typing import List, Optional, Tuple

from .config import PipelineConfig, load_config
from .context import ShotContext

_VERSION_RE = re.compile(r"(?:^|[._-])v(?P<version>\d{3,})(?:$|[._-])", re.IGNORECASE)
_FOLDER_RE = re.compile(r"^v(?P<version>\d{3,})$", re.IGNORECASE)


def _extract_version(name: str) -> Optional[int]:
    folder_match = _FOLDER_RE.search(name)
    if folder_match:
        return int(folder_match.group("version"))

    token_match = _VERSION_RE.search(name)
    if token_match:
        return int(token_match.group("version"))

    return None


def next_version(directory: Path, stem_hint: Optional[str] = None) -> int:
    if not directory.exists():
        return 1

    versions: List[int] = []
    for child in directory.iterdir():
        if stem_hint and stem_hint not in child.name and not child.is_dir():
            continue
        parsed = _extract_version(child.name)
        if parsed is not None:
            versions.append(parsed)

    return (max(versions) + 1) if versions else 1


def build_render_path(
    context: ShotContext,
    layer: str = "beauty",
    ext: str = "exr",
    version: Optional[int] = None,
    cfg: Optional[PipelineConfig] = None,
) -> Tuple[Path, int]:
    cfg = cfg or load_config()
    layer_root = Path(cfg.render_root) / context.show / context.sequence / context.shot / layer

    if version is None:
        version = next_version(layer_root)

    version_dir = layer_root / "v{0:03d}".format(version)
    filename = cfg.render_filename_template.format(
        show=context.show,
        sequence=context.sequence,
        shot=context.shot,
        layer=layer,
        version=version,
        ext=ext,
    )
    return version_dir / filename, version


def build_publish_path(
    context: ShotContext,
    version: Optional[int] = None,
    cfg: Optional[PipelineConfig] = None,
) -> Tuple[Path, int]:
    cfg = cfg or load_config()
    publish_dir = (
        Path(cfg.publish_root)
        / context.show
        / context.sequence
        / context.shot
        / "nuke"
        / "publish"
    )

    stem_hint = "{0}_{1}_{2}_{3}".format(
        context.show,
        context.sequence,
        context.shot,
        context.task,
    )
    if version is None:
        version = next_version(publish_dir, stem_hint=stem_hint)

    filename = cfg.publish_filename_template.format(
        show=context.show,
        sequence=context.sequence,
        shot=context.shot,
        task=context.task,
        version=version,
    )
    return publish_dir / filename, version