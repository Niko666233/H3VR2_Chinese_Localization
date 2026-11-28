# Changelog

## 0.1.1 — 2026-11-28

Runtime + static fixes for the death screen, RecyclR / item labels and the VendOS panels.
**Tested on the Venture emulator only** — not yet installed or run on a Quest headset.

### Localization

- Magazine suffix in RecyclR / item labels now reads `名字（+30 发）`: the C# format literal
  `"{0} (+{1} rounds)"` is replaced byte-for-byte inside `global-metadata`.
- Level / biome / power-up / sosig `displayName` fields are translated **in place** (same object
  size, same 4-byte alignment). These assets carry a `ManagedReferencesRegistry` trailer that the
  strict TypeTree reader cannot finish, so they were skipped before — that is why the map name on
  the death screen stayed English.
- Rich-text aware runtime translation: a text such as `<color=#FFFFFF40>Free Play</color>` or
  `<color=#C30000>Killed By:  </color> Yourself` is now translated segment by segment with the tags
  preserved, instead of only matching when the whole string is a dictionary key.
- Case-insensitive dictionary fallback, so ALL-CAPS banners (`ACTIVE ALERT IN EFFECT`) match.
- `Footlong Base` → `Footlong 基地`; unknown-string log cap raised from 400 to 3000 entries so
  late-session misses (death screen, alert ticker) are no longer dropped.
- Mixed-language composites are translated again: the runtime no longer skips every string that
  already contains CJK (that made `Object 1| 名字（+30 发） |` stay half-English), it only skips
  strings with no ASCII letters at all.
- Pre-render sweep: `TMP_Text` / `TextMeshPro` / `TextMeshProUGUI` `OnPreRenderCanvas` now re-check
  the component's current text right before it renders, so text assigned without going through
  `set_text` / `SetText` (the death screen's `Time:` line, the alert ticker) still gets translated.
- Magazine names: `Škorpion 20rd .32ACP Magazine` → `Škorpion 20 发 .32ACP 弹匣`. Rules nested inside `{T:…}`
  now fall back to other rules, so the item name inside `Object 1| 名字（+30 发） |` is translated too.
- In-place field patches now also cover `_displayName` and magazine `_itemName` values (brand/caliber kept,
  `45rd` → `45 发`, `Magazine` → `弹匣`, `Bakelite` → `电木`). Two modes: padded (fills the 4-byte slot) and
  same-length (keeps the length prefix, pads with spaces). Every candidate is validated by re-reading the
  whole object field by field — if offsets or any other value move, the edit is dropped.
- Curated `tm.json` entries win over the magazine formula, so proofread names are what ends up in the data.
- `Footlong.Content.ItemSpawnerDef._itemName` is now translated through a full field rewrite (so the
  Chinese may be longer than the English): that field is display-only for RecyclR / the wrist menu,
  unlike `ItemDef._itemName` which is still left alone. Bare `NNrd` and `NNrd Coupled` magazine names
  (`STANAG Polymag 10rd`, `STANAG BBnB PentaMag 50rd`) now match the magazine formula, and curated
  `tm.json` entries still win.
- Death-screen killer line for sosig kills: the C# literal `" armed with {0}"` is replaced with
  `（使用{0}）` inside `global-metadata` (same byte length), so it reads `击杀者：香肠安保警卫 T2（使用AK-74）`
  instead of `T2 armed with AK-74`. A runtime rule `^(.+?) armed with (.+)$` covers the same pattern when it
  arrives as one string.
- Added hooks for `TMP_Text.SetTextInternal`, `OnPreRenderObject` (3D `TextMeshPro` has no
  `OnPreRenderCanvas`) and both `SetCharArray` overloads — the last one builds text straight from a
  `char[]` without ever touching a `string` setter, which is how the RecyclR row and the alert ticker
  were escaping every earlier hook. Whole-buffer calls only, so typewriter effects still work.
- New `{T:…}`-recursive rule for `名字（+N 发）` so the item name inside a suffixed label is translated.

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