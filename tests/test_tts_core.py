# -*- coding: utf-8 -*-
"""Tests for the pure audio-core helpers in tts_gui.

These cover the logic most likely to break silently: text/pause parsing, the
edge-tts parameter formatting, subtitle cue grouping and timing, and WAV
stitching. Nothing here touches the network or ffmpeg.
"""

import os
import sys
import wave

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tts_gui as core  # noqa: E402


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
class TestSettings:
    def test_missing_file_gives_empty_dict(self, tmp_path, monkeypatch):
        monkeypatch.setattr(core, "_settings_path",
                            lambda: str(tmp_path / "nope.json"))
        assert core.load_settings() == {}

    def test_corrupt_file_gives_empty_dict(self, tmp_path, monkeypatch):
        path = tmp_path / "settings.json"
        path.write_text("{not json", encoding="utf-8")
        monkeypatch.setattr(core, "_settings_path", lambda: str(path))
        assert core.load_settings() == {}

    def test_round_trip(self, tmp_path, monkeypatch):
        path = tmp_path / "sub" / "settings.json"
        monkeypatch.setattr(core, "_settings_path", lambda: str(path))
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
