# -*- coding: utf-8 -*-
"""
分团管理面板（黑金主题CustomTkinter版本）- 5分页版本
支持评分/击败/输出/治疗/承伤 五个页面的切换显示
"""
import tkinter as tk

import customtkinter as ctk
from tkinter import messagebox
from typing import Dict, Optional, List

from config import COLORS, FONTS, GROUP_COLOR_OPTIONS, get_px, get_font, get_line_px


class GroupPanel(ctk.CTkFrame):
    """分团管理面板 - 黑金主题卡片式布局 - 5分页版本"""

    MAX_GROUPS = 8

    # 页面类型
    PAGE_DATA = "data"        # 数据页面（综合评分）
    PAGE_KDA = "kda"          # KDA页面
    PAGE_OUTPUT = "output"    # 输出页面
    PAGE_HEAL = "heal"        # 治疗页面
    PAGE_D_TAKEN = "d_taken"  # 承伤页面

    # 字段中英文映射（用于前端显示）
    FIELD_DISPLAY_NAMES = {
        # 数据面板
        "season_avg_data": "赛季平均",
        "last_avg_data": "最新场均",
        # KDA面板
        "season_avg_kills": "赛季平均",
        "last_avg_kills": "最新场均",
        "last_total_kills": "最新总",
        # 输出面板
        "season_avg_damage": "赛季平均",
        "last_avg_damage": "最新场均",
        "last_total_damage": "最新总",
        # 治疗面板
        "season_avg_heal": "赛季平均",
        "last_avg_heal": "最新场均",
        "last_total_heal": "最新总",
        # 承伤面板
        "season_avg_d_taken": "赛季平均",
        "last_avg_d_taken": "最新场均",
        "last_total_d_taken": "最新总",
    }

    # 页面配置：id, 按钮文字, 表头配置
    # 命名规范：[维度]_[指标]
    # - season_avg_xxx: 赛季平均
    # - last_avg_xxx: 最新场次平均
    PAGES = {
        PAGE_DATA: {
            "name": "数据",
            "columns": [
                {"id": "icon", "header": "颜色", "width": 50},
                {"id": "name", "header": "团名", "width": 75},
                {"id": "season_avg_data", "header": "赛季平均", "width": 80},
                {"id": "last_avg_data", "header": "最新场均", "width": 80},
            ]
        },
        PAGE_KDA: {
            "name": "击败",
            "columns": [
                {"id": "icon", "header": "颜色", "width": 50},
                {"id": "name", "header": "团名", "width": 75},
                {"id": "season_avg_kills", "header": "赛季平均", "width": 80},
                {"id": "last_avg_kills", "header": "最新场均", "width": 80},
            ]
        },
        PAGE_OUTPUT: {
            "name": "输出",
            "columns": [
                {"id": "icon", "header": "颜色", "width": 50},
                {"id": "name", "header": "团名", "width": 75},
                {"id": "season_avg_damage", "header": "赛季平均", "width": 80},
                {"id": "last_avg_damage", "header": "最新场均", "width": 80},
            ]
        },
        PAGE_HEAL: {
            "name": "治疗",
            "columns": [
                {"id": "icon", "header": "颜色", "width": 50},
                {"id": "name", "header": "团名", "width": 75},
                {"id": "season_avg_heal", "header": "赛季平均", "width": 80},
                {"id": "last_avg_heal", "header": "最新场均", "width": 80},
            ]
        },
        PAGE_D_TAKEN: {
            "name": "承伤",
            "columns": [
                {"id": "icon", "header": "颜色", "width": 50},
                {"id": "name", "header": "团名", "width": 75},
                {"id": "season_avg_d_taken", "header": "赛季平均", "width": 80},
                {"id": "last_avg_d_taken", "header": "最新场均", "width": 80},
            ]
        }
    }

    # 可选颜色列表
    COLOR_OPTIONS = GROUP_COLOR_OPTIONS

    CARD_COLORS = [
        "#1a2634", "#1f2937", "#1a1f2e", "#1f2328",
        "#1a2420", "#2a1f1a", "#1f1a2a", "#2a2a1a",
    ]

    def __init__(self, parent, data_service, on_groups_changed=None, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_card"], width=310, corner_radius=0)

        self.data_service = data_service
        self.on_groups_changed = on_groups_changed
        self.group_widgets: Dict[str, dict] = {}  # 存储每个团的UI组件

        # 当前页面
        self.current_page = self.PAGE_DATA

        self.pack_propagate(False)
        self._create_widgets()

        # 初始化加载分团数据
        self.refresh()

        # 注册分团统计变更回调（轻量级，不会导致全局刷新）
        self.data_service.add_group_stats_changed_callback(self._on_stats_changed)

    def _create_widgets(self):
        """创建组件"""
        # ========== 标题行 ==========
        title_frame = ctk.CTkFrame(self, fg_color="transparent", height=40)
        title_frame.pack(fill="x", padx=10, pady=(8, 0))
        title_frame.pack_propagate(False)

        ctk.CTkLabel(
            title_frame,
            text="分团管理",
            font=FONTS["heading"],
            text_color=COLORS["gold"]
        ).pack(side="left", pady=5)

        # 添加按钮（绿色 + 文字）
        add_btn = ctk.CTkButton(
            title_frame,
            text="＋ 添加团",
            command=self._add_group,
            fg_color="#1a5c1a",
            hover_color="#228B22",
            text_color="#FFFFFF",
            width=70,
            height=26,
            corner_radius=6,
            font=("Microsoft YaHei UI", 12)
        )
        add_btn.pack(side="right", pady=5)

        # ========== 分页按钮行 ==========
        self.page_button_frame = ctk.CTkFrame(self, fg_color="transparent", height=36)
        self.page_button_frame.pack(fill="x", padx=10, pady=(5, 5))
        self.page_button_frame.pack_propagate(False)

        # 创建4个分页按钮
        self.page_buttons = {}
        btn_width = 50
        btn_height = 28

        for page_id, page_config in self.PAGES.items():
            btn = ctk.CTkButton(
                self.page_button_frame,
                text=page_config["name"],
                command=lambda p=page_id: self._switch_page(p),
                width=btn_width,
                height=btn_height,
                corner_radius=6,
                font=("Microsoft YaHei UI", 12, "bold")
            )
            btn.pack(side="left", padx=(0, 4))
            self.page_buttons[page_id] = btn

        # 初始按钮状态
        self._update_page_buttons()

        # ========== 分割线 - 使用 get_line_px 保持纤细 ==========
        ctk.CTkFrame(self, fg_color=COLORS["gold_dark"], height=get_line_px(1)).pack(fill="x", padx=get_px(10), pady=(0, get_px(5)))

        # ========== 主体区域：表头 + 数据 ==========
        # 外层容器
        self.columns_frame = ctk.CTkFrame(self, fg_color="transparent", width=280)
        self.columns_frame.pack(fill="both", expand=True, padx=4, pady=(0, 5))
        self.columns_frame.pack_propagate(False)

        # 创建表头容器（固定高度28px）
        self.header_frame = ctk.CTkFrame(self.columns_frame, fg_color="transparent", height=28)
        self.header_frame.pack(fill="x")
        self.header_frame.pack_propagate(False)

        # 创建表头列容器
        self.header_columns = {}

        # 创建滚动区域容器
        self.scroll_container = ctk.CTkFrame(self.columns_frame, fg_color="transparent")
        self.scroll_container.pack(fill="both", expand=True)

        # 创建数据列容器
        self.column_containers = {}

        # 创建表头
        self._create_headers()

        # ========== 底部提示 ==========
        tip_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_hover"], height=26, corner_radius=4)
        tip_frame.pack(fill="x", padx=10, pady=(0, 8))
        tip_frame.pack_propagate(False)

        ctk.CTkLabel(
            tip_frame,
            text="💡 点击颜色更换 · 点击团名编辑",
            font=("Microsoft YaHei UI", 12),
            text_color=COLORS["text_muted"]
        ).pack(expand=True)

    def _update_page_buttons(self):
        """更新分页按钮状态（参考字体大小切换逻辑）"""
        for page_id, btn in self.page_buttons.items():
            if page_id == self.current_page:
                # 当前页面：金色高亮
                btn.configure(
                    fg_color=COLORS["gold"],
                    text_color=COLORS["text_dark"],
                    hover_color=COLORS["gold_dark"],
                    border_width=1,
                    border_color=COLORS["gold"]
                )
            else:
                # 非当前页面：深色底让按钮可见
                btn.configure(
                    fg_color="#2a2f3a",
                    text_color=COLORS["text_primary"],
                    hover_color=COLORS["gold_dark"],
                    border_width=1,
                    border_color=COLORS["gold_dark"]
                )

    def _switch_page(self, page_id: str):
        """切换页面"""
        if page_id == self.current_page:
            return

        self.current_page = page_id
        self._update_page_buttons()
        self._rebuild_all_cards()

    def _get_current_columns(self):
        """获取当前页面的列配置"""
        return self.PAGES[self.current_page]["columns"]

    def _create_headers(self):
        """创建表头 - 根据当前页面动态创建"""
        self._rebuild_headers()

    def _rebuild_headers(self):
        """重建表头"""
        # 清除旧的表头
        for child in self.header_frame.winfo_children():
            child.destroy()

        # 清除旧的数据列容器
        for child in self.scroll_container.winfo_children():
            child.destroy()
        self.column_containers.clear()

        columns = self._get_current_columns()
        HEADER_HEIGHT = 28

        # 创建表头列
        for col in columns:
            col_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent", width=col["width"])
            col_frame.pack(side="left", fill="y")
            col_frame.pack_propagate(False)
            self.header_columns[col["id"]] = col_frame

            # 表头文字
            label = ctk.CTkLabel(
                col_frame,
                text=col["header"],
                font=("Microsoft YaHei UI", 12, "bold"),
                text_color=COLORS["gold"],
                height=HEADER_HEIGHT
            )
            label.place(relx=0.5, rely=0.5, anchor="center")

            # 数据列容器
            data_col_frame = ctk.CTkFrame(
                self.scroll_container,
                fg_color="transparent",
                width=col["width"]
            )
            data_col_frame.pack(side="left", fill="y", padx=1)
            data_col_frame.pack_propagate(False)
            self.column_containers[col["id"]] = data_col_frame

        # 固定删除列（表头占位 + 数据容器）
        del_header_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent", width=25)
        del_header_frame.pack(side="left", fill="y")
        del_header_frame.pack_propagate(False)

        del_col_frame = ctk.CTkFrame(self.scroll_container, fg_color="transparent", width=25)
        del_col_frame.pack(side="left", fill="y")
        del_col_frame.pack_propagate(False)
        self.column_containers["_delete"] = del_col_frame

    def _rebuild_all_cards(self):
        """重建所有团卡片"""
        # 重建表头（如果列配置变化）
        self._rebuild_headers()

        # 清除所有数据列中的内容
        for col_id in self.column_containers:
            container = self.column_containers[col_id]
            for child in container.winfo_children():
                child.destroy()

        self.group_widgets.clear()

        stats = self.data_service.get_group_stats()

        for idx, group in enumerate(self.data_service.groups):
            self._create_group_card(group, stats, idx)

    def _create_group_card(self, group: str, stats: dict, idx: int):
        """创建团卡片"""
        gs = stats.get(group, {})

        card_color = self.CARD_COLORS[idx % len(self.CARD_COLORS)]

        # 统一行高配置
        ROW_HEIGHT = 40
        ROW_PADY = 2

        # 存储组件引用
        self.group_widgets[group] = {}

        columns = self._get_current_columns()

        for col in columns:
            col_id = col["id"]

            # 根据列ID创建不同内容
            if col_id == "icon":
                # 颜色列
                self._create_color_column(group, ROW_HEIGHT, ROW_PADY)
            elif col_id == "name":
                # 团名列
                self._create_name_column(group, card_color, ROW_HEIGHT, ROW_PADY)
            else:
                # 数据列 - 根据当前页面和数据字段
                self._create_data_column(group, gs, col_id, ROW_HEIGHT, ROW_PADY)

        # 固定删除列
        self._create_delete_column(group, ROW_HEIGHT, ROW_PADY)

    def _create_color_column(self, group: str, row_height: int, row_pady: int):
        """创建颜色列"""
        icon_frame = ctk.CTkFrame(
            self.column_containers["icon"],
            fg_color="transparent",
            height=row_height,
            width=50
        )
        icon_frame.pack(fill="x", pady=row_pady)
        icon_frame.pack_propagate(False)

        current_color = self.data_service.get_group_color(group)
        color_btn = ctk.CTkButton(
            icon_frame,
            text="",
            command=lambda g=group: self._show_color_menu_from_button(g),
            fg_color=current_color if current_color else "#404040",
            hover_color=current_color if current_color else "#505050",
            width=16,
            height=16,
            corner_radius=8,
            border_width=1,
            border_color=COLORS["gold_dark"]
        )
        color_btn.place(relx=0.5, rely=0.5, anchor="center")

        self.group_widgets[group]["color_btn"] = color_btn

    def _create_name_column(self, group: str, card_color: str, row_height: int, row_pady: int):
        """创建团名列"""
        name_frame = ctk.CTkFrame(
            self.column_containers["name"],
            fg_color=card_color,
            corner_radius=4,
            height=row_height,
            width=75
        )
        name_frame.pack(fill="x", pady=row_pady)
        name_frame.pack_propagate(False)

        entry = ctk.CTkEntry(
            name_frame,
            font=("Microsoft YaHei UI", 12),
            fg_color="#2a2a2a",
            border_color=COLORS["gold"],
            border_width=1,
            text_color=COLORS["text_primary"],
            height=26
        )
        entry.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.9)
        entry.insert(0, group)

        entry.bind("<Return>", lambda e, g=group, ent=entry: self._on_name_submit(g, ent))

        self.group_widgets[group]["entry"] = entry

    def _create_delete_column(self, group: str, row_height: int, row_pady: int):
        """创建删除列（未分团不显示叉号）"""
        cell = ctk.CTkFrame(
            self.column_containers["_delete"],
            fg_color="transparent",
            height=row_height,
            width=25
        )
        cell.pack(fill="x", pady=row_pady)
        cell.pack_propagate(False)

        if group != "未分团":
            del_btn = ctk.CTkButton(
                cell,
                text="×",
                command=lambda g=group: self._del_group(g),
                fg_color="transparent",
                hover_color="#5a1a1a",
                text_color="#cc3333",
                width=22,
                height=22,
                corner_radius=4,
                font=("Microsoft YaHei UI", 18, "bold")
            )
            del_btn.place(relx=0.5, rely=0.5, anchor="center")
            self.group_widgets[group]["del_btn"] = del_btn

    def _create_data_column(self, group: str, gs: dict, col_id: str, row_height: int, row_pady: int):
        """创建数据列"""
        # 获取对应字段的值
        value = gs.get(col_id, 0)

        # 创建容器
        data_frame = ctk.CTkFrame(
            self.column_containers[col_id],
            fg_color="transparent",
            height=row_height,
            width=60
        )
        data_frame.pack(fill="x", pady=row_pady)
        data_frame.pack_propagate(False)

        # 根据值决定显示颜色
        if value > 0:
            text_color = COLORS["text_secondary"]
            text_value = self._format_value(value, col_id)
        else:
            text_color = COLORS["text_muted"]
            text_value = "—"

        label = ctk.CTkLabel(
            data_frame,
            text=text_value,
            font=("Microsoft YaHei UI", 12, "bold"),
            text_color=text_color
        )
        label.place(relx=0.5, rely=0.5, anchor="center")

        # 存储引用以便更新
        self.group_widgets[group][f"{col_id}_label"] = label

    def _format_value(self, value: float, col_id: str) -> str:
        """格式化数值显示"""
        if value >= 10000:
            return f"{value/10000:.1f}w"
        elif value >= 1000:
            return f"{value/1000:.1f}k"
        else:
            return str(int(value))

    def _on_name_submit(self, old_name: str, entry: ctk.CTkEntry):
        """团名提交（只响应回车键）"""
        new_name = entry.get().strip()

        # 名字没变，不处理
        if new_name == old_name:
            entry.focus_set()
            return

        # 限制4个字
        if len(new_name) > 4:
            new_name = new_name[:4]
            entry.delete(0, "end")
            entry.insert(0, new_name)

        # 空名字，不处理
        if not new_name:
            entry.delete(0, "end")
            entry.insert(0, old_name)
            entry.focus_set()
            return

        # 检查重名
        if new_name in self.data_service.groups:
            messagebox.showwarning("提示", f"团名「{new_name}」已存在", parent=self)
            entry.delete(0, "end")
            entry.insert(0, old_name)
            entry.focus_set()
            return

        # 执行重命名
        if self.data_service.rename_group(old_name, new_name, notify=False):
            self._rebuild_all_cards()
            self._notify_groups_changed(old_name, new_name)

        entry.focus_set()

    def _show_color_menu(self, group: str, event):
        """显示颜色选择弹窗（通过事件）"""
        x = event.x_root
        y = event.y_root
        self._show_color_menu_at(group, x, y)

    def _show_color_menu_from_button(self, group: str):
        """显示颜色选择弹窗（通过按钮调用）"""
        widgets = self.group_widgets.get(group)
        if not widgets:
            return

        btn = widgets.get("color_btn")
        if not btn:
            return

        x = btn.winfo_rootx() + btn.winfo_width() // 2
        y = btn.winfo_rooty() + btn.winfo_height() // 2
        self._show_color_menu_at(group, x, y)

    def _show_color_menu_at(self, group: str, x: int, y: int):
        """在指定位置显示颜色选择弹窗"""
        popup = ctk.CTkToplevel(self)
        popup.title("")
        popup.overrideredirect(True)
        popup.configure(fg_color=COLORS["bg_card"])
        popup.attributes("-topmost", True)

        popup.geometry(f"+{x}+{y}")

        frame = ctk.CTkFrame(popup, fg_color=COLORS["bg_card"], corner_radius=get_px(8))
        frame.pack(padx=get_px(2), pady=get_px(2))

        def select_color(color):
            self._on_color_select(group, color)
            popup.destroy()

        no_color_btn = ctk.CTkButton(
            frame,
            text="○ 无",
            command=lambda: select_color(""),
            fg_color="transparent",
            hover_color=COLORS["gold_dark"],
            text_color=COLORS["text_muted"],
            width=get_px(70),
            height=get_px(32),
            font=get_font(12)
        )
        no_color_btn.grid(row=0, column=0, columnspan=4, padx=get_px(4), pady=get_px(4), sticky="ew")

        colors = self.COLOR_OPTIONS
        for idx, color in enumerate(colors):
            row = (idx // 4) + 1
            col = idx % 4

            btn = ctk.CTkButton(
                frame,
                text="",
                command=lambda c=color: select_color(c),
                fg_color=color,
                hover_color=color,
                width=28,
                height=28,
                corner_radius=14,
                border_width=2,
                border_color=COLORS["gold"]
            )
            btn.grid(row=row, column=col, padx=4, pady=4)

        def on_focus_out(e):
            try:
                popup.destroy()
            except tk.TclError:
                pass

        popup.bind("<FocusOut>", on_focus_out)
        popup.focus_set()

    def _on_color_select(self, group: str, color: str):
        """选择颜色"""
        self.data_service.set_group_color(group, color, notify=False)

        widgets = self.group_widgets.get(group)
        if widgets and widgets.get("color_btn"):
            widgets["color_btn"].configure(
                fg_color=color if color else "#404040",
                hover_color=color if color else "#505050"
            )

        self._notify_groups_changed()

    def _notify_groups_changed(self, old_name: str = None, new_name: str = None):
        """通知分团变化"""
        if self.on_groups_changed:
            self.on_groups_changed(old_name, new_name)

    def _add_group(self):
        """添加团"""
        current_count = len([g for g in self.data_service.groups if g != "未分团"])
        if current_count >= self.MAX_GROUPS:
            messagebox.showwarning("提示", f"最多只能添加 {self.MAX_GROUPS} 个团", parent=self)
            return

        for i in range(1, self.MAX_GROUPS + 1):
            name = f"{i}团"
            if name not in self.data_service.groups:
                if self.data_service.add_group(name, notify=False):
                    self._rebuild_all_cards()
                    self._notify_groups_changed()
                return

    def _del_group(self, group: str):
        """删除团"""
        if group == self.data_service.groups[0] if self.data_service.groups else None:
            messagebox.showwarning("提示", "第一团无法删除", parent=self)
            return

        stats = self.data_service.get_group_stats()
        count = stats.get(group, {}).get("team_count", 0)

        msg = f"确定删除「{group}」吗？"
        if count > 0:
            msg += f"\n\n⚠️ 该团有 {count} 名成员，将移至「未分团」"

        result = messagebox.askyesno("确认删除", msg, parent=self)
        if result:
            self.data_service.remove_group(group, notify=False)
            self._rebuild_all_cards()
            self._notify_groups_changed()

    def _on_stats_changed(self):
        """分团统计变更回调 - 更新当前页面所有数据"""
        stats = self.data_service.get_group_stats()
        columns = self._get_current_columns()

        for group, widgets in self.group_widgets.items():
            gs = stats.get(group, {})

            # 更新当前页面所有数据列
            for col in columns:
                col_id = col["id"]
                if col_id in ["icon", "name"]:
                    continue

                label_key = f"{col_id}_label"
                value = gs.get(col_id, 0)

                if widgets.get(label_key):
                    if value > 0:
                        text_value = self._format_value(value, col_id)
                        widgets[label_key].configure(text=text_value, text_color=COLORS["text_secondary"])
                    else:
                        widgets[label_key].configure(text="—", text_color=COLORS["text_muted"])

    def refresh(self):
        """刷新（公开方法）"""
        self._rebuild_all_cards()
