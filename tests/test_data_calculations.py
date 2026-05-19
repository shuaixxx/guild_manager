# -*- coding: utf-8 -*-
import unittest
from datetime import datetime

from config import DEFAULT_SECT_WEIGHTS
from services.data_calculations import (
    calculate_score,
    parse_flag_time,
    parse_join_date,
    parse_match_date,
    parse_number,
)


class DataCalculationTests(unittest.TestCase):
    def test_parse_number_handles_commas_spaces_and_invalid_values(self):
        self.assertEqual(parse_number("1,234  "), 1234)
        self.assertEqual(parse_number("bad"), 0)

    def test_parse_flag_time_handles_chinese_time_units(self):
        self.assertEqual(parse_flag_time("1分30秒"), 90)
        self.assertEqual(parse_flag_time("2分"), 120)
        self.assertEqual(parse_flag_time("45秒"), 45)
        self.assertEqual(parse_flag_time("12"), 12)

    def test_parse_match_date_infers_year_from_current_month(self):
        now = datetime(2026, 5, 1)

        self.assertEqual(parse_match_date("1.10_对手_胜", now), "2026-01-10")
        self.assertEqual(parse_match_date("12.26_对手_负", now), "2025-12-26")
        self.assertEqual(parse_match_date("2026-01-30_对手_胜", now), "2026-01-30")
        self.assertIsNone(parse_match_date("对手", now))

    def test_parse_join_date_normalizes_separators(self):
        self.assertEqual(parse_join_date("2026/05/01"), "2026-05-01")
        self.assertEqual(parse_join_date("2026.05.01"), "2026-05-01")
        self.assertIsNone(parse_join_date("2026-99-01"))

    def test_calculate_score_applies_weights_and_flag_rate(self):
        weights = {k: v.copy() for k, v in DEFAULT_SECT_WEIGHTS.items()}
        weights["青云门"]["p_damage"] = 2

        score = calculate_score(
            {
                "玩家伤害": 100,
                "建筑伤害": 50,
                "治疗量": 25,
                "持旗时间": "1分",
                "击败": 3,
                "助攻": 4,
            },
            "青云门",
            weights,
            0.5,
        )

        self.assertEqual(score, 312)


if __name__ == "__main__":
    unittest.main()

