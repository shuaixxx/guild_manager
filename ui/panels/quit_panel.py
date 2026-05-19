# -*- coding: utf-8 -*-
"""
退帮名单面板 - 复用 DataPanel
"""
from typing import List, Dict, Any

from .data_panel import DataPanel


class QuitPanel(DataPanel):
    """
    退帮名单面板
    
    显示：玩家名称、门派、入帮时间、退帮时间、评级、所属团、平均数据、平均考勤、各场次得分
    与联赛数据的区别：多一列"退帮时间"，数据来源为退帮成员
    
    功能：
    - 右键玩家名称列可编辑名称
    - 悬浮玩家名称显示曾用名
    - 入帮时间、退帮时间均可双击直接编辑
    """
    
    def _create_table(self):
        """创建表格 - 添加退帮时间到可编辑列"""
        columns = self._get_columns()
        
        # 选项列配置（右键选择修改）- 使用动态分团列表
        from config import SECTS, RATINGS
        from ui.components.table import DataTable  # 导入 DataTable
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
            on_rejoin_member=self._on_rejoin_member,  # 加入帮会回调
            on_batch_rejoin_members=self._on_batch_rejoin_members,  # 批量加入帮会回调
            on_update_attendance=self._on_update_attendance,  # 更新考勤状态回调
            get_old_names=self._get_old_names,
            get_group_icon=self.data_service.get_group_icon,  # 获取分团图标（已废弃）
            get_group_color=self.data_service.get_group_color,  # 获取分团颜色（用于 Unicode 垂直条）
            editable_columns={"玩家名称", "入帮时间", "退帮时间"},  # 可双击编辑的列（添加退帮时间）
            option_columns=option_columns,  # 需要右键选项修改的列
            default_sort_column="退帮时间",  # 默认按退帮时间排序
            default_sort_reverse=True  # 降序（最新的在上面）
        )
        self.table.pack(fill="both", expand=True)
    
    def _get_columns(self) -> List[str]:
        """获取列 - 比联赛数据多一列退帮时间"""
        columns = ["玩家名称", "门派", "入帮时间", "退帮时间", "评级", "所属团", "平均数据", "平均考勤"]
        columns.extend(self.data_service.match_names)
        return columns
    
    def _get_data(self) -> List[Dict[str, Any]]:
        """获取数据 - 使用退帮成员数据"""
        return self.data_service.get_quit_panel_rows()
    
    def _on_edit_cell(self, player_name: str, col_name: str, new_value: str):
        """通用单元格编辑回调 - 只更新数据，不刷新面板"""
        if col_name == "入帮时间":
            self.data_service.update_member_join_time(player_name, new_value, notify=False)
        elif col_name == "退帮时间":
            self.data_service.update_member_quit_time(player_name, new_value, notify=False)

    def _on_rejoin_member(self, player_name: str):
        """加入帮会回调（单个）- 将退帮成员恢复为在帮"""
        from tkinter import messagebox
        result = messagebox.askyesno(
            "确认加入",
            f"确定要将 {player_name} 重新加入帮会吗？",
            parent=self
        )
        if result:
            if self.data_service.restore_member(player_name):
                messagebox.showinfo("成功", f"{player_name} 已重新加入帮会", parent=self)
            else:
                messagebox.showerror("失败", "操作失败", parent=self)

    def _on_batch_rejoin_members(self, players: List[str]):
        """批量加入帮会回调"""
        from tkinter import messagebox
        result = messagebox.askyesno(
            "确认批量加入",
            f"确定要将以下 {len(players)} 名玩家重新加入帮会吗？\n\n"
            + "\n".join(f"• {p}" for p in players[:10])
            + (f"\n... 等共 {len(players)} 人" if len(players) > 10 else ""),
            parent=self
        )
        if result:
            success_count = 0
            for player_name in players:
                if self.data_service.restore_member(player_name):
                    success_count += 1
            messagebox.showinfo("完成", f"已成功将 {success_count} 名玩家重新加入帮会", parent=self)
