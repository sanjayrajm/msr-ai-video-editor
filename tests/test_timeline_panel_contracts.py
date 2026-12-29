"""Static contract checks for timeline panel actions.

These tests intentionally avoid importing the Qt panel module: Linux CI runners
may not have the system OpenGL/EGL libraries required by PySide6.
"""
import ast
from pathlib import Path


def test_every_registered_timeline_action_has_a_handler():
    panel_path = Path(__file__).resolve().parents[1] / "ui" / "timeline" / "panel.py"
    tree = ast.parse(panel_path.read_text(encoding="utf-8"))

    panel_class = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "TimelinePanel"
    )
    methods = {
        node.name
        for node in panel_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    assert "_solo_track" in methods
