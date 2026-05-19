# -*- coding: utf-8 -*-
import unittest

from ui.panels.sandbox_config import SandboxConfigMixin
from ui.panels.sandbox_grid import SandboxGridMixin, find_nearest_free_cell
from ui.panels import sandbox_panel as sandbox_panel_module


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


class DummyResizeSandbox(DummySandboxGrid):
    DEFAULT_COLS = 5
    DEFAULT_ROWS = 5

    _get_zone_resize_limits = sandbox_panel_module.SandboxPanel._get_zone_resize_limits
    _fit_zone_size_for_player_count = sandbox_panel_module.SandboxPanel._fit_zone_size_for_player_count
    _constrain_zone_resize_cells = sandbox_panel_module.SandboxPanel._constrain_zone_resize_cells
    _get_zone_player_names_in_cell_order = sandbox_panel_module.SandboxPanel._get_zone_player_names_in_cell_order
    _reflow_zone_cards = sandbox_panel_module.SandboxPanel._reflow_zone_cards


class DummyMember:
    def __init__(self):
        self.group = "原团"


class DummyDataService:
    def __init__(self):
        self.active_members = {"玩家": DummyMember()}


class DummyCanvas:
    def __init__(self):
        self.deleted = []

    def delete(self, item):
        self.deleted.append(item)


class DummySelectSandbox:
    CARD_W = 120
    CARD_H = 28
    RATING_W = 24
    DATA_H = 18
    SELECT_OVERLAP_RATIO = sandbox_panel_module.SandboxPanel.SELECT_OVERLAP_RATIO

    def __init__(self):
        self.zones = {"raid": {"x": 0, "y": 0, "w": 3000, "h": 3000}}
        self.cards = {
            "visible": {"group": "raid", "x": 2000, "y": 2000},
            "leave_placeholder": {"group": "leave", "x": 2000, "y": 2000},
            "ungroup_placeholder": {"group": "ungroup", "x": 2000, "y": 2000},
        }
        self.selected = set()
        self.canvas = DummyCanvas()
        self.select_box = {"x1": 1980, "y1": 1980, "x2": 2030, "y2": 2030, "rect": 42}

    def _select(self, player):
        self.selected.add(player)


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
        self.hide_rating = False
        self.hide_data = False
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

    def _refresh_data_mode_buttons(self):
        if not all(hasattr(self, attr) for attr in ("season_btn", "latest_btn", "attendance_btn")):
            return
        self.season_btn.configure(text="● 赛季" if self.data_mode == "season" else "赛季")
        self.latest_btn.configure(text="● 最新" if self.data_mode == "latest" else "最新")
        self.attendance_btn.configure(text="● 考勤" if self.data_mode == "attendance" else "考勤")

    def _refresh_visibility_buttons(self):
        if hasattr(self, "rating_btn"):
            self.rating_btn.configure(text_color="#555555" if self.hide_rating else "gold")
        if hasattr(self, "data_btn"):
            self.data_btn.configure(text_color="#555555" if self.hide_data else "gold")


class DummyButton:
    def __init__(self):
        self.calls = []

    def configure(self, **kwargs):
        self.calls.append(kwargs)


class DummyApplyDataService:
    def __init__(self):
        self.group_updates = []
        self.attendance_updates = []
        self.notified = False

    def update_member_group(self, name, group, notify=True):
        self.group_updates.append((name, group, notify))
        return True

    def update_attendance(self, player_name, match_name, status, notify=True):
        self.attendance_updates.append((player_name, match_name, status, notify))
        return True

    def _notify_group_stats_changed(self):
        self.notified = True


class DummyApplySandbox:
    def __init__(self):
        self.cards = {
            "甲": {"group": "一团"},
            "乙": {"group": "请假"},
        }
        self.current_match_name = "第1场"
        self.data_service = DummyApplyDataService()
        self.applied_updates = None
        self.leave_updates = None
        self.on_apply_groups_callback = lambda updates: setattr(self, "applied_updates", updates)
        self.on_leave_sync_callback = lambda updates: setattr(self, "leave_updates", updates)


class SandboxGridTests(unittest.TestCase):
    def test_ungroup_layout_wraps_vertically_first(self):
        layout = sandbox_panel_module.SandboxPanel._calculate_vertical_wrapped_card_layout(
            item_count=7,
            available_w=32,
            card_w=10,
            card_h=5,
            spacing=1,
            pad_x=0,
        )

        self.assertEqual(layout["cards_per_col"], 3)
        self.assertEqual(layout["row_count"], 3)
        self.assertEqual(layout["col_count"], 3)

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

    def test_first_free_cell_prefers_vertical_order(self):
        sandbox = DummySandboxGrid()
        sandbox.cell_occupancy = {"一团": {(0, 0): "一号"}}

        self.assertEqual(sandbox._find_first_free_cell("一团"), (0, 1))

        sandbox.cell_occupancy["一团"][(0, 1)] = "二号"
        self.assertEqual(sandbox._find_first_free_cell("一团"), (1, 0))

    def test_resize_width_clamps_to_minimum_capacity(self):
        sandbox = DummyResizeSandbox()
        sandbox.cards = {
            f"玩家{i}": {"group": "一团", "x": 0, "y": 0}
            for i in range(20)
        }

        size = sandbox._constrain_zone_resize_cells(
            "一团",
            target_cols=3,
            target_rows=5,
            orig_size={"cols": 5, "rows": 5},
        )

        self.assertEqual(size, (4, 5))

    def test_resize_height_clamps_without_widening_when_width_unchanged(self):
        sandbox = DummyResizeSandbox()
        sandbox.cards = {
            f"玩家{i}": {"group": "一团", "x": 0, "y": 0}
            for i in range(20)
        }

        size = sandbox._constrain_zone_resize_cells(
            "一团",
            target_cols=4,
            target_rows=3,
            orig_size={"cols": 4, "rows": 5},
        )

        self.assertEqual(size, (4, 5))

    def test_reflow_zone_cards_uses_vertical_order(self):
        sandbox = DummyResizeSandbox()
        sandbox.cards = {
            "一号": {"group": "一团", "x": 0, "y": 0},
            "二号": {"group": "一团", "x": 0, "y": 0},
            "三号": {"group": "一团", "x": 0, "y": 0},
            "四号": {"group": "一团", "x": 0, "y": 0},
        }

        sandbox._reflow_zone_cards("一团", ["一号", "二号", "三号", "四号"])

        self.assertEqual(
            sandbox.cell_occupancy["一团"],
            {(0, 0): "一号", (0, 1): "二号", (1, 0): "三号", (1, 1): "四号"},
        )

    def test_resize_constraint_prevents_overflow_capacity(self):
        sandbox = DummyResizeSandbox()
        sandbox.cards = {
            f"玩家{i}": {"group": "一团", "x": 0, "y": 0}
            for i in range(7)
        }

        cols, rows = sandbox._constrain_zone_resize_cells(
            "一团",
            target_cols=2,
            target_rows=2,
            orig_size={"cols": 3, "rows": 2},
        )

        self.assertGreaterEqual(cols * rows, 7)
        self.assertEqual((cols, rows), (4, 2))

    def test_resize_from_six_by_five_cannot_shrink_below_player_count(self):
        sandbox = DummyResizeSandbox()
        sandbox.cards = {
            f"玩家{i}": {"group": "一团", "x": 0, "y": 0}
            for i in range(26)
        }

        cols, rows = sandbox._constrain_zone_resize_cells(
            "一团",
            target_cols=5,
            target_rows=5,
            orig_size={"cols": 6, "rows": 5},
        )

        self.assertEqual((cols, rows), (6, 5))

    def test_zone_size_for_cells_fully_contains_last_card(self):
        sandbox = DummyResizeSandbox()
        width, height = sandbox._get_zone_size_for_cells(5, 5)
        zone = {"x": 100, "y": 200, "w": width, "h": height}

        self.assertEqual(sandbox._get_zone_max_cells(zone), (5, 5))

        card_w, card_h, _gap_x, _gap_y = sandbox._get_cell_dimensions()
        x, y = sandbox._cell_to_pos(zone, 4, 4)

        self.assertLessEqual(x + card_w, zone["x"] + zone["w"])
        self.assertLessEqual(y + card_h, zone["y"] + zone["h"])


class SandboxSelectionTests(unittest.TestCase):
    def test_main_canvas_select_box_ignores_floating_zone_placeholders(self):
        sandbox = DummySelectSandbox()

        sandbox_panel_module.SandboxPanel._finish_select_box(sandbox)

        self.assertEqual(sandbox.selected, {"visible"})
        self.assertIsNone(sandbox.select_box)
        self.assertEqual(sandbox.canvas.deleted, [42])

    def test_main_canvas_select_box_uses_easy_overlap_threshold(self):
        sandbox = DummySelectSandbox()
        sandbox.cards = {"edge": {"group": "raid", "x": 100, "y": 100}}
        sandbox.select_box = {
            "x1": 193.6,
            "y1": 100,
            "x2": 244,
            "y2": 150,
            "rect": 99,
        }

        sandbox_panel_module.SandboxPanel._finish_select_box(sandbox)

        self.assertEqual(sandbox.selected, {"edge"})
        self.assertIsNone(sandbox.select_box)
        self.assertEqual(sandbox.canvas.deleted, [99])


class SandboxConfigTests(unittest.TestCase):
    def test_collect_config_data_serializes_cell_occupancy(self):
        sandbox = DummySandboxConfig()

        config = sandbox._collect_config_data()

        self.assertEqual(
            config["saved_positions"],
            {"一团": {"玩家": {"x": 10, "y": 20}}},
        )
        self.assertEqual(config["cell_occupancy"], {"一团": {"1,0": "玩家"}})
        self.assertEqual(config["data_mode"], "season")
        self.assertFalse(config["hide_rating"])
        self.assertFalse(config["hide_data"])
        self.assertIn("created_at", config)

    def test_apply_config_data_restores_occupancy_without_changing_member_groups(self):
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
            "hide_rating": True,
            "hide_data": True,
            "data_mode": "latest",
            "zoom_index": 1,
            "cell_occupancy": {"二团": {"2,1": "玩家"}},
        }

        sandbox._apply_config_data(config)

        self.assertEqual(sandbox.cell_occupancy, {"二团": {(2, 1): "玩家"}})
        self.assertEqual(sandbox.data_service.active_members["玩家"].group, "原团")
        self.assertTrue(sandbox.hide_rating)
        self.assertTrue(sandbox.hide_data)
        self.assertEqual(sandbox.data_mode, "latest")
        self.assertEqual(sandbox.zoom, 0.8)
        self.assertTrue(sandbox.refreshed)
        self.assertFalse(sandbox._skip_position_save)

    def test_save_layout_merges_saved_and_live_zone_positions(self):
        sandbox = DummySandboxConfig()

        layout = sandbox.save_layout()

        self.assertEqual(layout["view"], {"x": 0.25, "y": 0.5})
        self.assertEqual(layout["positions"], {"一团": {"玩家": {"x": 10, "y": 20}}})
        self.assertEqual(layout["zone_positions"]["一团"], {"x": 1, "y": 2, "w": 3, "h": 4})
        self.assertEqual(layout["zone_positions"]["旧团"], {"x": 0, "y": 0, "w": 1, "h": 1})
        self.assertFalse(layout["hide_rating"])
        self.assertFalse(layout["hide_data"])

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
                "hide_rating": True,
                "hide_data": True,
            }
        )

        self.assertEqual(sandbox.zoom, 0.8)
        self.assertEqual(sandbox.data_mode, "latest")
        self.assertEqual(sandbox.latest_btn.calls[-1]["text"], "● 最新")
        self.assertTrue(sandbox.hide_rating)
        self.assertTrue(sandbox.hide_data)
        self.assertTrue(sandbox.zone_labels_updated)
        self.assertTrue(sandbox.refreshed)

    def test_apply_groups_keeps_leave_as_attendance_only(self):
        sandbox = DummyApplySandbox()
        original_askyesno = sandbox_panel_module.messagebox.askyesno
        original_showinfo = sandbox_panel_module.messagebox.showinfo
        sandbox_panel_module.messagebox.askyesno = lambda *args, **kwargs: True
        sandbox_panel_module.messagebox.showinfo = lambda *args, **kwargs: None

        try:
            sandbox_panel_module.SandboxPanel._apply_groups(sandbox)
        finally:
            sandbox_panel_module.messagebox.askyesno = original_askyesno
            sandbox_panel_module.messagebox.showinfo = original_showinfo

        self.assertEqual(sandbox.data_service.group_updates, [("甲", "一团", False)])
        self.assertEqual(sandbox.applied_updates, [("甲", "所属团", "一团")])
        self.assertEqual(sandbox.data_service.attendance_updates, [("乙", "第1场", "请假", False)])
        self.assertEqual(sandbox.leave_updates, [("乙", "第1场")])
        self.assertTrue(sandbox.data_service.notified)


if __name__ == "__main__":
    unittest.main()
