import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from utils import units  # noqa: E402


class UnitsTestCase(unittest.TestCase):
    def test_temperature_conversion(self):
        self.assertEqual(units.format_temperature(-2.5), "−2.5 °C")
        self.assertEqual(units.format_temperature(0, "f"), "32 °F")
        self.assertEqual(units.format_temperature_short(-2.5), "−2°")

    def test_pressure_and_wind_conversion(self):
        self.assertEqual(units.format_pressure(1013), "1013 hPa")
        self.assertEqual(units.format_pressure(760, "mmhg"), "570 мм рт. ст.")
        self.assertEqual(units.format_wind(5, "kn"), "9.7 уз.")

    def test_catch_length_and_weight_conversion(self):
        self.assertEqual(units.format_length(45), "0.45 м")
        self.assertEqual(units.format_length(45, "cm"), "45 см")
        self.assertEqual(units.format_weight(3.75), "3.75 кг")
        self.assertEqual(units.format_weight(3.75, "g"), "3750 г")

    def test_settings_summary_uses_short_labels(self):
        self.assertEqual(units.summary(units.DEFAULT_UNITS), "°C · hPa · м/с")

    def test_empty_values_are_placeholders(self):
        self.assertEqual(units.format_length(0), "—")
        self.assertEqual(units.format_weight(None), "—")
        self.assertEqual(units.format_temperature(None), "—")


if __name__ == "__main__":
    unittest.main()
