from .publish import publish_current_script
from .write_node import create_pipeline_write
from .nuke_api import require_nuke
from .filter_switch import create_filter_switch


def _run_command(func, *args, **kwargs):
    nuke = require_nuke()
    try:
        return func(*args, **kwargs)
    except Exception as exc:
        nuke.tprint("[pipeline_tools] Command failed: {0}".format(exc))
        nuke.message("Pipeline command failed:\n{0}".format(exc))
        raise


def command_create_beauty():
    return _run_command(create_pipeline_write, layer="beauty", ext="exr")


def command_create_matte():
    return _run_command(create_pipeline_write, layer="matte", ext="exr")


def command_publish_script():
    return _run_command(publish_current_script)


def command_create_filter_switch():
    return _run_command(create_filter_switch)


def _add_command_once(menu, label: str, command: str) -> None:
    nuke = require_nuke()
    full_path = "Pipeline/{0}".format(label)
    if nuke.menu("Nuke").findItem(full_path) is None:
        menu.addCommand(label, command)


def register_menu() -> None:
    nuke = require_nuke()
    nuke_menu = nuke.menu("Nuke")

    pipeline_menu = nuke_menu.findItem("Pipeline")
    if pipeline_menu is None:
        pipeline_menu = nuke_menu.addMenu("Pipeline")

    _add_command_once(
        pipeline_menu,
        "Create Write/Beauty",
        "import pipeline_tools.nuke_menu as _ptm; _ptm.command_create_beauty()",
    )
    _add_command_once(
        pipeline_menu,
        "Create Write/Matte",
        "import pipeline_tools.nuke_menu as _ptm; _ptm.command_create_matte()",
    )
    _add_command_once(
        pipeline_menu,
        "Publish Script",
        "import pipeline_tools.nuke_menu as _ptm; _ptm.command_publish_script()",
    )
    _add_command_once(
        pipeline_menu,
        "Create Node/Filter Switch",
        "import pipeline_tools.nuke_menu as _ptm; _ptm.command_create_filter_switch()",
    )
