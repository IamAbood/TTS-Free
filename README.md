<p align="center">
  <img src="assets/wordmark.png" alt="Polyvox" width="380">
</p>

<p align="center">
  <b>Every voice, every language.</b><br>
  Turn typed text into speech with 300+ real neural voices — no API key,
  no account, no cost.
</p>

<p align="center">
  <a href="https://www.linkedin.com/in/abdulkareem-alsaou/">
    <img src="https://img.shields.io/badge/Made%20by-Abdulkareem%20Alsaou-0a66c2?style=flat&logo=linkedin&logoColor=white" alt="Made by Abdulkareem Alsaou on LinkedIn">
  </a>
  <img src="https://img.shields.io/badge/license-MIT-4f46e5?style=flat" alt="MIT licensed">
  <img src="https://img.shields.io/badge/voices-322-4f46e5?style=flat" alt="322 voices">
</p>

<p align="center">
  <img src="assets/screenshot.png" alt="Polyvox in dark mode" width="330">
  <img src="assets/screenshot-light.png" alt="Polyvox in light mode" width="330">
  <img src="assets/screenshot-settings.png" alt="The Settings screen" width="330">
</p>

- Searchable picker covering every free Edge voice (300+, Arabic listed first)
- **Five screens** — Voice, Text, Output, Recent and Settings — so nothing
  hides below a scrollbar
- **Light and dark themes**, switchable from the header and remembered
- Speed / volume / pitch sliders, with preview of your own selected text
- Pause markers you can drop into the text, with adjustable lengths
- Exports **WAV, MP3, M4A or OGG** — optionally with a matching `.srt` subtitle file
- **Arabic text helpers** — spell numbers out as Arabic words, optional diacritics
- **Two voices at once** — Arabic text in an Arabic voice, embedded English in an English one
- **Batch mode** — a whole folder or one line per clip, rendered in one go
- **Audio polish** — loudness normalization, silence trimming, fade in/out
- Segments render in parallel, and a long job can be cancelled mid-run
- A Recent files list to replay, reveal, or restore the settings of any render
- A full command-line tool sharing the same engine
- Works on Windows, macOS and Linux from source

---

## Before you start

| | |
|---|---|
| **Operating system** | 64-bit Windows 10 or 11 for the `.exe`; the source runs on macOS and Linux too |
| **Install needed** | None — the `.exe` is fully self-contained |
| **Internet** | **Required.** The voices are generated on Microsoft's servers, so the app will not work offline |
| **Disk space** | ~50 MB |

---

## Part 1 — Running the app

### Step 1. Get the file

You need one file: **`Polyvox.exe`**.

If you built it yourself it is in the `dist` folder. If someone sent it to you,
save it anywhere you like — your Desktop or Documents folder is fine.

> The app saves your audio next to itself. If you put it somewhere Windows
> protects, like `C:\Program Files`, it still works — it just falls back to
> saving in your Documents folder instead.

### Step 2. Double-click it

That's the whole installation. There is nothing to set up.

### Step 3. Get past the blue warning screen

The first time you run it, Windows will likely show
**"Windows protected your PC"**.

1. Click **More info**
2. Click **Run anyway**

This appears because the app is not code-signed — a signing certificate is a
paid yearly subscription. It is not a sign that anything is wrong, and you will
only see it once per machine.

### Step 4. Wait a few seconds

The window takes about **3 seconds** to appear the first time, because the app
unpacks itself into a temporary folder. Nothing looks like it is happening
during this pause — that is normal. Later launches are quicker.

When the window opens, you're ready.

---

## Part 2 — Making your first audio file

### Step 1. Pick a voice

Choose one from the **Voice** dropdown at the top. Every free Edge voice is
listed — over 300 of them, with the Arabic ones first. Type in the **Filter**
box below the dropdown to narrow it down (try `Egypt`, `Female`, or `Saudi`).

| Voice | Accent |
|---|---|
| Salma / Shakir | Arabic — Egyptian |
| Zariyah / Hamed | Arabic — Saudi |
| Fatima / Hamdan | Arabic — UAE |
| Sana | Arabic — Jordanian |
| Noura | Arabic — Kuwaiti |
| Amina / Ismael | Arabic — Algerian |
| Laila / Ali | Arabic — Bahraini |
| Aria / Guy | English — US |
| Sonia | English — UK |

> The full list is fetched when the app starts. Without internet you still get
> the built-in shortlist above, so the app always opens.

### Step 2. Hear what it sounds like

Click **▶ Preview**. The app speaks a short sample in the selected voice, using
your current speed/volume/pitch settings. This is the fastest way to compare
voices without generating a whole file.

> **Tip:** select some of your own text first and Preview speaks *that* instead
> of the stock sample — handy for checking one awkward phrase.

### Step 3. Type your text

Click into the large text box and type or paste what you want spoken. Replace
the example text that is already there.

### Step 4. Add pauses (optional)

Put a marker anywhere in your text to insert a silence. Use the three buttons
above the text box to insert one at the cursor, or type it by hand.

| Marker | Default length |
|---|---|
| `[short-pause]` | 0.3 seconds |
| `[pause]` | 0.5 seconds |
| `[long-pause]` | 1.2 seconds |

Example:

```
مرحبا [pause] كيف حالك؟ [long-pause] أهلا وسهلا بك.
```

To change how long each one lasts, edit the numbers in the
**Pause lengths (seconds)** section. Any value from 0 to 10 seconds works.

### Step 5. Adjust the voice (optional)

| Slider | Range | What it does |
|---|---|---|
| **Speed** | −50% to +100% | Negative is slower, positive is faster |
| **Volume** | −100% to +100% | Quieter or louder |
| **Pitch** | −50 Hz to +50 Hz | Lower or higher voice |

Leave them all at 0 for the voice's natural sound.

### Step 6. Choose a format and where to save

Pick a **Format** — `wav`, `mp3`, `m4a` or `ogg`. WAV is uncompressed and large
(about 14 MB for five minutes); MP3 and M4A are roughly a tenth of that.

Tick **Also write subtitles (.srt)** if you want a subtitle file alongside the
audio, timed to the words actually spoken — inserted pauses included. It lands
next to the audio with the same name.

The **Output file** box already contains a path — by default, `output.wav`
right next to the app. Click **Browse...** to pick a different folder or name.
Changing the format updates the extension for you.

> If a file of that name already exists, the app asks before replacing it.

### Step 7. Generate

Click **Generate**.

The progress bar shows how many parts are done. Parts are fetched from
Microsoft's servers several at a time, so a long script with many pause markers
finishes several times faster than it used to. While it runs, the button turns
into **Cancel** — press it to stop and keep your existing file untouched. When
it finishes, the status line turns green and shows where the file was saved.

### Step 8. Listen

Click **▶ Play** to hear the result, or **■ Stop** to stop playback.
**Open folder** reveals the file in Explorer. Your audio is now saved and you
can use it anywhere.

### Step 9. Optional extras

**Numbers as Arabic words** — tick it and `2024` is spoken as
`ألفان و أربع و عشرون` instead of being guessed at. `15%` becomes
`خمس عشرة بالمئة`. Use **Preview spoken text** to see exactly what the voice
will receive before you generate.

**Separate voice for Latin text** — with this on, pick a second voice and any
English inside your Arabic is spoken by it. `عندي 3 كتب welcome to the studio`
renders the Arabic in Salma and the English in Aria, spliced seamlessly.

**Audio polish** — *Normalize loudness* evens out the level (useful when mixing
several voices), *Trim silence* removes the dead air at each end, and *Fade*
adds a fade in and out of the given length. Subtitle timings are corrected for
trimming automatically.

**Recent files** — every render is listed at the bottom. Double-click to play,
or use **Restore settings** to put the voice, sliders and text back exactly as
that file was made.

### Batch mode

Click **Batch from file / folder...** in the Output section to render many
clips at once. Two ways to supply the text:

| Input | Result |
|---|---|
| A `.txt` file | One audio file per line. Blank lines and lines starting with `#` are skipped. |
| A folder of `.txt` files | One audio file per `.txt`, keeping each file's name. |

You pick the destination folder, and every clip uses the voice, format and
polish settings currently on screen. If one entry fails the rest still finish,
and you get a summary of what did not work.

### Finding things

The work is split across five tabs:

| Tab | What's on it |
|---|---|
| **Voice** | The voice picker and filter, the second voice for Latin text, offline mode, and the speed/volume/pitch sliders |
| **Text** | The editor, pause-marker buttons, the Arabic helpers, and the pause lengths |
| **Output** | Format, subtitles, where to save, batch mode, and audio polish |
| **Recent** | Everything you have generated this session |
| **Settings** | Theme, which optional features are installed, and where your settings live |

Generate, Play and Stop stay at the bottom on every tab.

### Switching theme

The button in the top-right corner switches between light and dark. It shows
the theme you would move *to* — a sun while you are in dark, a moon while you
are in light. Your choice is remembered for next time, and the Windows title
bar follows it.

### Keyboard shortcuts

| Keys | Action |
|---|---|
| `Ctrl` + `Enter` | Generate |
| `Ctrl` + `P` | Preview |
| `Ctrl` + `S` | Browse for an output file |
| `Space` | Play / stop (when not typing) |

---

## Troubleshooting

| What you see | What to do |
|---|---|
| **"Windows protected your PC"** | Click **More info → Run anyway**. See Part 1, Step 3. |
| **Nothing happens after double-clicking** | Wait ~3 seconds — it is unpacking. If still nothing after 30 seconds, your antivirus may have quarantined it. |
| **Antivirus flags the file** | A known false positive for unsigned self-extracting apps. Allow the file, or build it yourself with `build.bat`. |
| **An error mentioning the network or connection** | The voices are generated online. Check your internet connection and try again. |
| **"Could not convert the audio"** | The bundled ffmpeg failed. The dialog shows its actual complaint — usually a full disk or a locked output file. |
| **Saved somewhere unexpected** | If the app sits in a protected folder, it saves to your Documents folder instead. The green status line always shows the full path it used. |
| **Cannot save / permission denied** | Use **Browse...** to pick a folder you own, such as Documents or Desktop. |
| **Ctrl+C / Ctrl+V do nothing in the text box** | Fixed in 2.1.1. If you are on an older build, use the right-click menu — Tk matched those shortcuts by keysym, which breaks on a non-Latin keyboard layout. |
| **Play does nothing** | Check your volume. On Linux, playback needs one of `paplay`, `aplay` or `ffplay` installed. Non-WAV formats open in your default player. |
| **A render failed once then worked** | Expected — transient network failures are retried automatically up to three times. |
| **"Could not reach the voice service"** | The network, not ffmpeg. Check your connection; the app already retried three times. |
| **No `.srt` was written** | Subtitles need the **Also write subtitles** box ticked before you generate. |
| **Subtitles drift out of sync** | Timings come from the voice itself and account for your pause markers. If they still look wrong, please open an issue with the text that caused it. |
| **Settings were not remembered** | They save when you close the window normally. Force-quitting skips the save. |
| **Nothing is spoken for part of the text** | Check your pause markers are spelled exactly, including the square brackets. |
| **"Add diacritics" is greyed out** | It needs the optional `mishkal` package — see below. It is not bundled. |
| **Numbers are read as digits** | Tick **Numbers as Arabic words**. It needs `pyarabic`, which `requirements.txt` installs. |
| **English inside Arabic sounds wrong** | Turn on **Separate voice for Latin text** and pick an English voice. |

---

## Part 3 — Running from the Python source

Only needed if you want to edit the code. Requires **Python 3.9 or newer**.

### Step 1. Install the dependencies

```
pip install -r requirements.txt
```

### Step 2. Run it

```
python tts_gui.py
```

### Using the command line

`tts.py` has everything the app does, without the window:

```
python tts.py "مرحبا بك"
python tts.py "مرحبا [pause] أهلا" -o hello.mp3 --format mp3 --srt
python tts.py -f script.txt --numbers --normalize --trim --fade 0.3
python tts.py --batch lines.txt --out-dir clips/ --format mp3
python tts.py --list-voices saudi
echo "أهلا وسهلا" | python tts.py -o piped.wav
```

`python tts.py --help` lists every option.

### Optional: offline mode

To keep working without an internet connection:

```
pip install pyttsx3
```

This uses the voices Windows itself has installed rather than the neural ones.
It sounds noticeably more robotic, and **produces no subtitles** — the system
speech API gives no word timings.

> **Arabic offline needs the Windows Arabic language pack.** A stock Windows
> install has only English voices, so there is nothing that can pronounce
> Arabic. The app checks and tells you rather than rendering Arabic in an
> English voice. Add it under Settings → Time & language → Language.

Offline mode is never selected for you — you have to tick it.

### Optional: Arabic diacritics

The **Add diacritics** button needs a package that is *not* bundled:

```
pip install mishkal
```

It is left out of the `.exe` on purpose. mishkal and its dictionaries add about
**100 MB** to a 50 MB app, and its output is only sometimes correct — it renders
`مرحبا` as `مُرْحِبًا` and `كيف حالك` as `كَيْف حَالِكُ`, both wrong. Because
wrong diacritics make the voice mispronounce words that it would otherwise have
guessed correctly, the feature always shows you a before/after comparison and
never rewrites your text without you accepting it.

### Step 3. Run the tests (optional)

```
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

The suite covers the parts that can break quietly — pause parsing, subtitle
timing and grouping, WAV stitching, settings, and the voice catalog. It needs
no network and no ffmpeg.

---

## Part 4 — Building the .exe yourself

### Step 1. Run the build script

Double-click **`build.bat`**, or run it from a terminal:

```
build.bat
```

It installs the build tooling, redraws the icon, and packages everything. This
takes a couple of minutes.

### Step 2. Collect your app

The finished file is:

```
dist\Polyvox.exe
```

Share that single file — it needs no Python and no install on the machine that
runs it.

### Doing it by hand instead

```
pip install -r requirements.txt pyinstaller pillow
python assets/make_icon.py
python -m PyInstaller --noconfirm tts_gui.spec
```

The build recipe lives in [tts_gui.spec](tts_gui.spec). Most of the ~50 MB is
ffmpeg (84 MB before compression), bundled so the app never depends on ffmpeg
being installed on the machine.

---

## What each file is

| File | Purpose |
|---|---|
| [tts_core.py](tts_core.py) | The engine — synthesis, Arabic text, subtitles, encoding |
| [tts_gui.py](tts_gui.py) | The desktop app — window, theming, interaction |
| [tts.py](tts.py) | Command-line tool, same engine |
| [tts_gui.spec](tts_gui.spec) | PyInstaller build recipe |
| [build.bat](build.bat) | One-command build |
| [assets/make_icon.py](assets/make_icon.py) | Draws `assets/icon.ico` (build-time only) |
| [assets/make_version.py](assets/make_version.py) | Stamps the Windows version resource (build-time only) |
| [.github/workflows/build.yml](.github/workflows/build.yml) | CI: tests, and builds the `.exe` on a tag |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each release |
| [LICENSE](LICENSE) | MIT |
| [requirements.txt](requirements.txt) | Runtime dependencies |
| [requirements-dev.txt](requirements-dev.txt) | Test dependencies |
| [tests/](tests/) | Test suite (`python -m pytest tests/ -q`) |
| [ROADMAP.md](ROADMAP.md) | Planned work, phase by phase |

---

## Author

**Abdulkareem Alsaou**
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Abdulkareem%20Alsaou-0a66c2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/abdulkareem-alsaou/)

Polyvox is MIT licensed — see [LICENSE](LICENSE). If you use it for something,
a link back is appreciated but not required.
