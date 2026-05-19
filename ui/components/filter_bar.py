# -*- coding: utf-8 -*-
"""
筛选栏组件 - 黑金主题CustomTkinter版本
提供门派和分团的多重筛选功能
"""
from typing import Dict, List, Set, Optional, Callable

import customtkinter as ctk

from config import COLORS, FONTS, SECTS, SECT_COLORS

_FONT       = ("Microsoft YaHei UI", 12)
_FONT_LABEL = ("Microsoft YaHei UI", 12)


class FilterBar(ctk.CTkFrame):
    """
    筛选栏组件 - 黑金主题，支持多重筛选

    门派和分团均支持多选：
    - 点击"全部"：清除该行已选项，显示全部
    - 点击具体项：切换选中状态（可同时选多个）
    - 若全部取消勾选，自动回到"全部"状态

    回调 on_filter_change(selected_sects: Set[str], selected_groups: Set[str])
    空集合代表"全部"。
    """

    def __init__(self, parent, groups: List[str],
                 on_filter_change: Optional[Callable] = None):
        super().__init__(parent, fg_color=COLORS["bg_card"], corner_radius=8)

        self.groups = groups
        self.on_filter_change = on_filter_change

        # 当前筛选状态：空集合 = "全部"
        self.selected_sects: Set[str] = set()
        self.selected_groups: Set[str] = set()

        # 按钮引用
        self.sect_buttons: Dict[str, ctk.CTkButton] = {}
        self.group_buttons: Dict[str, ctk.CTkButton] = {}

        self._create_widgets()

    # ------------------------------------------------------------------ layout
    def _create_widgets(self):
        # 门派筛选行
        sect_frame = ctk.CTkFrame(self, fg_color="transparent")
        sect_frame.pack(fill="x", pady=(6, 4), padx=10)

        ctk.CTkLabel(
            sect_frame,
            text="门派筛选：",
            font=_FONT_LABEL,
            text_color=COLORS["gold"]
        ).pack(side="left", padx=(0, 8))

        self.sect_button_frame = ctk.CTkFrame(sect_frame, fg_color="transparent")
        self.sect_button_frame.pack(side="left", fill="x", expand=True)
        self._create_sect_buttons()

        # 分团筛选行
        group_frame = ctk.CTkFrame(self, fg_color="transparent")
        group_frame.pack(fill="x", pady=(4, 6), padx=10)

        ctk.CTkLabel(
            group_frame,
            text="分团筛选：",
            font=_FONT_LABEL,
            text_color=COLORS["gold"]
        ).pack(side="left", padx=(0, 8))

        self.group_button_frame = ctk.CTkFrame(group_frame, fg_color="transparent")
        self.group_button_frame.pack(side="left", fill="x", expand=True)
        self._create_group_buttons()

    # --------------------------------------------------------------- builders
    def _create_sect_buttons(self):
        for w in self.sect_button_frame.winfo_children():
            w.destroy()
        self.sect_buttons.clear()

        self._add_btn(self.sect_button_frame, "全部", self.sect_buttons,
                      lambda: self._on_sect_click(None),
                      is_selected=not self.selected_sects)

        for sect in SECTS:
            self._add_btn(self.sect_button_frame, sect, self.sect_buttons,
                          lambda s=sect: self._on_sect_click(s),
                          is_selected=sect in self.selected_sects,
                          sect_color=SECT_COLORS.get(sect))

    def _create_group_buttons(self):
        for w in self.group_button_frame.winfo_children():
            w.destroy()
        self.group_buttons.clear()

        self._add_btn(self.group_button_frame, "全部", self.group_buttons,
                      lambda: self._on_group_click(None),
                      is_selected=not self.selected_groups)

        for group in self.groups:
            self._add_btn(self.group_button_frame, group, self.group_buttons,
                          lambda g=group: self._on_group_click(g),
                          is_selected=group in self.selected_groups)

    def _add_btn(self, parent, text, button_dict, command,
                 is_selected, sect_color=None):
        """创建单个筛选按钮"""
        if is_selected:
            fg      = COLORS["gold"]
            tc      = COLORS["text_dark"]
            hover   = COLORS["gold_hover"]
            bw      = 0
            bc      = COLORS["gold"]
        else:
            fg      = COLORS["btn_secondary_bg"]
            tc      = sect_color if sect_color else COLORS["text_secondary"]
            hover   = COLORS["btn_secondary_hover"]
            bw      = 1
            bc      = sect_color if sect_color else COLORS["border"]

        tlen = len(text)
        if tlen <= 2:
            w = 58
        elif tlen <= 3:
            w = 70
        elif tlen <= 4:
            w = 82
        else:
            w = 96

        btn = ctk.CTkButton(
            parent, text=text, font=_FONT,
            fg_color=fg, hover_color=hover, text_color=tc,
            border_width=bw, border_color=bc,
            width=w, height=30, corner_radius=6,
            command=command
        )
        btn.pack(side="left", padx=3)
        button_dict[text] = btn

    # --------------------------------------------------------------- handlers
    def _on_sect_click(self, sect: Optional[str]):
        if sect is None:
            # "全部"：清空选择
            self.selected_sects.clear()
        else:
            # 切换选中状态
            if sect in self.selected_sects:
                self.selected_sects.discard(sect)
            else:
                self.selected_sects.add(sect)
        self._refresh_sect_styles()
        self._notify_change()

    def _on_group_click(self, group: Optional[str]):
        if group is None:
            self.selected_groups.clear()
        else:
            if group in self.selected_groups:
                self.selected_groups.discard(group)
            else:
                self.selected_groups.add(group)
        self._refresh_group_styles()
        self._notify_change()

    # ------------------------------------------------------------- style sync
    def _refresh_sect_styles(self):
        all_selected = not self.selected_sects
        for text, btn in self.sect_buttons.items():
            if text == "全部":
                sel = all_selected
                sc  = None
            else:
                sel = text in self.selected_sects
                sc  = SECT_COLORS.get(text)
            self._apply_style(btn, sel, sc)

    def _refresh_group_styles(self):
        all_selected = not self.selected_groups
        for text, btn in self.group_buttons.items():
            if text == "全部":
                sel = all_selected
                sc  = None
            else:
                sel = text in self.selected_groups
                sc  = None
            self._apply_style(btn, sel, sc)

    def _apply_style(self, btn, is_selected, sect_color=None):
        if is_selected:
            btn.configure(
                fg_color=COLORS["gold"],
                text_color=COLORS["text_dark"],
                border_width=0,
                border_color=COLORS["gold"]
            )
        else:
            btn.configure(
                fg_color=COLORS["btn_secondary_bg"],
                text_color=sect_color if sect_color else COLORS["text_secondary"],
                border_width=1,
                border_color=sect_color if sect_color else COLORS["border"]
            )

    # ----------------------------------------------------------------- notify
    def _notify_change(self):
        if self.on_filter_change:
            self.on_filter_change(
                set(self.selected_sects),
                set(self.selected_groups)
            )

    # ----------------------------------------------------------------- public
    def update_groups(self, groups: List[str]):
        """更新分团列表（保留已选分团中仍有效的项）"""
        self.groups = groups
        self.selected_groups &= set(groups)
        self._create_group_buttons()

    def reset(self):
        """重置所有筛选"""
        self.selected_sects.clear()
        self.selected_groups.clear()
        self._refresh_sect_styles()
        self._refresh_group_styles()
        self._notify_change()

    def get_filter_state(self) -> tuple:
        """返回 (selected_sects, selected_groups)，空集合代表'全部'"""
        return (set(self.selected_sects), set(self.selected_groups))
