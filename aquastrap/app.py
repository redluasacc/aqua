#!/usr/bin/env python3
from pathlib import Path
import sys

try:
    import tkinter as tk
except ModuleNotFoundError as error:
    print("Aquastrap requires Tkinter. Install python3-tk or python3-tkinter, then launch Aquastrap again.", file=sys.stderr)
    raise SystemExit(1) from error

from config_store import ConfigStore
from ui import SoberManagerApp


def main() -> int:
    app = SoberManagerApp(ConfigStore())
    icon_path = Path(__file__).with_name("images") / "AquaStrap" / "AquaStrap.png"
    if not icon_path.exists():
        icon_path = Path(__file__).with_name("icon.png")
    if icon_path.exists():
        try:
            app.iconphoto(True, tk.PhotoImage(file=str(icon_path)))
        except tk.TclError:
            pass
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
