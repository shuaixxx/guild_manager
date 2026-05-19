# -*- coding: utf-8 -*-
"""修改记录面板"""
from tkinter import messagebox
import customtkinter as ctk
from typing import List

from services.modification_service import ModificationRecord


class ModificationsPanel(ctk.CTkFrame):
    """修改记录面板"""
    
    def __init__(self, parent, data_service, **kwargs):
        super().__init__(parent, fg_color="transparent")
        self.data_service = data_service
        self._create_layout()
        self.refresh()
    
    def _create_layout(self):
        """创建布局"""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # 标题
        title_frame = ctk.CTkFrame(self, fg_color="transparent")
        title_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)

        ctk.CTkLabel(title_frame, text="📝 修改记录", font=("Microsoft YaHei UI", 16, "bold")).pack(side="left")

        # 右侧按钮容器
        right_frame = ctk.CTkFrame(title_frame, fg_color="transparent")
        right_frame.pack(side="right", fill="x", expand=True, padx=15)

        # 全部清空按钮
        clear_btn = ctk.CTkButton(
            right_frame,
            text="🗑️ 清空全部",
            font=("Microsoft YaHei UI", 14),
            width=100,
            height=32,
            fg_color="#8B0000",
            border_color="#FFD700",
            border_width=1,
            hover_color="#FF4444",
            text_color="#FFFFFF",
            command=self._clear_all_records
        )
        clear_btn.pack(side="right", padx=5)

        # 筛选按钮容器
        filter_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        filter_frame.pack(side="right", fill="x", expand=True)

        # 筛选按钮
        self.filter_vars = {}
        filters = [
            ("all", "全部"),
            ("name", "名称修改"),
            ("sect", "门派修改"),
            ("time", "时间修改"),
            ("status", "场次修改"),
            ("join", "入帮修改"),
            ("quit", "退帮修改")
        ]

        for key, text in filters:
            var = ctk.StringVar(value="all" if key == "all" else "")
            self.filter_vars[key] = var

            btn = ctk.CTkButton(
                filter_frame,
                text=text,
                font=("Microsoft YaHei UI", 14),
                width=90,
                height=32,
                fg_color="transparent",
                border_width=1,
                text_color=("gray10", "gray90"),
                hover_color=("#E69100", "#E69100"),
                command=lambda k=key: self._on_filter_click(k)
            )
            btn.pack(side="left", padx=3)
        
        # 滚动框架
        self.scrollable_frame = ctk.CTkScrollableFrame(self, label_text="")
        self.scrollable_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
    
    def _on_filter_click(self, key):
        """筛选点击"""
        for k, var in self.filter_vars.items():
            if k == key:
                var.set("selected")
            else:
                var.set("")
        self.refresh()
    
    def _matches_filter(self, record: ModificationRecord) -> bool:
        """检查记录是否匹配筛选"""
        current_filter = None
        for k, var in self.filter_vars.items():
            if var.get() == "selected":
                current_filter = k
                break

        if not current_filter or current_filter == "all":
            return True

        field = record.field

        if current_filter == "name":
            return field == ModificationRecord.TYPE_RENAME
        elif current_filter == "sect":
            return field == ModificationRecord.TYPE_SECT
        elif current_filter == "time":
            return field in [ModificationRecord.TYPE_JOIN_TIME, ModificationRecord.TYPE_QUIT_TIME]
        elif current_filter == "status":
            return field in [ModificationRecord.TYPE_MATCH_ATTENDANCE, ModificationRecord.TYPE_MATCH_SCORE]
        elif current_filter == "join":
            if field == ModificationRecord.TYPE_JOIN_TIME:
                return True
            if field == ModificationRecord.TYPE_STATUS and record.old_value == "退帮":
                return True
            return False
        elif current_filter == "quit":
            return field == ModificationRecord.TYPE_QUIT_TIME or (
                field == ModificationRecord.TYPE_STATUS and record.old_value == "在帮"
            )
        
        return True
    
    def _create_record_frame(self, record: ModificationRecord, index: int):
        """创建单条记录框架"""
        frame = ctk.CTkFrame(self.scrollable_frame, fg_color="transparent")
        frame.pack(fill="x", pady=2)
        
        # 回退按钮 - 使用更醒目的颜色
        revert_btn = ctk.CTkButton(
            frame,
            text="↩️",
            font=("黑体", 14),
            width=32,
            height=28,
            fg_color="#4a3a2a",           # 深金色背景
            border_color="#ffd700",        # 金色边框
            border_width=1,
            hover_color="#ffd700",        # 悬停时变金色
            text_color="#ffd700",          # 金色文字
            command=lambda: self._revert_record(record)
        )
        revert_btn.pack(side="left", padx=5)
        
        # 序号
        ctk.CTkLabel(frame, text=f"#{index}", font=("Consolas", 12), width=35, anchor="w").pack(side="left")
        
        # 玩家名称
        ctk.CTkLabel(frame, text=record.player_name, font=("黑体", 14, "bold"), 
                    width=100, anchor="w").pack(side="left", padx=5)
        
        # 修改内容
        text = record.get_display_text()
        ctk.CTkLabel(frame, text=text, font=("黑体", 13), anchor="w").pack(side="left", padx=5, fill="x", expand=True)
        
        # 时间
        ctk.CTkLabel(frame, text=record.timestamp, font=("Consolas", 11),
                    text_color="gray", width=130, anchor="e").pack(side="right", padx=5)

    def _revert_record(self, record: ModificationRecord):
        """回退记录"""
        parent = self.winfo_toplevel()
        result = messagebox.askyesno("确认回退", "确定要回退此次修改吗？", parent=parent)
        if result:
            if self.data_service.mod_service.revert_latest(record):
                messagebox.showinfo("成功", "已成功回退修改", parent=parent)
                self.refresh()
            else:
                messagebox.showwarning("失败", "回退修改失败，可能的原因：\n• 玩家已不存在\n• 数据格式错误\n• 场次记录已删除", parent=parent)
    
    def refresh(self):
        """刷新"""
        # 清除现有记录
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        # 获取并显示记录
        records = self.data_service.mod_service.get_all_records()
        index = 1
        
        for record in records:
            if self._matches_filter(record):
                self._create_record_frame(record, index)
                index += 1
        
        if index == 1:
            ctk.CTkLabel(self.scrollable_frame, text="暂无修改记录", 
                        font=("黑体", 14), text_color="gray").pack(pady=20)

    def _clear_all_records(self):
        """清空所有修改记录"""
        parent = self.winfo_toplevel()
        record_count = self.data_service.mod_service.count()

        if record_count == 0:
            messagebox.showinfo("提示", "暂无修改记录可清空", parent=parent)
            return

        result = messagebox.askyesno(
            "确认清空",
            f"确定要清空所有修改记录吗？\n\n此操作不可恢复，共 {record_count} 条记录将被删除。",
            parent=parent
        )

        if result:
            self.data_service.mod_service.clear_all()
            messagebox.showinfo("成功", f"已清空 {record_count} 条修改记录", parent=parent)
            self.refresh()
