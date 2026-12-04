"""UI integration smoke tests with isolated in-memory application-service doubles.

Run on Linux: xvfb-run -a python -m unittest discover -s tests -v
Never writes real Sober settings, fonts, or Discord data.
"""

import importlib.util
import json
from pathlib import Path
import sys
import time
import tkinter as tk
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def module(name, **members):
    result = types.ModuleType(name)
    result.__dict__.update(members)
    return result


class Model:
    def __init__(self):
        self.settings = {}
        self.fflags = {}


class Settings:
    discord_enabled = False
    discord_app_id = ""
    discord_image_key = "aquastrap"

    @classmethod
    def load(cls):
        return cls()

    def save(self):
        pass


class Store:
    client = "Sober"
    path = Path("/preview/Sober/config.json")

    def __init__(self):
        self.model = Model()

    def load(self):
        result = Model()
        result.settings = self.model.settings.copy()
        result.fflags = self.model.fflags.copy()
        return result

    def save(self, model):
        self.model.settings = model.settings.copy()
        self.model.fflags = model.fflags.copy()
        return self.path

    def switch_client(self, client):
        self.client = client
        self.path = Path("/preview") / client / "config.json"


class Definition:
    def __init__(self, name="FIntExample", kind="int"):
        self.name = name
        self.value_type = kind
        self.choices = None
        self.minimum = 0
        self.category = "Graphics"
        self.description = "An example flag used only by the test harness."
        self.warning = ""

    def validate(self, value):
        return True, ""


class Launcher(tk.Frame):
    WIDTH, HEIGHT = 700, 500

    def __init__(self, master, **kwargs):
        super().__init__(master)


DEFINITIONS = {
    "close_on_leave": ("Close on leave", "Close Sober when you leave a game."),
    "use_libsecret": (
        "Secure credentials",
        "Store your session using the system keyring.",
    ),
    "use_opengl": ("Use OpenGL", "Choose the OpenGL rendering backend."),
    "enable_gamemode": ("GameMode", "Let Linux prioritise your game session."),
    "enable_hidpi": (
        "High-DPI display",
        "Scale the Sober interface for high-density screens.",
    ),
    "enable_mobile_home_screen": (
        "Mobile home screen",
        "Use the mobile home experience.",
    ),
    "use_console_experience": (
        "Console experience",
        "Use a controller-friendly interface.",
    ),
    "discord_rpc_enabled": ("Rich Presence", "Show your game activity on Discord."),
    "discord_rpc_show_join_button": (
        "Join button",
        "Let friends join your game from Discord.",
    ),
    "server_location_indicator_enabled": (
        "Server location",
        "Show a server’s geographic location when joining.",
    ),
    "allow_gamepad_permission": (
        "Controller access",
        "Allow Sober to use your gamepad.",
    ),
}


def load_subject():
    defs = [Definition(), Definition("FFlagExample", "bool")]
    replacements = {
        "app_config": module("app_config", AppSettings=Settings),
        "catalog": module(
            "catalog",
            FLAG_BY_NAME={d.name: d for d in defs},
            FLAG_DEFINITIONS=defs,
            SETTING_DEFINITIONS=DEFINITIONS,
        ),
        "config_store": module("config_store", ConfigStore=Store),
        "discord_rpc": module("discord_rpc", DiscordPresence=object),
        "launch": module("launch", LauncherView=Launcher),
        "models": module("models", SoberConfig=Model),
        "presets": module(
            "presets",
            PRESETS={
                "Low-end": {"FIntExample": 0},
                "Balanced": {"FIntExample": 2},
                "High fidelity": {"FIntExample": 5},
            },
            preset_values=lambda name: {"FIntExample": 2},
        ),
        "sober_fonts": module(
            "sober_fonts",
            FontOverlayError=RuntimeError,
            apply_font=lambda path: None,
            current_font=lambda: None,
        ),
        "theme": module("theme", APP_VERSION="preview"),
    }
    spec = importlib.util.spec_from_file_location(
        "aquastrap_test_subject", ROOT / "settings_window.py"
    )
    subject = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, replacements):
        spec.loader.exec_module(subject)
    return subject


UI = load_subject()


class NativeUiTests(unittest.TestCase):
    def setUp(self):
        self.root = UI.SoberManagerApp(Store())
        self.errors = []
        self.root.report_callback_exception = lambda *error: self.errors.append(error)
        self.root.show_settings()
        self.view = self.root.view
        self.pump()

    def pump(self, seconds=0.08):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def tearDown(self):
        self.root.destroy()
        self.assertEqual(self.errors, [])

    def test_all_pages_and_compact_layout(self):
        for size in ("1180x800", "620x560", "760x680"):
            self.root.geometry(size)
            for key in self.view.pages:
                self.view._show_page(key)
                self.pump(0.03)
                self.assertTrue(self.view.pages[key].winfo_ismapped())
            self.assertGreater(self.view.page_host.winfo_width(), 400)
            footer = self.view.side_footer
            self.assertLessEqual(
                footer.winfo_y() + footer.winfo_height(),
                self.view.sidebar.winfo_height(),
            )

    def test_save_toggle_and_search(self):
        self.assertFalse(self.view.dirty)
        self.view.setting_vars["use_opengl"].set(True)
        self.assertTrue(self.view.dirty)
        self.view.config_model.fflags.update({"FIntExample": 2, "Manual Flag": False})
        self.view._refresh_flags()
        self.assertEqual(len(self.view.flag_tree.get_children()), 2)
        self.view.search_var.set("manual")
        self.assertEqual(len(self.view.flag_tree.get_children()), 1)
        item = self.view.flag_tree.get_children()[0]
        self.view.flag_tree.selection_set(item)
        self.assertEqual(self.view._selected_name(), "Manual Flag")
        self.view._save()
        self.assertFalse(self.view.dirty)
        self.assertTrue(self.root.store.model.settings["use_opengl"])
        self.pump()

    def test_sheet_modes_and_validation(self):
        self.view._show_page("flags", animate=False)
        for mode in ("paste", "manual", "add"):
            self.view._show_inline_panel(mode)
            self.pump()
            dialogs = [
                w for w in self.view.winfo_children() if isinstance(w, tk.Toplevel)
            ]
            self.assertEqual(len(dialogs), 1)
            dialogs[0].close()
        editor = tk.Text(self.root)
        error = tk.Label(self.root)

        class Dialog:
            closed = False

            def close(self):
                self.closed = True

        dialog = Dialog()
        editor.insert("1.0", '{"fflags": false}')
        self.view._import_inline_json(editor, dialog, error)
        self.assertFalse(dialog.closed)
        self.assertIn("object", error.cget("text"))
        editor.delete("1.0", "end")
        editor.insert("1.0", '{"fflags": {"Manual": null}}')
        self.view._import_inline_json(editor, dialog, error)
        self.assertTrue(dialog.closed)
        self.assertIsNone(self.view.config_model.fflags["Manual"])

    def test_native_keyboard_switch(self):
        from aquastrap_style import Toggle

        var = tk.BooleanVar(self.root, value=False)
        control = Toggle(self.view, var)
        control.place(x=10, y=10)
        control.focus_force()
        self.pump()
        control.event_generate("<space>")
        self.pump()
        self.assertTrue(var.get())
        control.destroy()
        var.set(False)  # Removed trace must not access the dead canvas.
        self.pump()

    def test_client_switch_and_cancelled_boolean(self):
        self.view._switch_client("Mocktail")
        self.assertEqual(self.view.client_var.get(), "Mocktail")
        self.assertIn("Mocktail", self.view.path_var.get())
        with patch.object(UI.messagebox, "askyesnocancel", return_value=None):
            self.assertIs(
                self.view._value_dialog(Definition(kind="bool"), False), UI.CANCEL
            )
        with patch.object(UI.messagebox, "askyesnocancel", return_value=False):
            self.assertIs(self.view._value_dialog(Definition(kind="bool"), True), False)

    def test_repeated_view_cleanup(self):
        for _ in range(3):
            self.root.show_launcher()
            self.pump(0.03)
            self.root.show_settings("settings")
            self.pump(0.05)
        self.view = self.root.view
        self.pump(0.5)


if __name__ == "__main__":
    if "--preview" in sys.argv:
        root = UI.SoberManagerApp(Store())
        root.show_settings("integrations")
        root.title("Aquastrap · UI preview — in-memory demo data")
        root.mainloop()
    else:
        unittest.main()
