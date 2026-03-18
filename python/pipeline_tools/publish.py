from datetime import datetime
from pathlib import Path
import shutil
from typing import Tuple

from .config import load_config
from .context import current_context
from .nuke_api import get_current_script_path, require_nuke
from .pathing import build_publish_path


def _is_unsaved_script(path_text: str) -> bool:
    normalized = path_text.strip().lower()
    return (not normalized) or (normalized == "root") or (normalized == "untitled.nk")


def _append_publish_log(log_path: Path, source_path: Path, publish_path: Path, note: str = "") -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = "{0} | source={1} | publish={2}".format(timestamp, source_path, publish_path)
    if note.strip():
        line += " | note={0}".format(note.strip())

    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def publish_current_script(note: str = "") -> Tuple[str, int]:
    nuke = require_nuke()
    cfg = load_config()

    source_text = get_current_script_path()
    if _is_unsaved_script(source_text):
        raise ValueError("Save the Nuke script before publishing.")

    source_path = Path(source_text)
    if not source_path.exists():
        raise FileNotFoundError("Script path does not exist: {0}".format(source_path))

    context = current_context(cfg)
    publish_path, version = build_publish_path(context, cfg=cfg)

    publish_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(source_path), str(publish_path))

    _append_publish_log(
        publish_path.parent / "publish_log.txt",
        source_path,
        publish_path,
        note=note,
    )

    nuke.tprint("[pipeline_tools] Published script: {0}".format(publish_path))
    return str(publish_path), version
