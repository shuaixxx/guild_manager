# -*- coding: utf-8 -*-
"""
侧边导航栏（现代UI版本）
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
from config import COLORS, FONTS, get_font


class Sidebar(ttk.Frame if MODERN_UI else object):
    """侧边导航栏（兼容旧版）"""
    
    def __new__(cls, parent, on_page_change: Callable[[str], None]):
        if MODERN_UI:
            return super().__new__(cls)
        else:
            # 旧版tkinter实现
            import tkinter as tk
            frame = tk.Frame(parent, bg=COLORS["bg_sidebar"], width=180)
            frame.pack_propagate(False)
            
            # 导航按钮
            nav_items = [
                ("📊 联赛数据", "data"),
                ("📅 联赛考勤", "attendance"),
                ("👥 退帮名单", "quit_list"),
                ("🎯 分团沙盘", "sandbox"),
            ]
            
            frame.nav_buttons = {}
            frame.current_page = "data"
            frame.on_page_change = on_page_change
            
            for text, page_id in nav_items:
                btn = tk.Button(
                    frame,
                    text=text,
                    font=FONTS["sidebar"],
                    bg=COLORS["bg_sidebar"],
                    fg=COLORS["text_light"],
                    activebackground=COLORS["sidebar_hover"],
                    activeforeground=COLORS["text_light"],
                    relief="flat",
                    anchor="w",
                    padx=20,
                    pady=12,
                    command=lambda p=page_id: frame._on_click(p)
                )
                btn.pack(fill="x")
                frame.nav_buttons[page_id] = btn
            
            def _on_click(p):
                frame.current_page = p
                frame._update_selection()
                on_page_change(p)
            
            def _update_selection():
                for pid, btn in frame.nav_buttons.items():
                    if pid == frame.current_page:
                        btn.configure(bg=COLORS["sidebar_active"])
                    else:
                        btn.configure(bg=COLORS["bg_sidebar"])
            
            def select_page(p):
                frame.current_page = p
                frame._update_selection()
            
            frame._on_click = _on_click
            frame._update_selection = _update_selection
            frame.select_page = select_page
            
            return frame
    
    def __init__(self, parent, on_page_change: Callable[[str], None]):
        if not MODERN_UI:
            return
        
        super().__init__(parent, bootstyle="dark", width=180)
        self.pack_propagate(False)
        
        self.on_page_change = on_page_change
        self.current_page = "data"
        self.nav_buttons = {}
        
        self._create_widgets()
    
    def _create_widgets(self):
        """创建组件"""
        # 导航按钮
        nav_items = [
            ("📊", "联赛数据", "data"),
            ("📅", "联赛考勤", "attendance"),
            ("👥", "退帮名单", "quit_list"),
            ("🎯", "分团沙盘", "sandbox"),
        ]
        
        # 标题
        ttk.Label(
            self,
            text="功能导航",
            font=("Segoe UI", 20, "bold"),
            bootstyle="secondary"
        ).pack(pady=(20, 10), padx=15, anchor="w")
        
        ttk.Separator(self).pack(fill="x", padx=10, pady=(0, 10))
        
        for icon, text, page_id in nav_items:
            btn = ttk.Button(
                self,
                text=f"  {icon}  {text}",
                command=lambda p=page_id: self._on_click(p),
                bootstyle="dark",
                width=18,
                font=get_font(16)
            )
            btn.pack(fill="x", padx=10, pady=4)
            self.nav_buttons[page_id] = btn
    
    def _on_click(self, page_id: str):
        """点击事件"""
        self.current_page = page_id
        self._update_selection()
        self.on_page_change(page_id)
    
    def _update_selection(self):
        """更新选中状态"""
        for pid, btn in self.nav_buttons.items():
            if pid == self.current_page:
                btn.configure(bootstyle="primary")
            else:
                btn.configure(bootstyle="dark")
    
    def select_page(self, page_id: str):
        """选中页面"""
        self.current_page = page_id
        self._update_selection()
