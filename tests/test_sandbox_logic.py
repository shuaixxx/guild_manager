# -*- coding: utf-8 -*-
import unittest

from ui.panels.sandbox_config import SandboxConfigMixin
from ui.panels.sandbox_grid import SandboxGridMixin, find_nearest_free_cell


class DummySandboxGrid(SandboxGridMixin):
    CARD_W = 120
    CARD_H = 28
    RATING_W = 24
    DATA_H = 18

    def __init__(self):
        self.zones = {
            "一团": {"x": 100, "y": 200, "w": 476, "h": 152},
            "未分团": {"x": 0, "y": 0, "w": 476, "h": 152},
        }
        self.cards = {}
        self.cell_occupancy = {}
        self.moved = []

    def _move_card_to(self, player, x, y):
        self.moved.append((player, x, y))


class DummyMember:
    def __init__(self):
        self.group = ""


class DummyDataService:
    def __init__(self):
        self.active_members = {"玩家": DummyMember()}


class DummySandboxConfig(SandboxConfigMixin):
    DEFAULT_ZOOM_INDEX = 0
    ZOOM_LEVELS = [1.0, 0.8]
    ZOOM_LABELS = ["100%", "80%"]

    def __init__(self):
        self.zones = {"一团": {"x": 1, "y": 2, "w": 3, "h": 4}}
        self.zone_items = {"一团": {"rect": 1}}
        self.cards = {"玩家": {"group": "一团", "x": 10, "y": 20}}
        self.group_leaders = {"一团": "玩家"}
        self.player_roles = {"玩家": "团长"}
        self.player_marks = {"玩家": {"录像": True}}
        self.saved_positions = {}
        self.saved_zone_positions = {"旧团": {"x": 0, "y": 0, "w": 1, "h": 1}}
        self.saved_view = {}
        self.zone_sizes = {"一团": {"cols": 3, "rows": 2}}
        self.cell_occupancy = {"一团": {(1, 0): "玩家"}}
        self.sandbox_configs = {}
        self.active_config_name = None
        self.data_service = DummyDataService()
        self.zoom_index = 0
        self.zoom = 1.0
        self.data_mode = "season"
        self._skip_position_save = False
        self.refreshed = False
        self.card_display_updates = []
        self.zone_labels_updated = False

    def _save_view(self):
        self.saved_view = {"x": 0.25, "y": 0.5}

    def refresh(self):
        self.refreshed = True

    def _update_card_display(self, player):
        self.card_display_updates.append(player)

    def _update_zone_labels(self):
        self.zone_labels_updated = True


class DummyButton:
    def __init__(self):
        self.calls = []

    def configure(self, **kwargs):
        self.calls.append(kwargs)


class SandboxGridTests(unittest.TestCase):
    def test_cell_coordinates_round_trip(self):
        sandbox = DummySandboxGrid()
        zone = sandbox.zones["一团"]

        x, y = sandbox._cell_to_pos(zone, 2, 1)

        self.assertEqual((x, y), (414, 286))
        self.assertEqual(sandbox._pos_to_cell(zone, x, y), (2, 1))
        self.assertEqual(sandbox._get_zone_max_cells(zone), (3, 2))

    def test_find_nearest_free_cell_skips_occupied_neighbors(self):
        occupied = {
            (1, 1),
            (0, 0),
            (0, 1),
            (0, 2),
            (1, 0),
            (1, 2),
        }

        self.assertEqual(find_nearest_free_cell(1, 1, 3, 3, occupied), (2, 0))

    def test_safe_move_card_uses_nearest_free_cell(self):
        sandbox = DummySandboxGrid()
        sandbox.cards = {"玩家": {"group": "未分团", "x": 0, "y": 0}}
        sandbox.cell_occupancy = {"一团": {(0, 0): "占用"}}

        moved = sandbox._safe_move_card("玩家", "一团", 0, 0)

        self.assertTrue(moved)
        self.assertEqual(sandbox.cell_occupancy["一团"][(0, 1)], "玩家")
        self.assertEqual(sandbox.cards["玩家"]["group"], "一团")
        self.assertEqual(sandbox.cards["玩家"]["x"], 110)
        self.assertEqual(sandbox.cards["玩家"]["y"], 286)
        self.assertEqual(sandbox.moved, [("玩家", 110, 286)])


class SandboxConfigTests(unittest.TestCase):
    def test_collect_config_data_serializes_cell_occupancy(self):
        sandbox = DummySandboxConfig()

        config = sandbox._collect_config_data()

        self.assertEqual(
            config["saved_positions"],
            {"一团": {"玩家": {"x": 10, "y": 20}}},
        )
        self.assertEqual(config["cell_occupancy"], {"一团": {"1,0": "玩家"}})
        self.assertIn("created_at", config)

    def test_apply_config_data_restores_occupancy_and_member_groups(self):
        sandbox = DummySandboxConfig()
        config = {
            "zones": {"二团": {"x": 5, "y": 6, "w": 7, "h": 8}},
            "zone_items": {},
            "cards": {"玩家": {"group": "二团", "x": 1, "y": 2}},
            "group_leaders": {},
            "player_roles": {},
            "player_marks": {},
            "saved_positions": {"二团": {"玩家": {"x": 1, "y": 2}}},
            "saved_zone_positions": {},
            "saved_view": {},
            "zone_sizes": {},
            "cell_occupancy": {"二团": {"2,1": "玩家"}},
        }

        sandbox._apply_config_data(config)

        self.assertEqual(sandbox.cell_occupancy, {"二团": {(2, 1): "玩家"}})
        self.assertEqual(sandbox.data_service.active_members["玩家"].group, "二团")
        self.assertTrue(sandbox.refreshed)
        self.assertFalse(sandbox._skip_position_save)

    def test_save_layout_merges_saved_and_live_zone_positions(self):
        sandbox = DummySandboxConfig()

        layout = sandbox.save_layout()

        self.assertEqual(layout["view"], {"x": 0.25, "y": 0.5})
        self.assertEqual(layout["positions"], {"一团": {"玩家": {"x": 10, "y": 20}}})
        self.assertEqual(layout["zone_positions"]["一团"], {"x": 1, "y": 2, "w": 3, "h": 4})
        self.assertEqual(layout["zone_positions"]["旧团"], {"x": 0, "y": 0, "w": 1, "h": 1})

    def test_load_layout_restores_zoom_and_updates_display_state(self):
        sandbox = DummySandboxConfig()
        sandbox.season_btn = DummyButton()
        sandbox.latest_btn = DummyButton()
        sandbox.attendance_btn = DummyButton()

        sandbox.load_layout(
            {
                "view": {"x": 1},
                "positions": {},
                "zone_positions": {},
                "leaders": {},
                "marks": {},
                "zone_sizes": {},
                "player_roles": {},
                "zoom_index": 1,
                "data_mode": "latest",
            }
        )

        self.assertEqual(sandbox.zoom, 0.8)
        self.assertEqual(sandbox.data_mode, "latest")
        self.assertEqual(sandbox.latest_btn.calls[-1]["text"], "● 最新")
        self.assertTrue(sandbox.zone_labels_updated)
        self.assertTrue(sandbox.refreshed)


if __name__ == "__main__":
    unittest.main()
