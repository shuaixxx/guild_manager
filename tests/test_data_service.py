# -*- coding: utf-8 -*-
import unittest

import pandas as pd

from models.member import AttendanceStatus, MemberData
from services.data_service import DataService


class DataServiceTests(unittest.TestCase):
    def test_calculate_score_uses_aliases_and_flag_time(self):
        service = DataService()
        raw_data = {
            "玩家伤害": "1,000",
            "建筑伤害": "500",
            "治疗量": 250,
            "持旗时间": "1分30秒",
            "击败": 3,
            "助攻": 7,
        }

        score = service.calculate_score(raw_data, "青云门")

        self.assertEqual(score, 1850)

    def test_process_match_data_resolves_old_names_and_marks_statuses(self):
        service = DataService()
        service.add_member(MemberData(name="当前名", sect="青云门", old_names=["旧名"]))
        service.add_member(MemberData(name="低分", sect="青云门"))
        service.add_member(MemberData(name="未参赛", sect="青云门"))

        df = pd.DataFrame([
            {"玩家名称": "旧名", "对玩家伤害": 100},
            {"玩家名称": "低分", "对玩家伤害": 1},
        ])

        service.process_match_data("1.10_剑染风禾_负", df)

        self.assertIn("当前名", service.matches["1.10_剑染风禾_负"].player_scores)
        self.assertNotIn("旧名", service.matches["1.10_剑染风禾_负"].player_scores)
        self.assertEqual(
            service.get_member("当前名").get_match_attendance("1.10_剑染风禾_负"),
            AttendanceStatus.NORMAL,
        )
        self.assertEqual(
            service.get_member("低分").get_match_attendance("1.10_剑染风禾_负"),
            AttendanceStatus.AFK,
        )
        self.assertEqual(
            service.get_member("未参赛").get_match_attendance("1.10_剑染风禾_负"),
            AttendanceStatus.ABSENT,
        )

    def test_update_attendance_validates_status_and_updates_stats(self):
        service = DataService()
        member = MemberData(name="玩家")
        member.set_match_record("场次", 100, AttendanceStatus.NORMAL)
        service.add_member(member)

        self.assertFalse(service.update_attendance("玩家", "场次", "不存在"))
        self.assertTrue(service.update_attendance("玩家", "场次", "请假"))
        self.assertEqual(member.get_match_attendance("场次"), AttendanceStatus.LEAVE)
        self.assertEqual(member.season_avg_attendance, 100)

    def test_group_stats_cache_is_invalidated_after_group_change(self):
        service = DataService()
        service.add_group("一团")
        service.add_member(MemberData(name="玩家", group="一团"))

        first_stats = service.get_group_stats()
        self.assertIs(first_stats, service.get_group_stats())

        service.update_member_group("玩家", "未分团")

        self.assertIsNot(first_stats, service.get_group_stats())


if __name__ == "__main__":
    unittest.main()

