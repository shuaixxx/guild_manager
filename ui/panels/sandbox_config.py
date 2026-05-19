# -*- coding: utf-8 -*-
"""
沙盘配置与布局保存逻辑。

这些方法仍依赖 SandboxPanel 的状态与 UI 回调，但从主面板文件中拆出，
让沙盘面板更专注于界面创建和事件流。
"""
from datetime import datetime
from tkinter import messagebox
from typing import Any, Dict, Optional

import customtkinter as ctk


class SandboxConfigMixin:
    """沙盘配置、存档布局相关行为。"""

    def _collect_config_data(self) -> Dict[str, Any]:
        """收集当前沙盘配置数据"""
        # 先保存当前卡片位置
        self._save_positions_realtime()

        config_data = {
            "zones": self.zones.copy(),
            "zone_items": self.zone_items.copy(),
            "cards": self.cards.copy(),
            "group_leaders": self.group_leaders.copy(),
            "player_roles": self.player_roles.copy(),
            "player_marks": self.player_marks.copy(),
            "saved_positions": self.saved_positions.copy(),
            "saved_zone_positions": self.saved_zone_positions.copy(),
            "saved_view": self.saved_view.copy(),
            "zone_sizes": self.zone_sizes.copy(),
            "zoom_index": self.zoom_index,
            "data_mode": self.data_mode,
            "hide_rating": self.hide_rating,
            "hide_data": self.hide_data,
            "cell_occupancy": {
                k: {f"{key[0]},{key[1]}": v for key, v in val.items()}
                for k, val in self.cell_occupancy.items()
            },
            "created_at": datetime.now().isoformat(),
        }
        return config_data

    def _apply_config_data(self, config_data: Dict[str, Any]):
        """应用配置数据到沙盘"""
        self.zones = config_data.get("zones", {})
        self.zone_items = config_data.get("zone_items", {})
        self.cards = config_data.get("cards", {})
        self.group_leaders = config_data.get("group_leaders", {})
        self.player_roles = config_data.get("player_roles", {})
        self.player_marks = config_data.get("player_marks", {})
        self.saved_positions = config_data.get("saved_positions", {})
        self.saved_zone_positions = config_data.get("saved_zone_positions", {})
        self.saved_view = config_data.get("saved_view", {})
        self.zone_sizes = config_data.get("zone_sizes", {})
        self.hide_rating = bool(config_data.get("hide_rating", False))
        self.hide_data = bool(config_data.get("hide_data", False))

        saved_zoom_index = config_data.get("zoom_index", self.DEFAULT_ZOOM_INDEX)
        if 0 <= saved_zoom_index < len(self.ZOOM_LEVELS):
            self.zoom_index = saved_zoom_index
            self.zoom = self.ZOOM_LEVELS[self.zoom_index]

        saved_data_mode = config_data.get("data_mode", "season")
        if saved_data_mode in ["season", "latest", "attendance"]:
            self.data_mode = saved_data_mode

        if hasattr(self, "_refresh_data_mode_buttons"):
            self._refresh_data_mode_buttons()
        if hasattr(self, "_refresh_visibility_buttons"):
            self._refresh_visibility_buttons()
        if hasattr(self, "zoom_display"):
            self.zoom_display.configure(text=self.ZOOM_LABELS[self.zoom_index])

        # 如果当前配置是场次配置，设置对应的 match_name
        if self.active_config_name and self._is_match_config(self.active_config_name):
            self.current_match_name = self.active_config_name

        # 恢复格子占用
        cell_data = config_data.get("cell_occupancy", {})
        self.cell_occupancy = {}
        for zone_name, cells in cell_data.items():
            self.cell_occupancy[zone_name] = {}
            for key, value in cells.items():
                # 支持新旧格式：字符串 "col,row" 或列表 [col, row]
                if isinstance(key, str):
                    parts = key.split(",")
                    coord = (int(parts[0]), int(parts[1]))
                else:
                    coord = tuple(key)
                self.cell_occupancy[zone_name][coord] = value

        # 刷新整个沙盘UI（不保存当前位置，避免覆盖配置数据）
        self._skip_position_save = True
        self.refresh()
        self._skip_position_save = False

    def _update_config_combo(self):
        """更新配置下拉框"""
        # 设置标志，防止触发回调
        self._updating_combo_programmatically = True

        values = ["(未保存)"] + sorted(self.sandbox_configs.keys())
        self.config_combo.configure(values=values)

        if self.active_config_name:
            self.config_combo.set(self.active_config_name)
        else:
            self.config_combo.set("(未保存)")

        # 使用 after_idle 确保在 UI 空闲时清除标志
        self.after_idle(self._clear_updating_flag)

    def _clear_updating_flag(self):
        """清除程序化更新标志"""
        self._updating_combo_programmatically = False

    def _on_config_select(self, selection: str):
        """配置选择回调"""
        # 如果是程序化更新，直接返回
        if self._updating_combo_programmatically:
            return

        if selection == "(未保存)":
            self.active_config_name = None
            return

        if selection in self.sandbox_configs:
            # 切换前先保存当前配置
            self._auto_save_config()

            self.active_config_name = selection
            config_data = self.sandbox_configs[selection]
            self._apply_config_data(config_data)
        else:
            self._update_config_combo()

    def _create_new_config(self):
        """创建新配置"""
        # 检查是否达到上限
        if len(self.sandbox_configs) >= self.MAX_CONFIGS:
            messagebox.showwarning(
                "配置已满",
                f"已达到最大配置数量 {self.MAX_CONFIGS} 个，请先删除一些配置。",
            )
            return

        # 弹出输入对话框让用户输入配置名
        dialog = ctk.CTkInputDialog(
            title="新建配置",
            text="请输入配置名称：",
        )
        config_name = dialog.get_input()

        if not config_name or not config_name.strip():
            return

        config_name = config_name.strip()

        # 检查名称是否已存在
        if config_name in self.sandbox_configs:
            messagebox.showwarning("名称重复", "该配置名称已存在，请使用其他名称。")
            return

        # 保存当前配置
        new_data = self._collect_config_data()
        self.sandbox_configs[config_name] = new_data
        self.active_config_name = config_name

        # 更新UI
        self._update_config_combo()

    def _rename_current_config(self):
        """重命名当前配置"""
        if not self.active_config_name:
            messagebox.showinfo("提示", "当前没有激活的配置，无法重命名。")
            return

        # 弹出输入对话框
        dialog = ctk.CTkInputDialog(
            title="重命名配置",
            text=f"请输入新的配置名称（当前：{self.active_config_name}）：",
        )
        new_name = dialog.get_input()

        if not new_name or not new_name.strip():
            return

        new_name = new_name.strip()

        if new_name == self.active_config_name:
            return

        # 检查名称是否已存在
        if new_name in self.sandbox_configs:
            messagebox.showwarning("名称重复", "该配置名称已存在，请使用其他名称。")
            return

        # 重命名
        self.sandbox_configs[new_name] = self.sandbox_configs.pop(self.active_config_name)
        self.active_config_name = new_name

        # 更新UI
        self._update_config_combo()

    def _delete_current_config(self):
        """删除当前配置"""
        if not self.active_config_name:
            messagebox.showinfo("提示", "当前没有激活的配置，无法删除。")
            return

        # 检查是否是场次配置（按场次导入生成的配置，不可删除）
        if self._is_match_config(self.active_config_name):
            messagebox.showwarning(
                "无法删除",
                f"配置 \"{self.active_config_name}\" 是场次导入时自动生成的配置，\n"
                f"不可删除。如需修改，请切换到其他配置或创建新配置。",
            )
            return

        # 确认删除
        result = messagebox.askyesno(
            "确认删除",
            f"确定要删除配置 \"{self.active_config_name}\" 吗？此操作不可撤销。",
        )

        if not result:
            return

        # 删除配置
        del self.sandbox_configs[self.active_config_name]
        self.active_config_name = None

        # 更新UI
        self._update_config_combo()

    def _is_match_config(self, config_name: str) -> bool:
        """
        判断配置是否是按场次生成的配置（场次名称与导入的场次匹配）

        Args:
            config_name: 配置名称

        Returns:
            True 表示是场次配置，不可删除
        """
        if not config_name:
            return False
        # 场次配置名称与场次名称完全匹配
        return config_name in self.data_service.matches

    def _create_match_config(self, match_name: str):
        """
        为指定场次创建配置（导入场次时调用）

        Args:
            match_name: 场次名称
        """
        if match_name in self.sandbox_configs:
            # 配置已存在，直接选中
            self._select_match_config(match_name)
            return

        # 创建新配置
        new_data = self._collect_config_data()
        # 标记为场次配置（通过配置名称与场次名称匹配来识别）
        new_data["is_match_config"] = True
        new_data["match_name"] = match_name

        self.sandbox_configs[match_name] = new_data
        self.active_config_name = match_name
        self.current_match_name = match_name

        # 更新UI
        self._update_config_combo()

    def _select_match_config(self, match_name: str):
        """
        选择指定场次的配置

        Args:
            match_name: 场次名称
        """
        if match_name not in self.sandbox_configs:
            return

        # 切换前先保存当前配置
        self._auto_save_config()

        self.active_config_name = match_name
        self.current_match_name = match_name
        config_data = self.sandbox_configs[match_name]
        self._apply_config_data(config_data)

        # 更新UI
        self._update_config_combo()

    def _sync_leave_status_to_sandbox(self, player_name: str, match_name: str):
        """
        从外部同步请假状态到沙盘（联赛面板修改请假时调用）
        将指定玩家移动到指定场次配置的请假分区

        Args:
            player_name: 玩家名称
            match_name: 场次名称
        """
        # 检查配置是否存在
        if match_name not in self.sandbox_configs:
            return

        # 如果当前显示的配置不是目标场次配置，先切换
        # 切换配置会触发 _apply_config_data -> refresh -> _render_cards
        # 这会让玩家的卡片被渲染到沙盘上
        if self.active_config_name != match_name:
            self._select_match_config(match_name)

        # 等待沙盘渲染完成（使用 after 确保在UI空闲时执行）
        self.after(50, lambda: self._do_sync_leave_to_zone(player_name, match_name))

    def _do_sync_leave_to_zone(self, player_name: str, match_name: str):
        """实际执行将玩家移动到请假分区"""
        # 确保玩家在沙盘上可见
        if player_name not in self.cards:
            # 玩家不在当前渲染的卡片中，可能还没有被加载
            return

        # 请假区是右侧悬浮面板，不在主画布 zones 中。
        self._safe_move_card(player_name, "请假", 0, 0)
        self._save_positions_realtime()

        # 按新的 saved_positions 重建，确保请假卡片留在悬浮区。
        self._render_cards()
        if hasattr(self, "_render_leave_cards"):
            self._render_leave_cards()
        if hasattr(self, "_render_ungroup_cards"):
            self._render_ungroup_cards()
        self._update_zone_labels()
        self._auto_save_config()

    def get_configs_for_save(self) -> Dict[str, Dict[str, Any]]:
        """获取所有配置数据（供存档使用）"""
        return self.sandbox_configs.copy()

    def set_configs_from_load(
        self,
        configs: Dict[str, Dict[str, Any]],
        active_name: Optional[str] = None,
    ):
        """从存档加载配置数据"""
        self.sandbox_configs = configs.copy() if configs else {}
        self.active_config_name = (
            active_name if active_name and active_name in self.sandbox_configs else None
        )

        # 更新UI
        self._update_config_combo()

        # 如果有激活的配置，应用它
        if self.active_config_name and self.active_config_name in self.sandbox_configs:
            self._apply_config_data(self.sandbox_configs[self.active_config_name])

    def _save_positions_realtime(self):
        """实时保存卡片位置（用于缩放等操作时保留当前状态）"""
        # 将当前卡片位置保存到 saved_positions
        self.saved_positions.clear()
        for name, card in self.cards.items():
            group = card["group"]
            if group not in self.saved_positions:
                self.saved_positions[group] = {}
            self.saved_positions[group][name] = {"x": card["x"], "y": card["y"]}

    def save_layout(self) -> Dict[str, Any]:
        """保存布局（包含所有沙盘状态）"""
        self._save_view()

        # 保存卡片位置
        positions = {}
        for name, card in self.cards.items():
            group = card["group"]
            if group not in positions:
                positions[group] = {}
            positions[group][name] = {"x": card["x"], "y": card["y"]}

        # 保存区域位置
        # 先用 saved_zone_positions 作为基础（覆盖未渲染时的兜底数据），
        # 再用实时 zones 覆盖（沙盘已渲染时更准确）
        zone_positions = {}
        for zone_name, pos in self.saved_zone_positions.items():
            zone_positions[zone_name] = pos.copy()
        for zone_name, zone in self.zones.items():
            zone_positions[zone_name] = {
                "x": zone["x"],
                "y": zone["y"],
                "w": zone["w"],
                "h": zone["h"],
            }

        return {
            "view": self.saved_view.copy(),
            "positions": positions,
            "zone_positions": zone_positions,
            "leaders": self.group_leaders.copy(),
            "marks": {k: v.copy() for k, v in self.player_marks.items()},
            "zone_sizes": {k: v.copy() for k, v in self.zone_sizes.items()},
            "player_roles": self.player_roles.copy(),
            "zoom_index": self.zoom_index,  # 保存缩放级别
            "data_mode": self.data_mode,  # 保存显示模式（赛季/最新场次/考勤）
            "hide_rating": self.hide_rating,
            "hide_data": self.hide_data,
        }

    def load_layout(self, layout: Dict[str, Any]):
        """加载布局（恢复所有沙盘状态）"""
        self.saved_view = layout.get("view", {})
        self.zone_sizes = {k: v.copy() for k, v in layout.get("zone_sizes", {}).items()}
        self.saved_positions = layout.get("positions", {})
        self.saved_zone_positions = layout.get("zone_positions", {})
        self.group_leaders = layout.get("leaders", {})
        self.player_marks = {k: v.copy() for k, v in layout.get("marks", {}).items()}
        self.player_roles = layout.get("player_roles", {}).copy()
        self.hide_rating = bool(layout.get("hide_rating", False))
        self.hide_data = bool(layout.get("hide_data", False))

        # 加载缩放级别
        saved_zoom_index = layout.get("zoom_index", self.DEFAULT_ZOOM_INDEX)
        if 0 <= saved_zoom_index < len(self.ZOOM_LEVELS):
            self.zoom_index = saved_zoom_index
            self.zoom = self.ZOOM_LEVELS[self.zoom_index]

        # 加载并应用显示模式（赛季/最新场次/考勤）
        saved_data_mode = layout.get("data_mode", "season")
        if saved_data_mode in ["season", "latest", "attendance"]:
            self.data_mode = saved_data_mode

        if hasattr(self, "_refresh_data_mode_buttons"):
            self._refresh_data_mode_buttons()
        if hasattr(self, "_refresh_visibility_buttons"):
            self._refresh_visibility_buttons()

        # 更新UI显示
        if hasattr(self, "zoom_display"):
            self.zoom_display.configure(text=self.ZOOM_LABELS[self.zoom_index])

        # 刷新所有卡片的显示（团长标记和职业标记）
        for player in self.cards:
            self._update_card_display(player)

        # 刷新区域标签（职业检查和统计数据）
        self._update_zone_labels()

        # 刷新整个沙盘UI（确保显示最新数据）
        self.refresh()
