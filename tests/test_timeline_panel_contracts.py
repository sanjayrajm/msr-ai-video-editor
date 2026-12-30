"""Static contract checks for timeline panel actions.

These tests intentionally avoid importing the Qt panel module: Linux CI runners
may not have the system OpenGL/EGL libraries required by PySide6.
"""
import ast
from pathlib import Path


def _panel_class():
    panel_path = Path(__file__).resolve().parents[1] / "ui" / "timeline" / "panel.py"
    tree = ast.parse(panel_path.read_text(encoding="utf-8"))
    return next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "TimelinePanel"
    )


def test_every_registered_timeline_action_has_a_handler():
    panel_class = _panel_class()
    methods = {
        node.name for node in panel_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    registered = set()
    for node in ast.walk(panel_class):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr == "connect":
            callback = node.args[0] if node.args else None
            if isinstance(callback, ast.Attribute) and isinstance(callback.value, ast.Name):
                if callback.value.id == "self":
                    registered.add(callback.attr)

    toolbar = next(
        node for node in ast.walk(panel_class)
        if isinstance(node, ast.For)
        and isinstance(node.target, ast.Tuple)
        and len(node.target.elts) == 2
    )
    for callback in ast.walk(toolbar.iter):
        if isinstance(callback, ast.Attribute) and isinstance(callback.value, ast.Name):
            if callback.value.id == "self" and callback.attr.startswith("_"):
                registered.add(callback.attr)

    assert registered
    assert registered <= methods
    assert "_solo_track" in registered
    assert "_undo" in registered
    assert "_redo" in registered


def test_undo_and_redo_handlers_delegate_to_timeline_service():
    panel_class = _panel_class()
    methods = {
        node.name: node for node in panel_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    for name in ("_undo", "_redo"):
        calls = {
            node.func.attr
            for node in ast.walk(methods[name])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        }
        assert name.removeprefix("_") in calls



def test_nested_sequence_ui_actions_are_wired_and_persist_active_sequence():
    panel_class = _panel_class()
    methods = {
        node.name: node for node in panel_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    source = Path(__file__).resolve().parents[1] / "ui" / "timeline" / "panel.py"
    text = source.read_text(encoding="utf-8")

    assert "_create_child_sequence" in methods
    assert "_add_nested_sequence" in methods
    assert "_select_sequence" in methods
    assert "_save_active_sequence" in methods
    assert "Create child sequence" in text
    assert "Add nested sequence" in text
    assert "render_timeline_recursive" in text

    for name in ("_create_child_sequence", "_add_nested_sequence", "_select_sequence"):
        assert name in text
    save_calls = {
        node.func.attr
        for node in ast.walk(methods["_save_active_sequence"])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    assert "save_sequence" in save_calls



def test_nested_sequence_canvas_and_edit_actions_are_wired():
    root = Path(__file__).resolve().parents[1]
    canvas_source = (root / "ui" / "timeline" / "canvas.py").read_text(encoding="utf-8")
    panel_source = (root / "ui" / "timeline" / "panel.py").read_text(encoding="utf-8")
    panel_class = _panel_class()
    methods = {
        node.name for node in panel_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    assert "nested_sequence_refs" in canvas_source
    assert "nestedActivated" in canvas_source
    assert "nestedMoved" in canvas_source
    for name in ("_canvas_nested_select", "_canvas_nested_move", "_move_nested", "_trim_nested", "_delete_nested"):
        assert name in methods
    for label in ("Move nested", "Trim nested", "Delete nested"):
        assert label in panel_source
    for name in ("_move_nested", "_trim_nested", "_delete_nested"):
        method = next(node for node in panel_class.body if isinstance(node, ast.FunctionDef) and node.name == name)
        assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "SnapshotCommand" for node in ast.walk(method))
