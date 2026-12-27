"""Application entry point using only Python's standard Tkinter GUI library."""

from __future__ import annotations

import sys


def main() -> int:
    try:
        import tkinter as tk
    except ImportError as exc:
        print(
            "Tkinter is required. On Linux, install the system package "
            "(for example: sudo apt install python3-tk).",
            file=sys.stderr,
        )
        print(f"Import error: {exc}", file=sys.stderr)
        return 2

    from .backends.factory import create_backend
    from .ui.main_window import MainWindow

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"Unable to open the Tkinter window: {exc}", file=sys.stderr)
        return 2

    window = MainWindow(root, create_backend())
    root.protocol("WM_DELETE_WINDOW", window.close)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
