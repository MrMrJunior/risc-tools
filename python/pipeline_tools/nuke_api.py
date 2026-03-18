from typing import Any

try:
    import nuke as _nuke
except ImportError:
    _nuke = None


def is_nuke_available() -> bool:
    return _nuke is not None


def require_nuke() -> Any:
    if _nuke is None:
        raise RuntimeError("Nuke Python module is not available in this environment.")
    return _nuke


def get_current_script_path() -> str:
    nuke = require_nuke()
    return str(nuke.root().name())