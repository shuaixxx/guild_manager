# -*- coding: utf-8 -*-
"""
权重配置面板（黑金主题CustomTkinter版本）
"""
import tkinter as tk

import customtkinter as ctk
from tkinter import messagebox
from typing import Dict

from config import COLORS, FONTS, SECTS, SECT_COLORS, get_px, get_line_px, WEIGHT_FIELD_DISPLAY_NAMES, WEIGHT_FIELDS


class WeightPanel(ctk.CTkFrame):
    """权重配置面板 - 黑金主题"""
    
    def __init__(self, parent, data_service, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_card"], width=350, corner_radius=0)
        
        self.data_service = data_service
        self.weight_vars: Dict[str, Dict[str, tk.StringVar]] = {}
        self.flag_carry_time_var = tk.StringVar(value=str(int(data_service.flag_carry_time_rate)))
        
        # 固定宽度
        self.pack_propagate(False)
        
        # 注册输入验证函数（限制 0-10，保留两位小数）
        self._register_validators()
        
        # 创建可滚动区域
        self._create_scrollable()
        self._create_widgets()
    
    def _register_validators(self):
        """注册输入验证函数"""
        # 权重系数验证：0-10，最多两位小数
        self._weight_validate_cmd = self.register(self._validate_weight)
        # 持旗时间验证：0-10，最多两位小数
        self._flag_validate_cmd = self.register(self._validate_flag)
    
    def _validate_weight(self, P):
        """验证权重系数输入"""
        # 空字符串允许（用于清除）
        if P == "":
            return True
        # 只能包含数字和小数点
        if P.count('.') > 1:
            return False
        # 小数点后最多两位
        if '.' in P:
            parts = P.split('.')
            if len(parts[1]) > 2:
                return False
        # 检查是否为有效数字
        try:
            val = float(P)
            if val < 0 or val > 10:
                return False
            return True
        except ValueError:
            return False
    
    def _validate_flag(self, P):
        """验证持旗时间输入"""
        # 空字符串允许（用于清除）
        if P == "":
            return True
        # 只能包含数字和小数点
        if P.count('.') > 1:
            return False
        # 小数点后最多两位
        if '.' in P:
            parts = P.split('.')
            if len(parts[1]) > 2:
                return False
        # 检查是否为有效数字
        try:
            val = float(P)
            if val < 0 or val > 10:
                return False
            return True
        except ValueError:
            return False
    
    def _create_scrollable(self):
        """创建可滚动区域"""
        self.scroll_frame = ctk.CTkScrollableFrame(
            self, 
            fg_color="transparent",
            scrollbar_button_color=COLORS["scrollbar_thumb"],
            scrollbar_button_hover_color=COLORS["scrollbar_thumb_hover"]
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=5, pady=5)
    
    def _create_widgets(self):
        """创建组件"""
        # 标题
        title_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        title_frame.pack(fill="x", pady=(0, 6))
        
        ctk.CTkLabel(
            title_frame,
            text="⚙️ 权重配置",
            font=FONTS["heading"],
            text_color=COLORS["gold"]
        ).pack(anchor="w", padx=8)
        
        # 金色分隔线 - 使用 get_line_px 保持纤细
        ctk.CTkFrame(self.scroll_frame, fg_color=COLORS["gold_dark"], height=get_line_px(2)).pack(fill="x", pady=get_px(6))
        
        # 权重设置
        self._create_weight_section()
        
        # 分隔线
        ctk.CTkFrame(self.scroll_frame, fg_color=COLORS["border"], height=1).pack(fill="x", pady=10)
        
        # 持旗时间
        self._create_flag_carry_time_section()
        
    
    def _create_weight_section(self):
        """权重设置区"""
        # 标题
        ctk.CTkLabel(
            self.scroll_frame,
            text="门派权重系数",
            font=FONTS["button_large"],  # 12号字
            text_color=COLORS["text_primary"]
        ).pack(anchor="w", padx=8, pady=(0, 6))
        
        # 表头 - 与内容行使用完全一致的布局结构
        header_row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        header_row.pack(fill="x", padx=8, pady=(0, 4))
        
        # 门派列（颜色圆点 + 标签，与内容行一致）
        header_sect = ctk.CTkFrame(header_row, fg_color="transparent", width=60)
        header_sect.grid(row=0, column=0, padx=3, sticky="w")
        header_sect.grid_propagate(False)
        
        canvas = tk.Canvas(header_sect, width=10, height=10, 
                         bg=COLORS["bg_card"], highlightthickness=0)
        canvas.pack(side="left", padx=(0, 4))
        canvas.create_oval(1, 1, 9, 9, fill=COLORS["gold"], outline="")
        
        ctk.CTkLabel(
            header_sect, 
            text="门派",
            font=FONTS["button_large"],  # 12号字
            text_color=COLORS["gold"],
            width=40
        ).pack(side="left")

        # 角色/治疗/建筑/击败/助攻标签（使用映射表）- 使用 grid 布局平均分配
        # 计算平均宽度：面板宽350减去门派列约60，再减去边距，剩余290/5=58
        field_width = 58
        for col, field in enumerate(WEIGHT_FIELDS):
            display_name = WEIGHT_FIELD_DISPLAY_NAMES.get(field, field)
            ctk.CTkLabel(header_row, text=display_name, font=FONTS["button_large"],  # 12号字
                        text_color=COLORS["gold"], width=field_width).grid(row=0, column=col+1, padx=1, sticky="ew")
        
        # 配置 grid 权重，使所有列平均分配
        for i in range(len(WEIGHT_FIELDS) + 1):
            header_row.grid_columnconfigure(i, weight=1)
        
        # 各门派
        for sect in SECTS:
            row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=4)
            
            # 配置 grid 权重
            for i in range(len(WEIGHT_FIELDS) + 1):
                row.grid_columnconfigure(i, weight=1)
            
            # 门派名（带颜色圆点）
            sect_frame = ctk.CTkFrame(row, fg_color="transparent", width=60)
            sect_frame.grid(row=0, column=0, padx=3, sticky="ew")
            sect_frame.grid_propagate(False)
            
            # 颜色圆点用canvas
            canvas = tk.Canvas(sect_frame, width=12, height=12, 
                             bg=COLORS["bg_card"], highlightthickness=0)
            canvas.pack(side="left", padx=(0, 4))
            canvas.create_oval(1, 1, 9, 9, fill=SECT_COLORS.get(sect, "#FFF"), outline="")
            
            ctk.CTkLabel(
                sect_frame, 
                text=sect[:2],  # 简写
                font=FONTS["button_large"],  # 12号字
                text_color=COLORS["text_secondary"],
                width=40
            ).pack(side="left")
            
            if sect not in self.weight_vars:
                self.weight_vars[sect] = {}
            
            weights = self.data_service.sect_weights.get(sect, {})
            for col, field in enumerate(WEIGHT_FIELDS):
                display_name = WEIGHT_FIELD_DISPLAY_NAMES.get(field, field)
                val = weights.get(field, 1.0)
                var = tk.StringVar(value=str(int(val) if val == int(val) else val))
                self.weight_vars[sect][field] = var
                
                entry = ctk.CTkEntry(
                    row, 
                    textvariable=var,
                    font=FONTS["button_large"],  # 12号字
                    width=50,
                    height=28,
                    justify="center",
                    fg_color=COLORS["input_bg"],
                    border_color=COLORS["gold"],
                    border_width=1,
                    text_color=COLORS["input_fg"],
                    validate="key",
                    validatecommand=(self._weight_validate_cmd, "%P")
                )
                entry.grid(row=0, column=col + 1, padx=1, sticky="ew")
                entry.bind("<Return>", lambda e, s=sect, f=field, w=entry: self._on_weight_change(s, f, w))
                entry.bind("<FocusOut>", lambda e, s=sect, f=field: self._on_weight_change(s, f))
        
        # 重置按钮
        ctk.CTkButton(
            self.scroll_frame,
            text="🔄 重置默认",
            command=self._reset_weights,
            fg_color="#DC3545",
            hover_color="#C82333",
            text_color="white",
            border_width=0,
            width=100,
            height=30,
            font=FONTS["button_large"]  # 12号字
        ).pack(pady=(8, 0))
    
    def _on_weight_change(self, sect: str, field: str, widget=None, event=None):
        """处理权重变更"""
        try:
            val_str = self.weight_vars[sect][field].get()
            if val_str == "":
                # 空值恢复为默认值1
                val = 1.0
                self.weight_vars[sect][field].set("1")
            else:
                val = float(val_str)
                # 限制范围并格式化
                val = max(0, min(10, val))
                # 保留两位小数
                val = round(val, 2)
                self.weight_vars[sect][field].set(f"{val:.2f}".rstrip('0').rstrip('.'))
            self.data_service.set_sect_weight(sect, field, val)
        except (ValueError, TypeError, tk.TclError):
            # 无效输入恢复为默认值1
            self.weight_vars[sect][field].set("1")
            self.data_service.set_sect_weight(sect, field, 1.0)
            self.weight_vars[sect][field].set("1")
        # 按回车键后让输入框失去焦点
        if widget is not None:
            self.focus()
    
    def _reset_weights(self):
        result = messagebox.askyesno("确认", "确定要重置所有权重吗？", parent=self)
        if result:
            self.data_service.reset_weights()
            for sect, vars in self.weight_vars.items():
                for ct, var in vars.items():
                    var.set("1")
            self.flag_carry_time_var.set("1")
    
    def _create_flag_carry_time_section(self):
        """持旗时间区"""
        ctk.CTkLabel(
            self.scroll_frame,
            text="持旗时间转化",
            font=FONTS["button_large"],  # 12号字
            text_color=COLORS["text_primary"]
        ).pack(anchor="w", padx=8, pady=(0, 4))

        row = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        row.pack(fill="x", padx=8)

        ctk.CTkLabel(
            row, 
            text="1秒持旗 = ",
            font=FONTS["button_large"],  # 12号字
            text_color=COLORS["text_secondary"]
        ).pack(side="left")

        entry = ctk.CTkEntry(
            row, 
            textvariable=self.flag_carry_time_var,
            font=FONTS["button_large"],  # 12号字
            width=60,
            height=26,
            justify="center",
            fg_color=COLORS["input_bg"],
            border_color=COLORS["gold"],
            border_width=1,
            text_color=COLORS["input_fg"],
            validate="key",
            validatecommand=(self._flag_validate_cmd, "%P")
        )
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda e, w=entry: self._on_flag_change(e, w))
        entry.bind("<FocusOut>", self._on_flag_change)

        ctk.CTkLabel(
            row, 
            text="积分",
            font=FONTS["button_large"],  # 12号字
            text_color=COLORS["text_secondary"]
        ).pack(side="left")
    
    def _on_flag_change(self, event=None, widget=None):
        """处理持旗时间变更"""
        try:
            val_str = self.flag_carry_time_var.get()
            if val_str == "":
                # 空值恢复为默认值1
                val = 1.0
                self.flag_carry_time_var.set("1")
            else:
                val = float(val_str)
                # 限制范围并格式化
                val = max(0, min(10, val))
                # 保留两位小数
                val = round(val, 2)
                self.flag_carry_time_var.set(f"{val:.2f}".rstrip('0').rstrip('.'))
            self.data_service.set_flag_carry_time_rate(val)
        except (ValueError, TypeError, tk.TclError):
            # 无效输入恢复为默认值1
            self.flag_carry_time_var.set("1")
            self.data_service.set_flag_carry_time_rate(1.0)
            self.flag_carry_time_var.set("1")
        # 按回车键后让输入框失去焦点
        if widget is not None:
            self.focus()
    
    def refresh(self):
        """刷新面板 - 从 data_service 重新读取权重配置并更新界面"""
        # 刷新权重系数显示
        for sect in SECTS:
            if sect in self.weight_vars:
                weights = self.data_service.sect_weights.get(sect, {})
                for field in WEIGHT_FIELDS:
                    if field in self.weight_vars[sect]:
                        val = weights.get(field, 1.0)
                        # 格式化显示：如果是整数显示为整数，否则显示小数
                        self.weight_vars[sect][field].set(str(int(val) if val == int(val) else val))
        
        # 刷新持旗时间转化率显示
        flag_rate = self.data_service.flag_carry_time_rate
        self.flag_carry_time_var.set(str(int(flag_rate) if flag_rate == int(flag_rate) else flag_rate))
