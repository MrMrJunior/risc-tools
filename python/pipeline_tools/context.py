from dataclasses import dataclass
import re
from typing import Optional

from .config import PipelineConfig, load_config
from .nuke_api import get_current_script_path


@dataclass(frozen=True)
class ShotContext:
    show: str
    sequence: str
    shot: str
    task: str = "comp"

    @property
    def shot_code(self) -> str:
        return "{0}_{1}_{2}".format(self.show, self.sequence, self.shot)


def _normalize(path: str) -> str:
    return path.replace("\\", "/")


def infer_context_from_path(script_path: str, cfg: Optional[PipelineConfig] = None) -> ShotContext:
    if not script_path or script_path in ("Root", "root"):
        raise ValueError("Save the Nuke script before using pipeline tools.")

    cfg = cfg or load_config()
    normalized = _normalize(script_path)
    show_root = _normalize(cfg.show_root).rstrip("/")

    if show_root:
        lowered_path = normalized.lower()
        lowered_root = show_root.lower()
        idx = lowered_path.find(lowered_root)
        if idx != -1:
            relative = normalized[idx + len(show_root) :].lstrip("/")
            parts = [segment for segment in relative.split("/") if segment]
            if len(parts) >= 3:
                return ShotContext(parts[0], parts[1], parts[2], cfg.comp_task)

    matches = list(re.finditer(cfg.context_regex, normalized))
    if matches:
        match = matches[-1]
        return ShotContext(
            match.group("show"),
            match.group("sequence"),
            match.group("shot"),
            cfg.comp_task,
        )

    raise ValueError(
        "Unable to infer show/sequence/shot from script path: {0}".format(script_path)
    )


def current_context(cfg: Optional[PipelineConfig] = None) -> ShotContext:
    return infer_context_from_path(get_current_script_path(), cfg=cfg)