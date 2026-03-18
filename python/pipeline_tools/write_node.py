from pathlib import Path
from typing import Optional

from .config import load_config
from .context import current_context
from .nuke_api import require_nuke
from .pathing import build_render_path


def _set_knob_if_present(node, knob_name: str, value) -> None:
    knob = node.knob(knob_name)
    if knob is not None:
        knob.setValue(value)


def create_pipeline_write(
    layer: str = "beauty",
    ext: str = "exr",
    colorspace: Optional[str] = None,
):
    nuke = require_nuke()
    cfg = load_config()
    context = current_context(cfg)

    render_path, version = build_render_path(context, layer=layer, ext=ext, cfg=cfg)
    Path(render_path).parent.mkdir(parents=True, exist_ok=True)

    write = nuke.nodes.Write()

    node_name = "Write_{0}_v{1:03d}".format(layer, version)
    try:
        write.setName(node_name, uncollide=True)
    except TypeError:
        write.setName(node_name)

    _set_knob_if_present(write, "file", str(render_path).replace("\\", "/"))
    _set_knob_if_present(write, "file_type", ext)
    _set_knob_if_present(write, "create_directories", True)

    if colorspace:
        _set_knob_if_present(write, "colorspace", colorspace)

    nuke.tprint("[pipeline_tools] Created write node: {0}".format(render_path))
    return write