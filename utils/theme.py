"""Палитра приложения из макета at-anchor.

Тёмная морская тема: фон #08141C, поверхности #0E2230/#15303F,
границы #24475E, акцент #F5B544, бирюза #3CCFC0.
"""

from kivy.event import EventDispatcher
from kivy.properties import BooleanProperty, ColorProperty

_DARK = {
    "bg": [8 / 255, 20 / 255, 28 / 255, 1],
    "surface": [14 / 255, 34 / 255, 48 / 255, 1],
    "surface_alt": [21 / 255, 48 / 255, 63 / 255, 1],
    "border": [36 / 255, 71 / 255, 94 / 255, 1],
    "text": [232 / 255, 241 / 255, 245 / 255, 1],
    "muted": [143 / 255, 176 / 255, 194 / 255, 1],
    "accent": [245 / 255, 181 / 255, 68 / 255, 1],
    "accent_ink": [26 / 255, 20 / 255, 5 / 255, 1],
    "teal": [60 / 255, 207 / 255, 192 / 255, 1],
    "danger": [229 / 255, 115 / 255, 115 / 255, 1],
    "nav_active": [245 / 255, 181 / 255, 68 / 255, 0.16],
    "overlay": [8 / 255, 20 / 255, 28 / 255, 0.96],
}

_LIGHT = {
    "bg": [243 / 255, 247 / 255, 249 / 255, 1],
    "surface": [1, 1, 1, 1],
    "surface_alt": [233 / 255, 241 / 255, 245 / 255, 1],
    "border": [210 / 255, 224 / 255, 232 / 255, 1],
    "text": [16 / 255, 34 / 255, 46 / 255, 1],
    "muted": [92 / 255, 116 / 255, 132 / 255, 1],
    "accent": [224 / 255, 163 / 255, 46 / 255, 1],
    "accent_ink": [26 / 255, 20 / 255, 5 / 255, 1],
    "teal": [15 / 255, 140 / 255, 130 / 255, 1],
    "danger": [198 / 255, 40 / 255, 40 / 255, 1],
    "nav_active": [224 / 255, 163 / 255, 46 / 255, 0.18],
    "overlay": [243 / 255, 247 / 255, 249 / 255, 0.96],
}


class Palette(EventDispatcher):
    """Цвета, на которые подписаны все кастомные виджеты."""

    bg = ColorProperty(_DARK["bg"])
    surface = ColorProperty(_DARK["surface"])
    surface_alt = ColorProperty(_DARK["surface_alt"])
    border = ColorProperty(_DARK["border"])
    text = ColorProperty(_DARK["text"])
    muted = ColorProperty(_DARK["muted"])
    accent = ColorProperty(_DARK["accent"])
    accent_ink = ColorProperty(_DARK["accent_ink"])
    teal = ColorProperty(_DARK["teal"])
    danger = ColorProperty(_DARK["danger"])
    nav_active = ColorProperty(_DARK["nav_active"])
    overlay = ColorProperty(_DARK["overlay"])
    is_dark = BooleanProperty(True)

    def apply(self, dark: bool) -> None:
        source = _DARK if dark else _LIGHT
        for key, value in source.items():
            setattr(self, key, value)
        self.is_dark = dark


palette = Palette()
