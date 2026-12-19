"""Entry point for the attendguard GUI application.

Launches the Tkinter main window with the MVP presenter.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from attendguard.gui.controller import AttendGuardPresenter


def main() -> None:
    """Entry point for `attendguard gui` or `python3 -m attendguard.gui`."""
    root = tk.Tk()
    presenter = AttendGuardPresenter(root)
    root.mainloop()


if __name__ == "__main__":
    main()