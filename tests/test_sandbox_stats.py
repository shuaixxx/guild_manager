# -*- coding: utf-8 -*-
import unittest

from models.member import AttendanceStatus, MemberData
from ui.panels.sandbox_stats import (
    calculate_zone_attendance_avg,
    calculate_zone_latest_avg,
    calculate_zone_season_avg,
    check_missing_roles,
    format_member_data_text,
    format_zone_stats_text,
    get_member_latest_status,
)


REQUIRED_ROLES = [
    "团长",
    "录像",
    "灵汐阁D",
    "灵汐阁",
    "天音阁",
    "天音阁N",
    "合欢派",
    "焚香谷",
    "鬼王宗D",
    "鬼王宗T",
]


class SandboxStatsTests(unittest.TestCase):
    def test_zone_averages_use_cards_as_group_source(self):
        first = MemberData(name="甲", sect="灵汐阁")
        first.season_avg_score = 100
        first.season_avg_attendance = 80
        first.set_match_record("最新场", 50, AttendanceStatus.NORMAL)

        second = MemberData(name="乙", sect="天音阁")
        second.season_avg_score = 200
        second.season_avg_attendance = 40
        second.set_match_record("最新场", 150, AttendanceStatus.NORMAL)

        outside = MemberData(name="丙", sect="合欢派")
        outside.season_avg_score = 999
        outside.season_avg_attendance = 100
        outside.set_match_record("最新场", 999, AttendanceStatus.NORMAL)

        cards = {
            "甲": {"group": "一团"},
            "乙": {"group": "一团"},
            "丙": {"group": "二团"},
        }
        members = {"甲": first, "乙": second, "丙": outside}

        self.assertEqual(calculate_zone_season_avg(cards, members, "一团"), 150)
        self.assertEqual(calculate_zone_latest_avg(cards, members, "一团", "最新场"), 100)
        self.assertEqual(calculate_zone_attendance_avg(cards, members, "一团"), 60)

    def test_member_latest_status_and_data_text_follow_attendance(self):
        member = MemberData(name="玩家")
        member.season_avg_score = 88
        member.season_avg_attendance = 75
        member.set_match_record("请假场", 0, AttendanceStatus.LEAVE)
        member.set_match_record("挂机场", 12, AttendanceStatus.AFK)

        self.assertEqual(format_member_data_text("season", member, "请假场"), ("赛季平均：88", "#aabbcc"))
        self.assertEqual(format_member_data_text("attendance", member, "请假场"), ("赛季考勤：75%", "#FFD700"))
        self.assertEqual(get_member_latest_status(member, "缺席场"), "absent")
        self.assertEqual(format_member_data_text("latest", member, "缺席场"), ("最新场次：未参加", "#FF6B6B"))
        self.assertEqual(format_member_data_text("latest", member, "请假场"), ("最新场次：请假", "#6B9BFF"))
        self.assertEqual(format_member_data_text("latest", member, "挂机场"), ("最新场次：12(挂)", "#FFA500"))

    def test_zone_stats_text_formats_empty_and_attendance_modes(self):
        self.assertEqual(format_zone_stats_text("season", 0, 100), "赛季平均：--")
        self.assertEqual(format_zone_stats_text("season", 123.9, 100), "赛季平均：123")
        self.assertEqual(format_zone_stats_text("latest", 100, 88.8), "最新场次：88")
        self.assertEqual(format_zone_stats_text("attendance", 100, 88, 66.6), "赛季考勤：66%")
        self.assertEqual(format_zone_stats_text("attendance", 100, 88, 0), "赛季考勤：--")

    def test_missing_roles_respects_leader_explicit_roles_and_base_sects(self):
        cards = {
            "团长玩家": {"group": "一团"},
            "录像玩家": {"group": "一团"},
            "灵D玩家": {"group": "一团"},
            "天N玩家": {"group": "一团"},
            "天音玩家": {"group": "一团"},
            "合欢玩家": {"group": "一团"},
            "焚香玩家": {"group": "一团"},
            "鬼D玩家": {"group": "一团"},
        }
        members = {
            "团长玩家": MemberData(name="团长玩家", sect="灵汐阁"),
            "录像玩家": MemberData(name="录像玩家", sect="青云门"),
            "灵D玩家": MemberData(name="灵D玩家", sect="灵汐阁"),
            "天N玩家": MemberData(name="天N玩家", sect="天音阁"),
            "天音玩家": MemberData(name="天音玩家", sect="天音阁"),
            "合欢玩家": MemberData(name="合欢玩家", sect="合欢派"),
            "焚香玩家": MemberData(name="焚香玩家", sect="焚香谷"),
            "鬼D玩家": MemberData(name="鬼D玩家", sect="鬼王宗"),
        }
        player_roles = {
            "录像玩家": "录像",
            "灵D玩家": "灵汐阁D",
            "天N玩家": "天音阁N",
            "鬼D玩家": "鬼王宗D",
        }

        missing = check_missing_roles(
            cards,
            members,
            player_roles,
            {"一团": "团长玩家"},
            REQUIRED_ROLES,
            "一团",
        )

        self.assertEqual(missing, ["鬼T"])


if __name__ == "__main__":
    unittest.main()
