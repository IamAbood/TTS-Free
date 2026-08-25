# -*- coding: utf-8 -*-
"""
Arabic TTS Studio — command line.

The same engine as the desktop app, without the window. Useful for scripting
and batch jobs.

Examples:
    python tts.py "مرحبا بك"
    python tts.py "مرحبا [pause] أهلا" -o hello.mp3 --format mp3
    python tts.py -f script.txt --srt --normalize --trim
    python tts.py --batch lines.txt --out-dir clips/ --format mp3
    python tts.py --list-voices ar

Setup:
    pip install -r requirements.txt
"""

import argparse
import os
import sys

from tts_core import (
    Cancelled,
    DEFAULT_PAUSES,
    FORMATS,
    VOICES,
    __version__,
    build_voice_catalog,
    diacritics_available,
    generate_wav,
    list_voices_sync,
    read_batch_entries,
    safe_filename,
    swap_extension,
)

DEFAULT_VOICE = "ar-EG-SalmaNeural"


def _print(text):
    """Print Arabic safely even on a legacy console codepage."""
    try:
        print(text)
    except UnicodeEncodeError:
        encoding = sys.stdout.encoding or "utf-8"
        print(text.encode(encoding, "replace").decode(encoding))


def build_parser():
    p = argparse.ArgumentParser(
        prog="tts.py",
        description="Turn text into speech with free Microsoft Edge voices.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Examples:")[1].split("Setup:")[0].rstrip()
        if "Examples:" in __doc__ else None,
    )
    p.add_argument("text", nargs="?", help="the text to speak")
    p.add_argument("-f", "--file", help="read the text from a file instead")
    p.add_argument("-o", "--output", help="output path (default: output.<format>)")
    p.add_argument("-v", "--voice", default=DEFAULT_VOICE,
                   help=f"voice id (default: {DEFAULT_VOICE})")
    p.add_argument("--secondary-voice",
                   help="voice for Latin-script runs inside Arabic text")
    p.add_argument("--format", choices=FORMATS, default="wav",
                   help="output format (default: wav)")

    p.add_argument("--rate", type=float, default=0, metavar="PCT",
                   help="speed change, -50 to 100 (default: 0)")
    p.add_argument("--volume", type=float, default=0, metavar="PCT",
                   help="volume change, -100 to 100 (default: 0)")
    p.add_argument("--pitch", type=float, default=0, metavar="HZ",
                   help="pitch change in Hz, -50 to 50 (default: 0)")

    p.add_argument("--srt", action="store_true", help="also write subtitles")
    p.add_argument("--numbers", action="store_true",
                   help="spell digits out as Arabic words")
    p.add_argument("--diacritics", action="store_true",
                   help="add tashkeel first (needs the optional mishkal)")
    p.add_argument("--normalize", action="store_true",
                   help="normalize loudness")
    p.add_argument("--trim", action="store_true",
                   help="trim silence from both ends")
    p.add_argument("--fade", type=float, default=0.0, metavar="SEC",
                   help="fade in and out over SEC seconds")

    p.add_argument("--batch", metavar="PATH",
                   help="a .txt file (one clip per line) or a folder of .txt")
    p.add_argument("--out-dir", help="where batch output goes")

    p.add_argument("--list-voices", nargs="?", const="", metavar="FILTER",
                   help="list available voices, optionally filtered")
    p.add_argument("-q", "--quiet", action="store_true",
                   help="only report errors")
    p.add_argument("--version", action="version",
                   version=f"Arabic TTS Studio {__version__}")
    return p


def do_list_voices(needle):
    """Print the voice catalog, falling back to the built-in list offline."""
    try:
        catalog = build_voice_catalog(list_voices_sync())
    except Exception:
        _print("Could not reach the voice list; showing the built-in one.\n")
        catalog = list(VOICES)
    needle = (needle or "").lower()
    shown = 0
    for label, vid in catalog:
        if needle and needle not in label.lower() and needle not in vid.lower():
            continue
        _print(f"  {vid:<34} {label}")
        shown += 1
    _print(f"\n{shown} voice{'s' if shown != 1 else ''}.")
    return 0


def read_input_text(args, parser):
    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as f:
                return f.read().strip()
        except OSError as e:
            parser.error(f"could not read {args.file}: {e}")
    if args.text:
        return args.text.strip()
    if not sys.stdin.isatty():  # piped input
        return sys.stdin.read().strip()
    parser.error("give some text, use --file, or pipe it in")


def render_options(args):
    return {
        "fmt": args.format,
        "subtitles": args.srt,
        "secondary_voice": args.secondary_voice,
        "numbers": args.numbers,
        "normalize": args.normalize,
        "trim_silence": args.trim,
        "fade": args.fade,
    }


def make_progress(quiet):
    if quiet:
        return None
    state = {"last": ""}

    def report(_fraction, message):
        if message != state["last"]:
            state["last"] = message
            _print(f"  {message}")

    return report


def apply_diacritics(text, quiet):
    from tts_core import add_diacritics

    if not diacritics_available():
        _print("Diacritization needs the optional 'mishkal' package.")
        _print("Install it with:  pip install mishkal")
        return None
    if not quiet:
        _print("  Adding diacritics...")
    return add_diacritics(text)


def run_single(args, text, parser):
    out = args.output or f"output.{args.format}"
    out = swap_extension(out, args.format)
    folder = os.path.dirname(os.path.abspath(out))
    if not os.path.isdir(folder):
        parser.error(f"no such folder: {folder}")

    result = generate_wav(
        text, args.voice, args.rate, args.volume, args.pitch,
        DEFAULT_PAUSES, out, progress=make_progress(args.quiet),
        **render_options(args))
    if not args.quiet:
        _print(f"Saved: {os.path.abspath(result['audio'])}")
        if result.get("subtitles"):
            _print(f"Saved: {os.path.abspath(result['subtitles'])}")
    return 0


def run_batch(args, parser):
    try:
        entries = read_batch_entries(args.batch)
    except OSError as e:
        parser.error(f"could not read {args.batch}: {e}")
    if not entries:
        parser.error(f"no usable entries in {args.batch}")

    dest = args.out_dir or "."
    os.makedirs(dest, exist_ok=True)

    written, failed = [], []
    for i, (hint, body) in enumerate(entries, start=1):
        stem = hint or safe_filename(body, i)
        out = os.path.join(dest, f"{stem}.{args.format}")
        if not args.quiet:
            _print(f"[{i}/{len(entries)}] {os.path.basename(out)}")
        try:
            generate_wav(body, args.voice, args.rate, args.volume, args.pitch,
                         DEFAULT_PAUSES, out, **render_options(args))
            written.append(out)
        except Exception as e:  # one bad entry must not sink the batch
            failed.append((stem, e))
            _print(f"    failed: {e}")

    _print(f"\n{len(written)} written to {os.path.abspath(dest)}"
           + (f", {len(failed)} failed." if failed else "."))
    return 1 if failed and not written else 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_voices is not None:
        return do_list_voices(args.list_voices)

    try:
        if args.batch:
            return run_batch(args, parser)

        text = read_input_text(args, parser)
        if args.diacritics:
            text = apply_diacritics(text, args.quiet)
            if text is None:
                return 1
        return run_single(args, text, parser)
    except Cancelled:
        _print("Cancelled.")
        return 130
    except ValueError as e:
        _print(f"Error: {e}")
        return 2
    except Exception as e:
        _print(f"Error: {e}")
        _print("If this looks like a network problem, check your connection "
               "(voices are generated online).")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        _print("\nInterrupted.")
        sys.exit(130)
