# -*- coding: utf-8 -*-
"""
数据表格组件 - 全新版本
基于tksheet，支持自定义右键菜单和悬浮提示
"""
import tkinter as tk
from tkinter import Menu
from typing import Dict, List, Optional, Any, Callable
import logging

import customtkinter as ctk

from config import (
    COLORS, TABLE_CONFIG, SECT_COLORS,
    RATING_COLORS, ATTENDANCE_COLORS, ATTENDANCE_STATUS,
    get_font, get_table_config, GROUP_COLORS,
    get_px, _TABLE_CONFIG_BASE
)
from utils.helpers import parse_match_name

logger = logging.getLogger(__name__)

try:
    from tksheet import Sheet
    TKSHEET_AVAILABLE = True
except ImportError:
    TKSHEET_AVAILABLE = False
    logger.warning("tksheet未安装，请运行 pip install tksheet")



class ToolTip:
    """悬浮提示框"""
    
    def __init__(self, widget):
        self.widget = widget
        self.tip_window = None
        self.text = ""
    
    def show(self, text: str, x: int, y: int):
        """显示提示框"""
        if not text:
            return
        
        self.text = text
        self.hide()
        
        # 创建悬浮窗口
        self.tip_window = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x+15}+{y+10}")
        
        # 黑金主题样式
        frame = tk.Frame(
            tw, 
            bg=COLORS["bg_card"], 
            bd=1, 
            relief="solid",
            highlightbackground=COLORS["gold"],
            highlightthickness=1
        )
        frame.pack()
        
        label = tk.Label(
            frame,
            text=text,
            justify="left",
            bg=COLORS["bg_card"],
            fg=COLORS["gold"],
            font=get_font(12),
            padx=10,
            pady=6
        )
        label.pack()
    
    def hide(self):
        """隐藏提示框"""
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None

    def __del__(self):
        """析构函数，确保清理资源"""
        self.hide()


class ColumnManagerDialog(ctk.CTkToplevel):
    """列管理弹窗 - 可拖拽排序和显示/隐藏列 - 黑金主题"""
    
    def __init__(self, table: 'DataTable'):
        super().__init__(table.winfo_toplevel())
        self.table = table
        self.title("列位置管理")
        
        # 设置黑金主题背景
        self.configure(fg_color=COLORS["bg_primary"])
        
        # ✅ 使用 get_px() 设置窗口大小（基于1080p基准：420x550）
        self.geometry(f"{get_px(420)}x{get_px(550)}")
        self.resizable(False, True)
        
        # 模态窗口
        self.transient(table.winfo_toplevel())
        self.grab_set()
        
        # 存储列状态：[(列名, 是否显示)]
        self.column_states = []
        for col in table.all_columns:
            visible = col not in table.hidden_columns
            self.column_states.append([col, visible])
        
        # ✅ 使用 get_px() 设置拖拽项高度
        self.drag_start_index = None
        self.drag_ghost = None
        self.drag_indicator = None
        self.item_frames = []
        self.item_height = get_px(52)
        
        self._create_widgets()
        
        # 居中显示（相对于主窗口）
        self.update_idletasks()
        main_window = table.winfo_toplevel()
        main_x = main_window.winfo_rootx()
        main_y = main_window.winfo_rooty()
        main_w = main_window.winfo_width()
        main_h = main_window.winfo_height()
        dialog_w = self.winfo_width()
        dialog_h = self.winfo_height()
        x = main_x + (main_w - dialog_w) // 2
        y = main_y + (main_h - dialog_h) // 2
        self.geometry(f"+{x}+{y}")
    
    def _create_widgets(self):
        """创建组件 - 黑金主题"""
        # 标题栏
        title_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_secondary"], corner_radius=0)
        title_frame.pack(fill="x")
        
        # ✅ 使用 get_font() 设置标题字体
        title_label = ctk.CTkLabel(
            title_frame,
            text="📊 列位置管理",
            text_color=COLORS["gold"],
            font=get_font(18, "bold")
        )
        title_label.pack(pady=get_px(15))
        
        # ✅ 使用 get_font() 设置提示文字
        hint_label = ctk.CTkLabel(
            self,
            text="拖拽调整列顺序，点击眼睛图标切换显示/隐藏",
            text_color=COLORS["text_secondary"],
            font=get_font(12)
        )
        hint_label.pack(pady=(get_px(12), get_px(8)))
        
        # ✅ 使用 get_px() 设置列表容器 padding
        list_container = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"])
        list_container.pack(fill="both", expand=True, padx=get_px(15), pady=get_px(5))
        
        # 滚动区域（使用 tk.Canvas 配合 CTk 样式）
        self.canvas = tk.Canvas(
            list_container,
            bg=COLORS["bg_card"],
            highlightthickness=2,
            highlightbackground=COLORS["gold_dark"]
        )
        
        scrollbar = ctk.CTkScrollbar(
            list_container,
            orientation="vertical",
            command=self.canvas.yview,
            fg_color=COLORS["bg_secondary"],
            button_color=COLORS["gold_dark"],
            button_hover_color=COLORS["gold"]
        )
        
        self.inner_frame = tk.Frame(self.canvas, bg=COLORS["bg_card"])
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side="right", fill="y", padx=(5, 0))
        self.canvas.pack(side="left", fill="both", expand=True)
        
        self.canvas_window = self.canvas.create_window((0, 0), window=self.inner_frame, anchor="nw")
        
        self.inner_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.inner_frame.bind("<MouseWheel>", self._on_mousewheel)
        
        self._refresh_list()
        
        # 底部关闭按钮
        close_btn = ctk.CTkButton(
            self,
            text="✓ 关闭",
            command=self.destroy,
            fg_color=COLORS["gold"],
            text_color=COLORS["text_dark"],
            hover_color=COLORS["gold_dark"],
            font=get_font(14, "bold"),
            corner_radius=8,
            width=120,
            height=40
        )
        close_btn.pack(pady=15)
    
    def _on_frame_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)
    
    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def _refresh_list(self):
        """刷新列表"""
        self.canvas.pack_forget()
        
        for widget in self.inner_frame.winfo_children():
            widget.destroy()
        
        self.item_frames = []
        
        for idx, (col_name, visible) in enumerate(self.column_states):
            frame = self._create_column_item(idx, col_name, visible)
            self.item_frames.append(frame)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def _create_column_item(self, idx: int, col_name: str, visible: bool):
        """创建单个列项 - 黑金主题"""
        bg_color = COLORS["bg_secondary"] if visible else COLORS["bg_card"]
        border_color = COLORS["gold_dark"] if visible else COLORS["border"]
        
        item_frame = tk.Frame(
            self.inner_frame,
            bg=bg_color,
            highlightthickness=1,
            highlightbackground=border_color,
            height=self.item_height
        )
        item_frame.pack(fill="x", padx=8, pady=3)
        item_frame.pack_propagate(False)
        item_frame.idx = idx
        item_frame.col_name = col_name
        
        # 序号
        num_label = tk.Label(
            item_frame,
            text=f"{idx + 1}.",
            bg=bg_color,
            fg=COLORS["gold"] if visible else COLORS["text_secondary"],
            font=get_font(13, "bold"),
            width=3
        )
        num_label.pack(side="left", padx=(10, 0), pady=12)
        
        # 拖拽手柄
        handle = tk.Label(
            item_frame,
            text="⇅",
            bg=bg_color,
            fg=COLORS["gold"] if visible else COLORS["text_secondary"],
            font=get_font(18, "bold"),
            cursor="fleur"
        )
        handle.pack(side="left", padx=(0, 14), pady=12)
        
        # 列名
        name_label = tk.Label(
            item_frame,
            text=col_name,
            bg=bg_color,
            fg=COLORS["text_primary"] if visible else COLORS["text_secondary"],
            font=("Microsoft YaHei UI", 14, "bold" if visible else "normal")
        )
        name_label.pack(side="left", fill="x", expand=True, anchor="w", pady=12)
        
        # 显示/隐藏按钮
        eye_text = "👁" if visible else "🚫"
        eye_btn = tk.Button(
            item_frame,
            text=eye_text,
            command=lambda i=idx: self._toggle_visibility(i),
            bg=bg_color,
            fg=COLORS["gold"] if visible else COLORS["danger"],
            activebackground=COLORS["gold_dark"],
            activeforeground=COLORS["text_dark"],
            font=("Segoe UI Emoji", 16),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=12
        )
        eye_btn.pack(side="right", padx=14, pady=12)
        
        # 绑定拖拽事件
        for widget in [item_frame, handle, name_label, num_label]:
            widget.bind("<Button-1>", lambda e, i=idx, n=col_name: self._start_drag(e, i, n))
            widget.bind("<B1-Motion>", self._on_drag)
            widget.bind("<ButtonRelease-1>", self._end_drag)
            widget.bind("<MouseWheel>", self._on_mousewheel)
        
        return item_frame
    
    def _toggle_visibility(self, idx: int):
        """切换列可见性 - 实时应用"""
        col_name = self.column_states[idx][0]
        will_hide = self.column_states[idx][1]  # 当前是显示状态，将要隐藏
        
        # 如果要隐藏该列，先保存它当前的列宽
        if will_hide:
            self._save_column_width_before_hide(col_name)
        
        self.column_states[idx][1] = not self.column_states[idx][1]
        self._refresh_list()
        self._apply_to_table()
    
    def _save_column_width_before_hide(self, col_name: str):
        """隐藏列之前保存该列的列宽"""
        try:
            col_idx = self.table.all_columns.index(col_name)
            width = self.table.sheet.column_width(column=col_idx)
            if width and width > 0:
                self.table.col_widths[col_name] = width
        except Exception as e:
            # 静默处理，因为这不是关键功能
            pass
    
    def _start_drag(self, event, idx: int, col_name: str):
        """开始拖拽"""
        self.drag_start_index = idx
        self.drag_col_name = col_name
        self._create_drag_ghost(event, col_name)
        self._create_drag_indicator()
        
        if idx < len(self.item_frames):
            self.item_frames[idx].configure(
                highlightbackground=COLORS["gold"],
                highlightthickness=2
            )
    
    def _create_drag_ghost(self, event, col_name: str):
        """创建拖拽虚影"""
        if self.drag_ghost:
            self.drag_ghost.destroy()
        
        self.drag_ghost = tk.Toplevel(self)
        self.drag_ghost.overrideredirect(True)
        self.drag_ghost.attributes('-alpha', 0.85)
        self.drag_ghost.attributes('-topmost', True)
        
        ghost_frame = tk.Frame(
            self.drag_ghost,
            bg=COLORS["gold_dark"],
            highlightthickness=2,
            highlightbackground=COLORS["gold"]
        )
        ghost_frame.pack(fill="both", expand=True)
        
        ghost_label = tk.Label(
            ghost_frame,
            text=f"  ☰  {col_name}",
            bg=COLORS["gold_dark"],
            fg=COLORS["text_dark"],
            font=("Microsoft YaHei UI", 11, "bold"),
            padx=12,
            pady=10
        )
        ghost_label.pack()
        
        self.drag_ghost.geometry(f"+{event.x_root + 10}+{event.y_root - 15}")
    
    def _create_drag_indicator(self):
        """创建插入位置指示线"""
        if self.drag_indicator:
            self.drag_indicator.destroy()
        
        self.drag_indicator = tk.Frame(
            self.inner_frame,
            bg=COLORS["gold"],
            height=3
        )
    
    def _on_drag(self, event):
        """拖拽中"""
        if self.drag_start_index is None:
            return
        
        if self.drag_ghost:
            self.drag_ghost.geometry(f"+{event.x_root + 10}+{event.y_root - 15}")
        
        canvas_y = event.widget.winfo_rooty() + event.y - self.canvas.winfo_rooty()
        scroll_offset = self.canvas.canvasy(0)
        y = canvas_y + scroll_offset
        
        actual_item_height = self.item_height + 6
        target_idx = int(y / actual_item_height)
        target_idx = max(0, min(len(self.column_states), target_idx))
        
        self._update_indicator_position(target_idx)
        self.drag_target_index = target_idx
    
    def _update_indicator_position(self, target_idx: int):
        """更新指示线位置"""
        if not self.drag_indicator:
            return
        
        self.drag_indicator.pack_forget()
        
        if target_idx <= 0:
            if self.item_frames:
                self.drag_indicator.pack(before=self.item_frames[0], fill="x", padx=5, pady=0)
        elif target_idx >= len(self.item_frames):
            if self.item_frames:
                self.drag_indicator.pack(after=self.item_frames[-1], fill="x", padx=5, pady=0)
        else:
            self.drag_indicator.pack(before=self.item_frames[target_idx], fill="x", padx=5, pady=0)
    
    def _end_drag(self, event):
        """结束拖拽"""
        if self.drag_start_index is None:
            return
        
        need_apply = False
        
        if hasattr(self, 'drag_target_index') and self.drag_target_index is not None:
            target = self.drag_target_index
            if target > self.drag_start_index:
                target -= 1
            
            if target != self.drag_start_index and target >= 0:
                item = self.column_states.pop(self.drag_start_index)
                self.column_states.insert(target, item)
                need_apply = True
        
        if self.drag_ghost:
            self.drag_ghost.destroy()
            self.drag_ghost = None
        
        if self.drag_indicator:
            self.drag_indicator.destroy()
            self.drag_indicator = None
        
        start_idx = self.drag_start_index
        self.drag_start_index = None
        self.drag_target_index = None
        
        if need_apply:
            self._refresh_list()
            self._apply_to_table()
        else:
            if start_idx is not None and start_idx < len(self.item_frames):
                visible = self.column_states[start_idx][1]
                border_color = COLORS["gold_dark"] if visible else COLORS["border"]
                self.item_frames[start_idx].configure(
                    highlightbackground=border_color,
                    highlightthickness=1
                )
    
    def _apply_to_table(self):
        """实时应用更改到主面板"""
        new_all_columns = []
        new_columns = []
        new_hidden = set()
        
        for col_name, visible in self.column_states:
            new_all_columns.append(col_name)
            if visible:
                new_columns.append(col_name)
            else:
                new_hidden.add(col_name)
        
        self.table.all_columns = new_all_columns
        self.table.columns = new_columns
        self.table.hidden_columns = new_hidden
        self.table._rebuild_table()


class DataTable(tk.Frame):
    """
    数据表格组件 - 支持自定义右键和悬浮提示
    """
    
    def __init__(self, parent, columns: List[str], show_row_numbers: bool = True, **kwargs):
        super().__init__(parent, bg=COLORS["bg_primary"])
        
        self.columns = columns
        self.data: List[Dict[str, Any]] = []
        self._row_index_by_player: Dict[str, int] = {}
        self._col_index_by_name: Dict[str, int] = {}
        self._text_width_cache: Dict[tuple, int] = {}
        self.show_row_numbers = show_row_numbers
        self.sort_column: Optional[str] = None
        self.sort_reverse: bool = True
        
        # 回调函数
        self.on_edit_name: Optional[Callable] = kwargs.get('on_edit_name')  # 编辑名称回调
        self.on_edit_cell: Optional[Callable] = kwargs.get('on_edit_cell')  # 通用单元格编辑回调
        self.on_select_option: Optional[Callable] = kwargs.get('on_select_option')  # 选项修改回调（单个）
        self.on_batch_select_option: Optional[Callable] = kwargs.get('on_batch_select_option')  # 批量选项修改回调
        self.on_remove_member: Optional[Callable] = kwargs.get('on_remove_member')  # 移出帮会回调（单个）
        self.on_batch_remove_members: Optional[Callable] = kwargs.get('on_batch_remove_members')  # 批量移出帮会回调
        self.on_rejoin_member: Optional[Callable] = kwargs.get('on_rejoin_member')  # 加入帮会回调（退帮名单用）
        self.on_batch_rejoin_members: Optional[Callable] = kwargs.get('on_batch_rejoin_members')  # 批量加入帮会回调
        self.get_old_names: Optional[Callable] = kwargs.get('get_old_names')  # 获取曾用名回调
        self.on_update_attendance: Optional[Callable] = kwargs.get('on_update_attendance')  # 更新考勤状态回调
        self.get_group_icon: Optional[Callable] = kwargs.get('get_group_icon')  # 获取分团图标回调（已废弃，改用 Unicode 垂直条）
        self.get_group_color: Optional[Callable] = kwargs.get('get_group_color')  # 获取分团颜色回调（用于 Unicode 垂直条染色）
        self.data_service: Optional[Any] = kwargs.get('data_service')  # 数据服务（用于获取最新场次等）
        
        # 双击列头计时器（用于区分单击和双击）
        self._header_click_timer = None
        self._header_click_col_idx = None
        
        # 可双击直接编辑的列（文本输入）
        self.editable_columns: set = kwargs.get('editable_columns', {"玩家名称", "入帮时间", "退帮时间"})
        
        # 需要选项修改的列（右键选择）
        self.option_columns: dict = kwargs.get('option_columns', {})
        
        # 默认排序列和排序方向
        self.default_sort_column: Optional[str] = kwargs.get('default_sort_column')
        self.default_sort_reverse: bool = kwargs.get('default_sort_reverse', True)  # True=降序
        
        # 隐藏的列
        self.hidden_columns: set = set()
        self.all_columns: List[str] = list(columns)  # 保存原始列列表（含隐藏列，保持顺序）
        
        # 列宽（记录每列的实际宽度，即使隐藏也保留）
        # 注意：不在这里初始化，留给 _rebuild_table 或 auto_resize_columns 设置
        self.col_widths: Dict[str, int] = {}

        # 最小列宽
        self.min_col_width = 5
        
        # 最小/最大列宽配置
        self.min_col_widths = TABLE_CONFIG.get("min_col_width", {})
        self.max_col_widths = TABLE_CONFIG.get("max_col_width", {})
        
        # 悬浮提示
        self.tooltip = ToolTip(self)
        self.hover_row = None
        self.hover_col = None

        # 字体大小设置（默认12pt）
        self.font_size = 12

        # 行高（初始值从配置读取）
        self.row_height = TABLE_CONFIG["row_height"]

        # 创建表格
        if TKSHEET_AVAILABLE:
            self._create_sheet()
        else:
            self._create_fallback()

    def _rebuild_indexes(self):
        """重建行列索引，避免局部更新时反复扫描整张表。"""
        self._row_index_by_player = {
            str(row.get("玩家名称")): idx
            for idx, row in enumerate(self.data)
            if row.get("玩家名称")
        }
        self._col_index_by_name = {col: idx for idx, col in enumerate(self.all_columns)}

    def _build_sheet_data(self) -> List[List[str]]:
        """把内部行数据转换为 tksheet 可显示的二维列表。"""
        sheet_data = []
        for row in self.data:
            row_data = []
            for col in self.all_columns:
                value = row.get(col, "")
                if col == "所属团" and value:
                    value = "▋ " + str(value)
                row_data.append(str(value) if value is not None else "")
            sheet_data.append(row_data)
        return sheet_data
    
    def _create_sheet(self):
        """创建tksheet"""
        # 使用 all_columns 创建所有列（包括隐藏列）
        headers = [self._format_header(col) for col in self.all_columns]
        
        # 选中效果统一颜色 - 金色调（更明显）
        select_bg = "#3D3518"  # 金褐色背景（更明显）
        select_fg = COLORS["text_primary"]  # 保持文字颜色
        select_border = COLORS["gold"]  # 金色边框
        
        self.sheet = Sheet(
            self,
            headers=headers,
            show_row_index=self.show_row_numbers,
            show_top_left=self.show_row_numbers,
            row_index_width=60 if self.show_row_numbers else 0,
            header_height=TABLE_CONFIG["header_height"],
            default_row_height=TABLE_CONFIG["row_height"],
            font=("Microsoft YaHei UI", 12, "normal"),
            header_font=("Microsoft YaHei UI", 12, "bold"),
            index_font=("Microsoft YaHei UI", 12, "normal"),
            # 黑金主题 - 基础颜色
            table_bg=COLORS["table_bg"],
            table_fg=COLORS["table_fg"],
            header_bg=COLORS["table_header_bg"],
            header_fg=COLORS["gold"],
            header_border_fg=COLORS["border"],
            index_bg=COLORS["table_header_bg"],
            index_fg=COLORS["text_primary"],  # 序号使用白色
            index_border_fg=COLORS["border"],
            top_left_bg=COLORS["table_header_bg"],
            top_left_fg=COLORS["gold"],
            frame_bg=COLORS["bg_primary"],
            # 表头选中
            header_selected_cells_bg=COLORS["gold_dark"],
            header_selected_cells_fg=COLORS["text_primary"],
            header_selected_columns_bg=COLORS["gold_dark"],
            header_selected_columns_fg=COLORS["text_primary"],
            # 行号选中
            index_selected_cells_bg=COLORS["gold_dark"],
            index_selected_cells_fg=COLORS["text_primary"],
            index_selected_rows_bg=COLORS["gold_dark"],
            index_selected_rows_fg=COLORS["text_primary"],
        )
        self.sheet.pack(fill="both", expand=True)
        
        # 使用正确的参数名强制设置选中颜色（tksheet 7.x 参数名带 table_ 前缀）
        self.sheet.set_options(
            # 单元格选中
            table_selected_cells_bg=select_bg,
            table_selected_cells_fg=select_fg,
            table_selected_cells_border_fg=select_border,
            # 框选时的文字颜色
            table_selected_box_cells_fg=select_fg,
            table_selected_box_rows_fg=select_fg,
            table_selected_box_columns_fg=select_fg,
            # 行选中
            table_selected_rows_bg=select_bg,
            table_selected_rows_fg=select_fg,
            table_selected_rows_border_fg=select_border,
            # 列选中
            table_selected_columns_bg=select_bg,
            table_selected_columns_fg=select_fg,
            table_selected_columns_border_fg=select_border,
        )
        
        # 设置所有列的列宽（隐藏列设为0）
        for i, col in enumerate(self.all_columns):
            if col in self.hidden_columns:
                try:
                    self.sheet.column_width(column=i, width=0)
                except Exception:
                    pass
            else:
                width = self.col_widths.get(col, TABLE_CONFIG["default_col_width"])
                width = max(width, self.min_col_width)
                try:
                    self.sheet.column_width(column=i, width=width)
                except Exception:
                    pass
        
        # 启用tksheet原生功能（标准选择行为）
        self.sheet.enable_bindings((
            # 选择功能（原生标准行为）
            "single_select",      # 单击选择单个单元格
            "ctrl_select",        # Ctrl+点击多选
            "shift_select",       # Shift+点击范围选择
            "row_select",         # 点击行号选择整行
            "column_select",      # 点击列头选择整列
            "drag_select",        # 拖拽框选
            "select_all",         # Ctrl+A 全选
            # 编辑功能
            "copy",
            "cut",
            "paste",
            "delete",
            "undo",
            "edit_cell",          # 双击编辑单元格
            # 列宽调整
            "column_width_resize",
            "double_click_column_resize",
            # 键盘导航
            "arrowkeys",
        ))
        
        # 表头点击排序
        self.sheet.bind("<ButtonRelease-1>", self._on_header_click, add="+")
        
        # 双击编辑前检查是否可编辑
        self.sheet.bind("<Double-Button-1>", self._on_double_click)
        
        # 监听单元格编辑完成事件
        self.sheet.bind("<<SheetModified>>", self._on_cell_edited)
        
        # 右键菜单（单元格和表头）
        self.sheet.bind("<Button-3>", self._on_right_click)
        
        # 鼠标移动（悬浮提示）
        self.sheet.bind("<Motion>", self._on_motion, add="+")
        self.sheet.bind("<Leave>", self._on_leave, add="+")
        
        # 绑定列宽调整结束事件（保存列宽）
        self.sheet.extra_bindings([
            ("end_column_width_resize", self._on_column_width_end),
        ])
        
        # 绑定滚动事件，更新图标位置
        self._bind_scroll_events()
    
    def _on_column_width_end(self, event=None):
        """列宽调整结束回调（不再保存到配置）"""
        pass
    
    def _is_near_column_border(self, event, threshold=8):
        """检查点击位置是否靠近列边框"""
        if not hasattr(self, 'sheet'):
            return False
        try:
            col_idx = self.sheet.identify_column(event)
            if col_idx is None:
                return False
            
            # 获取点击的 x 坐标
            click_x = event.x
            
            # 计算列的起始和结束位置
            col_start = 0
            for i in range(col_idx):
                col_start += self.sheet.column_width(column=i)
            col_end = col_start + self.sheet.column_width(column=col_idx)
            
            # 检查是否靠近左边框或右边框
            if click_x - col_start < threshold or col_end - click_x < threshold:
                return True
            return False
        except Exception:
            return False
    
    def _bind_scroll_events(self):
        """绑定滚动事件以更新垂直条位置"""
        if not hasattr(self, 'sheet'):
            return
        def on_scroll(*args):
            pass  # 不再需要更新垂直条
        
        try:
            # 绑定鼠标滚轮事件
            self.sheet.MT.bind("<MouseWheel>", lambda e: on_scroll(), add="+")
            self.sheet.MT.bind("<Button-4>", lambda e: on_scroll(), add="+")
            self.sheet.MT.bind("<Button-5>", lambda e: on_scroll(), add="+")
            
            # 绑定键盘导航
            self.sheet.bind("<KeyRelease>", lambda e: on_scroll() if e.keysym in (
                "Up", "Down", "Prior", "Next", "Home", "End"
            ) else None, add="+")
            
            # 使用 tksheet 的 extra_bindings 监听滚动
            self.sheet.extra_bindings([
                ("yview_scroll", lambda e: on_scroll()),
                ("xview_scroll", lambda e: on_scroll()),
            ])
        except Exception as e:
            logger.warning("绑定滚动事件失败: %s", e, exc_info=True)
    
    # ============ Unicode 垂直条功能结束 ============
    
    def _create_fallback(self):
        """tksheet不可用时显示提示"""
        label = tk.Label(
            self, 
            text="请安装 tksheet: pip install tksheet",
            bg=COLORS["bg_primary"],
            fg=COLORS["danger"],
            font=("Microsoft YaHei UI", 12)
        )
        label.pack(expand=True)
    
    def _format_header(self, col: str) -> str:
        """格式化表头 - 只显示对手名字"""
        parsed = parse_match_name(col)
        if parsed["opponent"]:
            return parsed["display_name"]
        return col
    
    def _apply_header_colors(self):
        """应用表头颜色（胜利绿色，失败红色）"""
        if not hasattr(self, 'sheet'):
            return
        
        try:
            for col_idx, col_name in enumerate(self.all_columns):
                parsed = parse_match_name(col_name)
                if parsed["result"]:
                    if "胜" in parsed["result"]:
                        # 胜利 - 绿色
                        self.sheet.highlight_cells(column=col_idx, canvas="header", fg="#4CAF50")
                    elif "负" in parsed["result"]:
                        # 失败 - 红色
                        self.sheet.highlight_cells(column=col_idx, canvas="header", fg="#EF5350")
        except Exception:
            pass
    
    def set_data(self, data: List[Dict[str, Any]]):
        """设置数据"""
        self.data = data
        
        # 应用默认排序
        if self.default_sort_column and self.default_sort_column in self.columns:
            self.sort_column = self.default_sort_column
            self.sort_reverse = self.default_sort_reverse
            self._apply_sort()
        
        self._rebuild_indexes()
        self._refresh()
    
    def _apply_sort(self):
        """应用排序（不刷新显示）"""
        if not self.sort_column:
            return
        
        def sort_key(row):
            value = row.get(self.sort_column, "")
            try:
                return float(str(value).replace(",", "").replace("%", "").replace(" ", ""))
            except (TypeError, ValueError):
                return str(value)
        
        self.data.sort(key=sort_key, reverse=self.sort_reverse)
        self._rebuild_indexes()
    
    def auto_resize_columns(self):
        """自动根据内容调整列宽（不压缩文本，确保完整显示）"""
        if not TKSHEET_AVAILABLE or not hasattr(self, 'sheet'):
            return

        if not self.data:
            return

        # 计算每列的最大宽度
        for col_idx, col_name in enumerate(self.all_columns):
            if col_name in self.hidden_columns:
                continue

            # 如果该列已有自定义宽度记录（用户手动调整或通过输入框设置的默认宽度），则跳过
            if col_name in self.col_widths:
                try:
                    self.sheet.column_width(column=col_idx, width=self.col_widths[col_name])
                except Exception:
                    pass
                continue

            # 计算表头的字符宽度（表头使用 bold 字体）
            header_text = self._format_header(col_name)
            header_width = self._calc_text_width(header_text, bold=True)
            
            # 遍历所有数据行，计算最大宽度
            content_max_width = header_width
            for row in self.data:
                value = row.get(col_name, "")
                text = str(value) if value is not None else ""
                text_width = self._calc_text_width(text, bold=False)
                content_max_width = max(content_max_width, text_width)
            
            # 获取最小列宽限制
            min_width = self.min_col_widths.get(col_name, 50)
            
            # 计算最终列宽：取内容和最小宽度的最大值（不设置上限，确保完整显示）
            final_width = max(min_width, content_max_width)
            
            # 玩家名称列稍微窄一点（减少15像素）
            if col_name == "玩家名称":
                final_width = max(min_width, final_width - 15)
            
            # 设置列宽
            self.col_widths[col_name] = final_width
            try:
                self.sheet.column_width(column=col_idx, width=final_width)
            except Exception:
                pass
    
    def _calc_text_width(self, text: str, bold: bool = False) -> int:
        """计算文本宽度（精确版本，使用实际字体度量）
        
        Args:
            text: 要测量的文本
            bold: 是否使用粗体（表头使用粗体）
        """
        if not text:
            return 20

        cache_key = (text, bold, self.font_size)
        cached = self._text_width_cache.get(cache_key)
        if cached is not None:
            return cached
        
        try:
            # 使用 tkinter Font 精确测量文本宽度
            weight = "bold" if bold else "normal"
            font = tk.Font(family="Microsoft YaHei UI", size=self.font_size, weight=weight)
            width = font.measure(text) + 16  # 增加边距，让列宽更宽松
        except Exception:
            # 备用方法：使用字符估算
            width = 0
            for char in text:
                if '\u4e00' <= char <= '\u9fff':  # 中文字符
                    width += 14 if not bold else 16  # bold 中文字符更宽
                elif '\u3000' <= char <= '\u303f' or '\uff00' <= char <= '\u9fff':  # 全角字符
                    width += 14 if not bold else 16
                else:  # 半角字符
                    width += 8 if not bold else 9
            width += 16  # 增加边距

        self._text_width_cache[cache_key] = width
        return width
    
    def _refresh(self):
        """刷新显示（自动调整列宽）"""
        if not TKSHEET_AVAILABLE or not hasattr(self, 'sheet'):
            return
        
        self._rebuild_indexes()
        sheet_data = self._build_sheet_data()
        
        # 设置数据时保持列位置不变
        self.sheet.set_sheet_data(sheet_data, reset_col_positions=False)
        
        self._apply_colors()
        self._apply_alignment()
        self._apply_header_colors()
        self._set_readonly_columns()
        
        # 自动调整列宽（根据内容）
        self.auto_resize_columns()
    
    def update_cell(self, player_name: str, col_name: str, new_value: str):
        """更新单个单元格（不刷新整个表格）"""
        if not hasattr(self, 'sheet'):
            return False
        
        # 找到玩家所在的行
        row_idx = self._row_index_by_player.get(str(player_name))
        if row_idx is None:
            self._rebuild_indexes()
            row_idx = self._row_index_by_player.get(str(player_name))
        
        if row_idx is None:
            return False
        
        # 找到列索引
        col_idx = self._col_index_by_name.get(col_name)
        if col_idx is None:
            self._rebuild_indexes()
            col_idx = self._col_index_by_name.get(col_name)

        if col_idx is None:
            return False
        
        # 更新内部数据
        self.data[row_idx][col_name] = new_value
        if col_name == "玩家名称":
            self._rebuild_indexes()
        
        # 更新表格显示（使用 Unicode 垂直条前缀）
        display_value = str(new_value) if new_value else ""
        if col_name == "所属团" and new_value:
            display_value = "▋ " + display_value
        self.sheet.set_cell_data(row_idx, col_idx, display_value)
        
        # 更新该单元格的颜色
        self._apply_cell_color(row_idx, col_idx, col_name, new_value)
        
        return True
    
    def update_cells_batch(self, updates: list):
        """批量更新单元格（不刷新整个表格）
        updates: [(player_name, col_name, new_value), ...]
        """
        if not hasattr(self, 'sheet'):
            return
        
        for player_name, col_name, new_value in updates:
            self.update_cell(player_name, col_name, new_value)
    
    def update_attendance_cells(self, cells: list):
        """批量更新考勤单元格（不刷新整个表格）
        cells: [(row_idx, col_idx, new_value, status), ...]
        """
        if not hasattr(self, 'sheet'):
            return
        
        for row_idx, col_idx, new_value, status in cells:
            # 更新内部数据
            if row_idx < len(self.data) and col_idx < len(self.all_columns):
                col_name = self.all_columns[col_idx]
                self.data[row_idx][col_name] = new_value
                self.data[row_idx][f"{col_name}_status"] = status
                
                # 更新单元格显示
                self.sheet.set_cell_data(row_idx, col_idx, new_value)
                
                # 更新单元格颜色（根据考勤状态）
                fg_color = ATTENDANCE_COLORS.get(status, COLORS["table_fg"])
                self.sheet.highlight_cells(row=row_idx, column=col_idx, fg=fg_color)
    
    def _apply_cell_color(self, row_idx: int, col_idx: int, col_name: str, value: str):
        """更新单个单元格的颜色"""
        if not hasattr(self, 'sheet'):
            return
        
        fg_color = None
        
        # 所属团颜色（染垂直条字符 ▋）
        if col_name == "所属团" and value:
            # 去掉前缀获取原始团名
            group = value
            if value.startswith("▋ "):
                group = value[2:]
            # 获取团的颜色
            if self.get_group_color:
                fg_color = self.get_group_color(group)
        # 门派颜色（文字染色）
        elif col_name == "门派" and value in SECT_COLORS:
            fg_color = SECT_COLORS[value]
        # 评级颜色
        elif col_name == "评级" and value in RATING_COLORS:
            fg_color = RATING_COLORS[value]
        # 考勤颜色（文字染色）
        elif value in ATTENDANCE_COLORS:
            fg_color = ATTENDANCE_COLORS[value]
        
        if fg_color:
            self.sheet.highlight_cells(row=row_idx, column=col_idx, fg=fg_color)
        else:
            # 恢复默认前景色
            self.sheet.highlight_cells(row=row_idx, column=col_idx, fg=COLORS["table_fg"])
    
    def _apply_colors(self):
        """应用颜色"""
        if not hasattr(self, 'sheet'):
            return
        
        # 先清除所有单元格的高亮（恢复默认颜色）
        try:
            self.sheet.dehighlight_all()
        except Exception:
            pass
        
        for row_idx, row in enumerate(self.data):
            for col_idx, col in enumerate(self.all_columns):
                value = row.get(col, "")
                bg_color = None
                fg_color = None
                
                # 所属团颜色（染垂直条字符 ▋）
                if col == "所属团" and value:
                    if self.get_group_color:
                        fg_color = self.get_group_color(value)
                
                # 门派颜色（文字染色）
                elif col == "门派" and value in SECT_COLORS:
                    fg_color = SECT_COLORS[value]
                
                # 评级颜色
                elif col == "评级" and value in RATING_COLORS:
                    fg_color = RATING_COLORS[value]
                
                # 场次列根据考勤状态染色
                elif "_" in col:
                    parsed = parse_match_name(col)
                    if parsed["opponent"] and parsed["date"]:
                        # 获取该场次的考勤状态
                        status = row.get(f"{col}_status", "")
                        if status in ATTENDANCE_COLORS:
                            fg_color = ATTENDANCE_COLORS[status]
                
                # 考勤面板的考勤颜色（直接值为考勤状态，使用文字颜色）
                elif value in ATTENDANCE_COLORS:
                    fg_color = ATTENDANCE_COLORS[value]
                
                if bg_color:
                    self.sheet.highlight_cells(row=row_idx, column=col_idx, bg=bg_color)
                if fg_color:
                    self.sheet.highlight_cells(row=row_idx, column=col_idx, fg=fg_color)
    
    def _apply_alignment(self):
        """设置列对齐方式：玩家名称左对齐，其他列水平居中"""
        if not hasattr(self, 'sheet') or not self.data:
            return
        
        try:
            for col_idx, col_name in enumerate(self.all_columns):
                if col_name == "玩家名称":
                    # 玩家名称列左对齐
                    self.sheet.align_columns(col_idx, align="w")
                else:
                    # 其他列水平居中
                    self.sheet.align_columns(col_idx, align="center")
            
            # 设置表头居中
            self.sheet.align_headers(align="center")
        except Exception:
            pass
    
    def _set_readonly_columns(self):
        """设置只读列（不可编辑的列）"""
        if not hasattr(self, 'sheet') or not self.data:
            return
        
        # 找出所有不可编辑的列索引（基于 all_columns）
        readonly_col_indices = []
        for col_idx, col_name in enumerate(self.all_columns):
            if col_name not in self.editable_columns:
                readonly_col_indices.append(col_idx)
        
        # 为每个不可编辑的列设置只读
        for col_idx in readonly_col_indices:
            for row_idx in range(len(self.data)):
                try:
                    self.sheet.readonly_cells(row=row_idx, column=col_idx)
                except Exception as e:
                    pass  # 某些版本的tksheet可能不支持
    
    def _on_header_click(self, event):
        """表头点击排序（点击边框时不触发），双击列头自动调整列宽"""
        if not hasattr(self, 'sheet'):
            return
        
        region = self.sheet.identify_region(event)
        if region != "header":
            return
        
        # 如果点击位置靠近列边框，不触发排序（让调整列宽生效）
        if self._is_near_column_border(event):
            return
        
        col_idx = self.sheet.identify_column(event)
        if col_idx is None or col_idx >= len(self.all_columns):
            return
        
        col_name = self.all_columns[col_idx]
        
        # 跳过隐藏列
        if col_name in self.hidden_columns:
            return
        
        # 检查是否为双击（通过计时器判断）
        if self._header_click_timer is not None:
            # 取消之前的单击计时器，说明这是双击
            self.after_cancel(self._header_click_timer)
            self._header_click_timer = None
            
            # 双击：自动调整该列列宽
            self._resize_column_to_fit(col_idx, col_name)
            return
        
        # 单击：启动计时器，等待双击检测
        self._header_click_col_idx = col_idx
        self._header_click_timer = self.after(300, self._do_header_sort)
    
    def _do_header_sort(self):
        """执行单击表头的排序操作"""
        if self._header_click_col_idx is not None:
            col_idx = self._header_click_col_idx
            col_name = self.all_columns[col_idx]
            if col_name not in self.hidden_columns:
                self._sort_by(col_name)
        self._header_click_timer = None
        self._header_click_col_idx = None
    
    def _resize_column_to_fit(self, col_idx: int, col_name: str):
        """双击列头时，自动调整该列列宽以适应内容"""
        if not self.data:
            return
        
        # 计算该列的最大宽度（表头使用 bold 字体）
        header_text = self._format_header(col_name)
        header_width = self._calc_text_width(header_text, bold=True)
        
        # 遍历所有数据行，计算最大宽度
        content_max_width = header_width
        for row in self.data:
            value = row.get(col_name, "")
            text = str(value) if value is not None else ""
            text_width = self._calc_text_width(text, bold=False)
            content_max_width = max(content_max_width, text_width)
        
        # 获取最小列宽限制
        min_width = self.min_col_widths.get(col_name, 50)
        
        # 计算最终列宽：取内容和最小宽度的最大值
        final_width = max(min_width, content_max_width)
        
        # 保存并应用列宽
        self.col_widths[col_name] = final_width
        try:
            self.sheet.column_width(column=col_idx, width=final_width)
        except Exception:
            pass
    
    def _sort_by(self, col_name: str):
        """排序"""
        if self.sort_column == col_name:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = col_name
            self.sort_reverse = True
        
        # 评级列使用自定义排序顺序：稀世 > S > A > B > C > N
        rating_order = {"稀世": 0, "S": 1, "A": 2, "B": 3, "C": 4, "N": 5}
        
        def sort_key(row):
            value = row.get(col_name, "")
            str_value = str(value).strip()
            
            # 评级列特殊处理
            if col_name == "评级":
                return (0, rating_order.get(str_value, 999))
            
            # 时间列特殊处理（入帮时间、退帮时间）
            if col_name in ["入帮时间", "退帮时间"]:
                if not str_value:
                    # 空值排最后
                    return (1, "9999-99-99")
                return (0, str_value)
            
            # 场次列特殊处理
            # 降序优先级（priority越大越靠前）：数值>0 -> 数值=0 -> 请假 -> 未参加 -> 不计入
            if str_value in ["-", "——", "—"]:
                # 不计入：priority=0（降序时排最后）
                return (0, 0)
            if str_value == "未参加":
                # 未参加：priority=1
                return (1, 0)
            if str_value == "请假":
                # 请假：priority=2
                return (2, 0)
            
            # 数值类型尝试转换
            try:
                num_value = float(str_value.replace(",", "").replace("%", "").replace(" ", ""))
                if num_value == 0:
                    # 数值为0：priority=3
                    return (3, 0)
                else:
                    # 数值不为0：priority=4，按数值排序
                    return (4, num_value)
            except (ValueError, TypeError):
                return (4, str_value)
        
        self.data.sort(key=sort_key, reverse=self.sort_reverse)
        self._rebuild_indexes()
        self._refresh()
    
    def _on_double_click(self, event):
        """双击检查是否可编辑"""
        if not hasattr(self, 'sheet'):
            return
        
        region = self.sheet.identify_region(event)
        if region != "table":
            return
        
        row_idx = self.sheet.identify_row(event)
        col_idx = self.sheet.identify_column(event)
        
        if row_idx is None or col_idx is None:
            return
        
        if col_idx >= len(self.all_columns):
            return
        
        col_name = self.all_columns[col_idx]
        
        # 隐藏列不可编辑
        if col_name in self.hidden_columns:
            return "break"
        
        # 如果列不可编辑，阻止编辑
        if col_name not in self.editable_columns:
            return "break"
        
        # 可编辑列，让 tksheet 处理双击编辑
        return
    
    def _on_cell_edited(self, event):
        """单元格编辑完成回调"""
        if not hasattr(self, 'sheet'):
            return
        
        # 获取修改的单元格信息
        try:
            # 获取当前选中的单元格
            selected = self.sheet.get_currently_selected()
            if not selected:
                return
            
            row_idx = selected.row
            col_idx = selected.column
            
            if row_idx is None or col_idx is None:
                return
            
            if col_idx >= len(self.all_columns) or row_idx >= len(self.data):
                return
            
            col_name = self.all_columns[col_idx]
            row_data = self.data[row_idx]
            player_name = row_data.get("玩家名称", "")
            
            # 获取新值
            new_value = self.sheet.get_cell_data(row_idx, col_idx)
            new_value = str(new_value).strip() if new_value else ""
            
            # 获取旧值
            old_value = str(row_data.get(col_name, "")).strip()
            
            # 值没变化则跳过
            if new_value == old_value:
                return
            
            # 更新内部数据
            row_data[col_name] = new_value
            
            # 根据列名调用不同的回调
            if col_name == "玩家名称" and self.on_edit_name:
                if new_value:
                    self.on_edit_name(old_value, new_value)
            elif col_name in self.editable_columns and self.on_edit_cell:
                self.on_edit_cell(player_name, col_name, new_value)
            self._rebuild_indexes()
                
        except Exception as e:
            logger.warning("编辑回调出错: %s", e, exc_info=True)
    
    def _on_right_click(self, event):
        """右键点击 - 根据区域显示不同菜单"""
        if not hasattr(self, 'sheet'):
            return "break"
        
        region = self.sheet.identify_region(event)
        
        # 表头区域：场次列右键菜单（标记最新场次等）
        if region == "header":
            col_idx = self.sheet.identify_column(event)
            if col_idx is not None and col_idx < len(self.all_columns):
                col_name = self.all_columns[col_idx]
                # 仅场次列（包含下划线的列名，格式如 "1.10_对手_胜"）显示菜单
                if "_" in col_name and not col_name.startswith("平均") and not col_name.startswith("合计"):
                    self.after(10, lambda: self._show_header_right_click_menu(event, col_idx, col_name))
                    return "break"
            return "break"
        
        # 非表格区域
        if region != "table":
            return "break"
        
        row_idx = self.sheet.identify_row(event)
        col_idx = self.sheet.identify_column(event)
        
        if row_idx is None or col_idx is None:
            return "break"
        
        if col_idx >= len(self.all_columns) or row_idx >= len(self.data):
            return "break"
        
        col_name = self.all_columns[col_idx]
        
        # 跳过隐藏列
        if col_name in self.hidden_columns:
            return "break"
        
        row_data = self.data[row_idx]
        player_name = row_data.get("玩家名称", "")
        
        # 延迟显示菜单，确保 tksheet 的选择状态已更新
        self.after(10, lambda: self._show_right_click_menu(event, row_idx, col_idx, col_name, row_data, player_name))
        return "break"
    
    def _show_header_right_click_menu(self, event, col_idx, col_name):
        """显示表头右键菜单"""
        # 创建黑金主题菜单
        menu_font_size = self.font_size
        menu = Menu(
            self,
            tearoff=0,
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            activebackground=COLORS["gold"],
            activeforeground=COLORS["text_dark"],
            font=("Microsoft YaHei UI", menu_font_size)
        )
        
        # 检查当前是否已标记为最新场次
        is_latest = False
        is_excluded = False
        if hasattr(self, 'data_service') and self.data_service:
            current_latest = self.data_service.latest_match
            is_latest = (current_latest == col_name)
            is_excluded = col_name in self.data_service.excluded_matches
        
        # ========== 场次不计入统计选项 ==========
        if hasattr(self, 'data_service') and self.data_service:
            match_names = self.data_service.match_names
            if col_name in match_names:
                # 是场次列，显示不计入统计选项
                menu.add_separator()
                
                if is_excluded:
                    menu.add_command(
                        label=f"✓ {col_name} (不计入统计)",
                        state="disabled"
                    )
                    menu.add_command(
                        label="取消不计入统计",
                        command=lambda: self._set_match_excluded(col_name, False)
                    )
                else:
                    menu.add_command(
                        label="不计入统计",
                        command=lambda: self._set_match_excluded(col_name, True)
                    )
                
                menu.add_separator()
        
        # ========== 最新场次标记选项 ==========
        if is_latest:
            menu.add_command(
                label=f"✓ {col_name} (已标记为最新场次)",
                state="disabled"
            )
            menu.add_separator()
        
        # 标记为最新场次
        label = f"标记为最新场次" if not is_latest else "重新标记为最新场次"
        menu.add_command(
            label=label,
            command=lambda: self._set_latest_match(col_name)
        )
        
        # 如果已有手动标记的场次，可以取消
        if hasattr(self, 'data_service') and self.data_service:
            current_override = self.data_service.latest_match_override
            if current_override and current_override != col_name:
                menu.add_command(
                    label=f"取消标记 ({current_override})",
                    command=lambda: self._set_latest_match(None)
                )
        
        # 显示菜单
        menu.tk_popup(event.x_root, event.y_root)
    
    def _set_latest_match(self, match_name: Optional[str]):
        """设置最新场次"""
        if hasattr(self, 'data_service') and self.data_service:
            self.data_service.set_latest_match_override(match_name)
    
    def _set_match_excluded(self, match_name: str, excluded: bool):
        """设置场次是否不计入统计"""
        if hasattr(self, 'data_service') and self.data_service:
            self.data_service.set_match_excluded(match_name, excluded)
    
    def _show_right_click_menu(self, event, row_idx, col_idx, col_name, row_data, player_name):
        """显示右键菜单"""
        # 获取当前选中的行（延迟后获取，确保状态已更新）
        selected_rows = self._get_selected_rows()
        
        # 检查右键点击的行是否在已选中的范围内
        if row_idx not in selected_rows:
            # 如果不在选中范围内，则选中该单元格（单选）
            self.sheet.select_cell(row_idx, col_idx)
            selected_rows = [row_idx]
        # 如果在选中范围内，保持原有的多选状态
        
        # 创建黑金主题菜单
        menu_font_size = self.font_size  # 根据当前字号模式选择菜单字体大小（小字=10pt，大字=12pt）
        menu = Menu(
            self,
            tearoff=0,
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            activebackground=COLORS["gold"],
            activeforeground=COLORS["text_dark"],
            font=("Microsoft YaHei UI", menu_font_size)
        )
        
        has_menu_items = False
        
        # 获取选中的玩家名称列表
        selected_players = []
        for r in selected_rows:
            if r < len(self.data):
                p_name = self.data[r].get("玩家名称", "")
                if p_name:
                    selected_players.append(p_name)
        
        # 批量操作分隔线
        if selected_players:
            menu.add_separator()
            has_menu_items = True
        
        # 玩家名称列：显示移出帮会或加入帮会（支持批量）
        if col_name == "玩家名称":
            # 优先显示加入帮会（退帮名单面板使用），其次显示移出帮会
            if self.on_rejoin_member:
                if len(selected_players) > 1:
                    menu.add_command(
                        label=f"🚪 批量加入帮会 ({len(selected_players)}人)",
                        command=lambda players=selected_players: self._batch_rejoin_members(players)
                    )
                else:
                    menu.add_command(
                        label="🚪 加入帮会",
                        command=lambda: self.on_rejoin_member(player_name)
                    )
                has_menu_items = True
            elif self.on_remove_member or self.on_batch_remove_members:
                if len(selected_players) > 1 and self.on_batch_remove_members:
                    # 批量移出
                    menu.add_command(
                        label=f"🚪 批量移出帮会 ({len(selected_players)}人)",
                        command=lambda players=selected_players: self.on_batch_remove_members(players)
                    )
                elif self.on_remove_member:
                    # 单个移出
                    menu.add_command(
                        label="🚪 移出帮会",
                        command=lambda: self.on_remove_member(player_name)
                    )
                has_menu_items = True
        
        # 选项列：显示选项子菜单（门派、评级、所属团）- 支持批量修改
        elif col_name in self.option_columns and self.on_select_option:
            options = self.option_columns[col_name]
            current_value = str(row_data.get(col_name, ""))
            
            # 显示选中数量
            if len(selected_players) > 1:
                menu.add_command(label=f"📋 已选中 {len(selected_players)} 人", state="disabled")
                menu.add_separator()
            
            # 创建选项子菜单
            for option in options:
                # 标记当前值（仅单选时显示）
                if len(selected_players) == 1:
                    label = f"✓ {option}" if option == current_value else f"   {option}"
                else:
                    label = f"   {option}"
                menu.add_command(
                    label=label,
                    command=lambda players=selected_players, c=col_name, v=option: self._batch_select_option(players, c, v)
                )
            has_menu_items = True
        
        # 场次列：显示考勤状态修改菜单 - 支持跨场次批量修改
        elif self.on_update_attendance and "_" in col_name:
            parsed = parse_match_name(col_name)
            if parsed["opponent"] and parsed["date"]:  # 确认是场次列
                # 获取所有选中的场次单元格信息
                selected_match_cells = self._get_selected_cells_with_match_info()
                
                if not selected_match_cells:
                    # 如果没有选中场次单元格，使用当前单元格
                    selected_match_cells = [(player_name, col_name, row_idx, col_idx)]
                
                current_status = str(row_data.get(f"{col_name}_status", "正常"))
                
                # 统计选中的单元格数量
                cell_count = len(selected_match_cells)
                unique_matches = set(m for _, m, _, _ in selected_match_cells)
                
                # 显示选中数量
                if cell_count > 1:
                    if len(unique_matches) > 1:
                        menu.add_command(label=f"📋 已选中 {cell_count} 个单元格 ({len(unique_matches)}场)", state="disabled")
                    else:
                        menu.add_command(label=f"📋 已选中 {cell_count} 个单元格", state="disabled")
                    menu.add_separator()
                
                # 创建考勤状态选项
                for status in ATTENDANCE_STATUS:
                    # 标记当前值（仅单选时显示）
                    if cell_count == 1:
                        label = f"✓ {status}" if status == current_status else f"   {status}"
                    else:
                        label = f"   {status}"
                    menu.add_command(
                        label=label,
                        command=lambda cells=selected_match_cells, s=status: self._batch_update_attendance_cells(cells, s)
                    )
                has_menu_items = True
        
        # 没有菜单项则不显示
        if not has_menu_items:
            return "break"
        
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        
        return "break"
    
    def _get_selected_rows(self) -> list:
        """获取所有选中的行索引"""
        if not hasattr(self, 'sheet'):
            return []
        
        selected_rows = set()
        try:
            # 获取选中的单元格
            selected = self.sheet.get_selected_cells()
            if selected:
                for cell in selected:
                    if isinstance(cell, tuple) and len(cell) >= 2:
                        selected_rows.add(cell[0])
            
            # 获取选中的行
            selected_row_ranges = self.sheet.get_selected_rows()
            if selected_row_ranges:
                for row_range in selected_row_ranges:
                    if isinstance(row_range, int):
                        selected_rows.add(row_range)
                    elif isinstance(row_range, tuple) and len(row_range) >= 2:
                        for r in range(row_range[0], row_range[1] + 1):
                            selected_rows.add(r)
        except Exception:
            pass
        
        return sorted(list(selected_rows))
    
    def _get_selected_cells_with_match_info(self) -> List[tuple]:
        """获取所有选中的单元格及其场次信息 (player_name, match_name, row_idx, col_idx)"""
        if not hasattr(self, 'sheet'):
            return []
        
        result = []
        try:
            selected = self.sheet.get_selected_cells()
            if selected:
                for cell in selected:
                    if isinstance(cell, tuple) and len(cell) >= 2:
                        row_idx, col_idx = cell[0], cell[1]
                        if row_idx < len(self.data) and col_idx < len(self.all_columns):
                            col_name = self.all_columns[col_idx]
                            # 检查是否是场次列
                            if "_" in col_name:
                                parsed = parse_match_name(col_name)
                                if parsed["opponent"] and parsed["date"]:
                                    player_name = self.data[row_idx].get("玩家名称", "")
                                    if player_name:
                                        result.append((player_name, col_name, row_idx, col_idx))
        except Exception:
            pass
        
        return result
    
    def _batch_select_option(self, players: list, col_name: str, value: str):
        """批量修改选项（只刷新一次）"""
        # 如果有批量修改回调，使用它（只刷新一次）
        if hasattr(self, 'on_batch_select_option') and self.on_batch_select_option:
            self.on_batch_select_option(players, col_name, value)
        elif self.on_select_option:
            # 降级：逐个修改（会多次刷新）
            for player in players:
                self.on_select_option(player, col_name, value)

    def _batch_rejoin_members(self, players: list):
        """批量加入帮会"""
        if hasattr(self, 'on_batch_rejoin_members') and self.on_batch_rejoin_members:
            self.on_batch_rejoin_members(players)
    
    def _batch_update_attendance(self, players: list, match_name: str, status: str):
        """批量更新考勤状态（单场次）"""
        if self.on_update_attendance:
            # 构建单元格列表
            cells = [(p, match_name, None, None) for p in players]
            self.on_update_attendance(cells, status)
    
    def _batch_update_attendance_cells(self, cells: list, status: str):
        """批量更新考勤状态（跨场次）
        
        Args:
            cells: [(player_name, match_name, row_idx, col_idx), ...]
            status: 新的考勤状态
        """
        if self.on_update_attendance:
            self.on_update_attendance(cells, status)
    
    def show_column_manager(self):
        """显示列管理弹窗"""
        ColumnManagerDialog(self)
    
    def _rebuild_table(self):
        """重建表格 - 使用列宽折叠方式隐藏列（不删除列）"""
        if not hasattr(self, 'sheet'):
            return
        
        # 注意：列宽在隐藏前已由 _save_column_width_before_hide 保存
        # 这里不再调用 _save_visible_col_widths，避免覆盖
        
        # 使用 all_columns 构建表头
        new_headers = [self._format_header(col) for col in self.all_columns]
        
        self._rebuild_indexes()
        sheet_data = self._build_sheet_data()
        
        # 设置表头和数据（重置列位置以确保顺序正确）
        self.sheet.headers(new_headers)
        self.sheet.set_sheet_data(sheet_data, reset_col_positions=False)
        
        # 设置所有列的列宽（隐藏列设为0）
        for i, col in enumerate(self.all_columns):
            if col in self.hidden_columns:
                # 隐藏列：宽度设为0
                try:
                    self.sheet.column_width(column=i, width=0)
                except Exception:
                    pass
            else:
                # 显示列：使用已保存的宽度或默认宽度
                if col not in self.col_widths:
                    self.col_widths[col] = TABLE_CONFIG["default_col_width"]
                width = max(self.col_widths[col], self.min_col_width)
                try:
                    self.sheet.column_width(column=i, width=width)
                except Exception:
                    pass
        
        # 更新 columns 列表
        self.columns = [col for col in self.all_columns if col not in self.hidden_columns]
        
        self._apply_colors()
        self._apply_alignment()
        self._apply_header_colors()
        self._set_readonly_columns()
    
    def _is_data_column(self, col_name: str) -> bool:
        """判断是否是数据列（平均数据或场次列）"""
        if col_name == "平均数据":
            return True
        # 场次列：检测是否包含日期格式或特定关键词
        if any(keyword in col_name for keyword in ["场", "月", "日", "赛季", "第"]):
            return True
        # 尝试解析为场次名称
        parsed = parse_match_name(col_name)
        if parsed:
            return True
        return False
    
    def _get_selected_data_cells_values(self) -> list:
        """获取选中的数据列单元格的数值"""
        if not hasattr(self, 'sheet'):
            return []
        
        values = []
        try:
            # 获取所有选中的单元格
            selected_cells = self.sheet.get_selected_cells()
            if not selected_cells:
                return []
            
            for cell in selected_cells:
                if isinstance(cell, tuple) and len(cell) >= 2:
                    row_idx, col_idx = cell[0], cell[1]
                    if col_idx < len(self.all_columns) and row_idx < len(self.data):
                        col_name = self.all_columns[col_idx]
                        # 只处理数据列
                        if self._is_data_column(col_name):
                            value = self.data[row_idx].get(col_name, "")
                            try:
                                num_val = float(str(value).replace(",", "").replace("%", "").replace(" ", ""))
                                values.append(num_val)
                            except (ValueError, TypeError):
                                pass  # 非数值忽略
        except Exception:
            pass
        
        return values
    
    def _on_motion(self, event):
        """鼠标移动 - 显示悬浮提示"""
        if not hasattr(self, 'sheet'):
            return
        
        region = self.sheet.identify_region(event)
        
        # 表头区域 - 仅场次列显示原始名称（sheet名称）
        if region == "header":
            col_idx = self.sheet.identify_column(event)
            if col_idx is not None and col_idx < len(self.all_columns):
                col_name = self.all_columns[col_idx]
                # 仅场次列（包含下划线的列名，格式如 "1.10_对手_胜"）显示悬浮提示
                if "_" in col_name:
                    parsed = parse_match_name(col_name)
                    if parsed["opponent"] and parsed["date"]:
                        # 显示原始 sheet 名称
                        tip_text = f"📋 Sheet名称:\n   {col_name}"
                        self.tooltip.show(tip_text, event.x_root, event.y_root)
                        return
            # 非场次列或无效列，隐藏提示
            self.tooltip.hide()
            return
        
        if region != "table":
            self.tooltip.hide()
            self.hover_row = None
            self.hover_col = None
            return
        
        row_idx = self.sheet.identify_row(event)
        col_idx = self.sheet.identify_column(event)
        
        if row_idx is None or col_idx is None:
            self.tooltip.hide()
            return
        
        if col_idx >= len(self.all_columns) or row_idx >= len(self.data):
            self.tooltip.hide()
            return
        
        col_name = self.all_columns[col_idx]
        
        # 隐藏列不显示提示
        if col_name in self.hidden_columns:
            self.tooltip.hide()
            return
        
        # 检查是否有多选的数据列单元格
        selected_values = self._get_selected_data_cells_values()
        if len(selected_values) > 1:
            # 计算平均值（四舍五入到个位）
            avg_value = round(sum(selected_values) / len(selected_values))
            tip_text = f"📊 已选中 {len(selected_values)} 个单元格\n\n" \
                       f"   平均值: {avg_value:,}"
            self.tooltip.show(tip_text, event.x_root, event.y_root)
            self.hover_row = row_idx
            self.hover_col = col_idx
            return
        
        # 只在"玩家名称"列显示曾用名提示
        if col_name == "玩家名称":
            # 检查是否是同一个单元格，避免重复显示
            if row_idx == self.hover_row and col_idx == self.hover_col:
                return
            
            self.hover_row = row_idx
            self.hover_col = col_idx
            
            # 获取玩家名称
            if row_idx < len(self.data):
                player_name = self.data[row_idx].get("玩家名称", "")
                
                # 获取曾用名
                if self.get_old_names:
                    old_names = self.get_old_names(player_name)
                    
                    if old_names:
                        tip_text = "曾用名：\n" + "\n".join(f"  • {name}" for name in old_names)
                        self.tooltip.show(tip_text, event.x_root, event.y_root)
                    else:
                        self.tooltip.hide()
                else:
                    self.tooltip.hide()
            else:
                self.tooltip.hide()
        else:
            self.tooltip.hide()
            self.hover_row = None
            self.hover_col = None
    
    def _on_leave(self, event):
        """鼠标离开"""
        self.tooltip.hide()
        self.hover_row = None
        self.hover_col = None

    # ==================== 列配置保存/加载 ====================

    def get_column_config(self) -> Dict[str, Any]:
        """
        获取列配置（用于保存到存档）
        注意：不再保存行高和列宽，统一使用默认配置

        Returns:
            {
                "all_columns": [...],       # 所有列的顺序
                "hidden_columns": [...]    # 隐藏的列
            }
        """
        return {
            "all_columns": list(self.all_columns),
            "hidden_columns": list(self.hidden_columns),
        }

    def apply_column_config(self, config: Dict[str, Any]):
        """
        应用列配置（从存档加载）
        注意：不再加载行高和列宽，统一使用默认配置

        Args:
            config: get_column_config() 返回的配置字典
        """
        if not config:
            return

        # 基本列（这些列的顺序应该被保留）
        base_columns = ["玩家名称", "门派", "入帮时间", "评级", "所属团", "平均数据", "平均考勤"]

        # 重建 all_columns：保留基本列的顺序，场次列使用当前的新列
        new_all_columns = []

        # 先添加保存的基本列（按保存的顺序）
        saved_all_columns = config.get("all_columns", [])
        for col in saved_all_columns:
            if col in base_columns and col not in new_all_columns:
                new_all_columns.append(col)

        # 再添加当前存在的基本列（如果保存的没有）
        current_columns = self.all_columns  # 当前表格的列
        for col in current_columns:
            if col in base_columns and col not in new_all_columns:
                new_all_columns.append(col)

        # 最后添加当前存在的场次列（新的）
        for col in current_columns:
            if col not in base_columns and col not in new_all_columns:
                new_all_columns.append(col)

        self.all_columns = new_all_columns

        # 处理隐藏列：只隐藏仍然存在的列
        saved_hidden = set(config.get("hidden_columns", []))
        # 保留仍然存在的基本列的隐藏状态
        self.hidden_columns = {col for col in saved_hidden if col in self.all_columns}

        # 重新计算显示的列
        self.columns = [col for col in self.all_columns if col not in self.hidden_columns]

        # 重建表格以应用更改（即使没有数据也要应用隐藏列设置）
        if hasattr(self, 'sheet'):
            self._rebuild_table()

    def update_font_size(self, font_size: int):
        """
        更新表格字体大小

        Args:
            font_size: 字体大小（默认12pt）
        """
        self.font_size = font_size
        self._text_width_cache.clear()

        if not hasattr(self, 'sheet'):
            return

        try:
            # 更新表格内容字体
            self.sheet.set_options(
                font=("Microsoft YaHei UI", font_size, "normal"),
                header_font=("Microsoft YaHei UI", font_size, "bold"),
                index_font=("Microsoft YaHei UI", font_size, "normal")
            )

            # 更新行高以适应字体（使用 TABLE_CONFIG 中的值，保证一致性）
            new_row_height = TABLE_CONFIG["row_height"]
            new_header_height = TABLE_CONFIG["header_height"]
            
            # 设置行高
            self.sheet.set_options(default_row_height=new_row_height)
            # 使用专门的表头高度设置方法
            self.sheet.set_header_height_pixels(new_header_height)

            # 延迟执行列宽调整，确保字体和行高设置已经生效
            self.after(50, self._delayed_resize_columns)

        except Exception as e:
            logger.warning("更新表格字体失败: %s", e, exc_info=True)

    def _delayed_resize_columns(self):
        """延迟调整列宽（确保字体设置生效后执行）"""
        self.auto_resize_columns()
        # 重新设置行高确保生效
        self.auto_resize_row_height()

    def auto_resize_row_height(self):
        """自动调整行高以适应字体大小"""
        if not TKSHEET_AVAILABLE or not hasattr(self, 'sheet'):
            return
        
        # 使用 TABLE_CONFIG 中的行高值
        new_row_height = TABLE_CONFIG["row_height"]
        new_header_height = TABLE_CONFIG["header_height"]
        
        try:
            self.sheet.set_options(default_row_height=new_row_height)
            # 使用专门的表头高度设置方法
            self.sheet.set_header_height_pixels(new_header_height)
        except Exception as e:
            logger.warning("设置行高失败: %s", e, exc_info=True)

    def set_row_height(self, row_height_1080p: int):
        """设置行高（已废弃，统一使用默认行高）"""
        pass

    def set_default_col_width(self, col_width_1080p: int):
        """设置默认列宽（已废弃，统一使用默认列宽）"""
        pass
