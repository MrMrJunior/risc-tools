import re

from .nuke_api import require_nuke

_MARKER_KNOB = "risc_filter_switch_enabled"
_TRIGGER_KNOBS = {
    "mask_flag",
    "filters",
    "inputChange",
}
_CALLBACKS_REGISTERED = False
_LAST_SOURCE_BY_NODE = {}


def _has_knob(node, knob_name: str) -> bool:
    try:
        return node.knob(knob_name) is not None
    except Exception:
        return False


def _read_knob_text(knob) -> str:
    try:
        value = knob.evaluate()
    except Exception:
        try:
            value = knob.value()
        except Exception:
            value = None
    return "" if value is None else str(value)


def _parse_filter_lines(raw_text: str):
    values = []
    if not raw_text:
        return values

    for raw_line in str(raw_text).splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if line:
            values.append(line)
    return values


def _filter_matches(source_text: str, filter_text: str) -> bool:
    if not source_text:
        return False

    if filter_text.startswith("re:"):
        regex = filter_text[3:]
        try:
            return re.search(regex, source_text, re.IGNORECASE) is not None
        except re.error:
            return False

    return filter_text.lower() in source_text.lower()


def _find_upstream_file_path(node) -> str:
    try:
        upstream = node.input(0)
    except Exception:
        return ""
    queue = [upstream] if upstream is not None else []
    visited = set()

    while queue:
        current = queue.pop(0)
        if current is None:
            continue

        try:
            full_name = current.fullName()
        except Exception:
            continue
        if full_name in visited:
            continue
        visited.add(full_name)

        try:
            file_knob = current.knob("file")
        except Exception:
            file_knob = None
        if file_knob is not None:
            value = _read_knob_text(file_knob).strip()
            if value:
                return value

        try:
            input_count = current.inputs()
        except Exception:
            input_count = 0

        for index in range(input_count):
            try:
                queue.append(current.input(index))
            except Exception:
                continue

    return ""


def _resolve_source_text(node) -> str:
    return _find_upstream_file_path(node)


def _find_matching_filter(node, source_text: str) -> str:
    if not _has_knob(node, "filters"):
        return ""

    for filter_text in _parse_filter_lines(node["filters"].value()):
        if _filter_matches(source_text, filter_text):
            return filter_text
    return ""


def _set_status(node, selected_input: int, matched_filter: str, source_text: str) -> None:
    mask_enabled = bool(node["mask_flag"].value()) if _has_knob(node, "mask_flag") else False
    mask_label = "mask1" if mask_enabled else "mask-"

    if _has_knob(node, "selected_input"):
        node["selected_input"].setValue(selected_input)

    if _has_knob(node, "label"):
        node["label"].setValue("{0}\nINPUT = {1}".format(mask_label, selected_input))


def refresh_node(node) -> None:
    source_text = _resolve_source_text(node)
    matched_filter = _find_matching_filter(node, source_text)
    selected_input = 1 if matched_filter else 0
    _set_status(node, selected_input, matched_filter, source_text)


def refresh_current() -> None:
    nuke = require_nuke()
    node = nuke.thisNode()
    if node is not None:
        refresh_node(node)


def _iter_filter_switch_nodes():
    nuke = require_nuke()
    for node in nuke.allNodes(recurseGroups=True):
        try:
            if node.Class() != "Group":
                continue
        except Exception:
            continue
        if _has_knob(node, _MARKER_KNOB):
            yield node


def refresh_all_nodes() -> None:
    for node in _iter_filter_switch_nodes():
        try:
            refresh_node(node)
        except Exception:
            continue


def _refresh_if_source_changed() -> None:
    live_names = set()
    for node in _iter_filter_switch_nodes():
        try:
            node_name = node.fullName()
        except Exception:
            continue
        live_names.add(node_name)

        try:
            source_text = _resolve_source_text(node)
            if _LAST_SOURCE_BY_NODE.get(node_name) != source_text:
                _LAST_SOURCE_BY_NODE[node_name] = source_text
                refresh_node(node)
        except Exception:
            continue

    stale = [name for name in _LAST_SOURCE_BY_NODE if name not in live_names]
    for name in stale:
        _LAST_SOURCE_BY_NODE.pop(name, None)


def _append_unique_filter(node, filter_text: str) -> bool:
    if not _has_knob(node, "filters"):
        return False

    existing = _parse_filter_lines(node["filters"].value())
    if filter_text in existing:
        return False

    existing.append(filter_text)
    node["filters"].setValue("\n".join(existing))
    return True


def add_filter_to_node(node) -> None:
    nuke = require_nuke()
    if node is None or not _has_knob(node, _MARKER_KNOB):
        return

    value = nuke.getInput("Add Switch Filter", "")
    if value is None:
        return

    filter_text = value.strip()
    if not filter_text:
        return

    _append_unique_filter(node, filter_text)
    refresh_node(node)


def add_filter_prompt_current() -> None:
    nuke = require_nuke()
    node = nuke.thisNode()
    if node is not None:
        add_filter_to_node(node)


def on_knob_changed() -> None:
    nuke = require_nuke()
    node = nuke.thisNode()
    knob = nuke.thisKnob()
    if node is None or knob is None:
        return

    if not _has_knob(node, _MARKER_KNOB):
        return

    try:
        knob_name = knob.name()
    except Exception:
        return

    if knob_name in _TRIGGER_KNOBS:
        try:
            refresh_node(node)
        except Exception:
            return


def _on_global_knob_changed() -> None:
    nuke = require_nuke()
    node = nuke.thisNode()
    knob = nuke.thisKnob()
    if node is None or knob is None:
        return

    try:
        if knob.name() != "file":
            return
    except Exception:
        return

    refresh_all_nodes()


def _on_script_load() -> None:
    _LAST_SOURCE_BY_NODE.clear()
    refresh_all_nodes()


def _on_read_graph_event() -> None:
    # Read creation/destruction/replacement can change upstream path without
    # touching this node's own knobs.
    refresh_all_nodes()


def _on_update_ui() -> None:
    # Fallback for graph rewires (for example reconnecting a Dot/Read input).
    _refresh_if_source_changed()


def register_callbacks() -> None:
    global _CALLBACKS_REGISTERED
    if _CALLBACKS_REGISTERED:
        return

    nuke = require_nuke()
    nuke.addKnobChanged(_on_global_knob_changed, nodeClass="*")
    for read_class in ("Read", "DeepRead", "ReadGeo", "ReadGeo2"):
        nuke.addKnobChanged(_on_global_knob_changed, nodeClass=read_class)
        nuke.addOnCreate(_on_read_graph_event, nodeClass=read_class)
        nuke.addOnDestroy(_on_read_graph_event, nodeClass=read_class)
    nuke.addOnScriptLoad(_on_script_load)
    nuke.addUpdateUI(_on_update_ui)
    _CALLBACKS_REGISTERED = True


def _add_user_knob(node, knob) -> None:
    if node.knob(knob.name()) is None:
        node.addKnob(knob)


def _delete_inner_nodes(group) -> None:
    nuke = require_nuke()
    group.begin()
    try:
        for inner in list(nuke.allNodes()):
            nuke.delete(inner)
    finally:
        group.end()


def _build_internal_graph(group) -> None:
    nuke = require_nuke()

    group.begin()
    try:
        input0 = nuke.nodes.Input(name="Input0")
        input0["number"].setValue(0)

        input1 = nuke.nodes.Input(name="Input1")
        input1["number"].setValue(1)

        mask_input = nuke.nodes.Input(name="mask")
        mask_input["number"].setValue(2)

        route_switch = nuke.nodes.Switch(name="FS_route_switch")
        route_switch.setInput(0, input0)
        route_switch.setInput(1, input1)
        route_switch["which"].setExpression("parent.selected_input")

        mask_dissolve = nuke.nodes.Dissolve(name="FS_mask_dissolve")
        mask_dissolve.setInput(0, input0)
        mask_dissolve.setInput(1, route_switch)
        mask_dissolve.setInput(2, mask_input)
        if mask_dissolve.knob("which") is not None:
            mask_dissolve["which"].setValue(1.0)

        mask_switch = nuke.nodes.Switch(name="FS_mask_switch")
        mask_switch.setInput(0, route_switch)
        mask_switch.setInput(1, mask_dissolve)
        mask_switch["which"].setExpression("parent.mask_flag")

        copy_metadata = nuke.nodes.CopyMetaData(name="FS_copy_metadata")
        copy_metadata.setInput(0, mask_switch)
        copy_metadata.setInput(1, input0)

        output = nuke.nodes.Output(name="Output1")
        output.setInput(0, copy_metadata)

        input0.setXYpos(-250, -250)
        input1.setXYpos(-40, -250)
        route_switch.setXYpos(-180, -140)
        mask_input.setXYpos(140, -60)
        mask_dissolve.setXYpos(-180, 0)
        mask_switch.setXYpos(-180, 100)
        copy_metadata.setXYpos(-180, 200)
        output.setXYpos(-180, 300)
    finally:
        group.end()


def configure_filter_switch(group):
    register_callbacks()
    nuke = require_nuke()
    if group.Class() != "Group":
        raise ValueError("Filter Switch must be configured on a Group node.")

    _add_user_knob(group, nuke.Tab_Knob("filter_switch_tab", "Filter Switch"))

    marker = nuke.Boolean_Knob(_MARKER_KNOB, "")
    _add_user_knob(group, marker)
    group[_MARKER_KNOB].setValue(True)
    group[_MARKER_KNOB].setVisible(False)

    mask_flag = nuke.Boolean_Knob("mask_flag", "mask")
    _add_user_knob(group, mask_flag)
    group["mask_flag"].setValue(True)

    add_filter = nuke.PyScript_Knob(
        "add_filter",
        "Add Filter",
        "import pipeline_tools.filter_switch as _fs; _fs.add_filter_prompt_current()",
    )
    _add_user_knob(group, add_filter)

    filters = nuke.Multiline_Eval_String_Knob("filters", "filters", "")
    _add_user_knob(group, filters)

    selected_input = nuke.Int_Knob("selected_input", "")
    _add_user_knob(group, selected_input)
    group["selected_input"].setVisible(False)

    callback = "import pipeline_tools.filter_switch as _fs; _fs.on_knob_changed()"
    existing = group["knobChanged"].value().strip()
    if callback not in existing:
        group["knobChanged"].setValue("{0}\n{1}".format(existing, callback) if existing else callback)

    _delete_inner_nodes(group)
    _build_internal_graph(group)
    refresh_node(group)
    return group


def create_filter_switch():
    register_callbacks()
    nuke = require_nuke()
    group = nuke.nodes.Group()

    node_name = "Filter_Switch"
    try:
        group.setName(node_name, uncollide=True)
    except TypeError:
        group.setName(node_name)

    return configure_filter_switch(group)


try:
    register_callbacks()
except Exception:
    # Safe to ignore outside Nuke startup; callbacks will register on node create.
    pass
