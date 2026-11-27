# Changelog

## 0.1.0 — 2026-11-27

First public build. Works on the Venture emulator; **not yet tested on a Quest headset**.

### Localization

- TMP font injection with **LXGW WenKai** (SIL OFL 1.1, `data/FONT-LICENSE-OFL.txt`); the game's own
  `FaceInfo` metrics are preserved so text boxes do not clip.
- I2 language table, prefab/UI text and `global-metadata` string literals (equal-byte-length replacement).
- Runtime overlay (`libh3vr2zh.so`) translates strings assigned to `TMP_Text` / `UnityEngine.UI.Text`.
- Text and regex rules now live in an external `zh-CN.json` (`{"strings": …, "patterns": […]}`), so
  translation updates no longer require rebuilding the native library.

### Tooling

- GUI: extract / build / verify / install / restore, system-font picker, and a proofreading window.
- Proofreading window: live search, per-row autosave, `Ctrl+S` writes the whole table,
  batch replace over translations, import of in-game untranslated strings from `zh-cn.log`.
- Build includes the runtime layer by default; the NDK is only needed by maintainers
  (prebuilt `.so` ships in `scotland2-zh/prebuilt/`).
- `build` falls back to the newest pristine backup when pointed at an already-patched game.
- `install` compares files against existing backups by checksum, skips redundant ~2.6 GB copies and
  never stores a patched build as an "original".

### Fixes after first upload (same v0.1.0 archive, re-uploaded)

- The root `启动.bat` / `start.bat` exited immediately: the file contained Chinese comments, and `cmd`
  parses batch files in the OEM code page, so those lines turned into garbage commands and the `call`
  never ran. The launchers are now pure ASCII and call `h3vr2zh\start.bat` (ASCII path).

### Known issues

- WienRpedia side notes show the term path (`WienRpedia/Definitions/shotshell`) because the game ships
  only 22 `Definitions/*` entries; the referenced ones do not exist in the base game.
- `MONEY` in wrist-menu reward rows (`100 MONEY;`) is still English; other reward labels are translated.
- A few strings are baked into textures and cannot be translated.