# -*- coding: utf-8 -*-
"""
联赛数据面板 - 全新版本
"""
import logging
from tkinter import messagebox
from typing import List, Dict, Any

from config import SECTS, RATINGS
from ui.components.table import DataTable
from .base_panel import BasePanel

logger = logging.getLogger(__name__)


class DataPanel(BasePanel):
    """
    联赛数据面板
    
    显示：玩家名称、门派、入帮时间、评级、所属团、平均数据、各场次得分
    
    功能：
    - 右键玩家名称列可编辑名称
    - 悬浮玩家名称显示曾用名
    """
    
    def __init__(self, parent, data_service, column_config=None, **kwargs):
        super().__init__(parent, data_service, show_filter_bar=True, column_config=column_config)
        # 保存列配置（用于读档后恢复隐藏列等设置）
        self._saved_column_config = None
        # 请假同步回调（用于通知沙盘面板某人某场被标记为请假）
        self.on_leave_sync_callback = None
        self._create_table()
        self._init_font_size()  # 表格创建后初始化字体
        self.refresh()
    
    def _create_table(self):
        """创建表格"""
        columns = self._get_columns()
        
        # 选项列配置（右键选择修改）- 使用动态分团列表
        option_columns = {
            "门派": SECTS,
            "评级": RATINGS,
            "所属团": self.data_service.groups  # 使用动态分团列表
        }
        
        self.table = DataTable(
            self.table_frame,
            columns=columns,
            show_row_numbers=True,
            on_edit_name=self._on_edit_name,
            on_edit_cell=self._on_edit_cell,
            on_select_option=self._on_select_option,
            on_batch_select_option=self._on_batch_select_option,  # 批量修改回调
            on_remove_member=self._on_remove_member,
            on_batch_remove_members=self._on_batch_remove_members,  # 批量移出回调
            on_update_attendance=self._on_update_attendance,  # 更新考勤状态回调
            get_old_names=self._get_old_names,
            get_group_icon=self.data_service.get_group_icon,  # 获取分团图标（已废弃）
            get_group_color=self.data_service.get_group_color,  # 获取分团颜色（用于 Unicode 垂直条）
            data_service=self.data_service,  # 数据服务（用于获取最新场次等）
            editable_columns={"玩家名称", "入帮时间"},  # 可双击编辑的列
            option_columns=option_columns,  # 需要右键选项修改的列
            default_sort_column="平均数据",  # 默认排序列
            default_sort_reverse=True  # 降序
        )
        self.table.pack(fill="both", expand=True)
    
    def _get_columns(self) -> List[str]:
        """获取列"""
        columns = ["玩家名称", "门派", "入帮时间", "评级", "所属团", "平均数据", "平均考勤", "场均击败", "场均伤害", "场均治疗"]
        columns.extend(self.data_service.match_names)
        return columns
    
    def _get_data(self) -> List[Dict[str, Any]]:
        """获取数据"""
        data = self.data_service.get_data_panel_rows(
            sect_filter=self.sect_filter,
            group_filter=self.group_filter
        )
        # 搜索过滤
        if self.search_text:
            search_lower = self.search_text.lower()
            data = [row for row in data if search_lower in row.get("玩家名称", "").lower()]
        return data
    
    def _on_edit_name(self, old_name: str, new_name: str):
        """编辑名称回调（双击直接编辑后触发）- 只更新单元格"""
        if not self.data_service.rename_member(old_name, new_name, notify=False):
            # 重命名失败，提示并刷新恢复原值
            messagebox.showerror(
                "失败", 
                f"重命名失败，名称 {new_name} 可能已存在",
                parent=self
            )
            # 失败时恢复原值（单元格）
            if self.table:
                self.table.update_cell(new_name, "玩家名称", old_name)
    
    def _on_edit_cell(self, player_name: str, col_name: str, new_value: str):
        """通用单元格编辑回调 - 只更新数据，不刷新面板"""
        if col_name == "入帮时间":
            self.data_service.update_member_join_time(player_name, new_value, notify=False)
    
    def _on_select_option(self, player_name: str, col_name: str, new_value: str):
        """选项修改回调（单个，门派、评级、所属团）- 只更新单元格，不刷新"""
        # 更新后端数据（notify=False 避免触发全局刷新）
        if col_name == "门派":
            self.data_service.update_member_sect(player_name, new_value, notify=False)
        elif col_name == "评级":
            self.data_service.update_member_rating(player_name, new_value, notify=False)
        elif col_name == "所属团":
            self.data_service.update_member_group(player_name, new_value, notify=False)
        
        # 只更新单元格，不刷新整个面板
        if self.table:
            self.table.update_cell(player_name, col_name, new_value)
    
    def _on_batch_select_option(self, players: List[str], col_name: str, new_value: str):
        """批量选项修改回调 - 只更新相关单元格，不刷新"""
        # 更新后端数据（notify=False 避免触发全局刷新）
        for player_name in players:
            if col_name == "门派":
                self.data_service.update_member_sect(player_name, new_value, notify=False)
            elif col_name == "评级":
                self.data_service.update_member_rating(player_name, new_value, notify=False)
            elif col_name == "所属团":
                self.data_service.update_member_group(player_name, new_value, notify=False)
        
        # 批量更新单元格，不刷新整个面板
        if self.table:
            updates = [(p, col_name, new_value) for p in players]
            self.table.update_cells_batch(updates)
    
    def _on_remove_member(self, player_name: str):
        """移出帮会回调（单个）"""
        result = messagebox.askyesno(
            "确认移出",
            f"确定要将 {player_name} 移出帮会吗？\n\n移出后将移动到退帮名单。",
            parent=self
        )
        if result:
            if self.data_service.remove_member(player_name):
                messagebox.showinfo("成功", f"{player_name} 已移出帮会", parent=self)
            else:
                messagebox.showerror("失败", "移出失败", parent=self)
    
    def _on_batch_remove_members(self, players: List[str]):
        """批量移出帮会回调"""
        result = messagebox.askyesno(
            "确认批量移出",
            f"确定要将以下 {len(players)} 名玩家移出帮会吗？\n\n"
            + "\n".join(f"• {p}" for p in players[:10])
            + (f"\n... 等共 {len(players)} 人" if len(players) > 10 else "")
            + "\n\n移出后将移动到退帮名单。",
            parent=self
        )
        if result:
            success_count = 0
            for player_name in players:
                if self.data_service.remove_member(player_name, notify=False):
                    success_count += 1
            # 最后统一通知刷新
            self.data_service._notify_data_changed()
            messagebox.showinfo(
                "完成", 
                f"已成功移出 {success_count}/{len(players)} 名玩家",
                parent=self
            )
    
    def _get_old_names(self, name: str) -> List[str]:
        """获取曾用名回调"""
        return self.data_service.get_member_old_names(name)
    
    def _on_update_attendance(self, cells: List[tuple], status: str):
        """更新考勤状态回调（支持跨场次批量）

        Args:
            cells: [(player_name, match_name, row_idx, col_idx), ...]
            status: 新的考勤状态
        """
        # 收集需要更新的单元格
        cells_to_update = []  # [(row_idx, col_idx, new_value), ...]

        # 记录修改前的平均分和需要刷新平均数据的玩家
        players_to_refresh_avg = set()
        old_avg_scores = {}

        # 记录请假同步信息（联赛面板请假→沙盘请假分区）
        leave_sync_players = []  # [(player_name, match_name), ...]

        for cell_info in cells:
            player_name, match_name, row_idx, col_idx = cell_info
            # 记录修改前的平均分
            member = self.data_service._members.get(player_name)
            if member:
                players_to_refresh_avg.add(player_name)
                old_avg_scores[player_name] = member.season_avg_score

            if self.data_service.update_attendance(player_name, match_name, status, notify=False):
                # 确定新的显示值
                if status == "不计入":
                    new_value = "——"  # 长横杠
                elif status == "未参加":
                    new_value = "未参加"
                elif status == "请假":
                    new_value = "请假"  # 显示请假文字
                    # 记录请假同步信息
                    leave_sync_players.append((player_name, match_name))
                else:
                    # 获取原始得分（正常、挂机状态显示数字）
                    member = self.data_service._members.get(player_name)
                    if member and match_name in member.match_records:
                        new_value = int(round(member.match_records[match_name].score))
                    else:
                        new_value = 0

                if row_idx is not None and col_idx is not None:
                    cells_to_update.append((row_idx, col_idx, str(new_value), status))

        # 批量更新单元格
        if cells_to_update and self.table:
            self.table.update_attendance_cells(cells_to_update)

        # 检查平均分是否变化，并刷新"平均数据"列
        need_full_refresh = False
        if players_to_refresh_avg and self.table:
            for player_name in players_to_refresh_avg:
                member = self.data_service._members.get(player_name)
                if member:
                    new_avg = member.season_avg_score
                    old_avg = old_avg_scores.get(player_name, 0)
                    # 检查平均分是否变化（允许微小误差）
                    if abs(new_avg - old_avg) > 0.01:
                        need_full_refresh = True
                    # 刷新"平均数据"列（增量更新）
                    self.table.update_cell(player_name, "平均数据", str(int(new_avg)))

        # 如果平均分变化了，需要触发完整刷新（因为排序可能变化）
        if need_full_refresh:
            # 触发轻量级回调刷新分团统计
            self.data_service._notify_group_stats_changed()
            # 完整刷新面板（因为排序可能变化）
            self.refresh()

        # 请假同步：如果有人被标记为请假，通知沙盘面板更新请假分区显示
        if leave_sync_players and self.on_leave_sync_callback:
            self.on_leave_sync_callback(leave_sync_players)
    
    def refresh(self, saved_config=None):
        """
        刷新面板数据和列配置（处理场次列变化）

        Args:
            saved_config: 存档中的列配置。如果为 None，则从当前表格获取（用于日常刷新）。
                         如果传入值，则使用传入的配置（用于读档后刷新，避免被默认值覆盖）。
        """
        # 保存当前的列配置（hidden_columns 等）
        column_config_to_apply = saved_config
        if column_config_to_apply is None and self.table and hasattr(self.table, 'get_column_config'):
            try:
                column_config_to_apply = self.table.get_column_config()
            except Exception as e:
                logger.warning("获取当前列配置失败: %s", e, exc_info=True)

        if self.table:
            # 检查场次列是否有变化
            current_columns = self._get_columns()
            table_columns = self.table.columns

            # 判断是否需要重建表格
            need_rebuild = len(current_columns) != len(table_columns) or \
               any(c not in table_columns for c in current_columns if c not in ["玩家名称", "门派", "入帮时间", "评级", "所属团", "平均数据", "平均考勤"])

            if need_rebuild:
                # 重建表格以更新场次列
                self.table.destroy()
                self._create_table()
                self._init_font_size()  # 重建表格后重新初始化字体

                # 应用保存的列配置
                if column_config_to_apply:
                    try:
                        self.table.apply_column_config(column_config_to_apply)
                    except Exception as e:
                        logger.warning("重建表格后应用列配置失败: %s", e, exc_info=True)
            else:
                # 场次列没变化，但如果有存档配置仍需应用
                if column_config_to_apply:
                    try:
                        self.table.apply_column_config(column_config_to_apply)
                    except Exception as e:
                        logger.warning("应用列配置失败: %s", e, exc_info=True)
                # 只更新数据
                new_data = self._get_data()
                self.table.set_data(new_data)
        super().refresh()
