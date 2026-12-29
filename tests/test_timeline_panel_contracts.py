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
        if isinstance(node.func, ast.Name) and node.func.id == "QPushButton":
            # The action toolbar is built from (label, self._handler) tuples.
            parent = node
            for candidate in ast.walk(panel_class):
                if isinstance(candidate, ast.For) and node in list(ast.walk(candidate.iter)):
                    parent = candidate
                    break
            for callback in ast.walk(parent):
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
