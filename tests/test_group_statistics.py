# -*- coding: utf-8 -*-
import unittest

from models.member import AttendanceStatus, MemberData
from services.group_statistics import calculate_group_stats


class GroupStatisticsTests(unittest.TestCase):
    def test_calculates_season_and_latest_group_metrics(self):
        first = MemberData(name="一号", group="一团")
        first.set_match_record(
            "1.10_对手_胜",
            100,
            AttendanceStatus.NORMAL,
            {"击败": 2, "玩家伤害": 1000, "建筑伤害": 500, "治疗量": 100, "助攻": 3, "承受伤害": 50},
        )
        first.set_match_record(
            "1.11_对手_胜",
            200,
            AttendanceStatus.NORMAL,
            {"击败": 4, "玩家伤害": 2000, "建筑伤害": 1000, "治疗量": 200, "助攻": 6, "承受伤害": 100},
        )

        second = MemberData(name="二号", group="一团")
        second.set_match_record(
            "1.11_对手_胜",
            50,
            AttendanceStatus.AFK,
            {"击败": 1, "玩家伤害": 300, "建筑伤害": 100, "治疗量": 20, "助攻": 1, "承受伤害": 10},
        )

        third = MemberData(name="三号", group="一团")
        third.set_match_record("1.11_对手_胜", 0, AttendanceStatus.ABSENT)

        stats = calculate_group_stats(["一团"], [first, second, third], "1.11_对手_胜")
        group = stats["一团"]

        self.assertEqual(group["team_count"], 3)
        self.assertEqual(group["season_total_score"], 350)
        self.assertEqual(group["season_avg_score"], 350 / 3)
        self.assertEqual(group["season_total_damage"], 4900)
        self.assertEqual(group["last_total_score"], 250)
        self.assertEqual(group["last_avg_score"], 250 / 3)
        self.assertEqual(group["last_total_kills"], 5)
        self.assertEqual(group["last_avg_kills"], 5 / 3)


if __name__ == "__main__":
    unittest.main()

