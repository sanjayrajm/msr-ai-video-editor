"""Desktop application entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from app.bootstrap import ApplicationBootstrap


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("MSR AI Video Editor")
    app.setOrganizationName("MSR Tech")
    bootstrap = ApplicationBootstrap()
    try:
        window = bootstrap.start()
        window.show()
        code = app.exec()
        bootstrap.shutdown()
        return code
    except Exception as exc:
        bootstrap.shutdown()
        QMessageBox.critical(None, "Startup failed", f"The application could not start.\n\n{exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
