from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PipelineConfig:
    show_root: str
    render_root: str
    publish_root: str
    comp_task: str = "comp"
    context_regex: str = r"(?P<show>[A-Za-z0-9]+)[/\\](?P<sequence>[A-Za-z0-9_]+)[/\\](?P<shot>[A-Za-z0-9_]+)"
    render_filename_template: str = "{show}_{sequence}_{shot}_{layer}_v{version:03d}.####.{ext}"
    publish_filename_template: str = "{show}_{sequence}_{shot}_{task}_v{version:03d}.nk"


def load_config() -> PipelineConfig:
    return PipelineConfig(
        show_root=os.getenv("RISC_SHOW_ROOT", "P:/shows"),
        render_root=os.getenv("RISC_RENDER_ROOT", "P:/renders"),
        publish_root=os.getenv("RISC_PUBLISH_ROOT", "P:/publish"),
    )