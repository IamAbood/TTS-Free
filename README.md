# Arabic TTS Studio

Turn typed text into spoken audio with real Arabic neural voices, saved as a
`.wav` file. It uses Microsoft Edge's free voices — no API key, no account,
no cost.

![Arabic TTS Studio](assets/screenshot.png)

- Voice picker with instant preview (Egyptian, Saudi, UAE, Jordanian, Kuwaiti, English)
- Speed / volume / pitch sliders
- Pause markers you can drop into the text, with adjustable lengths
- Live progress bar, and play/stop for the result
- Dark interface, including the Windows title bar

---

## Before you start

| | |
|---|---|
| **Operating system** | 64-bit Windows 10 or 11 |
| **Install needed** | None — the `.exe` is fully self-contained |
| **Internet** | **Required.** The voices are generated on Microsoft's servers, so the app will not work offline |
| **Disk space** | ~50 MB |

---

## Part 1 — Running the app

### Step 1. Get the file

You need one file: **`Arabic TTS Studio.exe`**.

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

Choose one from the **Voice** dropdown at the top.

| Voice | Accent |
|---|---|
| Salma / Shakir | Arabic — Egyptian |
| Zariyah / Hamed | Arabic — Saudi |
| Fatima / Hamdan | Arabic — UAE |
| Sana | Arabic — Jordanian |
| Noura | Arabic — Kuwaiti |
| Aria / Guy | English — US |
| Sonia | English — UK |

### Step 2. Hear what it sounds like

Click **▶ Preview**. The app speaks a short fixed sample in the selected voice,
using your current speed/volume/pitch settings. This is the fastest way to
compare voices without generating a whole file.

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

### Step 6. Choose where to save

The **Output file** box already contains a path — by default, `output.wav`
right next to the app. Click **Browse...** to pick a different folder or name.

> If you generate twice without changing the name, the second run overwrites
> the first. Give each one its own filename to keep them.

### Step 7. Generate

Click **Generate WAV**.

The progress bar shows which part is being synthesized. Longer text takes
longer, since each segment is fetched from Microsoft's servers. When it
finishes, the status line turns green and shows where the file was saved.

### Step 8. Listen

Click **▶ Play** to hear the result, or **■ Stop** to stop playback. Your
`.wav` file is now saved and you can use it anywhere.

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
| **Play does nothing** | Playback is Windows-only. Check your volume — the `.wav` file itself is still saved correctly. |
| **Nothing is spoken for part of the text** | Check your pause markers are spelled exactly, including the square brackets. |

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

There is also a minimal command-line version with no window:

```
python tts.py
```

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
dist\Arabic TTS Studio.exe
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
| [tts_gui.py](tts_gui.py) | The app — GUI, audio generation, theming |
| [tts.py](tts.py) | Minimal command-line version |
| [tts_gui.spec](tts_gui.spec) | PyInstaller build recipe |
| [build.bat](build.bat) | One-command build |
| [assets/make_icon.py](assets/make_icon.py) | Draws `assets/icon.ico` (build-time only) |
| [requirements.txt](requirements.txt) | Runtime dependencies |


and now a text 