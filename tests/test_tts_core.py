# -*- coding: utf-8 -*-
"""Tests for the pure audio-core helpers in tts_core.

These cover the logic most likely to break silently: text/pause parsing, the
edge-tts parameter formatting, subtitle cue grouping and timing, and WAV
stitching. Nothing here touches the network or ffmpeg.
"""

import asyncio
import os
import sys
import tempfile
import threading
import wave

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tts_core as core  # noqa: E402


DEFAULT_PAUSES = {"[short-pause]": 0.3, "[pause]": 0.5, "[long-pause]": 1.2}


# ---------------------------------------------------------------------------
# parse_text
# ---------------------------------------------------------------------------
class TestParseText:
    def test_plain_text_is_one_item(self):
        assert core.parse_text("hello world", DEFAULT_PAUSES) == [
            ("text", "hello world")
        ]

    def test_pause_splits_into_three_items(self):
        assert core.parse_text("a [pause] b", DEFAULT_PAUSES) == [
            ("text", "a"),
            ("pause", 0.5),
            ("text", "b"),
        ]

    def test_each_marker_maps_to_its_own_duration(self):
        items = core.parse_text(
            "a [short-pause] b [pause] c [long-pause] d", DEFAULT_PAUSES)
        assert [d for kind, d in items if kind == "pause"] == [0.3, 0.5, 1.2]

    def test_markers_are_case_insensitive(self):
        assert core.parse_text("a [PAUSE] b", DEFAULT_PAUSES) == [
            ("text", "a"),
            ("pause", 0.5),
            ("text", "b"),
        ]

    def test_leading_and_trailing_pauses_are_kept(self):
        items = core.parse_text("[pause] hi [pause]", DEFAULT_PAUSES)
        assert items[0] == ("pause", 0.5)
        assert items[-1] == ("pause", 0.5)

    def test_adjacent_pauses_both_survive(self):
        items = core.parse_text("a [pause][pause] b", DEFAULT_PAUSES)
        assert [k for k, _ in items] == ["text", "pause", "pause", "text"]

    def test_arabic_text_is_preserved(self):
        items = core.parse_text("مرحبا [pause] كيف حالك؟", DEFAULT_PAUSES)
        assert items[0] == ("text", "مرحبا")
        assert items[2] == ("text", "كيف حالك؟")

    def test_whitespace_only_text_yields_nothing(self):
        assert core.parse_text("   \n  ", DEFAULT_PAUSES) == []

    def test_unknown_marker_stays_as_text(self):
        items = core.parse_text("a [huge-pause] b", DEFAULT_PAUSES)
        assert items == [("text", "a [huge-pause] b")]


# ---------------------------------------------------------------------------
# edge-tts parameter formatting
# ---------------------------------------------------------------------------
class TestParamFormatting:
    @pytest.mark.parametrize("value,expected", [
        (0, "+0%"), (25, "+25%"), (-25, "-25%"),
        (0.4, "+0%"), (24.6, "+25%"), (-24.6, "-25%"), (100, "+100%"),
    ])
    def test_signed_pct(self, value, expected):
        assert core._signed_pct(value) == expected

    @pytest.mark.parametrize("value,expected", [
        (0, "+0Hz"), (12, "+12Hz"), (-12, "-12Hz"), (-0.2, "+0Hz"),
    ])
    def test_signed_hz(self, value, expected):
        assert core._signed_hz(value) == expected

    def test_edge_tts_accepts_the_formats(self):
        """edge-tts validates these with a regex, so keep them in its shape."""
        import re
        assert re.match(r"^[+-]\d+%$", core._signed_pct(-3))
        assert re.match(r"^[+-]\d+Hz$", core._signed_hz(-3))


# ---------------------------------------------------------------------------
# Subtitle timing and grouping
# ---------------------------------------------------------------------------
class TestTimestamps:
    @pytest.mark.parametrize("seconds,expected", [
        (0, "00:00:00,000"),
        (1.5, "00:00:01,500"),
        (61.25, "00:01:01,250"),
        (3661.007, "01:01:01,007"),
    ])
    def test_srt_timestamp(self, seconds, expected):
        assert core._fmt_timestamp(seconds) == expected

    def test_vtt_uses_a_dot_separator(self):
        assert core._fmt_timestamp(1.5, sep=".") == "00:00:01.500"

    def test_negative_clamps_to_zero(self):
        assert core._fmt_timestamp(-5) == "00:00:00,000"


def _w(start, end, text):
    return {"start": start, "end": end, "text": text}


class TestGroupCues:
    def test_no_words_gives_no_cues(self):
        assert core.group_cues([]) == []

    def test_short_run_becomes_one_cue(self):
        cues = core.group_cues([_w(0, 0.5, "hello"), _w(0.5, 1.0, "world")])
        assert len(cues) == 1
        assert cues[0]["text"] == "hello world"
        assert cues[0]["start"] == 0
        assert cues[0]["end"] == 1.0

    def test_long_gap_starts_a_new_cue(self):
        cues = core.group_cues(
            [_w(0, 0.5, "hello"), _w(5.0, 5.5, "world")], gap=0.7)
        assert [c["text"] for c in cues] == ["hello", "world"]

    def test_char_limit_starts_a_new_cue(self):
        words = [_w(i * 0.3, i * 0.3 + 0.3, "word") for i in range(20)]
        cues = core.group_cues(words, max_chars=20)
        assert len(cues) > 1
        assert all(len(c["text"]) <= 20 for c in cues)

    def test_duration_limit_starts_a_new_cue(self):
        words = [_w(i * 1.0, i * 1.0 + 1.0, "w") for i in range(10)]
        cues = core.group_cues(words, max_duration=3.0, gap=99)
        assert all(c["end"] - c["start"] <= 3.0 + 1e-9 for c in cues)

    def test_sentence_end_breaks_the_cue(self):
        cues = core.group_cues(
            [_w(0, 0.4, "Hi."), _w(0.4, 0.8, "Bye")], gap=99)
        assert [c["text"] for c in cues] == ["Hi.", "Bye"]

    def test_arabic_question_mark_breaks_the_cue(self):
        cues = core.group_cues(
            [_w(0, 0.4, "حالك؟"), _w(0.4, 0.8, "أهلا")], gap=99)
        assert len(cues) == 2

    def test_cues_stay_in_order_and_do_not_overlap(self):
        words = [_w(i * 0.5, i * 0.5 + 0.5, f"w{i}") for i in range(30)]
        cues = core.group_cues(words, max_chars=15)
        for a, b in zip(cues, cues[1:]):
            assert a["end"] <= b["start"]


class TestCompose:
    def test_srt_shape(self):
        srt = core.compose_srt([{"start": 0.0, "end": 1.5, "text": "hello"}])
        assert srt.splitlines()[:3] == [
            "1", "00:00:00,000 --> 00:00:01,500", "hello"]

    def test_srt_indices_increment(self):
        srt = core.compose_srt([
            {"start": 0.0, "end": 1.0, "text": "a"},
            {"start": 1.0, "end": 2.0, "text": "b"},
        ])
        assert "\n1\n" in "\n" + srt
        assert "\n2\n" in srt

    def test_empty_cue_list_is_empty_string(self):
        assert core.compose_srt([]) == ""

    def test_vtt_has_a_header_and_dot_timestamps(self):
        vtt = core.compose_vtt([{"start": 0.0, "end": 1.5, "text": "hi"}])
        assert vtt.startswith("WEBVTT")
        assert "00:00:00.000 --> 00:00:01.500" in vtt


class TestOffsetWords:
    def test_ticks_convert_to_seconds(self):
        raw = [{"offset": core.TICKS_PER_SECOND, "duration": core.TICKS_PER_SECOND // 2,
                "text": "hi"}]
        words = core.offset_words(raw, 0.0)
        assert words[0]["start"] == 1.0
        assert words[0]["end"] == 1.5

    def test_offset_shifts_every_word(self):
        raw = [{"offset": 0, "duration": core.TICKS_PER_SECOND, "text": "hi"}]
        words = core.offset_words(raw, 10.0)
        assert words[0]["start"] == 10.0
        assert words[0]["end"] == 11.0


# ---------------------------------------------------------------------------
# WAV stitching
# ---------------------------------------------------------------------------
def _make_wav(path, seconds, value=b"\x01\x00"):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(core.CHANNELS)
        w.setsampwidth(core.SAMPWIDTH)
        w.setframerate(core.FRAMERATE)
        w.writeframes(value * int(seconds * core.FRAMERATE))


class TestStitch:
    def test_single_wav_round_trips(self, tmp_path):
        src = tmp_path / "a.wav"
        out = tmp_path / "out.wav"
        _make_wav(src, 0.5)
        core._stitch([("wav", str(src))], str(out))
        assert core.wav_duration(str(out)) == pytest.approx(0.5, abs=1e-3)

    def test_silence_adds_exact_duration(self, tmp_path):
        out = tmp_path / "out.wav"
        core._stitch([("silence", 1.0)], str(out))
        assert core.wav_duration(str(out)) == pytest.approx(1.0, abs=1e-3)

    def test_durations_are_additive(self, tmp_path):
        a, b, out = tmp_path / "a.wav", tmp_path / "b.wav", tmp_path / "o.wav"
        _make_wav(a, 0.4)
        _make_wav(b, 0.6)
        core._stitch(
            [("wav", str(a)), ("silence", 0.5), ("wav", str(b))], str(out))
        assert core.wav_duration(str(out)) == pytest.approx(1.5, abs=1e-3)

    def test_output_keeps_the_declared_format(self, tmp_path):
        out = tmp_path / "out.wav"
        core._stitch([("silence", 0.1)], str(out))
        with wave.open(str(out), "rb") as w:
            assert w.getnchannels() == core.CHANNELS
            assert w.getsampwidth() == core.SAMPWIDTH
            assert w.getframerate() == core.FRAMERATE

    def test_silence_is_actually_silent(self, tmp_path):
        out = tmp_path / "out.wav"
        core._stitch([("silence", 0.05)], str(out))
        with wave.open(str(out), "rb") as w:
            assert set(w.readframes(w.getnframes())) == {0}


# ---------------------------------------------------------------------------
# Output path handling
# ---------------------------------------------------------------------------
class TestOutputPath:
    @pytest.mark.parametrize("fmt,ext", [
        ("wav", ".wav"), ("mp3", ".mp3"), ("m4a", ".m4a"), ("ogg", ".ogg"),
    ])
    def test_swap_extension(self, fmt, ext):
        assert core.swap_extension("C:/x/out.wav", fmt) == "C:/x/out" + ext

    def test_swap_extension_adds_one_when_missing(self):
        assert core.swap_extension("C:/x/out", "mp3") == "C:/x/out.mp3"

    def test_swap_extension_leaves_dots_in_the_stem_alone(self):
        assert core.swap_extension("C:/x/my.file.wav", "mp3") == "C:/x/my.file.mp3"


# ---------------------------------------------------------------------------
# Settings persistence
# ---------------------------------------------------------------------------
@pytest.fixture
def isolated_settings(tmp_path, monkeypatch):
    """Point both the current and legacy settings paths somewhere empty."""
    current = tmp_path / "current" / "settings.json"
    legacy = tmp_path / "legacy" / "settings.json"
    monkeypatch.setattr(core, "_settings_path", lambda: str(current))
    monkeypatch.setattr(core, "_legacy_settings_path", lambda: str(legacy))
    return current, legacy


class TestSettings:
    def test_missing_file_gives_empty_dict(self, isolated_settings):
        assert core.load_settings() == {}

    def test_corrupt_file_gives_empty_dict(self, isolated_settings):
        current, _ = isolated_settings
        current.parent.mkdir(parents=True)
        current.write_text("{not json", encoding="utf-8")
        assert core.load_settings() == {}

    def test_round_trip(self, isolated_settings):
        core.save_settings({"voice": "ar-EG-SalmaNeural", "speed": 10})
        assert core.load_settings() == {"voice": "ar-EG-SalmaNeural", "speed": 10}

    def test_save_never_raises_on_a_bad_path(self, monkeypatch):
        monkeypatch.setattr(core, "_settings_path",
                            lambda: "\x00://invalid/settings.json")
        core.save_settings({"a": 1})  # must not raise


# ---------------------------------------------------------------------------
# Voice catalog
# ---------------------------------------------------------------------------
class TestVoiceCatalog:
    def test_label_from_voice_metadata(self):
        voice = {
            "ShortName": "ar-EG-SalmaNeural",
            "Gender": "Female",
            "Locale": "ar-EG",
            "FriendlyName": "Microsoft Salma Online (Natural) - Arabic (Egypt)",
        }
        assert core.voice_label(voice) == "Arabic (Egypt) - Female - Salma"

    def test_label_falls_back_to_locale_without_a_friendly_name(self):
        voice = {"ShortName": "ar-EG-SalmaNeural", "Gender": "Female",
                 "Locale": "ar-EG", "FriendlyName": ""}
        assert core.voice_label(voice) == "ar-EG - Female - Salma"

    def test_arabic_voices_sort_first(self):
        voices = [
            {"ShortName": "en-US-AriaNeural", "Gender": "Female",
             "Locale": "en-US", "FriendlyName": "x - English (US)"},
            {"ShortName": "ar-EG-SalmaNeural", "Gender": "Female",
             "Locale": "ar-EG", "FriendlyName": "y - Arabic (Egypt)"},
            {"ShortName": "de-DE-KatjaNeural", "Gender": "Female",
             "Locale": "de-DE", "FriendlyName": "z - German (Germany)"},
        ]
        ordered = core.build_voice_catalog(voices)
        assert ordered[0][1].startswith("ar-")
        assert ordered[1][1].startswith("en-")

    def test_catalog_entries_are_label_id_pairs(self):
        voices = [{"ShortName": "ar-EG-SalmaNeural", "Gender": "Female",
                   "Locale": "ar-EG", "FriendlyName": "y - Arabic (Egypt)"}]
        (label, vid), = core.build_voice_catalog(voices)
        assert vid == "ar-EG-SalmaNeural"
        assert "Salma" in label

    def test_deprecated_voices_are_dropped(self):
        voices = [
            {"ShortName": "ar-EG-SalmaNeural", "Gender": "Female",
             "Locale": "ar-EG", "FriendlyName": "y - Arabic (Egypt)",
             "Status": "GA"},
            {"ShortName": "ar-EG-OldNeural", "Gender": "Male",
             "Locale": "ar-EG", "FriendlyName": "y - Arabic (Egypt)",
             "Status": "Deprecated"},
        ]
        assert len(core.build_voice_catalog(voices)) == 1

    def test_fallback_catalog_is_never_empty(self):
        assert len(core.VOICES) >= 10


# ---------------------------------------------------------------------------
# Communicate construction
# ---------------------------------------------------------------------------
class TestMakeCommunicate:
    def test_requests_word_boundaries_for_subtitles(self):
        """edge-tts 7 defaults to SentenceBoundary, far too coarse for subs."""
        c = core._make_communicate("hi", "en-US-AriaNeural",
                                   "+0%", "+0%", "+0Hz", True)
        assert c.tts_config.boundary == "WordBoundary"

    def test_skips_boundaries_when_not_needed(self):
        c = core._make_communicate("hi", "en-US-AriaNeural",
                                   "+0%", "+0%", "+0Hz", False)
        assert c.tts_config.boundary == "SentenceBoundary"

    def test_falls_back_when_boundary_is_unsupported(self, monkeypatch):
        """Older edge-tts has no `boundary` argument and must still work."""
        real = core.edge_tts.Communicate

        def no_boundary(*args, **kwargs):
            if "boundary" in kwargs:
                raise TypeError("unexpected keyword argument 'boundary'")
            return real(*args, **kwargs)

        monkeypatch.setattr(core.edge_tts, "Communicate", no_boundary)
        c = core._make_communicate("hi", "en-US-AriaNeural",
                                   "+0%", "+0%", "+0Hz", True)
        assert c is not None


# ---------------------------------------------------------------------------
# Arabic text processing
# ---------------------------------------------------------------------------
class TestMapTextChunks:
    def test_markers_survive_a_transform(self):
        out = core.map_text_chunks("a [pause] b", str.upper)
        assert out == "A [pause] B"

    def test_every_marker_kind_survives(self):
        text = "x [short-pause] y [pause] z [long-pause] w"
        out = core.map_text_chunks(text, lambda s: "Q")
        assert "[short-pause]" in out and "[pause]" in out and "[long-pause]" in out

    def test_transform_sees_no_marker_text(self):
        seen = []
        core.map_text_chunks("a [pause] b", lambda s: seen.append(s) or s)
        assert not any("pause" in s for s in seen)


class TestArabicDetection:
    def test_pure_arabic(self):
        assert core.arabic_ratio("مرحبا") == 1.0

    def test_pure_latin(self):
        assert core.arabic_ratio("hello") == 0.0

    def test_no_letters_is_zero(self):
        assert core.arabic_ratio("123 !?") == 0.0

    def test_is_mostly_arabic(self):
        assert core.is_mostly_arabic("مرحبا بك hello")
        assert not core.is_mostly_arabic("hello world مرحبا")


class TestSplitByScript:
    def test_pure_arabic_is_one_run(self):
        assert core.split_by_script("مرحبا بك") == [("ar", "مرحبا بك")]

    def test_pure_latin_is_one_run(self):
        assert core.split_by_script("hello world") == [("latin", "hello world")]

    def test_mixed_splits_into_two(self):
        runs = core.split_by_script("مرحبا hello")
        assert [s for s, _ in runs] == ["ar", "latin"]

    def test_digits_do_not_fragment_a_run(self):
        runs = core.split_by_script("عندي 3 كتب")
        assert len(runs) == 1 and runs[0][0] == "ar"

    def test_punctuation_does_not_fragment_a_run(self):
        runs = core.split_by_script("hello, world!")
        assert len(runs) == 1

    def test_alternating_runs(self):
        runs = core.split_by_script("مرحبا hello أهلا world")
        assert [s for s, _ in runs] == ["ar", "latin", "ar", "latin"]

    def test_no_text_is_no_runs(self):
        assert core.split_by_script("   ") == []


class TestPlanSegments:
    def test_without_secondary_every_segment_uses_one_voice(self):
        plan = core.plan_segments("مرحبا hello", DEFAULT_PAUSES, "V1")
        assert plan == [("text", "مرحبا hello", "V1")]

    def test_secondary_voice_takes_the_latin_run(self):
        plan = core.plan_segments("مرحبا hello", DEFAULT_PAUSES, "AR", "EN")
        assert plan == [("text", "مرحبا", "AR"), ("text", "hello", "EN")]

    def test_pauses_are_preserved_between_voices(self):
        plan = core.plan_segments("مرحبا [pause] hello", DEFAULT_PAUSES,
                                  "AR", "EN")
        assert [p[0] for p in plan] == ["text", "pause", "text"]
        assert plan[0][2] == "AR" and plan[2][2] == "EN"

    def test_pause_items_stay_two_tuples(self):
        plan = core.plan_segments("a [pause] b", DEFAULT_PAUSES, "V")
        pause = [p for p in plan if p[0] == "pause"][0]
        assert len(pause) == 2 and pause[1] == 0.5

    def test_empty_text_plans_nothing(self):
        assert core.plan_segments("   ", DEFAULT_PAUSES, "V") == []


# ---------------------------------------------------------------------------
# Number normalization
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not core.numbers_available(), reason="pyarabic not installed")
class TestNormalizeNumbers:
    def test_integer_is_spelled_out(self):
        out = core.normalize_numbers("عندي 3 كتب")
        assert "3" not in out and "ثلاث" in out

    def test_arabic_indic_digits_are_handled(self):
        out = core.normalize_numbers("عندي ٣ كتب")
        assert "٣" not in out

    def test_percent_gets_its_word(self):
        assert "بالمئة" in core.normalize_numbers("15%")

    def test_thousands_separator_is_stripped(self):
        out = core.normalize_numbers("1,500")
        assert "," not in out and "ألف" in out

    def test_decimal_gets_a_separator_word(self):
        assert "فاصلة" in core.normalize_numbers("3.5")

    def test_markers_are_not_touched(self):
        out = core.normalize_numbers("3 [pause] 4")
        assert "[pause]" in out

    def test_text_without_numbers_is_unchanged(self):
        assert core.normalize_numbers("مرحبا بك") == "مرحبا بك"


class TestSpokenText:
    def test_disabled_leaves_text_alone(self):
        assert core.spoken_text("3 كتب", numbers=False) == "3 كتب"


# ---------------------------------------------------------------------------
# Post-processing filter chain
# ---------------------------------------------------------------------------
class TestBuildFilters:
    def test_nothing_enabled_is_empty(self):
        assert core.build_filters() == ""

    def test_normalize_uses_loudnorm(self):
        assert "loudnorm" in core.build_filters(normalize=True)

    def test_trim_reverses_to_reach_the_tail(self):
        chain = core.build_filters(trim_silence=True)
        assert chain.count("silenceremove") == 2
        assert chain.count("areverse") == 2

    def test_fade_needs_a_duration(self):
        assert core.build_filters(fade=1.0) == ""
        assert "afade" in core.build_filters(fade=1.0, duration=10)

    def test_fade_is_skipped_when_clip_is_too_short(self):
        assert core.build_filters(fade=1.0, duration=1.5) == ""

    def test_fade_out_starts_before_the_end(self):
        chain = core.build_filters(fade=2.0, duration=10)
        assert "afade=t=out:st=8" in chain

    def test_normalize_comes_after_trim(self):
        chain = core.build_filters(normalize=True, trim_silence=True)
        assert chain.index("silenceremove") < chain.index("loudnorm")


# ---------------------------------------------------------------------------
# Diacritization (optional dependency)
# ---------------------------------------------------------------------------
class TestDiacritics:
    def test_availability_is_a_bool(self):
        assert isinstance(core.diacritics_available(), bool)

    def test_missing_dependency_explains_how_to_install(self, monkeypatch):
        monkeypatch.setattr(core, "_tashkeel_engine", None)
        real_import = __builtins__["__import__"] if isinstance(__builtins__, dict) \
            else __builtins__.__import__

        def blocked(name, *a, **k):
            if name.startswith("mishkal"):
                raise ImportError("no mishkal")
            return real_import(name, *a, **k)

        monkeypatch.setattr("builtins.__import__", blocked)
        with pytest.raises(RuntimeError, match="pip install mishkal"):
            core.add_diacritics("مرحبا")


# ---------------------------------------------------------------------------
# Batch input
# ---------------------------------------------------------------------------
class TestSafeFilename:
    def test_uses_the_text_as_a_stem(self):
        assert core.safe_filename("hello world", 1) == "001_hello world"

    def test_strips_path_separators_and_wildcards(self):
        name = core.safe_filename(r'a/b\c:d*e?f"g<h>i|j', 2)
        assert not any(ch in name for ch in r'/\:*?"<>|')

    def test_collapses_whitespace_and_newlines(self):
        assert core.safe_filename("a\n\n  b\tc", 3) == "003_a b c"

    def test_truncates_long_text(self):
        assert len(core.safe_filename("x" * 500, 4)) <= 44

    def test_index_only_when_text_is_unusable(self):
        assert core.safe_filename("///", 5) == "005"

    def test_no_trailing_dot_or_space(self):
        # Windows silently rejects both at the end of a filename.
        assert not core.safe_filename("hello...", 6).endswith(".")
        assert not core.safe_filename("hello   ", 7).endswith(" ")

    def test_arabic_text_is_kept(self):
        assert "مرحبا" in core.safe_filename("مرحبا بك", 8)


class TestReadBatchEntries:
    def test_one_entry_per_line(self, tmp_path):
        f = tmp_path / "b.txt"
        f.write_text("one\ntwo\nthree\n", encoding="utf-8")
        assert [t for _, t in core.read_batch_entries(str(f))] == [
            "one", "two", "three"]

    def test_blank_lines_and_comments_are_skipped(self, tmp_path):
        f = tmp_path / "b.txt"
        f.write_text("one\n\n# a comment\ntwo\n", encoding="utf-8")
        assert len(core.read_batch_entries(str(f))) == 2

    def test_arabic_lines_round_trip(self, tmp_path):
        f = tmp_path / "b.txt"
        f.write_text("مرحبا\nأهلا\n", encoding="utf-8")
        assert [t for _, t in core.read_batch_entries(str(f))] == ["مرحبا", "أهلا"]

    def test_folder_of_txt_files(self, tmp_path):
        (tmp_path / "a.txt").write_text("first", encoding="utf-8")
        (tmp_path / "b.txt").write_text("second", encoding="utf-8")
        (tmp_path / "skip.md").write_text("ignored", encoding="utf-8")
        entries = core.read_batch_entries(str(tmp_path))
        assert [n for n, _ in entries] == ["a", "b"]
        assert [t for _, t in entries] == ["first", "second"]

    def test_folder_entries_use_the_filename_as_the_hint(self, tmp_path):
        (tmp_path / "greeting.txt").write_text("hi", encoding="utf-8")
        assert core.read_batch_entries(str(tmp_path))[0][0] == "greeting"

    def test_empty_files_in_a_folder_are_skipped(self, tmp_path):
        (tmp_path / "a.txt").write_text("   ", encoding="utf-8")
        assert core.read_batch_entries(str(tmp_path)) == []

    def test_empty_file_gives_no_entries(self, tmp_path):
        f = tmp_path / "b.txt"
        f.write_text("", encoding="utf-8")
        assert core.read_batch_entries(str(f)) == []


class TestFallbackCatalogConsistency:
    """The offline list must agree with what the live catalog would produce.

    When these drift, the dropdown visibly relabels itself as the catalog
    loads and any label-based lookup (like the secondary voice) breaks.
    """

    @pytest.mark.parametrize("label,vid", core.VOICES)
    def test_label_matches_the_voice_id(self, label, vid):
        name = vid.split("-")[-1].replace("Neural", "")
        assert label.endswith(f"- {name}")

    @pytest.mark.parametrize("label,vid", core.VOICES)
    def test_label_has_the_three_part_shape(self, label, vid):
        assert label.count(" - ") == 2

    @pytest.mark.parametrize("label,vid", core.VOICES)
    def test_label_is_what_voice_label_would_build(self, label, vid):
        locale_desc, gender, _ = label.split(" - ")
        rebuilt = core.voice_label({
            "ShortName": vid,
            "Gender": gender,
            "Locale": vid.rsplit("-", 1)[0],
            "FriendlyName": f"Microsoft X Online (Natural) - {locale_desc}",
        })
        assert rebuilt == label

    def test_default_secondary_voice_is_in_the_fallback_list(self):
        assert core.DEFAULT_SECONDARY_VOICE in [v for _, v in core.VOICES]

    def test_labels_are_unique(self):
        labels = [l for l, _ in core.VOICES]
        assert len(labels) == len(set(labels))


class TestShiftWords:
    def test_negative_shift_moves_earlier(self):
        words = [{"start": 2.0, "end": 3.0, "text": "hi"}]
        out = core.shift_words(words, -0.5)
        assert out[0]["start"] == 1.5 and out[0]["end"] == 2.5

    def test_never_goes_before_the_start_of_the_file(self):
        words = [{"start": 0.1, "end": 0.4, "text": "hi"}]
        out = core.shift_words(words, -5.0)
        assert out[0]["start"] == 0.0 and out[0]["end"] == 0.0

    def test_text_is_preserved(self):
        words = [{"start": 1.0, "end": 2.0, "text": "مرحبا"}]
        assert core.shift_words(words, 1.0)[0]["text"] == "مرحبا"

    def test_empty_input(self):
        assert core.shift_words([], -1.0) == []


class TestTrimIsNotDoubleApplied:
    """Trimming runs as its own measured pass, so build_filters must skip it."""

    def test_pipeline_filter_chain_excludes_trim(self):
        # This is the call generate_wav makes after trimming itself.
        chain = core.build_filters(normalize=True, trim_silence=False,
                                   fade=0.5, duration=10)
        assert "silenceremove" not in chain
        assert "loudnorm" in chain and "afade" in chain


# ---------------------------------------------------------------------------
# Long-text chunking
# ---------------------------------------------------------------------------
class TestChunkText:
    def test_short_text_is_one_chunk(self):
        assert core.chunk_text("hello there") == ["hello there"]

    def test_empty_text_is_no_chunks(self):
        assert core.chunk_text("   ") == []

    def test_long_text_is_split(self):
        text = ("هذا اختبار طويل جدا. " * 120).strip()
        chunks = core.chunk_text(text)
        assert len(chunks) > 1
        assert all(len(c) <= core.MAX_SEGMENT_CHARS for c in chunks)

    def test_sentences_are_kept_whole(self):
        text = ("This is a sentence. " * 100).strip()
        for chunk in core.chunk_text(text):
            assert chunk.rstrip().endswith(".")

    def test_arabic_full_stop_is_a_boundary(self):
        text = ("مرحبا بك في الاستوديو؟ " * 90).strip()
        chunks = core.chunk_text(text)
        assert len(chunks) > 1
        assert all(len(c) <= core.MAX_SEGMENT_CHARS for c in chunks)

    def test_nothing_is_lost(self):
        text = ("Sentence number one. " * 90).strip()
        joined = " ".join(core.chunk_text(text))
        assert joined.replace(" ", "") == text.replace(" ", "")

    def test_text_with_no_punctuation_still_splits(self):
        text = "word " * 500
        chunks = core.chunk_text(text)
        assert all(len(c) <= core.MAX_SEGMENT_CHARS for c in chunks)

    def test_a_single_unbreakable_run_is_hard_split(self):
        text = "x" * 2500
        chunks = core.chunk_text(text)
        assert all(len(c) <= core.MAX_SEGMENT_CHARS for c in chunks)
        assert "".join(chunks) == text

    def test_custom_limit(self):
        chunks = core.chunk_text("One. Two. Three. Four.", limit=10)
        assert all(len(c) <= 10 for c in chunks)

    def test_plan_segments_chunks_long_input(self):
        text = ("جملة قصيرة. " * 200).strip()
        plan = core.plan_segments(text, DEFAULT_PAUSES, "V")
        assert len(plan) > 1
        assert all(len(item[1]) <= core.MAX_SEGMENT_CHARS for item in plan)


# ---------------------------------------------------------------------------
# Retry / error classification
# ---------------------------------------------------------------------------
class TestRetryClassification:
    @pytest.mark.parametrize("exc", [
        ConnectionError("dropped"),
        TimeoutError("slow"),
        OSError("socket"),
    ])
    def test_transient_errors_are_retryable(self, exc):
        assert core._is_retryable(exc)

    def test_cancellation_is_never_retried(self):
        assert not core._is_retryable(core.Cancelled())

    def test_bad_input_is_never_retried(self):
        assert not core._is_retryable(ValueError("no text"))

    def test_edge_tts_errors_are_matched_by_name(self):
        for name in ("NoAudioReceived", "UnexpectedResponse", "WebSocketError"):
            exc = type(name, (Exception,), {})()
            assert core._is_retryable(exc), name

    def test_unrelated_errors_are_not_retried(self):
        assert not core._is_retryable(KeyError("nope"))


class TestRetryBehaviour:
    """The retry loop is driven directly, with no network involved."""

    def _job(self, tmp_path):
        return {"text": "hi", "voice": "v",
                "mp3": str(tmp_path / "a.mp3"), "wav": str(tmp_path / "a.wav")}

    def test_succeeds_without_retrying(self, tmp_path, monkeypatch):
        calls = []

        async def fake(job, *a, **k):
            calls.append(1)
            return [{"offset": 0, "duration": 1, "text": "hi"}]

        monkeypatch.setattr(core, "_stream_segment", fake)
        done = []
        result = asyncio.run(core._synth_one(
            self._job(tmp_path), "+0%", "+0%", "+0Hz", None,
            lambda: done.append(1), True))
        assert len(calls) == 1 and len(done) == 1 and len(result) == 1

    def test_retries_then_succeeds(self, tmp_path, monkeypatch):
        calls = []

        async def flaky(job, *a, **k):
            calls.append(1)
            if len(calls) < 3:
                raise ConnectionError("dropped")
            return []

        monkeypatch.setattr(core, "_stream_segment", flaky)
        monkeypatch.setattr(core, "RETRY_BASE_DELAY", 0)
        asyncio.run(core._synth_one(self._job(tmp_path), "+0%", "+0%", "+0Hz",
                                    None, lambda: None, False))
        assert len(calls) == 3

    def test_gives_up_as_a_network_error(self, tmp_path, monkeypatch):
        async def always_fails(job, *a, **k):
            raise ConnectionError("dropped")

        monkeypatch.setattr(core, "_stream_segment", always_fails)
        monkeypatch.setattr(core, "RETRY_BASE_DELAY", 0)
        with pytest.raises(core.NetworkError):
            asyncio.run(core._synth_one(self._job(tmp_path), "+0%", "+0%",
                                        "+0Hz", None, lambda: None, False))

    def test_non_retryable_fails_immediately(self, tmp_path, monkeypatch):
        calls = []

        async def bad(job, *a, **k):
            calls.append(1)
            raise KeyError("nope")

        monkeypatch.setattr(core, "_stream_segment", bad)
        with pytest.raises(core.NetworkError):
            asyncio.run(core._synth_one(self._job(tmp_path), "+0%", "+0%",
                                        "+0Hz", None, lambda: None, False))
        assert len(calls) == 1

    def test_cancellation_propagates_uncaught(self, tmp_path, monkeypatch):
        async def cancelled(job, *a, **k):
            raise core.Cancelled()

        monkeypatch.setattr(core, "_stream_segment", cancelled)
        with pytest.raises(core.Cancelled):
            asyncio.run(core._synth_one(self._job(tmp_path), "+0%", "+0%",
                                        "+0Hz", None, lambda: None, False))


# ---------------------------------------------------------------------------
# generate_wav end to end, with the network faked out
# ---------------------------------------------------------------------------
class FakeSynth:
    """Stands in for edge-tts: writes a marker file per segment.

    Segments deliberately finish out of order, which is what the real
    parallel path does — the point is that the result still assembles in
    the order the text was written.
    """

    def __init__(self, monkeypatch, seconds=0.5):
        self.seen = []
        self.seconds = seconds
        monkeypatch.setattr(core, "_stream_segment", self._stream)
        monkeypatch.setattr(core, "_mp3_to_wav", self._decode)

    async def _stream(self, job, rate, volume, pitch, cancel, want_boundaries):
        # Later segments answer first, to scramble completion order.
        await asyncio.sleep(0.01 * (5 - len(self.seen) % 5))
        self.seen.append(job["text"])
        with open(job["mp3"], "wb") as f:
            f.write(job["text"].encode("utf-8"))
        if not want_boundaries:
            return []
        ticks = core.TICKS_PER_SECOND
        return [{"offset": 0, "duration": int(ticks * self.seconds),
                 "text": job["text"]}]

    def _decode(self, mp3_path, wav_path):
        text = open(mp3_path, "rb").read().decode("utf-8")
        with wave.open(wav_path, "wb") as w:
            w.setnchannels(core.CHANNELS)
            w.setsampwidth(core.SAMPWIDTH)
            w.setframerate(core.FRAMERATE)
            w.writeframes(b"\x01\x00" * int(self.seconds * core.FRAMERATE))
        self.decoded = text


@pytest.fixture
def fake_synth(monkeypatch):
    return FakeSynth(monkeypatch)


class TestGenerateWavOrdering:
    def test_segments_assemble_in_text_order(self, tmp_path, fake_synth):
        out = str(tmp_path / "o.wav")
        core.generate_wav("one [pause] two [pause] three", "V", 0, 0, 0,
                          DEFAULT_PAUSES, out)
        # Three 0.5s segments plus two 0.5s pauses.
        assert core.wav_duration(out) == pytest.approx(2.5, abs=0.05)

    def test_every_segment_is_synthesized(self, tmp_path, fake_synth):
        out = str(tmp_path / "o.wav")
        core.generate_wav("one [pause] two [pause] three", "V", 0, 0, 0,
                          DEFAULT_PAUSES, out)
        assert sorted(fake_synth.seen) == ["one", "three", "two"]

    def test_subtitles_follow_the_written_order(self, tmp_path, fake_synth):
        out = str(tmp_path / "o.wav")
        result = core.generate_wav("one [pause] two [pause] three", "V", 0, 0, 0,
                                   DEFAULT_PAUSES, out, subtitles=True)
        body = open(result["subtitles"], encoding="utf-8").read()
        assert body.index("one") < body.index("two") < body.index("three")

    def test_pause_length_shows_up_in_cue_timings(self, tmp_path, fake_synth):
        out = str(tmp_path / "o.wav")
        result = core.generate_wav("one [long-pause] two", "V", 0, 0, 0,
                                   DEFAULT_PAUSES, out, subtitles=True)
        body = open(result["subtitles"], encoding="utf-8").read()
        # First segment is 0.5s, then a 1.2s pause: cue two starts at 1.7s.
        assert "00:00:01,700" in body

    def test_progress_reaches_one(self, tmp_path, fake_synth):
        seen = []
        core.generate_wav("a [pause] b", "V", 0, 0, 0, DEFAULT_PAUSES,
                          str(tmp_path / "o.wav"),
                          progress=lambda f, m: seen.append(f))
        assert seen[-1] == 1.0
        assert seen == sorted(seen), "progress must never go backwards"

    def test_empty_text_raises_before_any_work(self, tmp_path, fake_synth):
        with pytest.raises(ValueError):
            core.generate_wav("   ", "V", 0, 0, 0, DEFAULT_PAUSES,
                              str(tmp_path / "o.wav"))
        assert fake_synth.seen == []

    def test_secondary_voice_routes_each_run(self, tmp_path, monkeypatch):
        fake = FakeSynth(monkeypatch)
        voices = []
        original = fake._stream

        async def spy(job, *a, **k):
            voices.append((job["text"], job["voice"]))
            return await original(job, *a, **k)

        monkeypatch.setattr(core, "_stream_segment", spy)
        core.generate_wav("مرحبا hello", "AR", 0, 0, 0, DEFAULT_PAUSES,
                          str(tmp_path / "o.wav"), secondary_voice="EN")
        assert dict(voices) == {"مرحبا": "AR", "hello": "EN"}

    def test_temp_directory_is_cleaned_up(self, tmp_path, fake_synth):
        before = set(os.listdir(tempfile.gettempdir()))
        core.generate_wav("a [pause] b", "V", 0, 0, 0, DEFAULT_PAUSES,
                          str(tmp_path / "o.wav"))
        after = set(os.listdir(tempfile.gettempdir()))
        assert not [d for d in after - before if d.startswith("tts_studio_")]

    def test_cancel_stops_and_cleans_up(self, tmp_path, monkeypatch):
        FakeSynth(monkeypatch)
        cancel = threading.Event()
        cancel.set()
        with pytest.raises(core.Cancelled):
            core.generate_wav("a [pause] b", "V", 0, 0, 0, DEFAULT_PAUSES,
                              str(tmp_path / "o.wav"), cancel=cancel)
        leftover = [d for d in os.listdir(tempfile.gettempdir())
                    if d.startswith("tts_studio_")]
        assert leftover == []


class TestRenderOptionContract:
    """The GUI/CLI pass render options as **kwargs, so the names must line up.

    A stray key here fails only at render time, after the user has clicked
    Generate, so it is worth pinning down.
    """

    OPTION_KEYS = {"fmt", "subtitles", "secondary_voice", "numbers",
                   "normalize", "trim_silence", "fade"}

    def test_generate_wav_accepts_every_render_option(self):
        import inspect
        accepted = set(inspect.signature(core.generate_wav).parameters)
        assert self.OPTION_KEYS <= accepted

    def test_offline_does_not_leak_into_render_options(self):
        import inspect
        accepted = set(inspect.signature(core.generate_wav).parameters)
        # Offline is a routing decision, not something generate_wav takes.
        assert "offline" not in accepted

    def test_generate_offline_accepts_what_the_caller_passes(self):
        import inspect
        accepted = set(inspect.signature(core.generate_offline).parameters)
        assert {"pause_durations", "voice_id", "rate_pct", "volume_pct",
                "fmt", "progress"} <= accepted


class TestSettingsMigration:
    """Renaming the app must not silently reset everyone's preferences."""

    def test_legacy_settings_are_picked_up(self, isolated_settings):
        _, legacy = isolated_settings
        legacy.parent.mkdir(parents=True)
        legacy.write_text('{"voice": "ar-EG-SalmaNeural", "speed": 25}',
                          encoding="utf-8")
        assert core.load_settings()["speed"] == 25

    def test_current_settings_win_over_legacy(self, isolated_settings):
        current, legacy = isolated_settings
        for path, speed in ((current, 10), (legacy, 99)):
            path.parent.mkdir(parents=True)
            path.write_text('{"speed": %d}' % speed, encoding="utf-8")
        assert core.load_settings()["speed"] == 10

    def test_corrupt_current_still_falls_back_to_legacy(self, isolated_settings):
        current, legacy = isolated_settings
        current.parent.mkdir(parents=True)
        current.write_text("{broken", encoding="utf-8")
        legacy.parent.mkdir(parents=True)
        legacy.write_text('{"speed": 7}', encoding="utf-8")
        assert core.load_settings()["speed"] == 7

    def test_saving_never_writes_to_the_legacy_path(self, isolated_settings):
        current, legacy = isolated_settings
        core.save_settings({"speed": 1})
        assert current.exists() and not legacy.exists()

    def test_settings_dir_is_named_for_the_app(self):
        assert "polyvox" in core._settings_dir().lower()


class TestPreviewSamples:
    """Auditioning a voice should use that voice's own language."""

    def test_arabic_voice_gets_arabic(self):
        assert core.preview_sample_for("ar-EG-SalmaNeural") == core.PREVIEW_SAMPLES["ar"]

    def test_spanish_voice_gets_spanish(self):
        assert "prueba" in core.preview_sample_for("es-ES-ElviraNeural")

    def test_japanese_voice_gets_japanese(self):
        assert core.preview_sample_for("ja-JP-NanamiNeural") == core.PREVIEW_SAMPLES["ja"]

    def test_unknown_language_falls_back_to_english(self):
        assert core.preview_sample_for("xx-YY-NobodyNeural") == core.PREVIEW_SAMPLES["en"]

    def test_empty_voice_id_still_returns_something(self):
        assert core.preview_sample_for("").strip()
        assert core.preview_sample_for(None).strip()

    def test_every_sample_is_non_empty(self):
        for lang, text in core.PREVIEW_SAMPLES.items():
            assert text.strip(), lang

    def test_english_is_always_present_as_the_fallback(self):
        assert "en" in core.PREVIEW_SAMPLES
