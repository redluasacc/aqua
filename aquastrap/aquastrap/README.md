# Aquastrap — soft modernism, native to Tk

## Design manifesto

The reference contributes its best idea: a quiet sidebar beside clear, horizontal settings rows. It does **not** dictate the identity. This remains **Aquastrap**, not AppleBlox.

The ocean illustration, glossy blue buttons, repeated framed cards, and uniform rounded boxes are gone. In their place: ink-green **#171C1B**, mineral charcoal **#202725**, warm ivory **#F2EFE6**, sea-glass **#88BFB0**, and pale lichen **#C4DAA7**. Open sections, fine rules, asymmetric editorial numbering, and a single textured overview field establish hierarchy without a wall of cards.

**Space Grotesk** leads the display hierarchy, **Manrope** handles interface copy, and **IBM Plex Mono** identifies metadata. Installed-font detection supplies DejaVu/Liberation fallbacks; the application does not download fonts. A custom monoline icon family replaces unrelated pictograms. Pill-shaped primary actions contrast with quieter squircle secondary controls.

Motion uses an included **damped-spring integrator built on Tk `after()`**, not Framer Motion or a web wrapper. It drives switch travel, hover response, short page entrances, staggered section movement, and toast entrances. Restrained press displacement and a shifting primary-button gradient provide tactile feedback without turning a configuration tool into an animation demo.

## Included files

- `settings_window.py` — complete replacement for the supplied settings/application-shell module.
- `aquastrap_style.py` — all palette tokens, font selection, drawing utilities, spring animation, buttons, switches, sidebar items, scrolling, and notifications.
- `tests/test_ui.py` — native Tk smoke tests plus an isolated, in-memory visual preview.

**There are no omitted methods or `...` implementation placeholders.** Your existing application services remain dependencies, rather than being replaced by speculative implementations.

## Integrate into your existing project

1. Back up the original settings module.
2. Replace its contents with `settings_window.py`. **Retain the original filename** if other project files import it under a different name.
3. Put `aquastrap_style.py` in that same directory.
4. Keep the existing backend/support modules beside them, as in the original project:

   ```text
   app_config.py
   catalog.py
   config_store.py
   discord_rpc.py
   launch.py
   models.py
   presets.py
   sober_fonts.py
   theme.py
   ```

5. Start the application through your existing entry point. The public `SoberManagerApp(store)` and `SettingsView(master, store, app)` entry points are unchanged.

Only Python's standard library is used by the new UI. You still need Tkinter and whatever dependencies the existing application services already require. On Debian/Ubuntu, Tkinter can be installed with `sudo apt install python3-tk`.

### Fonts

For the intended typography, optionally install Space Grotesk, Manrope, and IBM Plex Mono through your normal font manager. No font files are bundled and no network requests are made. Without them, the UI selects available DejaVu/Liberation fonts automatically.

### Reduced motion

```sh
AQUASTRAP_REDUCED_MOTION=1 python YOUR_EXISTING_ENTRY_POINT.py
```

Set the environment variable before starting the application. Motion resolves immediately; controls and focus cues are retained.

## Preserved workflows

- Sober/Mocktail configuration loading, editing, saving, and existing store backup behaviour.
- General, graphics, appearance, and integration settings with their original configuration keys.
- FastFlag search, catalog selection, manual insertion, JSON import, value editing, deletion, and presets.
- The Sober font overlay picker and installation service.
- Aquastrap Discord app presence, periodic connection status, and the separate Sober in-game presence settings.
- Existing launcher entry, launch/about callbacks, and presence teardown on exit.

The redesign does not add fictional Bloxstrap SDK support or settings merely because the screenshot contains them.

## Interaction improvements

- Save/reload actions are now available in the FastFlag editor as well as settings pages.
- An unsaved-change indicator and discard confirmation protect reload, client switching, launcher navigation, and window closing.
- A proper multi-column, horizontally and vertically scrollable FastFlag table replaces space-padded listbox rows.
- JSON import rejects malformed `fflags` containers instead of importing the container itself as a flag.
- Cancelling a boolean value dialog no longer silently changes a flag to false. Manual JSON `null` remains a valid editable value.
- Client switching updates the displayed configuration path and attempts to restore the previous client if loading fails.
- Callbacks, variable traces, wheel bindings, and animation jobs are cleaned up with their owning widgets.
- Font installation and Aquastrap presence changes apply immediately, as in the original; configuration changes still require Save.

## Keyboard and layout

- **Tab / Shift+Tab**: move between controls.
- **Space / Enter**: activate focused custom buttons, switches, and navigation items.
- **Ctrl+S**: save configuration.
- **Ctrl+F**: open FastFlags and focus search.
- **Enter / double-click** on a selected FastFlag: edit.
- **Delete** on a selected FastFlag: request deletion.
- **Escape** in a sheet: cancel; focus returns to the previous control.
- Visible focus rings, 44px button/switch interaction regions, high-contrast copy, and automatic scroll-to-focused-control behaviour.
- Below 880px, the sidebar becomes an icon rail. On shorter windows its spacing also tightens so the launcher action remains reachable. The supported minimum settings window is 620 × 560.

### Platform boundaries, stated honestly

This is a **native desktop Tkinter UI**, not a mobile website. Compact windows are supported; iOS/Android deployment is not provided. Portable Tk does not expose CSS backdrop blur, 3D card transforms, browser-style letter spacing, or a native cross-platform screen-reader role API for custom Canvas controls. Floating sheets therefore use opaque, high-contrast surfaces rather than pretending to provide real frosted glass. Keyboard access is implemented, but full screen-reader conformance would need platform-specific accessibility work or a different toolkit.

The imported `launch.LauncherView` was not supplied. Its existing implementation, assets, and launch behaviour are deliberately reused, **not restyled**. This replacement overhauls the supplied settings shell, pages, dialogs, and controls; it does not claim to rewrite that missing module.

## Preview without application dependencies

From this directory:

```sh
python tests/test_ui.py --preview
```

The preview uses explicitly marked in-memory service doubles. It never writes Sober configuration, installs fonts, or connects to Discord. It is a visual harness, **not a replacement launcher or production backend**.

## Verification

```sh
python -m py_compile aquastrap_style.py settings_window.py tests/test_ui.py
python -m unittest discover -s tests -v
```

For headless Linux:

```sh
sudo apt install xvfb
xvfb-run -a python -m unittest discover -s tests -v
```

Six native UI smoke tests were run successfully under Xvfb. They cover every page at three window sizes, compact-sidebar footer visibility, setting changes/save/search, all three editor sheets and malformed JSON, keyboard switch activation/trace cleanup, client/path updates, boolean cancellation, and repeated view destruction/recreation. The tests use service doubles: actual Discord connectivity, real font overlay installation, and your project's concrete ConfigStore implementation still need testing in your full application environment.
