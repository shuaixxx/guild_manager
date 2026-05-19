# -*- coding: utf-8 -*-
"""
基础面板类 - 全新版本
"""
from typing import List, Optional, Any, Dict, Set
from tkinter import messagebox

import customtkinter as ctk

from config import COLORS, SECTS, _TABLE_CONFIG_BASE
from ui.components.filter_bar import FilterBar
from ui.components.table import DataTable


class BasePanel(ctk.CTkFrame):
    """基础面板类"""
    
    def __init__(self, parent, data_service, show_filter_bar: bool = True,
                 column_config: Dict[str, Any] = None):
        super().__init__(parent, fg_color=COLORS["bg_primary"], corner_radius=0)

        self.data_service = data_service
        self.show_filter_bar = show_filter_bar
        self.column_config = column_config  # 存档中的列配置，读档后传入

        # 筛选状态（空集合代表"全部"）
        self.sect_filter: Set[str] = set()
        self.group_filter: Set[str] = set()
        self.search_text: str = ""  # 搜索文本

        # 表格引用
        self.table: Optional[DataTable] = None

        # 创建基础结构
        self._create_layout()

        # 注册数据变更回调
        self.data_service.add_data_changed_callback(self.refresh)
    
    def _create_layout(self):
        """创建布局"""
        # 顶部区域（筛选栏 + 工具按钮）
        top_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"], corner_radius=0)
        top_frame.pack(fill="x", padx=5, pady=5)
        
        # 筛选栏
        if self.show_filter_bar:
            self.filter_bar = FilterBar(
                top_frame,
                groups=self.data_service.groups,
                on_filter_change=self._on_filter_change
            )
            self.filter_bar.pack(side="left", fill="x", expand=True)
        
        # 工具按钮区
        self.tool_frame = ctk.CTkFrame(top_frame, fg_color="transparent")
        self.tool_frame.pack(side="right", padx=5)

        # 列管理 + 字号切换
        row1_frame = ctk.CTkFrame(self.tool_frame, fg_color="transparent")
        row1_frame.pack(side="left", padx=(0, 16))

        self.column_mgr_btn = ctk.CTkButton(
            row1_frame,
            text="📊 列管理",
            command=self._show_column_manager,
            width=80,
            height=30,
            fg_color=COLORS["bg_card"],
            hover_color=COLORS["gold_dark"],
            text_color=COLORS["text_primary"],
            font=("Microsoft YaHei UI", 12)
        )
        self.column_mgr_btn.pack(side="left")

        self.font_size_large = False
        btn_font_size = 12

        def _toggle_small():
            self.font_size_large = False
            self._update_font_size()

        def _toggle_large():
            self.font_size_large = True
            self._update_font_size()

        self.font_small_btn = ctk.CTkButton(
            row1_frame,
            text="小",
            command=_toggle_small,
            width=30,
            height=30,
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_dark"],
            text_color=COLORS["text_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            font=("Microsoft YaHei UI", btn_font_size, "bold")
        )
        self.font_small_btn.pack(side="left", padx=(6, 0))

        self.font_large_btn = ctk.CTkButton(
            row1_frame,
            text="大",
            command=_toggle_large,
            width=30,
            height=30,
            fg_color="#2a2f3a",
            hover_color=COLORS["gold_dark"],
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["gold_dark"],
            font=("Microsoft YaHei UI", btn_font_size, "bold")
        )
        self.font_large_btn.pack(side="left", padx=(2, 0))

        # 挂机阈值
        afk_frame = ctk.CTkFrame(self.tool_frame, fg_color="transparent")
        afk_frame.pack(fill="x", pady=(4, 0), padx=(16, 0))

        self.afk_label = ctk.CTkLabel(
            afk_frame,
            text="挂机:",
            font=("Microsoft YaHei UI", 12),
            text_color=COLORS["text_primary"]
        )
        self.afk_label.pack(side="left")

        def _validate_afk_input(P):
            if P == "":
                return True
            if P.isdigit() and 0 <= int(P) <= 100:
                return True
            return False

        self.afk_entry = ctk.CTkEntry(
            afk_frame,
            width=50,
            height=30,
            fg_color=COLORS["bg_card"],
            border_color=COLORS["gold"],
            border_width=1,
            text_color=COLORS["text_primary"],
            justify="center",
            font=("Microsoft YaHei UI", 12),
            validate="key",
            validatecommand=(self.register(_validate_afk_input), "%P")
        )
        self.afk_entry.pack(side="left", padx=(4, 2))
        self.afk_entry.insert(0, str(int(self.data_service.afk_threshold * 100)))
        self.afk_entry.bind("<Return>", self._on_afk_change)
        self.afk_entry.bind("<FocusOut>", self._on_afk_change)

        ctk.CTkLabel(
            afk_frame,
            text="% 最高分",
            font=("Microsoft YaHei UI", 12),
            text_color=COLORS["text_primary"]
        ).pack(side="left")
        self.max_score_label = afk_frame.winfo_children()[-1]

        # 列3：搜索 + 入帮
        col3 = ctk.CTkFrame(self.tool_frame, fg_color="transparent")
        col3.pack(side="left")

        search_frame = ctk.CTkFrame(col3, fg_color="transparent")
        search_frame.pack(fill="x")

        self.search_label = ctk.CTkLabel(
            search_frame,
            text="搜索:",
            font=("Microsoft YaHei UI", 12),
            text_color=COLORS["text_primary"]
        )
        self.search_label.pack(side="left")

        self.search_entry = ctk.CTkEntry(
            search_frame,
            width=180,
            height=30,
            fg_color=COLORS["bg_card"],
            border_color=COLORS["gold"],
            border_width=1,
            text_color=COLORS["text_primary"],
            placeholder_text="输入玩家名称",
            placeholder_text_color="#808080",
            font=("Microsoft YaHei UI", 12)
        )
        self.search_entry.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.search_entry.bind("<Return>", self._on_search)

        join_frame = ctk.CTkFrame(col3, fg_color="transparent")
        join_frame.pack(fill="x", pady=(4, 0))
        
        self.join_label = ctk.CTkLabel(
            join_frame,
            text="入帮:",
            font=("Microsoft YaHei UI", 12),
            text_color=COLORS["text_primary"]
        )
        self.join_label.pack(side="left")
        
        # 限制输入长度验证函数（最多16字符=8汉字）
        def _validate_name_length(P):
            if len(P) <= 16:
                return True
            return False
        
        self.name_entry = ctk.CTkEntry(
            join_frame,
            placeholder_text="名称",
            width=90,
            height=30,
            fg_color=COLORS["bg_card"],
            border_color=COLORS["gold"],
            border_width=1,
            text_color=COLORS["text_primary"],
            placeholder_text_color="#808080",
            font=("Microsoft YaHei UI", 12),
            validate="key",
            validatecommand=(self.register(_validate_name_length), "%P")
        )
        self.name_entry.pack(side="left", padx=(4, 3))
        # 回车键仅确认完毕，转移焦点
        self.name_entry.bind("<Return>", lambda e: self.focus_set())
        
        self.sect_combo = ctk.CTkComboBox(
            join_frame,
            values=SECTS,
            width=90,
            height=30,
            fg_color=COLORS["bg_card"],
            border_color=COLORS["border"],
            button_color=COLORS["gold_dark"],
            button_hover_color=COLORS["gold"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=("Microsoft YaHei UI", 12),
            state="readonly"
        )
        self.sect_combo.set("青云门")
        self.sect_combo.pack(side="left", padx=(3, 3))
        
        self.confirm_btn = ctk.CTkButton(
            join_frame,
            text="✓",
            command=self._add_member,
            width=32,
            height=30,
            fg_color=COLORS["success"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_dark"],
            font=("Microsoft YaHei UI", 14, "bold")
        )
        self.confirm_btn.pack(side="left")
        
        # 表格容器
        self.table_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"], corner_radius=0)
        self.table_frame.pack(fill="both", expand=True, padx=5, pady=5)

        # 初始化字体设置
        self._init_font_size()

    def _init_font_size(self):
        """初始化字号设置"""
        self.font_size_large = False
        # 初始化小/大按钮状态（按钮字体固定12pt）
        btn_font_size = 12
        self.font_small_btn.configure(
            fg_color=COLORS["gold"],
            text_color=COLORS["text_dark"],
            border_width=1,
            border_color=COLORS["gold"],
            font=("Microsoft YaHei UI", btn_font_size, "bold")
        )
        self.font_large_btn.configure(
            fg_color="#2a2f3a",
            text_color=COLORS["text_primary"],
            border_width=1,
            border_color=COLORS["gold_dark"],
            font=("Microsoft YaHei UI", btn_font_size, "bold")
        )

    def _update_font_size(self):
        """更新字号 - 小字=12pt，大字=14pt（仅主面板）"""
        font_size = 14 if self.font_size_large else 12
        btn_font_size = 12  # 按钮固定12pt

        # 更新按钮状态
        if self.font_size_large:
            # 大字模式：大按钮亮起，小按钮变暗
            self.font_small_btn.configure(
                fg_color="#2a2f3a",
                text_color=COLORS["text_primary"],
                border_width=1,
                border_color=COLORS["gold_dark"],
                font=("Microsoft YaHei UI", btn_font_size, "bold")
            )
            self.font_large_btn.configure(
                fg_color=COLORS["gold"],
                text_color=COLORS["text_dark"],
                border_width=1,
                border_color=COLORS["gold"],
                font=("Microsoft YaHei UI", btn_font_size, "bold")
            )
        else:
            # 小字模式：小按钮亮起，大按钮变暗
            self.font_small_btn.configure(
                fg_color=COLORS["gold"],
                text_color=COLORS["text_dark"],
                border_width=1,
                border_color=COLORS["gold"],
                font=("Microsoft YaHei UI", btn_font_size, "bold")
            )
            self.font_large_btn.configure(
                fg_color="#2a2f3a",
                text_color=COLORS["text_primary"],
                border_width=1,
                border_color=COLORS["gold_dark"],
                font=("Microsoft YaHei UI", btn_font_size, "bold")
            )

        # 更新表格字体（右键菜单会跟随）
        if hasattr(self, 'table') and self.table:
            self.table.update_font_size(font_size)

    def _add_member(self):
        """添加成员入帮"""
        from models.member import MemberData
        from datetime import datetime
        
        name = self.name_entry.get().strip()
        sect = self.sect_combo.get()
        
        if not name:
            messagebox.showwarning("提示", "请输入名称", parent=self)
            return
        
        if self.data_service.get_member(name):
            messagebox.showwarning("提示", f"已存在：{name}", parent=self)
            return
        
        m = MemberData(name=name, sect=sect, join_time=datetime.now().strftime("%Y-%m-%d"))
        if self.data_service.add_member(m):
            messagebox.showinfo("成功", f"已入帮：{name}", parent=self)
            self.name_entry.delete(0, "end")
            # 添加成功后转移焦点，隐藏光标
            self.focus_set()
    
    def _on_afk_change(self, event=None):
        """挂机阈值变更"""
        val_str = self.afk_entry.get().strip()

        # 如果为空，清空输入框
        if not val_str:
            return

        try:
            val = int(val_str)
            # 额外范围检查
            if 0 <= val <= 100:
                self.data_service.set_afk_threshold(val / 100.0)
        except ValueError:
            # 非数字输入，清空输入框
            self.afk_entry.delete(0, "end")

        # 确认后转移焦点到主面板，隐藏光标
        self.focus_set()

    def _show_column_manager(self):
        """显示列管理弹窗"""
        if self.table:
            self.table.show_column_manager()
    
    def _auto_resize_columns(self):
        """手动触发自动调整列宽"""
        if self.table:
            self.table.auto_resize_columns()
    
    def _on_filter_change(self, sects: Set[str], groups: Set[str]):
        """筛选变化（空集合代表'全部'）"""
        self.sect_filter = sects
        self.group_filter = groups
        self.refresh()
    
    def _on_search(self, event=None):
        """执行搜索"""
        self.search_text = self.search_entry.get().strip()
        self.refresh()
        # 搜索后转移焦点，隐藏光标
        self.focus_set()
    
    def _get_columns(self) -> List[str]:
        """获取列（子类重写）"""
        return []
    
    def _get_data(self) -> List[Dict[str, Any]]:
        """获取数据（子类重写）"""
        return []
    
    def refresh(self):
        """刷新面板"""
        if self.table:
            data = self._get_data()
            self.table.set_data(data)
        
        if hasattr(self, 'filter_bar'):
            self.filter_bar.update_groups(self.data_service.groups)
    
    def destroy(self):
        """销毁"""
        self.data_service.remove_data_changed_callback(self.refresh)
        super().destroy()
