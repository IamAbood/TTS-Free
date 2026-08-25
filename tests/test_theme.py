# -*- coding: utf-8 -*-
"""Tests for the Polyvox palette.

Importing tts_gui is safe without a display: it defines widgets but never
creates a Tk root at import time.
"""

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tts_gui as gui  # noqa: E402


HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


class TestThemes:
    def test_both_themes_exist(self):
        assert set(gui.THEMES) == {"dark", "light"}

    def test_default_theme_is_real(self):
        assert gui.DEFAULT_THEME in gui.THEMES

    def test_themes_define_the_same_tokens(self):
        """A token missing from one theme is a NameError on switching."""
        dark, light = gui.THEMES["dark"], gui.THEMES["light"]
        assert set(dark) == set(light)

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_every_value_is_a_hex_colour(self, name):
        for token, value in gui.THEMES[name].items():
            assert HEX.match(value), f"{name}.{token} = {value!r}"

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_use_theme_binds_every_token(self, name):
        gui.use_theme(name)
        for token, value in gui.THEMES[name].items():
            assert getattr(gui, token) == value
        gui.use_theme(gui.DEFAULT_THEME)

    def test_use_theme_returns_the_name(self):
        assert gui.use_theme("light") == "light"
        gui.use_theme(gui.DEFAULT_THEME)

    def test_switching_leaves_no_stale_values(self):
        gui.use_theme("dark")
        dark_bg = gui.BG
        gui.use_theme("light")
        assert gui.BG != dark_bg
        gui.use_theme("dark")
        assert gui.BG == dark_bg


def _luminance(hex_colour):
    """Relative luminance, per WCAG."""
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    channels = []
    for c in (r, g, b):
        channels.append(c / 12.92 if c <= 0.03928
                        else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


class TestContrast:
    """Body text has to stay readable on the surfaces it actually sits on."""

    @pytest.mark.parametrize("name", ["dark", "light"])
    @pytest.mark.parametrize("surface", ["BG", "CARD", "FIELD"])
    def test_body_text_meets_wcag_aa(self, name, surface):
        theme = gui.THEMES[name]
        assert _contrast(theme["TEXT"], theme[surface]) >= 4.5

    @pytest.mark.parametrize("name", ["dark", "light"])
    @pytest.mark.parametrize("surface", ["BG", "CARD"])
    def test_muted_text_meets_large_text_aa(self, name, surface):
        theme = gui.THEMES[name]
        assert _contrast(theme["TEXT_MUTED"], theme[surface]) >= 3.0

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_accent_button_label_is_readable(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["ON_ACCENT"], theme["ACCENT"]) >= 4.5

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_cancel_button_label_is_readable(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["ON_WARN"], theme["WARN"]) >= 3.0

    @pytest.mark.parametrize("name", ["dark", "light"])
    @pytest.mark.parametrize("token", ["OK", "WARN", "ERR"])
    def test_status_colours_are_legible_on_the_page(self, name, token):
        theme = gui.THEMES[name]
        assert _contrast(theme[token], theme["BG"]) >= 3.0

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_accent_is_visible_as_a_ui_component(self, name):
        # WCAG non-text contrast: controls need 3:1 against their background.
        theme = gui.THEMES[name]
        assert _contrast(theme["ACCENT"], theme["BG"]) >= 3.0

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_borders_are_discernible(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["BORDER"], theme["BG"]) >= 1.2

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_selected_text_is_readable(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["SELECT_FG"], theme["SELECT"]) >= 4.5


class TestBranding:
    def test_window_title_carries_the_product_name(self):
        assert "Polyvox" in gui.__doc__

    def test_no_stale_product_name_remains(self):
        source = open(gui.__file__, encoding="utf-8").read()
        assert "Arabic TTS Studio" not in source


class TestWidgetTiles:
    """The rounded button artwork is generated separately from the palette.

    Nothing at runtime notices if the two drift — the buttons simply render
    in last release's colour — so the link is asserted here instead.
    """

    @staticmethod
    def _roles():
        sys.path.insert(0, os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets"))
        import make_widgets
        return make_widgets.ROLES

    def test_tiles_cover_both_themes(self):
        assert set(self._roles()) == set(gui.THEMES)

    @pytest.mark.parametrize("theme", ["dark", "light"])
    def test_normal_button_matches_the_palette(self, theme):
        assert self._roles()[theme]["btn"]["normal"] == gui.THEMES[theme]["BTN"]

    @pytest.mark.parametrize("theme", ["dark", "light"])
    def test_hover_button_matches_the_palette(self, theme):
        assert self._roles()[theme]["btn"]["active"] == gui.THEMES[theme]["BTN_HOVER"]

    @pytest.mark.parametrize("theme", ["dark", "light"])
    def test_accent_button_matches_the_palette(self, theme):
        assert self._roles()[theme]["accent"]["normal"] == gui.THEMES[theme]["ACCENT"]

    @pytest.mark.parametrize("theme", ["dark", "light"])
    def test_cancel_button_matches_the_palette(self, theme):
        assert self._roles()[theme]["cancel"]["normal"] == gui.THEMES[theme]["WARN"]

    @pytest.mark.parametrize("theme", ["dark", "light"])
    def test_every_state_is_present(self, theme):
        for role, states in self._roles()[theme].items():
            assert set(states) == {"normal", "active", "pressed", "disabled"}, role

    def test_generated_tiles_exist_for_every_role(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        folder = os.path.join(root, "assets", "widgets")
        if not os.path.isdir(folder):
            pytest.skip("tiles not generated yet; run assets/make_widgets.py")
        for theme, roles in self._roles().items():
            for role, states in roles.items():
                for state in states:
                    name = f"{theme}-{role}-{state}.png"
                    assert os.path.exists(os.path.join(folder, name)), name


class TestAttribution:
    """The credit link is the one place the app points at a person."""

    def test_author_is_set(self):
        import tts_core
        assert tts_core.AUTHOR.strip()

    def test_author_url_is_the_linkedin_profile(self):
        import tts_core
        assert tts_core.AUTHOR_URL == (
            "https://www.linkedin.com/in/abdulkareem-alsaou/")

    def test_open_url_refuses_anything_that_is_not_http(self):
        # The opener must never be talked into launching a local path.
        import tts_core
        for bad in ("file:///C:/Windows/System32/calc.exe", "C:/evil.bat",
                    "javascript:alert(1)", "", None):
            assert tts_core.open_url(bad) is False

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_link_colour_is_readable_on_a_card(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["LINKEDIN"], theme["CARD"]) >= 4.5

    @pytest.mark.parametrize("name", ["dark", "light"])
    def test_link_hover_is_still_readable(self, name):
        theme = gui.THEMES[name]
        assert _contrast(theme["LINKEDIN_HOVER"], theme["CARD"]) >= 3.0
