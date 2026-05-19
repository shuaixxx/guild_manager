# -*- coding: utf-8 -*-
"""
工具栏（现代UI版本）
已整合到main_window.py中
保留此文件以兼容旧代码
"""
try:
    import ttkbootstrap as ttk
    from ttkbootstrap.constants import *
    MODERN_UI = True
except ImportError:
    import tkinter as tk
    from tkinter import ttk
    MODERN_UI = False

from typing import Callable, Optional
from config import COLORS, FONTS


class Toolbar(ttk.Frame if MODERN_UI else object):
    """顶部工具栏（兼容旧版）"""
    
    def __new__(cls, parent, on_import: Callable, on_export: Callable,
                on_save: Callable, on_load: Callable, on_clear: Callable):
        if MODERN_UI:
            return super().__new__(cls)
        else:
            import tkinter as tk
            frame = tk.Frame(parent, bg=COLORS["bg_toolbar"], height=50)
            
            # 应用名称
            tk.Label(
                frame,
                text="⚔️ 诛仙世界 帮会联赛分析管理系统",
                font=("Segoe UI", 12, "bold"),
                bg=COLORS["bg_toolbar"],
                fg=COLORS["text_primary"]
            ).pack(side="left", padx=15)
            
            # 按钮容器
            btn_frame = tk.Frame(frame, bg=COLORS["bg_toolbar"])
            btn_frame.pack(side="left", fill="x", expand=True)
            
            # 创建按钮
            buttons = [
                ("📥 导入", on_import, COLORS["info"]),
                ("📤 导出", on_export, COLORS["success"]),
                ("💾 存档", on_save, COLORS["warning"]),
                ("📂 读档", on_load, COLORS["warning"]),
                ("🗑️ 清空", on_clear, COLORS["danger"]),
            ]
            
            for text, cmd, color in buttons:
                tk.Button(
                    btn_frame,
                    text=text,
                    command=cmd,
                    font=FONTS["button"],
                    bg=color,
                    fg="white",
                    relief="flat",
                    padx=12,
                    pady=5
                ).pack(side="left", padx=5, pady=8)
            
            # 状态标签
            frame.status_label = tk.Label(
                frame,
                text="就绪",
                font=FONTS["small"],
                bg=COLORS["bg_toolbar"],
                fg=COLORS["text_secondary"]
            )
            frame.status_label.pack(side="right", padx=15)
            
            def set_status(text):
                frame.status_label.configure(text=text)
            
            frame.set_status = set_status
            return frame
    
    def __init__(self, parent, on_import: Callable, on_export: Callable,
                 on_save: Callable, on_load: Callable, on_clear: Callable):
        if not MODERN_UI:
            return
        
        super().__init__(parent, bootstyle="dark", padding=10)
        
        self.on_import = on_import
        self.on_export = on_export
        self.on_save = on_save
        self.on_load = on_load
        self.on_clear = on_clear
        
        self._create_widgets()
    
    def _create_widgets(self):
        """创建组件"""
        # 应用名称
        ttk.Label(
            self,
            text="⚔️ 诛仙世界 帮会联赛分析管理系统",
            font=("Segoe UI", 14, "bold"),
            bootstyle="inverse-dark"
        ).pack(side="left", padx=(10, 30))
        
        # 按钮容器
        btn_frame = ttk.Frame(self, bootstyle="dark")
        btn_frame.pack(side="left", fill="x", expand=True)
        
        # 导入按钮
        ttk.Button(
            btn_frame,
            text="📥 导入Excel",
            command=self.on_import,
            bootstyle="info-outline",
            width=12
        ).pack(side="left", padx=5)
        
        # 导出按钮
        ttk.Button(
            btn_frame,
            text="📤 导出Excel",
            command=self.on_export,
            bootstyle="success-outline",
            width=12
        ).pack(side="left", padx=5)
        
        ttk.Separator(btn_frame, orient="vertical").pack(side="left", fill="y", padx=15, pady=5)
        
        # 存档按钮
        ttk.Button(
            btn_frame,
            text="💾 存档",
            command=self.on_save,
            bootstyle="warning-outline",
            width=10
        ).pack(side="left", padx=5)
        
        # 读档按钮
        ttk.Button(
            btn_frame,
            text="📂 读档",
            command=self.on_load,
            bootstyle="warning-outline",
            width=10
        ).pack(side="left", padx=5)
        
        ttk.Separator(btn_frame, orient="vertical").pack(side="left", fill="y", padx=15, pady=5)
        
        # 清空按钮
        ttk.Button(
            btn_frame,
            text="🗑️ 清空数据",
            command=self.on_clear,
            bootstyle="danger-outline",
            width=12
        ).pack(side="left", padx=5)
        
        # 状态标签
        self.status_label = ttk.Label(
            self,
            text="就绪",
            font=("Segoe UI", 10),
            bootstyle="secondary"
        )
        self.status_label.pack(side="right", padx=20)
    
    def set_status(self, text: str):
        """设置状态"""
        self.status_label.configure(text=text)
