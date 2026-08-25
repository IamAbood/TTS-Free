# Changelog

All notable changes to Polyvox.

This project follows [Semantic Versioning](https://semver.org/).

---

## 2.1.1

### Added

- Author credit with a link to LinkedIn, on the Settings screen and in
  the README.

### Fixed

- **Copy and paste did nothing in the text box on a non-Latin keyboard
  layout.** Tk maps `<<Copy>>`/`<<Paste>>` to `<Control-Key-c>` and friends
  *by keysym*, and an Arabic (or Hebrew, or Cyrillic) layout sends a different
  keysym, so the virtual event never fired. They are now matched on the
  hardware keycode, which does not move with the layout.
- **Added a right-click menu** to the editor — Cut, Copy, Paste, Select all.
  There was none at all, which is how most people reach for paste.
- **The mouse wheel could get stuck over the text box.** Hovering the editor
  swallowed the scroll even when it had nothing left to scroll, so the page
  would not move. It now hands the scroll back once the editor reaches its
  end.
- Scrollbars no longer sit there permanently on content that fits.

### Changed

- **The form is now five tabs** — Voice, Text, Output, Recent, Settings —
  instead of one long scrolling column. Everything is reachable without
  scrolling at the default window size.
- **New Settings screen**: theme, a live list of which optional features are
  installed (with the `pip install` line for the ones that are not), version,
  voice count, and a shortcut to the settings folder.
- **Softer edges.** ttk has no border-radius, so the buttons are now drawn
  from nine-sliced rounded tiles generated at build time by
  `assets/make_widgets.py`. Panels lost their 1px outlines and read as raised
  surfaces instead.

---

## 2.1.0

Renamed, rebranded and re-themed. The app grew from an Arabic-only tool into
one that speaks 300+ voices across every language edge-tts offers, and the
name now says so.

### Changed

- **Renamed from Arabic TTS Studio to Polyvox** — *poly* (many) + *vox*
  (voice). The Arabic-specific features all stay; they are simply no longer
  the whole product.
- **New identity** — an "S" mark built from two arcs with sound rings
  radiating off it, drawn by `assets/make_icon.py` at build time. The app
  accent now matches the mark's indigo.
- **Light theme**, alongside the existing dark one, with a toggle in the
  header. Your choice is remembered, and the Windows title bar follows it.
- Header now carries the mark, the product name and a tagline.
- Sliders got a wider, solid handle; the progress bar was slimmed down.
- **Preview speaks the voice's own language.** The sample line was always
  Arabic, so auditioning a Spanish or Japanese voice told you nothing.
  Twenty languages have their own line; anything else gets English.

### Fixed

- The primary button's label failed WCAG AA against its own background
  (4.47:1). The dark accent was deepened to `#5850ec`, which clears it at
  5.6:1. Both palettes are now contrast-checked by the test suite.
- Closing the window no longer prints a Tcl error: the queued UI tick is
  cancelled rather than left to fire on a destroyed interpreter.

### Migration

- Settings move to `%APPDATA%\Polyvox` (`~/.config/polyvox`). Anything saved
  under the old name is read once and carried over, so nothing is lost.
- The built executable is now `Polyvox.exe`.

---

## 2.0.0

The engine moved into `tts_core.py`, shared by the desktop app and a real
command-line tool. Renders survive a flaky connection, run everywhere, and
work — with caveats — without any connection at all.

### Added

- **Command line** — `tts.py` is now a full CLI: every render option the app
  has, plus `--batch`, `--list-voices` and piped input.
- **Cross-platform playback** — Play and Preview work on macOS and Linux
  (`afplay` / `paplay` / `aplay` / `ffplay`), not just Windows.
- **Automatic retries** — transient network failures are retried three times
  with a widening delay, and network problems are now reported as such
  instead of sharing one catch-all error message.
- **Long-text chunking** — text over 1000 characters is split on sentence
  boundaries automatically, so one huge request cannot stall or fail.
- **Offline mode** *(optional, `pip install pyttsx3`)* — falls back to the
  system voices. Never selected automatically, and it warns when the machine
  has no voice matching the text's script.
- `__version__` as the single source of truth; the Windows version resource is
  generated from it at build time.
- `LICENSE` (MIT) and this changelog.
- GitHub Actions workflow: tagging `v*` builds the `.exe` and attaches it to a
  release with a published SHA-256.

### Changed

- `tts.py` was a minimal demo that had drifted from the app; it is now built on
  the same core and supports everything the app does.
- Playback of non-WAV formats hands off to the system player instead of
  silently doing nothing.

### Known limitations

- Offline mode produces no subtitles — SAPI gives no word timings.
- Offline Arabic needs the Windows Arabic language pack. Without it there is no
  Arabic system voice, and the app says so rather than mispronouncing the text.

---

## 1.2.0

Arabic-specific features — the ones that justify the name.

### Added

- **Numbers as Arabic words** — `2024` becomes `ألفان و أربع و عشرون`, `15%`
  becomes `خمس عشرة بالمئة`. **Preview spoken text** shows exactly what the
  voice will receive.
- **Separate voice for Latin text** — Arabic runs and embedded English runs go
  to different voices and are spliced together.
- **Diacritization** *(optional, `pip install mishkal`)* — adds tashkeel, always
  behind a before/after review. Not bundled: it adds ~100 MB and its output is
  only sometimes correct.
- **Batch mode** — a `.txt` file (one clip per line) or a folder of `.txt`
  files, rendered in one pass. A failing entry no longer sinks the batch.
- **Audio polish** — loudness normalization, silence trimming, and fades.
- **Recent files** — replay, reveal in the file manager, or restore the exact
  settings a render was made with.
- Right-to-left alignment when the text is predominantly Arabic.

### Fixed

- Trimming silence no longer slides subtitles out of sync. Trimming runs as two
  measured passes so the leading shift is known and subtracted from every cue.

---

## 1.1.0

Speed, formats and subtitles.

### Added

- **Parallel synthesis** — segments render concurrently instead of one at a
  time. Measured 4.1× faster on a 12-segment script.
- **Subtitles** — optional `.srt` alongside the audio, timed to the words
  actually spoken and correct across inserted pauses.
- **MP3 / M4A / OGG** output as well as WAV.
- **Cancel** — a running render can be stopped without killing the window.
- **Full voice catalog** — all 300+ Edge voices, searchable, Arabic listed
  first, with the built-in shortlist as an offline fallback.
- Settings persist between launches; keyboard shortcuts; Preview speaks the
  selected text when there is a selection.
- Test suite.

### Fixed

- The mouse wheel no longer scrolls the page out from under the text box, and
  the text box has its own scrollbar.
- Preview no longer collides with a second copy of the app, and playback is
  stopped before a file it holds open is overwritten.
- The output path is checked for writability *before* synthesis starts, not
  after.
- Overwriting an existing file now asks first.
- Background threads update the UI through a queue. Previously `after()` was
  called across threads, which registered callbacks that never reliably ran —
  the voice catalog silently never applied.

---

## 1.0.0

First release: voice picker, speed/volume/pitch, pause markers, WAV export,
dark theme, and a self-contained Windows `.exe`.
