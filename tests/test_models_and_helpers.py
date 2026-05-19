# -*- coding: utf-8 -*-
import math
import unittest

from models.match import MatchData, MatchResult
from models.member import AttendanceStatus, MatchRecord, MemberData
from utils.helpers import format_date, format_number, format_percent, parse_match_name


class MatchModelTests(unittest.TestCase):
    def test_match_name_parsing_extracts_date_opponent_and_result(self):
        match = MatchData("1.10_剑染风禾_负")

        self.assertEqual(match.date, "1.10")
        self.assertEqual(match.opponent, "剑染风禾")
        self.assertEqual(match.result, MatchResult.LOSE)
        self.assertEqual(match.display_name, "剑染风禾")
        self.assertEqual(match.result_color, "#F44336")

    def test_match_round_trip_preserves_core_fields(self):
        match = MatchData("1.11_对手_胜", is_excluded=True, max_score=123)
        match.player_scores = {"玩家": 99}

        restored = MatchData.from_dict(match.to_dict())

        self.assertEqual(restored.name, match.name)
        self.assertEqual(restored.result, MatchResult.WIN)
        self.assertTrue(restored.is_excluded)
        self.assertEqual(restored.player_scores, {"玩家": 99})


class MemberModelTests(unittest.TestCase):
    def test_invalid_rating_falls_back_to_n(self):
        member = MemberData(name="玩家", rating="SSR")

        self.assertEqual(member.rating, "N")

    def test_match_record_round_trip_handles_unknown_attendance(self):
        record = MatchRecord.from_dict({
            "match_name": "场次",
            "score": "10",
            "attendance": "不存在的状态",
            "original_attendance": "请假",
            "raw_data": {"击败": 1},
        })

        self.assertEqual(record.attendance, AttendanceStatus.NORMAL)
        self.assertEqual(record.original_attendance, AttendanceStatus.LEAVE)
        self.assertEqual(record.to_dict()["raw_data"], {"击败": 1})

    def test_calculate_season_stats_respects_attendance_and_exclusions(self):
        member = MemberData(name="玩家")
        member.set_match_record(
            "正常场",
            100,
            AttendanceStatus.NORMAL,
            {"击败": 2, "对玩家伤害": 300, "对建筑伤害": 100, "治疗量": 50},
        )
        member.set_match_record("请假场", 0, AttendanceStatus.LEAVE)
        member.set_match_record("挂机场", 20, AttendanceStatus.AFK)
        member.set_match_record("缺勤场", 0, AttendanceStatus.ABSENT)
        member.set_match_record("不计入场", 999, AttendanceStatus.EXCLUDED)

        member.calculate_season_stats()

        self.assertEqual(member.season_avg_score, 100)
        self.assertEqual(member.season_avg_attendance, 50)
        self.assertEqual(member.season_avg_kills, 2)
        self.assertEqual(member.season_avg_damage, 400)
        self.assertEqual(member.season_avg_healing, 50)

    def test_safe_row_output_handles_nan_values(self):
        member = MemberData(name="玩家")
        member.season_avg_score = math.nan

        row = member.to_data_row([])

        self.assertEqual(row["平均数据"], "0")


class HelperTests(unittest.TestCase):
    def test_format_helpers_normalize_common_values(self):
        self.assertEqual(format_number("1,234.4"), "1,234")
        self.assertEqual(format_percent("66.6%"), "67%")
        self.assertEqual(format_date("2026-05-01 12:30:00"), "2026-05-01")

    def test_parse_match_name_handles_full_and_partial_names(self):
        full = parse_match_name("1.10_剑染风禾_负")
        partial = parse_match_name("剑染风禾")

        self.assertEqual(full["date"], "1.10")
        self.assertEqual(full["opponent"], "剑染风禾")
        self.assertEqual(full["result"], "负")
        self.assertEqual(full["display_name"], "剑染风禾")
        self.assertEqual(partial["display_name"], "剑染风禾")


if __name__ == "__main__":
    unittest.main()

