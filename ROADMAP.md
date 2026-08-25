# Polyvox — Roadmap

Three phases, each a shippable release. Phase 1 makes the existing app faster
and more useful; Phase 2 makes it specifically good at *Arabic*; Phase 3 makes
it a maintainable product rather than a single script.

Effort key: **S** ≈ under an hour · **M** ≈ a few hours · **L** ≈ a day or more

---

## Phase 1 — Faster, more capable, fewer sharp edges

**Target: v1.1** · Theme: get the most user-visible value out of code that
already exists. Nothing here requires a new dependency.

### 1.1 Parallel segment synthesis — **M**

`generate_wav` currently calls `asyncio.run()` once per text segment
([tts_gui.py:286](tts_gui.py#L286)), so every segment pays a full event-loop
setup plus a serial network round-trip.

- Restructure into a single `asyncio.run()` driving `asyncio.gather`
- Bound concurrency with `asyncio.Semaphore(4)` so the Edge endpoint doesn't throttle
- Progress callback must stay ordered — report *completed count*, not segment index

*Done when:* text with 10 pause markers generates 3–5× faster, and the progress
bar still advances monotonically.

### 1.2 SRT / VTT subtitle export — **M**

The highest feature-per-line win available. edge-tts already emits
`WordBoundary` events that are currently thrown away.

- Switch `_synth_mp3` from `communicate.save()` to iterating `communicate.stream()`
- Feed boundaries into `edge_tts.SubMaker`
- Offset each segment's timings by the accumulated duration of everything before
  it, **including inserted silences**
- Write `<output>.srt` alongside the audio; checkbox in the Output group

*Done when:* a multi-segment clip with pauses produces subtitles that stay in
sync to the end of the file.

*Depends on:* 1.1 (both rewrite the same synthesis loop — do them together).

### 1.3 Export formats beyond WAV — **S**

24 kHz mono WAV is ~14 MB for five minutes. ffmpeg is already bundled.

- Format dropdown: WAV · MP3 · M4A · OGG
- Keep the internal splice pipeline on WAV; encode once at the end
- Swap the file extension in the Output box when the format changes
- Update the `filedialog` filter in `_browse` to match

### 1.4 Cancel a running generation — **S**

Long jobs are currently uninterruptible short of killing the window.

- `threading.Event` checked between segments inside `generate_wav`
- Generate button becomes "Cancel" while a job runs
- Clean up temp segment files on cancel (the existing `finally` block covers this)

### 1.5 Bug fixes — **S** each

- **Mousewheel hijack** — `bind_all("<MouseWheel>")` at
  [tts_gui.py:525](tts_gui.py#L525) steals scroll from the text box. Bind to the
  canvas with `<Enter>`/`<Leave>` instead, and give the Text widget its own scrollbar.
- **Preview temp-file collision** — fixed path `tts_preview.wav`
  ([tts_gui.py:633](tts_gui.py#L633)) collides across instances, and re-previewing
  during playback can hit a Windows sharing violation. Call `_stop()` first; use a
  per-instance filename.
- **Regenerate-while-playing** — same lock issue on the output file. Stop playback
  before writing.
- **Output path not validated up front** — a bad or read-only destination only
  fails *after* every segment is synthesized. Check writability before starting.
- **Overwrite confirmation** — silent overwrite is documented in the README as
  expected; prompt, or auto-increment to `output2.wav`.
- **Dead code** — `self._preview_tmp` ([tts_gui.py:331](tts_gui.py#L331)) is
  assigned and never read.

### 1.6 Settings persistence — **S**

Voice, sliders, pause lengths, output folder, and format reset on every launch.

- JSON at `%APPDATA%\ArabicTTSStudio\settings.json`, written on close
- Missing or corrupt file falls back to current defaults, never crashes

### 1.7 Full voice catalog — **M**

[tts_gui.py:145](tts_gui.py#L145) hardcodes 11 voices; edge-tts exposes 400+.

- `edge_tts.list_voices()` on a background thread at startup
- Group by language, with a filter box
- Keep the current 11 as an offline fallback so the app still opens without network

### 1.8 Keyboard shortcuts — **S**

Ctrl+Enter generate · Ctrl+P preview · Space play/stop · Ctrl+S browse.

### 1.9 Preview the selected text — **S**

`_preview` always speaks a fixed sample. If there's a selection in the text box,
speak that instead — far more useful for checking one tricky phrase.

---

## Phase 2 — Actually good at Arabic

**Target: v1.2** · Theme: the features that justify the name. This is where the
tool stops being "a generic edge-tts GUI" and becomes worth choosing.

### 2.1 Diacritization (tashkeel) — **L**

The single biggest quality lever for Arabic. Undiacritized text forces the neural
voice to guess vowels, and it guesses wrong on ambiguous words.

- "Add diacritics" button using `mishkal` (or comparable)
- Show a before/after diff so the user can review before synthesizing
- Must be optional and reversible — never silently rewrite the user's text
- Evaluate the size cost first: this may need to be an optional download rather
  than bundled into the `.exe`

### 2.2 Mixed Arabic/English voice switching — **M**

Detect script runs and synthesize each with its matching voice, then splice.
`_stitch` ([tts_gui.py:242](tts_gui.py#L242)) already supports this — segments
just need a per-segment voice instead of one global voice.

- Extend `parse_text` to return `('text', str, voice_override)`
- Secondary "Latin-script voice" dropdown
- Toggle to disable, for users who want one voice throughout

### 2.3 Number and date normalization — **M**

"2024" and "15%" are read inconsistently. Expand to Arabic words before synthesis.
Preview the normalized text so the user can see what will actually be spoken.

### 2.4 RTL text display — **S**

The Text widget ([tts_gui.py:558](tts_gui.py#L558)) is always left-aligned.
Right-align when the content is predominantly Arabic.

### 2.5 Batch mode — **M**

Drop in a `.txt`, `.csv`, or folder; generate one file per line or per input file.
Useful for dubbing decks, flashcards, IVR prompts. The core is already a clean
function — this is mostly GUI plus a naming template.

### 2.6 Audio post-processing — **S** each

One ffmpeg filter string apiece, on the encode pass added in 1.3:

- Loudness normalization (`loudnorm`) — matters when mixing several voices
- Leading/trailing silence trim (`silenceremove`)
- Fade in / out

### 2.7 History panel — **M**

Last N generated files with re-play, open-containing-folder, and
regenerate-with-same-settings. Also softens the overwrite problem from 1.5.

### 2.8 SSML passthrough — **M**

An "advanced" mode accepting raw SSML — emphasis, per-word rate, phoneme
overrides — instead of only the three global sliders. Validate before sending so
a malformed tag produces a clear error rather than a network failure.

---

## Phase 3 — A real product

**Target: v2.0** · Theme: run everywhere, fail gracefully, ship repeatably.

### 3.1 Test suite — **M**

Currently zero tests. `parse_text`, `_signed_pct`, `_signed_hz`, and `_stitch`
are pure and trivially testable.

- `tests/` with pytest; start with the pure functions
- Add a network-mocked test for `generate_wav`'s segment ordering
- This should ideally land *before* the Phase 1 rewrites, as a safety net

### 3.2 Cross-platform playback — **M**

`winsound` is Windows-only, so Play and Preview are dead on macOS and Linux even
though generation works fine. Shell out to `afplay`/`aplay`, or use `simpleaudio`.

### 3.3 Network resilience — **S**

The Edge endpoint occasionally 403s or drops.

- Three retries with exponential backoff
- Distinguish network errors from ffmpeg errors in the dialog, instead of the
  current catch-all message

### 3.4 Long-text chunking — **S**

Very long single segments can fail or time out. Auto-split on sentence boundaries
above ~1000 characters, transparently.

### 3.5 Offline fallback — **M**

The app is completely non-functional without internet. A SAPI5 (`pyttsx3`)
fallback produces worse audio but keeps the app usable on a flaky connection.
Label it clearly in the UI so nobody mistakes it for the neural voices.

### 3.6 Shared core module — **S**

`tts.py` has drifted from the GUI — different voice list, no pause markers, no
sliders. Extract the audio core into `tts_core.py` and have both import it, or
document in the README that the CLI is intentionally minimal.

### 3.7 Release engineering — **M**

- `__version__` in one place, surfaced in the window title and `version_info.txt`
- `LICENSE` and `CHANGELOG.md` — currently nobody knows if they may use this
- GitHub Actions workflow: build the `.exe` on tag, attach to a release with a
  published SHA-256 so users can verify the download
- Optional: code signing, which also removes the SmartScreen warning documented
  in the README

---

## Phase 4 — Identity and interface

**Target: v2.1** · Theme: the app outgrew its name. It speaks 300+ voices
across every language edge-tts offers, and the interface should look like a
product rather than a utility.

### 4.1 Rename to Polyvox — **M**

*poly* (many) + *vox* (voice). The Arabic features stay; they are no longer
the whole product.

- Rename across code, build, CI, docs and the executable
- Settings move to `%APPDATA%\Polyvox`, reading the old location once so the
  rename does not reset anyone

### 4.2 Logo — **M**

An "S" (for Alsaou) built from two arcs, with sound rings radiating off it so
it reads as a voice rather than a monogram. Drawn procedurally at build time
by `assets/make_icon.py`.

*Done when:* it still reads at 32px, where an app icon actually lives.

### 4.3 Light theme and toggle — **L**

- Two palettes sharing one token set, switched at runtime from the header
- The Windows title bar follows the theme
- Choice is remembered between launches

### 4.4 Interface polish — **M**

- One 4px spacing scale instead of ad-hoc gaps
- Three button weights: primary, secondary, and a quiet tertiary
- Wider, solid slider handles; slimmer progress bar; footer separator

---

## Sequencing notes

- **1.1 and 1.2 must be done together** — both rewrite the synthesis loop.
- **3.1 (tests) is listed in Phase 3 but is best pulled forward** to just before
  1.1, so the parallelization rewrite has a safety net.
- **1.3 (encode pass) unblocks 2.6** — the post-processing filters attach to the
  same ffmpeg invocation.
- **2.1 (diacritization) is the only item with real dependency risk.** Prototype
  the library and check its packaged size before committing to it.

---

## Out of scope (for now)

- Cloud/paid TTS providers (ElevenLabs, Azure paid tier) — free-and-no-API-key is
  the whole premise
- Voice cloning
- A web version
- Real-time streaming playback while synthesizing

---

# TODO

## Phase 1 — v1.1  ✅ complete

- [x] **P1-0** Pull tests forward: pytest scaffold covering `parse_text`, `_signed_pct`, `_signed_hz`, `_stitch` *(safety net for the rewrites below)*
- [x] **P1-1** Parallel segment synthesis — single `asyncio.run` + `gather` + `Semaphore(4)`
- [x] **P1-2** SRT/VTT export with silence-aware timing offsets *(own composer, not `SubMaker` — see note)*
- [x] **P1-3** Export formats: WAV · MP3 · M4A · OGG (single encode pass at the end)
- [x] **P1-4** Cancel button — `threading.Event`, Generate ⇄ Cancel swap
- [x] **P1-5a** Fix mousewheel hijack; give the Text widget its own scrollbar
- [x] **P1-5b** Fix preview temp-file collision + stop playback before regenerating
- [x] **P1-5c** Fix output-file lock when regenerating during playback
- [x] **P1-5d** Validate output path writability *before* synthesis starts
- [x] **P1-5e** Overwrite confirmation (or auto-increment filename)
- [x] **P1-5f** Remove dead `self._preview_tmp`
- [x] **P1-6** Settings persistence to `%APPDATA%\ArabicTTSStudio\settings.json`
- [x] **P1-7** Full voice catalog via `list_voices()`, with filter + offline fallback
- [x] **P1-8** Keyboard shortcuts (Ctrl+Enter, Ctrl+P, Space, Ctrl+S)
- [x] **P1-9** Preview the selected text instead of the fixed sample
- [x] **P1-10** *(unplanned)* Fix cross-thread Tk updates — worker threads now
  hand work to the UI through a queue drained on the Tk thread

**Notes from the build:**

- `SubMaker` was dropped in favour of a local SRT composer. Its API has churned
  across edge-tts versions (`create_sub`/`generate_subs` → `feed`/`get_srt`) and
  it cannot express the per-segment time offsets that inserted silences need.
- edge-tts 7 defaults to `boundary="SentenceBoundary"`; word timings have to be
  requested explicitly, with a fallback for older versions that lack the argument.
- `root.after()` from a worker thread registers a callback but does not reliably
  wake the event loop, so the voice catalog silently never applied. All
  background→UI traffic now goes through `App._ui` / `App._pump`.

## Phase 2 — v1.2  ✅ complete (except 2.8, blocked)

- [x] **P2-1** Diacritization (tashkeel) with before/after review — *spike the library size first*
- [x] **P2-2** Mixed Arabic/English per-segment voice switching
- [x] **P2-3** Number and date normalization to Arabic words
- [x] **P2-4** RTL right-alignment when content is predominantly Arabic
- [x] **P2-5** Batch mode (`.txt` / `.csv` / folder → one file per entry)
- [x] **P2-6a** Loudness normalization (`loudnorm`)
- [x] **P2-6b** Leading/trailing silence trim (`silenceremove`)
- [x] **P2-6c** Fade in / out
- [x] **P2-7** History panel with replay, open-folder, regenerate
- [ ] **P2-8** SSML passthrough — **BLOCKED, not implementable via edge-tts**
- [x] **P2-9** *(unplanned)* Fix subtitle drift when trimming silence

**Notes from the build:**

- **2.8 is blocked.** edge-tts calls `escape(remove_incompatible_characters(text))`
  before building its own SSML envelope, so user SSML is XML-escaped and spoken
  aloud. Verified empirically: `<prosody rate="x-slow">hello</prosody>` comes back
  as the words `prosody`, `rate`, `=`, `x-slow`, `hello`, `/`, `prosody`. Delivering
  it would require either a fork of edge-tts's `mkssml`/`stream` path or talking to
  the endpoint directly — both out of proportion to the feature. The rate/volume/
  pitch sliders already cover what most SSML users want.
- **2.1 ships as an optional dependency, not bundled.** mishkal plus its
  dictionaries is ~102 MB installed against a ~50 MB app, and its output is only
  sometimes right (`مرحبا` → `مُرْحِبًا`, `كيف حالك` → `كَيْف حَالِكُ`, both wrong).
  The button is present but disabled unless `pip install mishkal` is done, and
  every result goes through a before/after review before it touches the text.
- **2.3 uses pyarabic** (1.7 MB, one small dep) and is a real requirement.
- **Trimming silence shifted subtitles late**, since cues are timed against the
  untrimmed audio. Trimming now runs as two measured passes so the head shift is
  known and subtracted from every cue.

## Phase 3 — v2.0  ✅ complete

- [x] **P3-1** Expand test suite; network-mocked `generate_wav` ordering test
- [x] **P3-2** Cross-platform playback (`afplay` / `aplay` / `simpleaudio`)
- [x] **P3-3** Retry with exponential backoff; distinguish network vs ffmpeg errors
- [x] **P3-4** Long-text chunking on sentence boundaries above ~1000 chars
- [x] **P3-5** Offline SAPI5 fallback, clearly labeled in the UI
- [x] **P3-6** Extract shared `tts_core.py`; reconcile `tts.py` with the GUI
- [x] **P3-7a** Single `__version__`, surfaced in title bar and `version_info.txt`
- [x] **P3-7b** Add `LICENSE` and `CHANGELOG.md`
- [x] **P3-7c** GitHub Actions: build `.exe` on tag, attach to release with SHA-256
- [ ] **P3-7d** *(optional, not done)* Code signing to clear the SmartScreen
  warning — needs a paid certificate, so it is the owner's call

**Notes from the build:**

- **3.6 restructure**: `tts_core.py` (867 lines) now holds everything that makes
  audio; `tts_gui.py` keeps the window and theming. `tts.py` was rewritten from a
  minimal demo into a full CLI on the same core — every render option plus
  `--batch`, `--list-voices` and piped stdin.
- **3.5 offline mode ships optional and never automatic.** pyttsx3 works, but a
  stock Windows install has only English SAPI voices — this machine reports just
  David and Zira. Rendering Arabic with an English voice would be worse than
  failing, so `offline_voice_for()` returns None when nothing matches the script
  and the app says so. Subtitles are unavailable offline (SAPI gives no word
  timings).
- **pyttsx3 hangs on a second `runAndWait()`** on the same engine — reproduced
  directly. Each segment now gets a fresh engine.
- **3.7a**: `__version__` in `tts_core.py` is the single source. The Windows
  version resource is generated from it by `assets/make_version.py` at build time,
  so it cannot drift.
- **LICENSE is MIT** as a conventional default — swap it if you want something
  else, since only the owner can make that call.

## Phase 4 — v2.1  ✅ complete

- [x] **P4-1** Rename to Polyvox everywhere, with settings migration
- [x] **P4-2** S-mark logo, generated at build time (`icon.ico`, `logo.png`,
  `logo48.png`, `wordmark.png`)
- [x] **P4-3** Light + dark themes with a header toggle, persisted
- [x] **P4-4** Spacing scale, button hierarchy, slider and footer polish
- [x] **P4-5** *(unplanned)* Preview now speaks the selected voice's own
  language instead of always Arabic
- [x] **P4-6** *(unplanned)* Fix WCAG AA failure on the primary button
- [x] **P4-7** *(unplanned)* Cancel the queued UI tick on close, so exiting
  no longer prints a Tcl error

**Notes from the build:**

- **Contrast is now enforced by tests.** `tests/test_theme.py` checks both
  palettes for WCAG AA on body text, AA-large on muted text, and 3:1 non-text
  contrast on accents and status colours. It caught the primary button at
  4.47:1 against white; the dark accent was deepened to `#5850ec` (5.6:1).
- **PIL draws an arc's width inward** from its bounding box, so round end caps
  placed on the nominal radius bulge outside the stroke. The logo's S looked
  lumpy until the bounding box was grown by half the stroke.
- **clam genuinely couples the Scale's parts.** A quiet track with an accent
  handle is not expressible: any `bordercolor` differing from `background`
  surfaces as grip lines across the handle. The handle was widened to 26px
  instead, which fixes the "stray block" look without fighting the theme.
- **Not restructured into tabs or a sidebar.** With seven groups stacked, the
  Output and Recent files sections still need scrolling on an 820px window.
  A notebook would fix it, but that is a layout decision, not a polish one.

### Still open

- [ ] **P4-8** Reduce vertical scrolling — the lower half of the form is below
  the fold. Tabs (Voice / Text / Output / Extras) are the obvious fix, and
  would be a deliberate layout change rather than more polish.
- [ ] **P3-7d** *(optional)* Code signing — needs a paid certificate
