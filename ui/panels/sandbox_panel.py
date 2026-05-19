# -*- coding: utf-8 -*-
"""
分团沙盘面板 - 全新自由摆放版本
支持：自由拖拽、智能吸附、框选多选、平滑平移
"""
import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont
from typing import Dict, List, Optional, Any, Tuple, Set, Callable
from math import ceil, sqrt
import logging

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageTk

from config import COLORS, SECTS, SECT_COLORS, RATING_COLORS, BaseScale, get_px
from ui.panels.sandbox_config import SandboxConfigMixin
from ui.panels.sandbox_grid import SandboxGridMixin
from ui.panels.sandbox_stats import SandboxStatsMixin

logger = logging.getLogger(__name__)

# 可用的团图标
GROUP_ICONS = ["🔥", "⚡", "🌙", "☀️", "❄️", "🐉", "🦊", "🌟"]

# ===== 基础设计尺寸（1080p基准） =====
_SANDBOX_CARD_W = 120  # 名字宽度
_SANDBOX_CARD_H = 28   # 名字高度
_SANDBOX_RATING_W = 24  # 评级格宽度
_SANDBOX_DATA_H = 18    # 数据格高度
_SANDBOX_CELL_W = _SANDBOX_CARD_W + _SANDBOX_RATING_W + 8  # 152
_SANDBOX_CELL_H = _SANDBOX_CARD_H + _SANDBOX_DATA_H + 6   # 52


class SandboxPanel(SandboxConfigMixin, SandboxGridMixin, SandboxStatsMixin, ctk.CTkFrame):
    """
    分团沙盘面板 - 自由摆放版本

    特性：
    - 卡片可在区域内任意位置摆放
    - 智能吸附（可关闭）
    - 框选多选
    - 平滑平移
    - 一键对齐
    - 多选拖拽
    - 根据分辨率自动调整尺寸
    """

    # 默认区域大小（格子数）
    DEFAULT_COLS = 5
    DEFAULT_ROWS = 5
    UNGROUP_COLS = 15
    UNGROUP_ROWS = 15

    # 吸附距离
    SNAP_DISTANCE = 12
    ZONE_MIN_GAP = 24
    DRAG_START_THRESHOLD = 4

    # 门派排序顺序
    SECT_ORDER = ["青云门", "焚香谷", "鬼王宗", "合欢派", "天音阁", "灵汐阁"]

    # 缩放级别配置
    ZOOM_LEVELS = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5]  # 100%, 90%, 80%, 70%, 60%, 50%
    ZOOM_LABELS = ["100%", "90%", "80%", "70%", "60%", "50%"]
    DEFAULT_ZOOM_INDEX = 2  # 默认100%

    def __init__(self, parent, data_service, **kwargs):
        super().__init__(parent, fg_color=COLORS["bg_primary"], corner_radius=0)

        self.data_service = data_service

        # ===== 根据分辨率计算卡片尺寸 =====
        self.CARD_W = get_px(_SANDBOX_CARD_W)
        self.CARD_H = get_px(_SANDBOX_CARD_H)
        self.RATING_W = get_px(_SANDBOX_RATING_W)
        self.DATA_H = get_px(_SANDBOX_DATA_H)
        # 格子尺寸（评级+名称+数据）
        self.CELL_W = self.CARD_W + self.RATING_W + get_px(8)
        self.CELL_H = self.CARD_H + self.DATA_H + get_px(6)
        
        # 画布
        self.canvas: Optional[tk.Canvas] = None
        self.canvas_size = 4000
        
        # 分团区域 {团名: {"x": x, "y": y, "w": w, "h": h}}
        self.zones: Dict[str, Dict[str, float]] = {}
        self.zone_items: Dict[str, Dict[str, int]] = {}
        
        # 卡片数据 {玩家名: {"x": x, "y": y, "group": group, ...}}
        self.cards: Dict[str, Dict[str, Any]] = {}
        
        # 选中的卡片
        self.selected: Set[str] = set()
        
        # 拖拽状态
        self.drag_data: Optional[Dict[str, Any]] = None
        self.pan_data: Optional[Dict[str, Any]] = None
        self.select_box: Optional[Dict[str, Any]] = None
        self.pending_canvas_action: Optional[Dict[str, Any]] = None
        self.pending_floating_action: Optional[Dict[str, Any]] = None
        
        # 功能开关
        self.snap_enabled = True
        self.hide_rating = False
        self.hide_data = False
        self.data_mode = "season"  # "season" 或 "latest"
        
        # 平移累积
        self.pan_accum = {"x": 0.0, "y": 0.0}
        
        # 团长和标记
        self.group_leaders: Dict[str, str] = {}
        self.player_marks: Dict[str, Dict[str, bool]] = {}
        
        # 玩家职业设置 {玩家名: 职业}
        self.player_roles: Dict[str, str] = {}
        
        # 彩色emoji图片缓存
        self._icon_images: Dict[str, ImageTk.PhotoImage] = {}
        self._icon_size = 48  # 大号图标尺寸
        
        # 团队所需职业
        self.REQUIRED_ROLES = ["团长", "录像", "灵汐阁D", "灵汐阁", "天音阁", "天音阁N", 
                               "合欢派", "焚香谷", "鬼王宗D", "鬼王宗T"]
        
        # 门派对应可设置的职业
        self.SECT_ROLES = {
            "灵汐阁": ["灵汐阁", "灵汐阁D"],
            "天音阁": ["天音阁", "天音阁N"],  
            "鬼王宗": ["鬼王宗D", "鬼王宗T"],
            "合欢派": ["合欢派"],
            "焚香谷": ["焚香谷"],
            "青云门": [],
        }
        
        # 通用职业（所有人都可以设置）
        self.COMMON_ROLES = ["团长", "录像"]
        
        # 应用分团时的回调（用于批量更新表格，避免全局刷新）
        self.on_apply_groups_callback = None
        
        # 保存的布局
        self.saved_positions: Dict[str, Dict[str, Any]] = {}
        self.saved_zone_positions: Dict[str, Dict[str, float]] = {}
        self.saved_view: Dict[str, float] = {}
        
        # 区域大小配置 {团名: {"cols": 列数, "rows": 行数}}
        self.zone_sizes: Dict[str, Dict[str, int]] = {}

        # ===== 配置管理 =====
        # 最大配置数量
        self.MAX_CONFIGS = 30
        # 沙盘配置集合 {配置名: 配置数据}
        self.sandbox_configs: Dict[str, Dict[str, Any]] = {}
        # 当前激活的配置名（None表示未使用任何保存的配置）
        self.active_config_name: Optional[str] = None

        # 标志：是否正在程序化更新下拉框（避免触发回调）
        self._updating_combo_programmatically = False

        # 自动保存回调（操作后自动保存）
        self.auto_save_callback: Optional[Callable] = None

        # ===== 请假分区支持 =====
        # 默认分区（不可删除）：未分团、请假
        self.DEFAULT_ZONES = ["未分团", "请假"]
        # 当前显示的配置对应的场次名称（用于请假同步）
        self.current_match_name: Optional[str] = None
        # 请假同步回调：用于通知外部（如联赛面板）某人某场状态变为请假
        self.on_leave_sync_callback: Optional[callable] = None
        
        # ===== 严格的格子占用管理 =====
        # 格式: {zone_name: {(col, row): player_name}}
        self.cell_occupancy: Dict[str, Dict[Tuple[int, int], str]] = {}
        
        # ===== 缩放功能 =====
        self.zoom_index = self.DEFAULT_ZOOM_INDEX  # 当前缩放级别索引
        self.zoom = self.ZOOM_LEVELS[self.zoom_index]  # 当前缩放比例
        self._zoom_label = None  # 缩放显示标签ID
        
        self._create_widgets()
    
    # ==================== 缩放坐标变换 ====================
    
    def _to_screen(self, x: float, y: float) -> Tuple[float, float]:
        """将逻辑坐标转换为屏幕坐标（仅应用缩放）"""
        # 应用缩放
        screen_x = x * self.zoom
        screen_y = y * self.zoom
        return screen_x, screen_y
    
    def _to_logical(self, screen_x: float, screen_y: float) -> Tuple[float, float]:
        """将屏幕坐标转换为逻辑坐标（仅去除缩放）"""
        # 去除缩放
        if self.zoom != 0:
            logical_x = screen_x / self.zoom
            logical_y = screen_y / self.zoom
        else:
            logical_x = screen_x
            logical_y = screen_y
        return logical_x, logical_y
    
    def _set_zoom(self, new_zoom_index: int):
        """设置缩放级别（以视觉中心为原点）"""
        if new_zoom_index < 0 or new_zoom_index >= len(self.ZOOM_LEVELS):
            return
        
        old_zoom = self.zoom
        self.zoom_index = new_zoom_index
        self.zoom = self.ZOOM_LEVELS[self.zoom_index]
        
        # 获取当前视口中心对应的逻辑坐标（以视觉中心为缩放原点）
        canvas_w = self.canvas.winfo_width() or 800
        canvas_h = self.canvas.winfo_height() or 600
        
        # 当前视口中心的逻辑坐标
        current_view_x = self.canvas.xview()[0]
        current_view_y = self.canvas.yview()[0]
        
        # 视口中心在画布上的像素位置
        center_pixel_x = current_view_x * (self.canvas_size * old_zoom) + canvas_w / 2
        center_pixel_y = current_view_y * (self.canvas_size * old_zoom) + canvas_h / 2
        
        # 对应的逻辑坐标（使用旧缩放比例）
        center_logical_x = center_pixel_x / old_zoom if old_zoom != 0 else center_pixel_x
        center_logical_y = center_pixel_y / old_zoom if old_zoom != 0 else center_pixel_y
        
        # 重新绘制
        self._apply_zoom_to_canvas()
        
        # 计算缩放后视口中心应该在的位置（保持相同的逻辑坐标在屏幕中心）
        new_center_pixel_x = center_logical_x * self.zoom
        new_center_pixel_y = center_logical_y * self.zoom
        
        # 转换为视图比例
        new_view_x = (new_center_pixel_x - canvas_w / 2) / (self.canvas_size * self.zoom)
        new_view_y = (new_center_pixel_y - canvas_h / 2) / (self.canvas_size * self.zoom)
        
        # 限制范围
        new_view_x = max(0, min(1 - 0.001, new_view_x))
        new_view_y = max(0, min(1 - 0.001, new_view_y))
        
        # 应用新的视图位置
        self.canvas.xview_moveto(new_view_x)
        self.canvas.yview_moveto(new_view_y)
        
        # 更新UI显示
        self._update_zoom_display()
        
        # 更新悬浮面板中的缩放显示
        if hasattr(self, 'zoom_display'):
            self.zoom_display.configure(text=self.ZOOM_LABELS[self.zoom_index])
    
    def _apply_zoom_to_canvas(self):
        """应用缩放到画布（重新渲染所有元素）"""
        if not self.canvas:
            return

        # 重新设置画布滚动区域（考虑缩放）
        scaled_size = self.canvas_size * self.zoom
        self.canvas.configure(scrollregion=(0, 0, scaled_size, scaled_size))

        # 重新绘制背景
        self._draw_background()

        # 重新绘制区域
        self._build_zones()

        # 重新绘制卡片前，先实时保存当前卡片位置，避免缩放后数据丢失
        self._save_positions_realtime()

        # 重新绘制卡片
        self._render_cards()

        # 悬浮区卡片也要跟随缩放比例重绘
        if hasattr(self, "leave_canvas"):
            self._render_leave_cards()
        if hasattr(self, "ungroup_canvas"):
            self._render_ungroup_cards()

        # 恢复视图位置
        self._restore_view()
    
    def _update_zoom_display(self):
        """更新缩放显示"""
        if self._zoom_label:
            self.canvas.itemconfigure(self._zoom_label, text=self.ZOOM_LABELS[self.zoom_index])
    
    def _get_icon_image(self, emoji: str, size: int = None) -> Optional[ImageTk.PhotoImage]:
        """获取彩色emoji图片"""
        if not emoji:
            return None
        
        size = size or self._icon_size
        cache_key = f"{emoji}_{size}"
        
        if cache_key in self._icon_images:
            return self._icon_images[cache_key]
        
        try:
            # 尝试使用 Segoe UI Emoji 字体生成彩色emoji
            img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            
            # 尝试不同的字体路径
            font = None
            font_paths = [
                "C:/Windows/Fonts/seguiemj.ttf",  # Segoe UI Emoji
                "C:/Windows/Fonts/segoe-ui-emoji.ttf",
                "/System/Library/Fonts/Apple Color Emoji.ttc",
            ]
            
            for font_path in font_paths:
                try:
                    font = ImageFont.truetype(font_path, int(size * 0.85))
                    break
                except OSError:
                    continue
            
            if not font:
                font = ImageFont.load_default()
            
            # 居中绘制
            bbox = draw.textbbox((0, 0), emoji, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
            x = (size - text_w) // 2 - bbox[0]
            y = (size - text_h) // 2 - bbox[1]
            draw.text((x, y), emoji, font=font, embedded_color=True)
            
            photo = ImageTk.PhotoImage(img)
            self._icon_images[cache_key] = photo
            return photo
        except Exception as e:
            logger.warning("生成emoji图片失败: %s", e, exc_info=True)
            return None
    
    def _create_widgets(self):
        """创建组件"""
        # ========== 顶部工具栏 ==========
        toolbar = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], height=50)
        toolbar.pack(fill="x", padx=10, pady=(10, 5))
        toolbar.pack_propagate(False)
        
        # 标题
        ctk.CTkLabel(
            toolbar,
            text="🎯 分团沙盘",
            font=("Microsoft YaHei UI", 18, "bold"),
            text_color=COLORS["gold"]
        ).pack(side="left", padx=15)

        # ========== 配置管理 ==========
        config_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        config_frame.pack(side="left", padx=10)

        # 配置选择下拉框
        self.config_combo = ctk.CTkOptionMenu(
            config_frame,
            values=["(未保存)"],
            width=120,
            height=32,
            fg_color=COLORS["bg_secondary"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["gold_hover"],
            font=("Microsoft YaHei UI", 11),
            command=self._on_config_select
        )
        self.config_combo.configure(dropdown_font=("Microsoft YaHei UI", 11))
        # 尝试修改箭头颜色
        try:
            self.config_combo._arrow_label.configure(text_color="#000000")
        except (AttributeError, tk.TclError):
            pass
        self.config_combo.pack(side="left", padx=5)

        # 新建配置按钮
        ctk.CTkButton(
            config_frame,
            text="+新建",
            command=self._create_new_config,
            width=60,
            height=32,
            fg_color=COLORS["bg_secondary"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            font=("Microsoft YaHei UI", 11),
            hover_color=COLORS["bg_hover"]
        ).pack(side="left", padx=2)

        # 重命名按钮
        ctk.CTkButton(
            config_frame,
            text="✏️重命名",
            command=self._rename_current_config,
            width=70,
            height=32,
            fg_color=COLORS["bg_secondary"],
            border_width=1,
            border_color=COLORS["border"],
            text_color=COLORS["text_primary"],
            font=("Microsoft YaHei UI", 11),
            hover_color=COLORS["bg_hover"]
        ).pack(side="left", padx=2)

        # 删除按钮
        ctk.CTkButton(
            config_frame,
            text="🗑️删除",
            command=self._delete_current_config,
            width=70,
            height=32,
            fg_color="#8B0000",
            border_width=1,
            border_color="#5c0000",
            text_color="white",
            font=("Microsoft YaHei UI", 11),
            hover_color="#a00000"
        ).pack(side="left", padx=2)
        
        # 右侧按钮组
        btn_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        btn_frame.pack(side="right", padx=10)
        
        # 应用按钮
        ctk.CTkButton(
            btn_frame,
            text="✅ 应用分团",
            command=self._apply_groups,
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_dark"],
            width=100,
            height=32,
            font=("Microsoft YaHei UI", 12, "bold")
        ).pack(side="right", padx=5)
        
        # ========== 主内容区域：使用Grid布局 ==========
        main_content = ctk.CTkFrame(self, fg_color=COLORS["bg_primary"])
        main_content.pack(fill="both", expand=True, padx=10, pady=(0, 5))
        
        # 配置行（在主内容区上方）
        config_row = ctk.CTkFrame(main_content, fg_color=COLORS["bg_card"], height=50)
        config_row.pack(fill="x", pady=(0, 5))
        config_row.pack_propagate(False)
        
        # 将配置按钮移到config_row
        config_frame.pack_forget()
        config_frame.pack(side="left", padx=10)
        config_frame.configure(height=50)
        # 应用按钮
        btn_frame.pack_forget()
        btn_frame.pack(side="right", padx=10)
        
        # ========== 沙盘区域 + 请假侧边栏 ==========
        sandbox_container = ctk.CTkFrame(main_content, fg_color=COLORS["bg_dark"], corner_radius=8)
        sandbox_container.pack(fill="both", expand=True)
        
        # 使用grid布局：沙盘在左(占据所有空间)，请假栏在右(固定宽度)
        sandbox_container.grid_rowconfigure(0, weight=1)
        sandbox_container.grid_columnconfigure(0, weight=1)
        
        # 主沙盘画布区域
        canvas_holder = tk.Frame(sandbox_container, bg=COLORS["bg_dark"])
        canvas_holder.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        
        # 画布
        self.canvas = tk.Canvas(
            canvas_holder,
            bg="#15181c",
            highlightthickness=0,
            cursor="arrow"
        )
        
        self.canvas.grid(row=0, column=0, sticky="nsew")
        canvas_holder.grid_rowconfigure(0, weight=1)
        canvas_holder.grid_columnconfigure(0, weight=1)
        
        # ========== 请假区侧边栏（右侧悬浮面板）==========
        self._create_leave_sidebar(sandbox_container)
        
        # ========== 悬浮控制面板（右下角）==========
        self._create_float_panel(sandbox_container)
        
        # ========== 未分团区底部面板 ==========
        self._create_ungroup_panel(main_content)
        
        # ========== 底部提示 ==========
        tip = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], height=36)
        tip.pack(fill="x", padx=10, pady=(5, 10))
        tip.pack_propagate(False)
        
        ctk.CTkLabel(
            tip,
            text="🖱️ 左键拖拽卡片  |  Ctrl+左键 多选  |  左键空白处 框选  |  右键 平移画布  |  双击区域 自动整理",
            font=("Microsoft YaHei UI", 11),
            text_color=COLORS["text_muted"]
        ).pack(expand=True)
        
        # ========== 绑定事件 ==========
        self.canvas.bind("<ButtonPress-1>", self._on_left_down)
        self.canvas.bind("<B1-Motion>", self._on_left_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_left_up)
        self.canvas.bind("<ButtonPress-3>", self._on_right_down)
        self.canvas.bind("<B3-Motion>", self._on_right_move)
        self.canvas.bind("<ButtonRelease-3>", self._on_right_up)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Control-ButtonPress-1>", self._on_ctrl_click)
        
        # 缩放事件（Ctrl+滚轮）
        self.canvas.bind("<Control-MouseWheel>", self._on_zoom_wheel)
        self.canvas.bind("<Control-Button-4>", self._on_zoom_wheel)  # Linux/Unix
        self.canvas.bind("<Control-Button-5>", self._on_zoom_wheel)  # Linux/Unix

    def _create_leave_sidebar(self, parent):
        """创建请假区侧边栏（使用 Canvas 绘制卡片）"""
        # 请假栏容器
        self.leave_frame = ctk.CTkFrame(
            parent,
            fg_color="#1a1d22",
            corner_radius=8,
            border_width=1,
            border_color=COLORS["gold_dark"],
            width=280
        )
        self.leave_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 2), pady=2)
        self.leave_frame.grid_propagate(False)
        
        # 请假栏标题
        header = ctk.CTkFrame(self.leave_frame, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(12, 8))
        
        ctk.CTkLabel(
            header,
            text="📋 请假区",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color=COLORS["gold"]
        ).pack(side="left")
        
        # 折叠按钮
        self._leave_collapse_btn = ctk.CTkButton(
            header,
            text="−",
            width=24,
            height=24,
            fg_color="#2a3a4a",
            hover_color="#3a4a5a",
            text_color="#FFFFFF",
            font=("Arial", 14, "bold"),
            command=self._toggle_leave_sidebar
        )
        self._leave_collapse_btn.pack(side="right")
        
        # ===== Canvas 替代 ScrollableFrame =====
        # 创建 Canvas 和 Scrollbar
        self.leave_canvas = tk.Canvas(
            self.leave_frame,
            bg="#1a1d22",
            highlightthickness=0,
            bd=0
        )
        self.leave_scrollbar = ttk.Scrollbar(
            self.leave_frame,
            orient="vertical",
            command=self.leave_canvas.yview
        )
        self.leave_canvas.configure(yscrollcommand=self.leave_scrollbar.set)
        
        self.leave_scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=8)
        self.leave_canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        
        # 创建卡片容器 frame（用于滚动区域）
        self.leave_cards_container = tk.Frame(self.leave_canvas, bg="#1a1d22")
        self.leave_canvas_window = self.leave_canvas.create_window(
            (0, 0), window=self.leave_cards_container, anchor="nw"
        )
        
        # 绑定 Canvas 滚动事件
        self.leave_cards_container.bind(
            "<Configure>",
            lambda e: self.leave_canvas.configure(scrollregion=self.leave_canvas.bbox("all"))
        )
        
        # 请假区折叠状态
        self._leave_collapsed = False
        
        # 请假区卡片管理
        self._leave_canvas_cards = {}  # {player_name: {"items": [], "rect": id}}
        
        # 绑定拖拽事件
        self.leave_canvas.bind("<ButtonPress-1>", self._on_leave_canvas_click)
        self.leave_canvas.bind("<B1-Motion>", self._on_leave_canvas_drag)
        self.leave_canvas.bind("<ButtonRelease-1>", self._on_leave_canvas_release)
        self.leave_canvas.bind("<ButtonPress-3>", lambda e: self._on_floating_canvas_right_click(e, "请假"))
        
        # 渲染请假卡片
        self._render_leave_cards()
    
    def _toggle_leave_sidebar(self):
        """切换请假区侧边栏折叠状态"""
        self._leave_collapsed = not self._leave_collapsed
        
        if self._leave_collapsed:
            self.leave_frame.configure(width=40)
            self.leave_canvas.pack_forget()
            self.leave_scrollbar.pack_forget()
            self._leave_collapse_btn.configure(text="+")
        else:
            self.leave_frame.configure(width=280)
            self.leave_scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=8)
            self.leave_canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
            self._leave_collapse_btn.configure(text="−")

    def _get_floating_card_metrics(self) -> Dict[str, float]:
        """获取悬浮区卡片尺寸，跟随沙盘缩放比例。"""
        scale = max(0.1, self.zoom)
        return {
            "scale": scale,
            "card_w": (self.CARD_W + self.RATING_W + get_px(8)) * scale,
            "card_h": (self.CARD_H + self.DATA_H + get_px(4)) * scale,
            "rating_w": self.RATING_W * scale,
            "name_w": self.CARD_W * scale,
            "name_h": self.CARD_H * scale,
            "data_h": self.DATA_H * scale,
            "pad_x": get_px(8) * scale,
            "stroke_d": max(0.5, 1 * scale),
            "leave_spacing": get_px(2) * scale,
            "ungroup_spacing": get_px(4) * scale,
            "line_w": max(1, round(1 * scale)),
            "rating_font": max(8, int(12 * scale)),
            "name_font": max(8, int(11 * scale)),
            "data_font": max(8, int(10 * scale)),
            "empty_font": max(8, int(11 * scale)),
        }

    def _create_drag_preview(self, player_name: str, event, grab_offset: Tuple[float, float] = None):
        """创建统一的置顶拖拽预览卡片。"""
        self._destroy_drag_preview()

        metrics = self._get_floating_card_metrics()
        w = max(1, int(metrics["card_w"]))
        h = max(1, int(metrics["card_h"]))

        preview = tk.Toplevel(self)
        preview.overrideredirect(True)
        preview.attributes("-alpha", 0.9)
        preview.attributes("-topmost", True)
        preview.configure(bg="#252830")

        preview_canvas = tk.Canvas(
            preview,
            width=w,
            height=h,
            bg="#252830",
            highlightthickness=0,
            bd=0
        )
        preview_canvas.pack(fill="both", expand=True)
        self._draw_drag_preview_card(preview_canvas, player_name, w, h, metrics)

        self._drag_preview = preview
        self._drag_preview_size = (w, h)
        self._drag_preview_grab_offset = grab_offset
        self._move_drag_preview(event)

    def _draw_drag_preview_card(self, canvas: tk.Canvas, player_name: str, w: float, h: float, metrics: Dict[str, float]):
        """在预览窗口里绘制和悬浮栏一致的玩家卡片。"""
        card = self.cards.get(player_name, {})
        member = self.data_service.active_members.get(player_name)
        sect = card.get("sect") or (member.sect if member else "")
        rating = card.get("rating") or ""
        sect_color = SECT_COLORS.get(sect, "#2a2a2a")
        rating_color = RATING_COLORS.get(rating, "#888")
        data_text, data_color = self._get_card_data_text(member)

        rating_w = metrics["rating_w"]
        name_w = metrics["name_w"]
        name_h = metrics["name_h"]
        data_h = metrics["data_h"]
        pad_x = metrics["pad_x"]
        stroke_d = metrics["stroke_d"]
        line_w = metrics["line_w"]

        canvas.create_rectangle(
            0, 0, w, h,
            fill="#252830",
            outline="#3a3f4a",
            width=line_w
        )
        canvas.create_rectangle(
            0, 0, rating_w, name_h,
            fill="#1a1d22",
            outline=""
        )
        canvas.create_text(
            rating_w / 2, name_h / 2,
            text="稀" if rating == "稀世" else rating,
            fill=rating_color,
            font=("Microsoft YaHei UI", metrics["rating_font"], "bold")
        )
        canvas.create_rectangle(
            rating_w + line_w, 0,
            rating_w + line_w + name_w, name_h,
            fill=sect_color,
            outline=""
        )

        display_name = self._format_name(player_name)
        for dx, dy in [(-stroke_d, -stroke_d), (-stroke_d, stroke_d), (stroke_d, -stroke_d), (stroke_d, stroke_d)]:
            canvas.create_text(
                rating_w + pad_x + dx, name_h / 2 + dy,
                text=display_name,
                fill="#000000",
                font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
                anchor="w"
            )
        canvas.create_text(
            rating_w + pad_x, name_h / 2,
            text=display_name,
            fill="#FFFFFF",
            font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
            anchor="w"
        )
        canvas.create_rectangle(
            0, h - data_h, w, h,
            fill="#1a1d22",
            outline=""
        )
        canvas.create_text(
            w / 2, h - data_h / 2,
            text=data_text,
            fill=data_color,
            font=("Microsoft YaHei UI", metrics["data_font"])
        )

    def _move_drag_preview(self, event):
        """移动拖拽预览，并保持在应用最上层。"""
        preview = getattr(self, "_drag_preview", None)
        if not preview:
            return

        w, h = getattr(self, "_drag_preview_size", (100, 35))
        grab_offset = getattr(self, "_drag_preview_grab_offset", None)
        if grab_offset:
            offset_x, offset_y = grab_offset
            x = event.x_root - offset_x
            y = event.y_root - offset_y
        else:
            x = event.x_root + get_px(15)
            y = event.y_root - max(get_px(8), h // 2)

        try:
            preview.geometry(f"+{int(x)}+{int(y)}")
            preview.attributes("-topmost", True)
            preview.lift()
        except tk.TclError:
            self._drag_preview = None

    def _destroy_drag_preview(self):
        """销毁统一拖拽预览和旧版遗留预览。"""
        for attr in ("_drag_preview", "_leave_drag_preview", "_ungroup_drag_preview"):
            preview = getattr(self, attr, None)
            if preview:
                try:
                    preview.destroy()
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        self._drag_preview_grab_offset = None

    def _create_multi_drag_preview(
        self,
        player_names: List[str],
        primary_player: str,
        event,
        source_card_map: Dict[str, Dict[str, Any]],
        grab_offset: Tuple[float, float] = None,
    ):
        """创建多选拖拽预览，保持被选中卡片的相对布局。"""
        if not player_names:
            return

        primary_info = source_card_map.get(primary_player)
        if not primary_info:
            self._create_drag_preview(primary_player, event, grab_offset)
            return

        min_x = min(source_card_map[p]["x"] for p in player_names if p in source_card_map)
        min_y = min(source_card_map[p]["y"] for p in player_names if p in source_card_map)
        max_x = max(source_card_map[p]["x"] + source_card_map[p]["w"] for p in player_names if p in source_card_map)
        max_y = max(source_card_map[p]["y"] + source_card_map[p]["h"] for p in player_names if p in source_card_map)

        pad = max(1, get_px(6))
        w = max(1, int(max_x - min_x + pad * 2))
        h = max(1, int(max_y - min_y + pad * 2))

        self._destroy_drag_preview()

        preview = tk.Toplevel(self)
        preview.overrideredirect(True)
        preview.attributes("-alpha", 0.9)
        preview.attributes("-topmost", True)
        preview.configure(bg="#252830")

        preview_canvas = tk.Canvas(
            preview,
            width=w,
            height=h,
            bg="#252830",
            highlightthickness=0,
            bd=0
        )
        preview_canvas.pack(fill="both", expand=True)

        metrics = self._get_floating_card_metrics()
        for player_name in player_names:
            card_info = source_card_map.get(player_name)
            if not card_info:
                continue
            x = card_info["x"] - min_x + pad
            y = card_info["y"] - min_y + pad
            self._draw_drag_preview_card_at(
                preview_canvas,
                player_name,
                x,
                y,
                card_info["w"],
                card_info["h"],
                metrics,
            )

        if grab_offset:
            offset_x = primary_info["x"] - min_x + pad + grab_offset[0]
            offset_y = primary_info["y"] - min_y + pad + grab_offset[1]
        else:
            offset_x = primary_info["x"] - min_x + pad
            offset_y = primary_info["y"] - min_y + pad

        self._drag_preview = preview
        self._drag_preview_size = (w, h)
        self._drag_preview_grab_offset = (offset_x, offset_y)
        self._move_drag_preview(event)

    def _create_canvas_multi_drag_preview(
        self,
        player_names: List[str],
        primary_player: str,
        event,
        grab_offset: Tuple[float, float] = None,
    ):
        """为主画布多选拖入悬浮栏创建多卡片置顶预览。"""
        card_map = {}
        metrics = self._get_floating_card_metrics()
        card_w = metrics["card_w"]
        card_h = metrics["card_h"]
        for player_name in player_names:
            card = self.cards.get(player_name)
            if not card:
                continue
            card_map[player_name] = {
                "x": card["x"] * self.zoom,
                "y": card["y"] * self.zoom,
                "w": card_w,
                "h": card_h,
            }

        self._create_multi_drag_preview(
            player_names,
            primary_player,
            event,
            card_map,
            grab_offset,
        )

    def _draw_drag_preview_card_at(
        self,
        canvas: tk.Canvas,
        player_name: str,
        x: float,
        y: float,
        w: float,
        h: float,
        metrics: Dict[str, float],
    ):
        """在多选预览指定位置绘制一张玩家卡片。"""
        card = self.cards.get(player_name, {})
        member = self.data_service.active_members.get(player_name)
        sect = card.get("sect") or (member.sect if member else "")
        rating = card.get("rating") or ""
        sect_color = SECT_COLORS.get(sect, "#2a2a2a")
        rating_color = RATING_COLORS.get(rating, "#888")
        data_text, data_color = self._get_card_data_text(member)

        rating_w = metrics["rating_w"]
        name_w = metrics["name_w"]
        name_h = metrics["name_h"]
        data_h = metrics["data_h"]
        pad_x = metrics["pad_x"]
        stroke_d = metrics["stroke_d"]
        line_w = metrics["line_w"]

        canvas.create_rectangle(
            x, y, x + w, y + h,
            fill="#252830",
            outline="#3a3f4a",
            width=line_w
        )
        canvas.create_rectangle(
            x, y, x + rating_w, y + name_h,
            fill="#1a1d22",
            outline=""
        )
        canvas.create_text(
            x + rating_w / 2, y + name_h / 2,
            text="稀" if rating == "稀世" else rating,
            fill=rating_color,
            font=("Microsoft YaHei UI", metrics["rating_font"], "bold")
        )
        canvas.create_rectangle(
            x + rating_w + line_w, y,
            x + rating_w + line_w + name_w, y + name_h,
            fill=sect_color,
            outline=""
        )

        display_name = self._format_name(player_name)
        for dx, dy in [(-stroke_d, -stroke_d), (-stroke_d, stroke_d), (stroke_d, -stroke_d), (stroke_d, stroke_d)]:
            canvas.create_text(
                x + rating_w + pad_x + dx, y + name_h / 2 + dy,
                text=display_name,
                fill="#000000",
                font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
                anchor="w"
            )
        canvas.create_text(
            x + rating_w + pad_x, y + name_h / 2,
            text=display_name,
            fill="#FFFFFF",
            font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
            anchor="w"
        )
        canvas.create_rectangle(
            x, y + h - data_h, x + w, y + h,
            fill="#1a1d22",
            outline=""
        )
        canvas.create_text(
            x + w / 2, y + h - data_h / 2,
            text=data_text,
            fill=data_color,
            font=("Microsoft YaHei UI", metrics["data_font"])
        )

    def _set_floating_card_state(self, canvas: tk.Canvas, card_map: Dict[str, Dict[str, Any]], player_name: str, state: str):
        """显示或隐藏悬浮栏里的原卡片。"""
        card_info = card_map.get(player_name)
        if not card_info:
            return

        for item_id in card_info.get("items", []):
            try:
                canvas.itemconfigure(item_id, state=state)
            except tk.TclError:
                pass

    def _get_floating_context(self, zone_name: str):
        """获取悬浮栏 Canvas 和卡片映射。"""
        if zone_name == "请假":
            return getattr(self, "leave_canvas", None), getattr(self, "_leave_canvas_cards", {})
        if zone_name == "未分团":
            return getattr(self, "ungroup_canvas", None), getattr(self, "_ungroup_canvas_cards", {})
        return None, {}

    def _find_floating_card_at(self, card_map: Dict[str, Dict[str, Any]], x: float, y: float) -> Optional[str]:
        """查找悬浮栏坐标下的卡片。"""
        for player_name, card_info in card_map.items():
            cx, cy, cw, ch = card_info["x"], card_info["y"], card_info["w"], card_info["h"]
            if cx <= x <= cx + cw and cy <= y <= cy + ch:
                return player_name
        return None

    def _apply_floating_selection_state(self, canvas: tk.Canvas, card_map: Dict[str, Dict[str, Any]], player_name: str):
        """刷新悬浮栏单张卡片的选中描边。"""
        card_info = card_map.get(player_name)
        if not card_info:
            return

        outline = COLORS["gold"] if player_name in self.selected else "#3a3f4a"
        width = 2 if player_name in self.selected else 1
        for key in ("bg", "n_rect"):
            item_id = card_info.get(key)
            if item_id:
                canvas.itemconfigure(item_id, outline=outline, width=width)

    def _refresh_floating_selection_states(self):
        """刷新两个悬浮栏的选中描边。"""
        if hasattr(self, "leave_canvas"):
            for player_name in self._leave_canvas_cards:
                self._apply_floating_selection_state(self.leave_canvas, self._leave_canvas_cards, player_name)
        if hasattr(self, "ungroup_canvas"):
            for player_name in self._ungroup_canvas_cards:
                self._apply_floating_selection_state(self.ungroup_canvas, self._ungroup_canvas_cards, player_name)

    def _on_floating_canvas_right_click(self, event, zone_name: str):
        """悬浮栏右键菜单。"""
        canvas, card_map = self._get_floating_context(zone_name)
        if not canvas:
            return

        x = canvas.canvasx(event.x)
        y = canvas.canvasy(event.y)
        player_name = self._find_floating_card_at(card_map, x, y)
        if not player_name:
            return

        if player_name not in self.selected:
            self._clear_selection()
            self._select(player_name)
        self._show_card_menu(event, player_name)

    def _prepare_floating_card_action(
        self,
        canvas: tk.Canvas,
        zone_name: str,
        card_map: Dict[str, Dict[str, Any]],
        player_name: str,
        event,
        x: float,
        y: float,
    ):
        """记录悬浮栏卡片点击，超过阈值后才开始拖动。"""
        card_info = card_map[player_name]
        self.pending_floating_action = {
            "kind": "card",
            "canvas": canvas,
            "zone": zone_name,
            "card_map": card_map,
            "player": player_name,
            "state": event.state,
            "start_x": x,
            "start_y": y,
            "grab_offset": (x - card_info["x"], y - card_info["y"]),
            "event": event,
        }

    def _prepare_floating_select_action(self, canvas: tk.Canvas, zone_name: str, event, x: float, y: float):
        """记录悬浮栏空白点击，超过阈值后才开始框选。"""
        self.pending_floating_action = {
            "kind": "select",
            "canvas": canvas,
            "zone": zone_name,
            "state": event.state,
            "start_x": x,
            "start_y": y,
            "event": event,
        }

    def _maybe_start_pending_floating_action(self, event):
        """根据鼠标移动距离启动悬浮栏拖拽或框选。"""
        action = self.pending_floating_action
        if not action:
            return

        canvas = action["canvas"]
        x = canvas.canvasx(event.x)
        y = canvas.canvasy(event.y)
        if abs(x - action["start_x"]) < self.DRAG_START_THRESHOLD and abs(y - action["start_y"]) < self.DRAG_START_THRESHOLD:
            return

        self.pending_floating_action = None
        if action["kind"] == "card":
            player_name = action["player"]
            if player_name not in self.selected:
                if not (action["state"] & 0x4):
                    self._clear_selection()
                self._select(player_name)
            self._start_floating_card_drag(action["zone"], player_name, event, action["grab_offset"])
            self._move_drag_preview(event)
        else:
            if not (action["state"] & 0x4):
                self._clear_selection()
            self._start_floating_select_box(canvas, action["zone"], action["start_x"], action["start_y"])
            self._update_floating_select_box(event)

    def _finish_pending_floating_action(self, event):
        """完成未超过拖动阈值的悬浮栏点击。"""
        action = self.pending_floating_action
        self.pending_floating_action = None
        if not action:
            return

        if action["kind"] == "card":
            player_name = action["player"]
            if action["state"] & 0x4:
                if player_name in self.selected:
                    self._deselect(player_name)
                else:
                    self._select(player_name)
            elif player_name not in self.selected:
                self._clear_selection()
                self._select(player_name)
        else:
            if not (action["state"] & 0x4):
                self._clear_selection()

    def _start_floating_card_drag(self, zone_name: str, player_name: str, event, grab_offset: Tuple[float, float] = None):
        """按区域启动悬浮栏卡片拖动。"""
        if zone_name == "请假":
            self._start_leave_card_drag(player_name, event, grab_offset)
        elif zone_name == "未分团":
            self._start_ungroup_card_drag(player_name, event, grab_offset)

    def _update_canvas_drag_preview(self, event):
        """主画布卡片拖到悬浮栏上方时，切换为置顶移动卡片。"""
        if not self.drag_data:
            return

        over_floating_panel = (
            self._is_over_leave_sidebar(event.x_root, event.y_root) or
            self._is_over_ungroup_panel(event.x_root, event.y_root)
        )
        preview_active = getattr(self, "_canvas_drag_preview_active", False)

        if over_floating_panel:
            if not preview_active:
                primary = self.drag_data.get("primary")
                if primary:
                    primary_offset = self.drag_data.get("offsets", {}).get(primary, {})
                    grab_offset = (
                        -primary_offset.get("dx", 0) * self.zoom,
                        -primary_offset.get("dy", 0) * self.zoom,
                    )
                    self._create_canvas_multi_drag_preview(
                        self._get_drag_players(primary),
                        primary,
                        event,
                        grab_offset,
                    )
                for player_name in list(self.selected):
                    self._hide_card(player_name)
                self._canvas_drag_preview_active = True
            self._move_drag_preview(event)
        elif preview_active:
            self._deactivate_canvas_drag_preview(show_cards=True)

    def _deactivate_canvas_drag_preview(self, show_cards: bool = True):
        """关闭主画布拖到悬浮栏时使用的置顶移动卡片。"""
        if not getattr(self, "_canvas_drag_preview_active", False):
            return

        self._destroy_drag_preview()
        if show_cards:
            for player_name in list(self.selected):
                self._show_card(player_name)
        self._canvas_drag_preview_active = False
    
    def _render_leave_cards(self):
        """渲染请假区的卡片（Canvas 版本）"""
        # 清空 Canvas
        self.leave_canvas.delete("leave_card")
        self._leave_canvas_cards.clear()
        metrics = self._get_floating_card_metrics()
        
        # 获取请假区的玩家
        leave_players = [name for name, card in self.cards.items() if card.get("group") == "请假"]
        
        if not leave_players:
            # 显示空提示
            self.leave_canvas.create_text(
                get_px(100) * metrics["scale"], get_px(50) * metrics["scale"],
                text="暂无请假人员",
                fill=COLORS["text_muted"],
                font=("Microsoft YaHei UI", metrics["empty_font"]),
                tags="leave_card"
            )
            self.leave_canvas.configure(scrollregion=self.leave_canvas.bbox("all"))
            return
        
        # 计算卡片位置
        card_w = metrics["card_w"]
        card_h = metrics["card_h"]
        spacing = metrics["leave_spacing"]
        start_x = metrics["pad_x"]
        start_y = metrics["pad_x"]
        
        for idx, player_name in enumerate(leave_players):
            y = start_y + idx * (card_h + spacing)
            self._draw_leave_card_on_canvas(player_name, start_x, y, card_w, card_h)

        self.leave_canvas.configure(scrollregion=self.leave_canvas.bbox("all"))
    
    def _draw_leave_card_on_canvas(self, player_name: str, x: float, y: float, w: float, h: float):
        """在 Canvas 上绘制请假卡片"""
        card = self.cards.get(player_name)
        if not card:
            return
        
        member = self.data_service.active_members.get(player_name)
        sect = card.get("sect") or (member.sect if member else "")
        rating = card.get("rating") or ""
        sect_color = SECT_COLORS.get(sect, "#2a2a2a")
        rating_color = RATING_COLORS.get(rating, "#888")
        
        # 获取数据
        data_text, data_color = self._get_card_data_text(member)
        
        # 尺寸
        metrics = self._get_floating_card_metrics()
        rating_w = metrics["rating_w"]
        card_name_w = metrics["name_w"]
        data_h = metrics["data_h"]
        name_h = metrics["name_h"]
        pad_x = metrics["pad_x"]
        stroke_d = metrics["stroke_d"]
        
        tag = f"leave_card:{player_name}"
        
        # 背景框
        bg_rect = self.leave_canvas.create_rectangle(
            x, y, x + w, y + h,
            fill="#252830",
            outline="#3a3f4a",
            width=metrics["line_w"],
            tags=("leave_card", tag, "bg")
        )
        
        # 评级框
        r_rect = self.leave_canvas.create_rectangle(
            x, y, x + rating_w, y + name_h,
            fill="#1a1d22",
            outline="",
            tags=("leave_card", tag, "rating_bg")
        )
        
        # 评级文字
        r_text = self.leave_canvas.create_text(
            x + rating_w / 2, y + name_h / 2,
            text="稀" if rating == "稀世" else rating,
            fill=rating_color,
            font=("Microsoft YaHei UI", metrics["rating_font"], "bold"),
            tags=("leave_card", tag, "rating_text")
        )
        
        # 名字框
        n_rect = self.leave_canvas.create_rectangle(
            x + rating_w + metrics["line_w"], y,
            x + rating_w + metrics["line_w"] + card_name_w,
            y + name_h,
            fill=sect_color,
            outline="",
            tags=("leave_card", tag, "name_bg")
        )
        
        # 名字文字（黑色描边）
        display_name = self._format_name(player_name)
        for dx, dy in [(-stroke_d, -stroke_d), (-stroke_d, stroke_d), (stroke_d, -stroke_d), (stroke_d, stroke_d)]:
            self.leave_canvas.create_text(
                x + rating_w + pad_x + dx, y + name_h / 2 + dy,
                text=display_name,
                fill="#000000",
                font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
                anchor="w",
                tags=("leave_card", tag, "name_stroke")
            )
        
        n_text = self.leave_canvas.create_text(
            x + rating_w + pad_x, y + name_h / 2,
            text=display_name,
            fill="#FFFFFF",
            font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
            anchor="w",
            tags=("leave_card", tag, "name_text")
        )
        
        # 数据格
        d_rect = self.leave_canvas.create_rectangle(
            x, y + h - data_h, x + w, y + h,
            fill="#1a1d22",
            outline="",
            tags=("leave_card", tag, "data_bg")
        )
        
        d_text = self.leave_canvas.create_text(
            x + w / 2, y + h - data_h / 2,
            text=data_text,
            fill=data_color,
            font=("Microsoft YaHei UI", metrics["data_font"]),
            tags=("leave_card", tag, "data_text")
        )
        
        # 保存卡片信息
        self._leave_canvas_cards[player_name] = {
            "tag": tag,
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "data_h": data_h,
            "bg": bg_rect,
            "n_rect": n_rect,
            "items": [bg_rect, r_rect, r_text, n_rect, n_text, d_rect, d_text]
        }
        self._apply_floating_selection_state(self.leave_canvas, self._leave_canvas_cards, player_name)
    
    def _on_leave_canvas_click(self, event):
        """请假区 Canvas 点击"""
        # 获取点击位置
        x = self.leave_canvas.canvasx(event.x)
        y = self.leave_canvas.canvasy(event.y)

        player_name = self._find_floating_card_at(self._leave_canvas_cards, x, y)
        if player_name:
            self._prepare_floating_card_action(
                self.leave_canvas,
                "请假",
                self._leave_canvas_cards,
                player_name,
                event,
                x,
                y,
            )
            return

        self._prepare_floating_select_action(self.leave_canvas, "请假", event, x, y)
    
    def _on_leave_canvas_drag(self, event):
        """请假区 Canvas 拖拽"""
        if hasattr(self, '_leave_dragging') and self._leave_dragging:
            self._move_drag_preview(event)
        elif getattr(self, "_floating_select_box", None):
            self._update_floating_select_box(event)
        elif self.pending_floating_action:
            self._maybe_start_pending_floating_action(event)
    
    def _on_leave_canvas_release(self, event):
        """请假区 Canvas 释放"""
        if hasattr(self, '_leave_dragging') and self._leave_dragging:
            player_name = self._leave_dragging
            self._leave_dragging = None
            
            self._destroy_drag_preview()
            moving_players = list(getattr(self, "_floating_drag_players", [player_name]))
            self._floating_drag_players = []
            
            # 检查是否放置在未分团栏或主画布上
            if self._is_over_ungroup_panel(event.x_root, event.y_root):
                self._move_players_to_floating_zone(moving_players, "未分团")
            else:
                drop_target = self._detect_drop_target(event.x_root, event.y_root)
                if drop_target:
                    self._move_players_to_group(moving_players, drop_target)
                else:
                    for moving_player in moving_players:
                        self._set_floating_card_state(self.leave_canvas, self._leave_canvas_cards, moving_player, "normal")
        elif getattr(self, "_floating_select_box", None):
            self._finish_floating_select_box(event)
        elif self.pending_floating_action:
            self._finish_pending_floating_action(event)
    
    def _start_leave_card_drag(self, player_name: str, event, grab_offset: Tuple[float, float] = None):
        """开始拖拽请假卡片"""
        self._leave_dragging = player_name
        self._floating_drag_players = self._get_drag_players(player_name)
        for moving_player in self._floating_drag_players:
            self._set_floating_card_state(self.leave_canvas, self._leave_canvas_cards, moving_player, "hidden")
        self._create_multi_drag_preview(
            self._floating_drag_players,
            player_name,
            event,
            self._leave_canvas_cards,
            grab_offset,
        )
    
    def _get_card_data_text(self, member) -> Tuple[str, str]:
        """获取卡片数据文本（用于侧边栏/底部栏卡片）"""
        from ui.panels.sandbox_stats import format_member_data_text
        
        data_color = "#aabbcc"
        
        if not member:
            if self.data_mode == "season":
                return "赛季平均：0", data_color
            if self.data_mode == "attendance":
                return "赛季考勤：0%", data_color
            return "最新场次：0", data_color
        
        if self.data_mode == "season":
            value = member.season_avg_score if member.season_avg_score else 0
            return f"赛季平均：{int(value)}", data_color
        
        if self.data_mode == "attendance":
            value = member.season_avg_attendance if member.season_avg_attendance else 0
            attendance_color = "#4ecdc4" if value >= 80 else "#ff6b6b" if value < 50 else "#ffdd57"
            return f"赛季考勤：{int(value)}%", attendance_color
        
        # latest 模式
        latest_match = None
        if hasattr(self, '_get_latest_match'):
            latest_match = self._get_latest_match()
        latest_match_name = latest_match.name if latest_match else None
        
        return format_member_data_text(self.data_mode, member, latest_match_name)
    
    # ==================== 跨区域拖拽支持（保留备用） ====================
    
    def _create_native_drag_preview(self, player_name: str, event):
        """创建原生 tkinter 拖拽预览（减少卡顿）"""
        pass  # 已废弃，使用 Canvas 内置拖拽
    
    def _detect_drop_target(self, screen_x: int, screen_y: int):
        """
        检测放置目标区域
        返回：分团名称 或 None（无效放置）
        """
        # 获取画布的屏幕坐标
        canvas_x = self.canvas.winfo_rootx()
        canvas_y = self.canvas.winfo_rooty()
        canvas_w = self.canvas.winfo_width()
        canvas_h = self.canvas.winfo_height()
        
        # 检查是否在画布范围内
        if not (canvas_x <= screen_x <= canvas_x + canvas_w and
                canvas_y <= screen_y <= canvas_y + canvas_h):
            return None
        
        # 转换为画布坐标（考虑滚动和缩放）
        raw_cx = self.canvas.canvasx(screen_x - canvas_x)
        raw_cy = self.canvas.canvasy(screen_y - canvas_y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        # 检查在哪个分团区域内
        for name, zone in self.zones.items():
            # 排除默认分区（未分团、请假）
            if name in self.DEFAULT_ZONES:
                continue
            if (zone["x"] <= cx <= zone["x"] + zone["w"] and
                zone["y"] <= cy <= zone["y"] + zone["h"]):
                return name
        
        return None
    
    def _handle_cross_zone_drop(self, player_name: str, from_zone: str, to_zone: str):
        """处理跨区域放置"""
        if from_zone == to_zone:
            return  # 同一区域，无需移动
        
        logger.info(f"跨区域拖拽: {player_name} 从 {from_zone} 移动到 {to_zone}")
        
        # 使用安全移动方法
        self._safe_move_card_to_group(player_name, to_zone)

        # 先固化新分组，再重绘；否则 _render_cards 会按旧缓存把卡片刷回去
        self._save_positions_realtime()
        self._render_cards()
        
        # 刷新显示
        self._render_leave_cards()
        self._render_ungroup_cards()
        self._update_zone_labels()
        
        # 自动保存
        self._auto_save_config()

    def _move_players_to_floating_zone(self, players, target_zone: str):
        """把主画布上的一个或多个玩家移动到未分团/请假悬浮栏。"""
        if target_zone not in self.DEFAULT_ZONES:
            return False

        moved = False
        for player_name in players:
            card = self.cards.get(player_name)
            if not card:
                continue
            if card.get("group") == target_zone:
                moved = True
                continue
            self._safe_move_card(player_name, target_zone, 0, 0)
            moved = True

        if not moved:
            return False

        self.selected.difference_update(players)
        self._save_positions_realtime()
        self._render_cards()
        self._render_leave_cards()
        self._render_ungroup_cards()
        self._rebuild_occupancy_from_cards()
        self._update_zone_labels()
        self._auto_save_config()
        return True

    def _move_players_to_group(self, players, target_zone: str):
        """把一个或多个玩家移动到主画布分团区域。"""
        if target_zone not in self.zones:
            return False

        moved = False
        for player_name in players:
            card = self.cards.get(player_name)
            if not card:
                continue
            if card.get("group") == target_zone:
                moved = True
                continue
            self._safe_move_card_to_group(player_name, target_zone)
            moved = True

        if not moved:
            return False

        self.selected.difference_update(players)
        self._save_positions_realtime()
        self._render_cards()
        self._render_leave_cards()
        self._render_ungroup_cards()
        self._rebuild_occupancy_from_cards()
        self._update_zone_labels()
        self._auto_save_config()
        return True

    def _get_drag_players(self, primary_player: str) -> List[str]:
        """获取本次拖拽应移动的玩家列表。"""
        if primary_player in self.selected:
            same_group = self.cards.get(primary_player, {}).get("group")
            players = [
                player_name for player_name in self.selected
                if self.cards.get(player_name, {}).get("group") == same_group
            ]
            if players:
                return players
        return [primary_player]

    def _save_card_position_state(self, player_name: str, group: str, x: float, y: float):
        """保存单张卡片的位置，并清理旧分组里的同名缓存。"""
        empty_groups = []
        for saved_group, players_pos in self.saved_positions.items():
            players_pos.pop(player_name, None)
            if not players_pos:
                empty_groups.append(saved_group)

        for saved_group in empty_groups:
            self.saved_positions.pop(saved_group, None)

        self.saved_positions.setdefault(group, {})[player_name] = {"x": x, "y": y}
    
    def _safe_move_card_to_group(self, player_name: str, target_zone: str):
        """安全移动卡片到指定分团"""
        card = self.cards.get(player_name)
        if not card:
            return
        
        # 释放旧位置
        self._release_player_all_zones(player_name)
        
        # 如果目标区域在画布上
        if target_zone in self.zones:
            zone = self.zones[target_zone]
            
            # 找到空闲格子
            free_cell = self._find_free_cell(target_zone, 0, 0)
            if free_cell:
                col, row = free_cell
                self._occupy_cell(target_zone, col, row, player_name)
                px, py = self._cell_to_pos(zone, col, row)
                
                # 保存到 saved_positions（跨刷新保持位置）
                self._save_card_position_state(player_name, target_zone, px, py)
                
                card["x"] = px
                card["y"] = py
                card["group"] = target_zone
                
                # 检查卡片是否已在画布上渲染（如果有 items）
                if "items" in card and card["items"]:
                    # 已在画布上，直接移动
                    self._show_card(player_name)
                    self._move_card_to(player_name, px, py)
                else:
                    # 需要在画布上绘制卡片
                    member = self.data_service.active_members.get(player_name)
                    self._draw_card(
                        player_name,
                        card.get("sect", member.sect if member else ""),
                        card.get("rating", ""),
                        target_zone,
                        px, py,
                        member
                    )
            else:
                logger.warning(f"区域 {target_zone} 已满，无法放置 {player_name}")
        else:
            # 目标区域不在画布上（未分团、请假）
            self._safe_move_card(player_name, target_zone, 0, 0)
    
    def _show_card(self, player_name: str):
        """显示卡片"""
        card = self.cards.get(player_name)
        if not card or "items" not in card:
            return
        
        for item_id in card["items"].values():
            if isinstance(item_id, int):
                self.canvas.itemconfigure(item_id, state="normal")
    
    def _is_over_leave_sidebar(self, screen_x: int, screen_y: int):
        """检查鼠标是否在请假区侧边栏上"""
        if not hasattr(self, 'leave_frame'):
            return False
        
        leave_x = self.leave_frame.winfo_rootx()
        leave_y = self.leave_frame.winfo_rooty()
        leave_w = self.leave_frame.winfo_width()
        leave_h = self.leave_frame.winfo_height()
        
        return (leave_x <= screen_x <= leave_x + leave_w and
                leave_y <= screen_y <= leave_y + leave_h)

    def _is_over_ungroup_panel(self, screen_x: int, screen_y: int):
        """检查鼠标是否在未分团底部栏上"""
        if not hasattr(self, 'ungroup_frame'):
            return False

        ungroup_x = self.ungroup_frame.winfo_rootx()
        ungroup_y = self.ungroup_frame.winfo_rooty()
        ungroup_w = self.ungroup_frame.winfo_width()
        ungroup_h = self.ungroup_frame.winfo_height()

        return (ungroup_x <= screen_x <= ungroup_x + ungroup_w and
                ungroup_y <= screen_y <= ungroup_y + ungroup_h)
    
    def _create_ungroup_panel(self, parent):
        """创建未分团区底部面板（使用 Canvas 绘制卡片）"""
        # 未分团区容器
        self.ungroup_frame = ctk.CTkFrame(
            parent,
            fg_color="#1a1d22",
            corner_radius=8,
            border_width=1,
            border_color="#4a5568",
            height=200
        )
        self.ungroup_frame.pack(fill="x", pady=(5, 0))
        self.ungroup_frame.pack_propagate(False)
        
        # 未分团栏标题栏
        header = ctk.CTkFrame(self.ungroup_frame, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 5))
        
        ctk.CTkLabel(
            header,
            text="👥 未分团",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color="#9ca3af"
        ).pack(side="left")
        
        # 未分团人数
        self._ungroup_count_label = ctk.CTkLabel(
            header,
            text="0 人",
            font=("Microsoft YaHei UI", 11),
            text_color=COLORS["text_muted"]
        )
        self._ungroup_count_label.pack(side="left", padx=10)
        
        # 折叠按钮
        self._ungroup_collapse_btn = ctk.CTkButton(
            header,
            text="−",
            width=24,
            height=24,
            fg_color="#2a3a4a",
            hover_color="#3a4a5a",
            text_color="#FFFFFF",
            font=("Arial", 14, "bold"),
            command=self._toggle_ungroup_panel
        )
        self._ungroup_collapse_btn.pack(side="right")
        
        # ===== Canvas 替代 ScrollableFrame =====
        self.ungroup_canvas = tk.Canvas(
            self.ungroup_frame,
            bg="#1a1d22",
            highlightthickness=0,
            bd=0,
            yscrollincrement=0
        )
        self.ungroup_scrollbar = ttk.Scrollbar(
            self.ungroup_frame,
            orient="vertical",
            command=self.ungroup_canvas.yview
        )
        self.ungroup_canvas.configure(yscrollcommand=self.ungroup_scrollbar.set)
        
        self.ungroup_scrollbar.pack(side="right", fill="y", padx=(0, 8), pady=(0, 4))
        self.ungroup_canvas.pack(side="left", fill="both", expand=True, padx=8, pady=(0, 4))
        
        # 创建卡片容器 frame
        self.ungroup_cards_container = tk.Frame(self.ungroup_canvas, bg="#1a1d22")
        self.ungroup_canvas_window = self.ungroup_canvas.create_window(
            (0, 0), window=self.ungroup_cards_container, anchor="nw"
        )
        
        # 绑定 Canvas 事件
        self.ungroup_cards_container.bind(
            "<Configure>",
            lambda e: self.ungroup_canvas.configure(scrollregion=self.ungroup_canvas.bbox("all"))
        )
        
        # 未分团区折叠状态
        self._ungroup_collapsed = False
        
        # 未分团区卡片管理
        self._ungroup_canvas_cards = {}  # {player_name: card_info}
        
        # 绑定拖拽事件
        self.ungroup_canvas.bind("<ButtonPress-1>", self._on_ungroup_canvas_click)
        self.ungroup_canvas.bind("<B1-Motion>", self._on_ungroup_canvas_drag)
        self.ungroup_canvas.bind("<ButtonRelease-1>", self._on_ungroup_canvas_release)
        self.ungroup_canvas.bind("<ButtonPress-3>", lambda e: self._on_floating_canvas_right_click(e, "未分团"))
        self.ungroup_canvas.bind("<Configure>", lambda e: self._render_ungroup_cards())
        
        # 渲染未分团卡片
        self._render_ungroup_cards()
    
    def _toggle_ungroup_panel(self):
        """切换未分团区底部面板折叠状态"""
        self._ungroup_collapsed = not self._ungroup_collapsed
        
        if self._ungroup_collapsed:
            self.ungroup_frame.configure(height=40)
            self.ungroup_canvas.pack_forget()
            self.ungroup_scrollbar.pack_forget()
            self._ungroup_collapse_btn.configure(text="+")
        else:
            self.ungroup_frame.configure(height=200)
            self.ungroup_scrollbar.pack(side="right", fill="y", padx=(0, 8), pady=(0, 4))
            self.ungroup_canvas.pack(side="left", fill="both", expand=True, padx=8, pady=(0, 4))
            self._ungroup_collapse_btn.configure(text="−")
    
    def _render_ungroup_cards(self):
        """渲染未分团区的卡片（Canvas 版本）"""
        # 清空 Canvas
        self.ungroup_canvas.delete("ungroup_card")
        self._ungroup_canvas_cards.clear()
        metrics = self._get_floating_card_metrics()
        
        # 获取未分团的玩家
        ungroup_players = [name for name, card in self.cards.items() if card.get("group") == "未分团"]
        
        # 更新人数统计
        self._ungroup_count_label.configure(text=f"{len(ungroup_players)} 人")
        
        if not ungroup_players:
            self.ungroup_canvas.create_text(
                get_px(50) * metrics["scale"], get_px(20) * metrics["scale"],
                text="所有成员已分团",
                fill=COLORS["text_muted"],
                font=("Microsoft YaHei UI", metrics["empty_font"]),
                tags="ungroup_card"
            )
            self.ungroup_canvas.configure(scrollregion=self.ungroup_canvas.bbox("all"))
            return
        
        # 计算卡片位置（按可视宽度自动换行）
        card_w = metrics["card_w"]
        card_h = metrics["card_h"]
        spacing = metrics["ungroup_spacing"]
        start_x = metrics["pad_x"]
        start_y = metrics["pad_x"]
        canvas_w = self.ungroup_canvas.winfo_width()
        if canvas_w <= 1 and hasattr(self, "ungroup_frame"):
            canvas_w = self.ungroup_frame.winfo_width()
        if canvas_w <= 1:
            canvas_w = get_px(1000)

        content_w = max(card_w, canvas_w - start_x * 2)
        cards_per_row = max(1, int((content_w + spacing) // (card_w + spacing)))
        
        for idx, player_name in enumerate(ungroup_players):
            col = idx % cards_per_row
            row = idx // cards_per_row
            x = start_x + col * (card_w + spacing)
            y = start_y + row * (card_h + spacing)
            self._draw_ungroup_card_on_canvas(player_name, x, y, card_w, card_h)

        self.ungroup_canvas.configure(scrollregion=self.ungroup_canvas.bbox("all"))
    
    def _draw_ungroup_card_on_canvas(self, player_name: str, x: float, y: float, w: float, h: float):
        """在 Canvas 上绘制未分团卡片"""
        card = self.cards.get(player_name)
        if not card:
            return
        
        member = self.data_service.active_members.get(player_name)
        sect = card.get("sect") or (member.sect if member else "")
        rating = card.get("rating") or ""
        sect_color = SECT_COLORS.get(sect, "#2a2a2a")
        rating_color = RATING_COLORS.get(rating, "#888")
        
        # 获取数据
        data_text, data_color = self._get_card_data_text(member)
        
        # 尺寸
        metrics = self._get_floating_card_metrics()
        rating_w = metrics["rating_w"]
        card_name_w = metrics["name_w"]
        data_h = metrics["data_h"]
        name_h = metrics["name_h"]
        pad_x = metrics["pad_x"]
        stroke_d = metrics["stroke_d"]
        
        tag = f"ungroup_card:{player_name}"
        
        # 背景框
        bg_rect = self.ungroup_canvas.create_rectangle(
            x, y, x + w, y + h,
            fill="#252830",
            outline="#3a3f4a",
            width=metrics["line_w"],
            tags=("ungroup_card", tag, "bg")
        )
        
        # 评级框
        r_rect = self.ungroup_canvas.create_rectangle(
            x, y, x + rating_w, y + name_h,
            fill="#1a1d22",
            outline="",
            tags=("ungroup_card", tag, "rating_bg")
        )
        
        # 评级文字
        r_text = self.ungroup_canvas.create_text(
            x + rating_w / 2, y + name_h / 2,
            text="稀" if rating == "稀世" else rating,
            fill=rating_color,
            font=("Microsoft YaHei UI", metrics["rating_font"], "bold"),
            tags=("ungroup_card", tag, "rating_text")
        )
        
        # 名字框
        n_rect = self.ungroup_canvas.create_rectangle(
            x + rating_w + metrics["line_w"], y,
            x + rating_w + metrics["line_w"] + card_name_w,
            y + name_h,
            fill=sect_color,
            outline="",
            tags=("ungroup_card", tag, "name_bg")
        )
        
        # 名字文字（黑色描边）
        display_name = self._format_name(player_name)
        for dx, dy in [(-stroke_d, -stroke_d), (-stroke_d, stroke_d), (stroke_d, -stroke_d), (stroke_d, stroke_d)]:
            self.ungroup_canvas.create_text(
                x + rating_w + pad_x + dx, y + name_h / 2 + dy,
                text=display_name,
                fill="#000000",
                font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
                anchor="w",
                tags=("ungroup_card", tag, "name_stroke")
            )
        
        n_text = self.ungroup_canvas.create_text(
            x + rating_w + pad_x, y + name_h / 2,
            text=display_name,
            fill="#FFFFFF",
            font=("Microsoft YaHei UI", metrics["name_font"], "bold"),
            anchor="w",
            tags=("ungroup_card", tag, "name_text")
        )
        
        # 数据格
        d_rect = self.ungroup_canvas.create_rectangle(
            x, y + h - data_h, x + w, y + h,
            fill="#1a1d22",
            outline="",
            tags=("ungroup_card", tag, "data_bg")
        )
        
        d_text = self.ungroup_canvas.create_text(
            x + w / 2, y + h - data_h / 2,
            text=data_text,
            fill=data_color,
            font=("Microsoft YaHei UI", metrics["data_font"]),
            tags=("ungroup_card", tag, "data_text")
        )
        
        # 保存卡片信息
        self._ungroup_canvas_cards[player_name] = {
            "tag": tag,
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "data_h": data_h,
            "bg": bg_rect,
            "n_rect": n_rect,
            "items": [bg_rect, r_rect, r_text, n_rect, n_text, d_rect, d_text]
        }
        self._apply_floating_selection_state(self.ungroup_canvas, self._ungroup_canvas_cards, player_name)
    
    def _on_ungroup_canvas_click(self, event):
        """未分团区 Canvas 点击"""
        x = self.ungroup_canvas.canvasx(event.x)
        y = self.ungroup_canvas.canvasy(event.y)

        player_name = self._find_floating_card_at(self._ungroup_canvas_cards, x, y)
        if player_name:
            self._prepare_floating_card_action(
                self.ungroup_canvas,
                "未分团",
                self._ungroup_canvas_cards,
                player_name,
                event,
                x,
                y,
            )
            return

        self._prepare_floating_select_action(self.ungroup_canvas, "未分团", event, x, y)
    
    def _on_ungroup_canvas_drag(self, event):
        """未分团区 Canvas 拖拽"""
        if hasattr(self, '_ungroup_dragging') and self._ungroup_dragging:
            self._move_drag_preview(event)
        elif getattr(self, "_floating_select_box", None):
            self._update_floating_select_box(event)
        elif self.pending_floating_action:
            self._maybe_start_pending_floating_action(event)
    
    def _on_ungroup_canvas_release(self, event):
        """未分团区 Canvas 释放"""
        if hasattr(self, '_ungroup_dragging') and self._ungroup_dragging:
            player_name = self._ungroup_dragging
            self._ungroup_dragging = None
            
            self._destroy_drag_preview()
            moving_players = list(getattr(self, "_floating_drag_players", [player_name]))
            self._floating_drag_players = []
            
            # 检查放置目标
            if self._is_over_leave_sidebar(event.x_root, event.y_root):
                self._move_players_to_floating_zone(moving_players, "请假")
            else:
                drop_target = self._detect_drop_target(event.x_root, event.y_root)
                if drop_target:
                    self._move_players_to_group(moving_players, drop_target)
                else:
                    for moving_player in moving_players:
                        self._set_floating_card_state(self.ungroup_canvas, self._ungroup_canvas_cards, moving_player, "normal")
        elif getattr(self, "_floating_select_box", None):
            self._finish_floating_select_box(event)
        elif self.pending_floating_action:
            self._finish_pending_floating_action(event)
    
    def _start_ungroup_card_drag(self, player_name: str, event, grab_offset: Tuple[float, float] = None):
        """开始拖拽未分团卡片"""
        self._ungroup_dragging = player_name
        self._floating_drag_players = self._get_drag_players(player_name)
        for moving_player in self._floating_drag_players:
            self._set_floating_card_state(self.ungroup_canvas, self._ungroup_canvas_cards, moving_player, "hidden")
        self._create_multi_drag_preview(
            self._floating_drag_players,
            player_name,
            event,
            self._ungroup_canvas_cards,
            grab_offset,
        )
    
    def _create_float_panel(self, parent):
        """创建悬浮控制面板"""
        # 悬浮面板容器
        float_panel = ctk.CTkFrame(
            parent,
            fg_color="#1a1d22",
            corner_radius=12,
            border_width=1,
            border_color="#3a3f4a"
        )
        float_panel.place(relx=0, rely=0, anchor="nw", x=10, y=10)
        
        # 使用 grid 布局实现整齐对齐
        content = ctk.CTkFrame(float_panel, fg_color="transparent")
        content.pack(padx=12, pady=10)
        
        # ========== 第一行：整理 + 评级 ==========
        row1 = ctk.CTkFrame(content, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 4))
        
        # 整理按钮
        ctk.CTkButton(
            row1,
            text="📐 整理",
            command=self._auto_align_all,
            fg_color="#2a3a4a",
            hover_color="#3a4a5a",
            text_color="#FFFFFF",
            width=65,
            height=28,
            corner_radius=6,
            font=("Microsoft YaHei UI", 11, "bold")
        ).pack(side="left", padx=(0, 6))
        
        # 评级按钮
        self.rating_btn = ctk.CTkButton(
            row1,
            text="评级",
            command=self._toggle_rating,
            fg_color="transparent",
            hover_color="#2a2f3a",
            text_color="#FFD700",
            width=55,
            height=28,
            corner_radius=6,
            font=("Microsoft YaHei UI", 12, "bold")
        )
        self.rating_btn.pack(side="left", padx=(0, 6))
        
        # 数据按钮
        self.data_btn = ctk.CTkButton(
            row1,
            text="数据",
            command=self._toggle_data,
            fg_color="transparent",
            hover_color="#2a2f3a",
            text_color="#FFD700",
            width=55,
            height=28,
            corner_radius=6,
            font=("Microsoft YaHei UI", 12, "bold")
        )
        self.data_btn.pack(side="left")
        
        # ========== 第二行：数据模式切换 ==========
        row2 = ctk.CTkFrame(content, fg_color="transparent")
        row2.pack(fill="x", pady=(0, 4))
        
        ctk.CTkLabel(
            row2, text="数据：",
            font=("Microsoft YaHei UI", 11),
            text_color=COLORS["text_muted"]
        ).pack(side="left", padx=(0, 6))
        
        # 赛季按钮
        self.season_btn = ctk.CTkButton(
            row2,
            text="赛季",
            command=lambda: self._set_data_mode("season"),
            fg_color="transparent",
            hover_color="#2a2f3a",
            text_color=COLORS["gold"],
            width=48,
            height=24,
            corner_radius=5,
            font=("Microsoft YaHei UI", 11, "bold")
        )
        self.season_btn.pack(side="left", padx=(0, 4))

        # 平均按钮
        self.latest_btn = ctk.CTkButton(
            row2,
            text="平均",
            command=lambda: self._set_data_mode("latest"),
            fg_color="transparent",
            hover_color="#2a2f3a",
            text_color="#888888",
            width=48,
            height=24,
            corner_radius=5,
            font=("Microsoft YaHei UI", 11, "bold")
        )
        self.latest_btn.pack(side="left", padx=(0, 4))

        # 考勤按钮
        self.attendance_btn = ctk.CTkButton(
            row2,
            text="考勤",
            command=lambda: self._set_data_mode("attendance"),
            fg_color="transparent",
            hover_color="#2a2f3a",
            text_color="#888888",
            width=48,
            height=24,
            corner_radius=5,
            font=("Microsoft YaHei UI", 11, "bold")
        )
        self.attendance_btn.pack(side="left")
        
        # ========== 第三行：缩放控制 ==========
        row3 = ctk.CTkFrame(content, fg_color="transparent")
        row3.pack(fill="x")
        
        ctk.CTkLabel(
            row3, text="缩放：",
            font=("Microsoft YaHei UI", 11),
            text_color=COLORS["text_muted"]
        ).pack(side="left", padx=(0, 6))
        
        # 缩小按钮
        ctk.CTkButton(
            row3,
            text="−",
            command=self._zoom_out,
            fg_color="#2a3a4a",
            hover_color="#3a4a5a",
            text_color="#FFFFFF",
            width=28,
            height=26,
            corner_radius=6,
            font=("Microsoft YaHei UI", 14, "bold")
        ).pack(side="left", padx=(0, 4))
        
        # 缩放级别显示
        self.zoom_display = ctk.CTkLabel(
            row3,
            text=self.ZOOM_LABELS[self.zoom_index],
            font=("Microsoft YaHei UI", 12, "bold"),
            text_color=COLORS["gold"],
            width=45,
            height=26
        )
        self.zoom_display.pack(side="left", padx=4)
        
        # 放大按钮
        ctk.CTkButton(
            row3,
            text="＋",
            command=self._zoom_in,
            fg_color="#2a3a4a",
            hover_color="#3a4a5a",
            text_color="#FFFFFF",
            width=28,
            height=26,
            corner_radius=6,
            font=("Microsoft YaHei UI", 14, "bold")
        ).pack(side="left", padx=(4, 0))
    
    def _set_data_mode(self, mode: str):
        """设置数据模式"""
        if mode == self.data_mode:
            return

        self.data_mode = mode

        # 更新按钮样式
        if mode == "season":
            self.season_btn.configure(text="● 赛季", text_color=COLORS["gold"])
            self.latest_btn.configure(text="平均", text_color="#888888")
            self.attendance_btn.configure(text="考勤", text_color="#888888")
        elif mode == "latest":
            self.season_btn.configure(text="赛季", text_color="#888888")
            self.latest_btn.configure(text="● 平均", text_color=COLORS["gold"])
            self.attendance_btn.configure(text="考勤", text_color="#888888")
        else:  # attendance
            self.season_btn.configure(text="赛季", text_color="#888888")
            self.latest_btn.configure(text="平均", text_color="#888888")
            self.attendance_btn.configure(text="● 考勤", text_color=COLORS["gold"])

        # 更新数据显示（卡片数据格）
        self._update_data_texts()
        # 更新区域标签（团统计数据）
        self._update_zone_labels()
    
    def _zoom_in(self):
        """放大（缩小索引）"""
        new_index = self.zoom_index - 1
        if new_index >= 0:
            self._set_zoom(new_index)
    
    def _zoom_out(self):
        """缩小（增大索引）"""
        new_index = self.zoom_index + 1
        if new_index < len(self.ZOOM_LEVELS):
            self._set_zoom(new_index)
    
    # ==================== 刷新和渲染 ====================
    
    def refresh(self):
        """刷新沙盘"""
        if not self.canvas:
            return

        self._save_view()
        # 只有在没有跳过位置保存标志时才保存当前位置
        if not getattr(self, '_skip_position_save', False):
            self._save_positions_realtime()
        self._draw_background()
        self._build_zones()
        self._render_cards()
        self._restore_view()
        
        # 刷新悬浮面板
        self._render_leave_cards()
        self._render_ungroup_cards()
    
    def _save_view(self):
        """保存视图位置"""
        if self.canvas:
            try:
                self.saved_view["x"] = self.canvas.xview()[0]
                self.saved_view["y"] = self.canvas.yview()[0]
            except tk.TclError:
                pass
    
    def _restore_view(self):
        """恢复视图位置"""
        if self.canvas and self.saved_view:
            try:
                self.canvas.xview_moveto(self.saved_view.get("x", 0.25))
                self.canvas.yview_moveto(self.saved_view.get("y", 0.2))
            except tk.TclError:
                pass
        elif self.canvas:
            # 默认聚焦到未分团区域顶部
            self._focus_on_ungroup()
    
    def _focus_on_ungroup(self):
        """聚焦到中心区域（未分团和请假区已移出到悬浮面板）"""
        if not self.canvas:
            return
        # 聚焦到画布中心
        self.canvas.xview_moveto(0.25)
        self.canvas.yview_moveto(0.25)
    
    def _draw_background(self):
        """绘制背景（应用缩放）"""
        self.canvas.delete("bg")
        
        # 深色渐变（应用缩放）
        size = self.canvas_size * self.zoom
        steps = 15
        for i in range(steps):
            t = i / max(1, steps - 1)
            r = int(21 + (15 - 21) * t)
            g = int(24 + (18 - 24) * t)
            b = int(28 + (22 - 28) * t)
            color = f"#{r:02x}{g:02x}{b:02x}"
            y1 = i * size / steps
            y2 = (i + 1) * size / steps
            self.canvas.create_rectangle(0, y1, size, y2, fill=color, outline="", tags="bg")
        
        # 添加缩放显示标签（右上角）
        zoom_text = self.ZOOM_LABELS[self.zoom_index]
        self._zoom_label = self.canvas.create_text(
            size - 20, 30,
            text=zoom_text,
            fill="#888888",
            font=("Microsoft YaHei UI", 12, "bold"),
            anchor="center",
            tags=("bg", "zoom_label")
        )
        
        self.canvas.tag_lower("bg")
        self.canvas.configure(scrollregion=(0, 0, size, size))
    
    def _build_zones(self):
        """构建分团区域（不包括未分团和请假，它们在悬浮面板中）"""
        self.canvas.delete("zone")
        self.zones.clear()
        self.zone_items.clear()
        
        # 获取可删除的团（排除默认分区：未分团、请假）
        groups = [g for g in self.data_service.groups if g not in self.DEFAULT_ZONES]

        # 只初始化分团的区域大小（未分团和请假不需要在画布上显示）
        if not self.zone_sizes:
            for g in groups:
                if g not in self.zone_sizes:
                    self.zone_sizes[g] = {"cols": self.DEFAULT_COLS, "rows": self.DEFAULT_ROWS}
        else:
            for g in groups:
                if g not in self.zone_sizes:
                    self.zone_sizes[g] = {"cols": self.DEFAULT_COLS, "rows": self.DEFAULT_ROWS}
        
        # 计算区域尺寸（根据格子数）
        def calc_size(zone_name):
            sz = self.zone_sizes.get(zone_name, {"cols": self.DEFAULT_COLS, "rows": self.DEFAULT_ROWS})
            margin = get_px(20)
            w = sz["cols"] * self.CELL_W + margin
            h = sz["rows"] * self.CELL_H + margin
            return w, h

        # 布局参数
        gap = get_px(40)
        
        # 计算团区域的最大宽高
        max_zone_w = 0
        max_zone_h = 0
        for g in groups:
            w, h = calc_size(g)
            max_zone_w = max(max_zone_w, w)
            max_zone_h = max(max_zone_h, h)
        
        if not groups:
            margin = get_px(20)
            max_zone_w = self.DEFAULT_COLS * self.CELL_W + margin
            max_zone_h = self.DEFAULT_ROWS * self.CELL_H + margin
        
        # 画布中心
        center_x = self.canvas_size / 2
        center_y = self.canvas_size / 2
        
        # ===== 检查是否有保存的区域位置 =====
        def get_zone_position(zone_name, default_x, default_y, default_w, default_h):
            """获取区域位置（优先使用保存的位置）"""
            if zone_name in self.saved_zone_positions:
                saved = self.saved_zone_positions[zone_name]
                return saved.get("x", default_x), saved.get("y", default_y)
            return default_x, default_y
        
        # 各分团区域 - 围绕中心排列
        top_groups = groups[:4]  # 最多4个在上方
        bottom_groups = groups[4:8]  # 最多4个在下方
        
        # 上方区域
        if top_groups:
            top_y = center_y - max_zone_h / 2 - max_zone_h - gap
            total_top_w = len(top_groups) * max_zone_w + (len(top_groups) - 1) * gap
            top_start_x = center_x - total_top_w / 2
            
            for idx, name in enumerate(top_groups):
                zone_w, zone_h = calc_size(name)
                default_x = top_start_x + idx * (max_zone_w + gap)
                x, y = get_zone_position(name, default_x, top_y, zone_w, zone_h)
                self._create_zone(name, x, y, zone_w, zone_h)
        
        # 下方区域
        if bottom_groups:
            bottom_y = center_y + max_zone_h / 2 + gap
            total_bottom_w = len(bottom_groups) * max_zone_w + (len(bottom_groups) - 1) * gap
            bottom_start_x = center_x - total_bottom_w / 2
            
            for idx, name in enumerate(bottom_groups):
                zone_w, zone_h = calc_size(name)
                default_x = bottom_start_x + idx * (max_zone_w + gap)
                x, y = get_zone_position(name, default_x, bottom_y, zone_w, zone_h)
                self._create_zone(name, x, y, zone_w, zone_h)
    
    def _create_zone(self, name: str, x: float, y: float, w: float, h: float):
        """创建单个区域（应用缩放）"""
        canvas = self.canvas
        sz = self.zone_sizes.get(name, {"cols": self.DEFAULT_COLS, "rows": self.DEFAULT_ROWS})
        
        # 应用缩放
        sx, sy = self._to_screen(x, y)
        sw = w * self.zoom
        sh = h * self.zoom
        
        # 区域背景（半透明深色）
        bg = canvas.create_rectangle(
            sx, sy, sx + sw, sy + sh,
            fill="#1a1d22",
            outline=COLORS["gold_dark"],
            width=2,
            dash=(8, 4),
            tags=("zone", f"zone:{name}", "zone_bg")
        )
        
        # ===== 第一行：图标 + 团名 + 平均分数据 =====
        icon_emoji = ""
        icon_image = None
        icon_item = None
        stats_label = None
        
        # 图标和统计数据：默认分区（未分团、请假）不显示
        if name not in self.DEFAULT_ZONES:
            icon_emoji = self.data_service.get_group_icon(name) or ""
            if icon_emoji:
                icon_image = self._get_icon_image(icon_emoji, int(48 * self.zoom))
        
        # 第一行位置：区域上方50px处（缩放）
        line1_y = sy - 50 * self.zoom
        
        # 团名文本（根据缩放调整字号）
        font_size = max(10, int(14 * self.zoom))
        label = canvas.create_text(
            sx + sw / 2, line1_y,
            text=name,
            fill=COLORS["gold"],
            font=("Microsoft YaHei UI", font_size, "bold"),
            anchor="center",
            tags=("zone", f"zone:{name}", "zone_label", f"label:{name}")
        )
        
        # 图标图片（在团名左侧）
        if icon_image:
            label_bbox = canvas.bbox(label)
            if label_bbox:
                text_left = label_bbox[0]
                icon_x = text_left - 27 * self.zoom
                icon_y = line1_y + 3 * self.zoom
                icon_item = canvas.create_image(
                    icon_x, icon_y,
                    image=icon_image,
                    anchor="center",
                    tags=("zone", f"zone:{name}", "zone_icon", f"icon:{name}")
                )
        
        # 平均分数据（在团名右侧）- 默认分区不显示
        if name not in self.DEFAULT_ZONES:
            label_bbox = canvas.bbox(label)
            if label_bbox:
                text_right = label_bbox[2]
                # 计算赛季平均和最新场次平均
                season_avg = self._calc_zone_season_avg(name)
                latest_avg = self._calc_zone_latest_avg(name)
                
                # 根据当前显示模式显示对应数据
                if self.data_mode == "season":
                    stats_text = f"赛季平均：{int(season_avg)}" if season_avg > 0 else "赛季平均：--"
                else:
                    stats_text = f"最新场次：{int(latest_avg)}" if latest_avg > 0 else "最新场次：--"
                
                stats_label = canvas.create_text(
                    text_right + 20 * self.zoom, line1_y,
                    text=stats_text,
                    fill="#aaaaaa",
                    font=("Microsoft YaHei UI", max(8, int(14 * self.zoom))),
                    anchor="w",
                    tags=("zone", f"zone:{name}", "zone_stats", f"stats:{name}")
                )
        
        # ===== 第二行：职业检查 =====
        line2_y = sy - 20 * self.zoom  # 区域上方20px处
        
        # 检查缺少的职业（请假分区不检查）
        should_check_role = name not in self.DEFAULT_ZONES
        missing = self._check_missing_roles(name) if should_check_role else []
        if missing:
            role_text = f"⚠️ 缺少：{', '.join(missing)}"
            role_color = "#ff6b6b"  # 红色警告
        elif should_check_role:
            role_text = "✅ 职业齐全"
            role_color = "#4ecdc4"  # 绿色完成
        else:
            role_text = ""  # 默认分区不显示职业检查
            role_color = "#4ecdc4"
        
        role_label = None
        if role_text:
            role_label = canvas.create_text(
                sx + sw / 2, line2_y,
                text=role_text,
                fill=role_color,
                font=("Microsoft YaHei UI", max(8, int(12 * self.zoom))),
                anchor="center",
                tags=("zone", f"zone:{name}", "zone_role", f"role:{name}")
            )
        
        # 调整大小的手柄（右下角）
        handle_size = 16 * self.zoom
        handle = canvas.create_rectangle(
            sx + sw - handle_size, sy + sh - handle_size,
            sx + sw, sy + sh,
            fill=COLORS["gold_dark"],
            outline=COLORS["gold"],
            width=1,
            tags=("zone", f"zone:{name}", "zone_handle", f"handle:{name}")
        )
        
        # 手柄图标
        handle_icon = canvas.create_text(
            sx + sw - handle_size / 2, sy + sh - handle_size / 2,
            text="⤡",
            fill=COLORS["gold"],
            font=("Microsoft YaHei UI", max(6, int(10 * self.zoom))),
            tags=("zone", f"zone:{name}", "zone_handle", f"handle:{name}")
        )
        
        self.zones[name] = {"x": x, "y": y, "w": w, "h": h}
        self.zone_items[name] = {
            "bg": bg, "label": label, "handle": handle, "handle_icon": handle_icon,
            "icon": icon_item, "icon_image": icon_image, "role_label": role_label,
            "stats_label": stats_label
        }
        
        # 绑定手柄事件（调整大小）
        canvas.tag_bind(f"handle:{name}", "<ButtonPress-1>", lambda e, n=name: self._start_resize(n, e))
        canvas.tag_bind(f"handle:{name}", "<B1-Motion>", lambda e, n=name: self._do_resize(n, e))
        canvas.tag_bind(f"handle:{name}", "<ButtonRelease-1>", lambda e, n=name: self._end_resize(n, e))
        canvas.tag_bind(f"handle:{name}", "<Enter>", lambda e: canvas.config(cursor="sizing"))
        canvas.tag_bind(f"handle:{name}", "<Leave>", lambda e: canvas.config(cursor="arrow"))
        
        # 绑定标签事件（拖动整个区域）- 包括图标、职业检查和统计数据
        for tag in [f"label:{name}", f"icon:{name}", f"role:{name}", f"stats:{name}"]:
            canvas.tag_bind(tag, "<ButtonPress-1>", lambda e, n=name: self._start_zone_drag(n, e))
            canvas.tag_bind(tag, "<B1-Motion>", lambda e, n=name: self._do_zone_drag(n, e))
            canvas.tag_bind(tag, "<ButtonRelease-1>", lambda e, n=name: self._end_zone_drag(n, e))
        canvas.tag_bind(f"label:{name}", "<Enter>", lambda e: canvas.config(cursor="fleur"))
        canvas.tag_bind(f"label:{name}", "<Leave>", lambda e: canvas.config(cursor="arrow"))
    
    def _start_zone_drag(self, zone_name: str, event):
        """开始拖动整个区域"""
        # 获取屏幕坐标并转换为逻辑坐标（统一使用逻辑坐标）
        raw_start_x = self.canvas.canvasx(event.x)
        raw_start_y = self.canvas.canvasy(event.y)
        start_x, start_y = self._to_logical(raw_start_x, raw_start_y)

        self.zone_drag_data = {
            "zone": zone_name,
            "start_x": start_x,
            "start_y": start_y,
            "orig_zone": self.zones[zone_name].copy()
        }
        self.canvas.config(cursor="fleur")
    
    def _do_zone_drag(self, zone_name: str, event):
        """执行区域拖动（应用缩放）"""
        if not hasattr(self, 'zone_drag_data') or not self.zone_drag_data:
            return
        if self.zone_drag_data["zone"] != zone_name:
            return
        
        # 获取画布坐标并转换为逻辑坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        dx = cx - self.zone_drag_data["start_x"]
        dy = cy - self.zone_drag_data["start_y"]
        
        orig = self.zone_drag_data["orig_zone"]
        new_x = orig["x"] + dx
        new_y = orig["y"] + dy
        
        zone = self.zones[zone_name]
        self._move_zone_to(zone_name, new_x, new_y)

    def _move_zone_to(self, zone_name: str, new_x: float, new_y: float):
        """移动区域及其内部卡片到指定坐标。"""
        zone = self.zones.get(zone_name)
        if not zone:
            return

        move_dx = new_x - zone["x"]
        move_dy = new_y - zone["y"]
        if move_dx == 0 and move_dy == 0:
            return
        
        # 移动区域（更新逻辑坐标）
        zone["x"] = new_x
        zone["y"] = new_y
        
        # 移动区域图形元素（转换为屏幕坐标）
        items = self.zone_items[zone_name]
        sx, sy = self._to_screen(new_x, new_y)
        sw = zone["w"] * self.zoom
        sh = zone["h"] * self.zoom
        self.canvas.coords(items["bg"], sx, sy, sx + sw, sy + sh)
        
        # 第一行：团名（y - 50）
        line1_y = sy - 50 * self.zoom
        self.canvas.coords(items["label"], sx + sw / 2, line1_y)
        
        # 图标（在团名左侧）
        if items.get("icon"):
            label_bbox = self.canvas.bbox(items["label"])
            if label_bbox:
                icon_x = label_bbox[0] - 27 * self.zoom  # 左侧24px + 向左3px
                icon_y = line1_y + 3 * self.zoom  # 向下3px
                self.canvas.coords(items["icon"], icon_x, icon_y)
        
        # 统计标签（在团名右侧）
        if items.get("stats_label"):
            label_bbox = self.canvas.bbox(items["label"])
            if label_bbox:
                stats_x = label_bbox[2] + 20 * self.zoom
                self.canvas.coords(items["stats_label"], stats_x, line1_y)
        
        # 第二行：职业检查（y - 20）
        line2_y = sy - 20 * self.zoom
        if items.get("role_label"):
            self.canvas.coords(items["role_label"], sx + sw / 2, line2_y)
        
        handle_size = 16 * self.zoom
        self.canvas.coords(items["handle"],
            sx + sw - handle_size, sy + sh - handle_size,
            sx + sw, sy + sh)
        self.canvas.coords(items["handle_icon"],
            sx + sw - handle_size / 2, sy + sh - handle_size / 2)
        
        # 移动区域内的所有卡片
        for name, card in self.cards.items():
            if card["group"] == zone_name:
                card["x"] += move_dx
                card["y"] += move_dy
                self._move_card_to(name, card["x"], card["y"])

    def _zone_would_overlap(self, zone_name: str, x: float, y: float, w: float, h: float) -> bool:
        """检查区域移动后是否会与其他团区域重叠或距离过近。"""
        gap = get_px(self.ZONE_MIN_GAP)
        left = x - gap
        top = y - gap
        right = x + w + gap
        bottom = y + h + gap

        for other_name, other in self.zones.items():
            if other_name == zone_name:
                continue

            other_left = other["x"]
            other_top = other["y"]
            other_right = other["x"] + other["w"]
            other_bottom = other["y"] + other["h"]

            separated = (
                right <= other_left or
                left >= other_right or
                bottom <= other_top or
                top >= other_bottom
            )
            if not separated:
                return True

        return False

    def _find_nearest_non_overlapping_zone_position(
        self,
        zone_name: str,
        x: float,
        y: float,
        w: float,
        h: float,
    ) -> Tuple[float, float]:
        """从当前位置附近寻找最近的不重叠区域坐标。"""
        if not self._zone_would_overlap(zone_name, x, y, w, h):
            return x, y

        step = max(1, get_px(8))
        max_radius = self.canvas_size
        radius = step
        best = None
        best_distance = float("inf")

        while radius <= max_radius:
            candidates = []
            for offset in range(-radius, radius + 1, step):
                candidates.append((x + offset, y - radius))
                candidates.append((x + offset, y + radius))
                candidates.append((x - radius, y + offset))
                candidates.append((x + radius, y + offset))

            # 去重并按距离排序，保证选最近的可用点。
            unique_candidates = list(dict.fromkeys(candidates))
            unique_candidates.sort(key=lambda pos: (pos[0] - x) ** 2 + (pos[1] - y) ** 2)

            for candidate_x, candidate_y in unique_candidates:
                if self._zone_would_overlap(zone_name, candidate_x, candidate_y, w, h):
                    continue

                distance = (candidate_x - x) ** 2 + (candidate_y - y) ** 2
                if distance < best_distance:
                    best = (candidate_x, candidate_y)
                    best_distance = distance

            if best is not None:
                return best

            radius += step

        return x, y
    
    def _auto_save_config(self):
        """自动保存当前配置（操作后自动调用）"""
        if not self.active_config_name:
            return
        if self.active_config_name not in self.sandbox_configs:
            return

        try:
            config_data = self._collect_config_data()
            self.sandbox_configs[self.active_config_name] = config_data
            # 调用外部自动保存回调（如果设置了）
            if self.auto_save_callback:
                self.auto_save_callback()
        except Exception as e:
            logger.warning(f"自动保存配置失败: {e}")

    def _end_zone_drag(self, zone_name: str, event):
        """结束区域拖动"""
        # 实时保存区域位置
        zone = self.zones.get(zone_name)
        if zone:
            final_x, final_y = self._find_nearest_non_overlapping_zone_position(
                zone_name,
                zone["x"],
                zone["y"],
                zone["w"],
                zone["h"],
            )
            self._move_zone_to(zone_name, final_x, final_y)
            zone = self.zones.get(zone_name)

            self.saved_zone_positions[zone_name] = {
                "x": zone["x"],
                "y": zone["y"],
                "w": zone["w"],
                "h": zone["h"]
            }

        self.zone_drag_data = None
        self.canvas.config(cursor="arrow")

        # 自动保存
        self._auto_save_config()
    
    def _render_cards(self):
        """渲染卡片"""
        self.canvas.delete("card")
        self.cards.clear()
        
        members = self.data_service.active_members
        if not members:
            return
        
        # 构建保存位置的反向索引：{玩家名: 所在分组}
        saved_groups = {}
        for grp, players_pos in self.saved_positions.items():
            for player_name in players_pos:
                saved_groups[player_name] = grp
        
        # 按团分组（优先使用保存的分组）
        by_group: Dict[str, List] = {}
        for name, m in members.items():
            # 优先使用保存的分组
            saved_group = saved_groups.get(name)
            if saved_group and (saved_group in self.zones or saved_group in self.DEFAULT_ZONES):
                group = saved_group
            elif m.group in self.zones or m.group in self.DEFAULT_ZONES:
                group = m.group
            else:
                group = "未分团"
            
            if group not in by_group:
                by_group[group] = []
            by_group[group].append({
                "name": name,
                "sect": m.sect,
                "rating": m.rating,
                "score": m.season_avg_score if m.season_avg_score else 0,
                "member": m
            })
        
        # 按门派排序，门派相同按分数降序
        def sort_key(p):
            sect = p["sect"] or ""
            sect_idx = self.SECT_ORDER.index(sect) if sect in self.SECT_ORDER else len(self.SECT_ORDER)
            return (sect_idx, -p["score"])
        
        for group in by_group:
            by_group[group].sort(key=sort_key)
        
        # ===== 使用严格占用系统渲染卡片 =====
        self._clear_all_occupancy()
        
        for group, players in by_group.items():
            zone = self.zones.get(group)
            
            # 未分团和请假区域不在画布上显示
            if not zone:
                # 初始化卡片数据但不绘制
                for p in players:
                    self._init_card_for_floating_zone(p["name"], p["sect"], p["rating"], group, p["member"])
                continue
            
            # 检查是否有保存的位置
            saved = self.saved_positions.get(group, {})
            max_cols, max_rows = self._get_zone_max_cells(zone)
            
            # 第一轮：处理有保存位置的玩家
            remaining_players = []
            for p in players:
                name = p["name"]
                
                if name in saved:
                    # 将保存的坐标转换为格子
                    col, row = self._pos_to_cell(zone, saved[name]["x"], saved[name]["y"])
                    col = min(max(0, col), max_cols - 1)
                    row = min(max(0, row), max_rows - 1)
                    
                    # 检查格子是否空闲
                    if self._is_cell_free(group, col, row):
                        # 占用格子并绘制
                        self._occupy_cell(group, col, row, name)
                        px, py = self._cell_to_pos(zone, col, row)
                        self._draw_card(name, p["sect"], p["rating"], group, px, py, p["member"])
                    else:
                        # 保存的位置被占用，加入待处理列表
                        remaining_players.append(p)
                else:
                    # 没有保存位置，加入待处理列表
                    remaining_players.append(p)
            
            # 第二轮：为没有保存位置或位置被占用的玩家分配空闲格子
            for p in remaining_players:
                name = p["name"]
                
                # 找到空闲格子
                free_cell = self._find_free_cell(group, 0, 0)
                if free_cell:
                    col, row = free_cell
                    self._occupy_cell(group, col, row, name)
                    px, py = self._cell_to_pos(zone, col, row)
                    self._draw_card(name, p["sect"], p["rating"], group, px, py, p["member"])
    
    def _init_card_for_floating_zone(self, name: str, sect: str, rating: str, group: str, member=None):
        """为悬浮区域（未分团、请假）初始化卡片数据（不绘制）"""
        # 使用画布中心作为占位坐标
        center_x = self.canvas_size / 2
        center_y = self.canvas_size / 2
        
        # 初始化卡片数据
        self.cards[name] = {
            "x": center_x,
            "y": center_y,
            "group": group,
            "sect": sect,
            "rating": rating,
            "items": {},  # 空字典，因为不在画布上绘制
        }
    
    def _draw_card(self, name: str, sect: str, rating: str, group: str, x: float, y: float, member=None):
        """绘制单个卡片（应用缩放）"""
        canvas = self.canvas
        tag = f"card:{name}"
        
        # 应用缩放转换为屏幕坐标
        sx, sy = self._to_screen(x, y)
        
        # 缩放尺寸
        scaled_rating_w = self.RATING_W * self.zoom
        scaled_card_w = self.CARD_W * self.zoom
        scaled_card_h = self.CARD_H * self.zoom
        scaled_data_w = (self.RATING_W + self.CARD_W) * self.zoom
        scaled_data_h = self.DATA_H * self.zoom
        metrics = self._get_floating_card_metrics()
        
        sect_color = SECT_COLORS.get(sect, "#2a2a2a")
        rating_color = RATING_COLORS.get(rating, "#888")
        
        # 评级框
        r_rect = canvas.create_rectangle(
            sx, sy, sx + scaled_rating_w, sy + scaled_card_h,
            fill="#252830", outline="#3a3f4a", width=1,
            tags=("card", tag, "rating_box")
        )
        
        # 评级文字（与未分团/请假栏统一字号计算）
        r_text = canvas.create_text(
            sx + scaled_rating_w / 2, sy + scaled_card_h / 2,
            text="稀" if rating == "稀世" else rating,
            fill=rating_color,
            font=("Microsoft YaHei UI", metrics["rating_font"], "bold"),
            tags=("card", tag, "rating_text")
        )
        
        # 名称框
        n_rect = canvas.create_rectangle(
            sx + scaled_rating_w, sy, sx + scaled_rating_w + scaled_card_w, sy + scaled_card_h,
            fill=sect_color, outline="#3a3f4a", width=1,
            tags=("card", tag)
        )
        
        # 名称文字（与未分团/请假栏统一字号计算）
        display = self._format_name(name)
        text_x = sx + scaled_rating_w + metrics["pad_x"]
        text_y = sy + scaled_card_h / 2
        text_font = ("Microsoft YaHei UI", metrics["name_font"], "bold")
        
        # 黑色描边（4个方向偏移）
        stroke_ids = []
        stroke_offset = max(0.5, 1 * self.zoom)
        for dx, dy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            stroke_id = canvas.create_text(
                text_x + dx * stroke_offset, text_y + dy * stroke_offset,
                text=display,
                fill="#000000",
                font=text_font,
                anchor="w",
                tags=("card", tag, "name_stroke")
            )
            stroke_ids.append(stroke_id)
        
        # 白色主文字
        n_text = canvas.create_text(
            text_x, text_y,
            text=display,
            fill="#FFFFFF",
            font=text_font,
            anchor="w",
            tags=("card", tag, "name_text")
        )
        
        # 数据格（间距缩小）
        data_y = sy + scaled_card_h + 1 * self.zoom
        
        d_rect = canvas.create_rectangle(
            sx, data_y, sx + scaled_data_w, data_y + scaled_data_h,
            fill="#1a1d22", outline="#2a2f3a", width=1,
            tags=("card", tag, "data_box")
        )
        
        # 获取数据文本和颜色
        data_text, data_color = self._format_member_data_text(member)
        
        # 数据文字（与未分团/请假栏统一字号计算）
        d_text = canvas.create_text(
            sx + scaled_data_w / 2, data_y + scaled_data_h / 2,
            text=data_text,
            fill=data_color,
            font=("Microsoft YaHei UI", metrics["data_font"]),
            tags=("card", tag, "data_text")
        )
        
        # 根据当前设置隐藏
        if self.hide_data:
            canvas.itemconfigure(d_rect, state="hidden")
            canvas.itemconfigure(d_text, state="hidden")
        
        self.cards[name] = {
            "x": x, "y": y,
            "group": group,
            "sect": sect,
            "rating": rating,
            "items": {
                "r_rect": r_rect, "r_text": r_text,
                "n_rect": n_rect, "n_text": n_text,
                "n_strokes": stroke_ids,  # 描边文字ID列表
                "d_rect": d_rect, "d_text": d_text
            },
            "tag": tag
        }
    
    def _format_name(self, name: str) -> str:
        """格式化显示名称（包含团长和职业标记）"""
        # 检查是否是团长
        is_leader = False
        for group, leader_name in self.group_leaders.items():
            if leader_name == name:
                is_leader = True
                break

        # 获取职业
        role = self.player_roles.get(name, "")

        # 构建后缀
        suffix = ""

        # 团长标记
        if is_leader:
            suffix += "（团长）"
        # 职业标记
        elif role:
            role_suffix = {
                "录像": "（录）",
                "灵汐阁D": "（D）", "天音阁N": "（N）",
                "鬼王宗D": "（D）", "鬼王宗T": "（T）"
            }.get(role, "")
            if role_suffix:
                suffix += role_suffix

        # 旧版标记兼容（player_marks）
        marks = self.player_marks.get(name, {})
        if marks.get("record"):
            suffix += "(录)"
        if marks.get("lingxi_d"):
            suffix += "(D)"
        if marks.get("tianyin_n"):
            suffix += "(N)"

        return name + suffix
    
    # ==================== 事件处理 ====================
    
    def _on_left_down(self, event):
        """左键按下"""
        self.pending_canvas_action = None
        # 获取画布坐标（考虑滚动）
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        
        # 转换为逻辑坐标（考虑缩放）
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        # 检查是否点击了特殊元素（区域标签、手柄等）
        # 注意：find_closest 仍然使用屏幕坐标，所以我们需要用原始坐标
        item = self.canvas.find_closest(raw_cx, raw_cy)
        if item:
            tags = self.canvas.gettags(item)
            # 检查是否是区域标签或手柄（由专门的事件处理）
            for t in tags:
                if t.startswith("label:") or t.startswith("handle:"):
                    return  # 由专门的事件处理，不启动框选
            
            # 检查是否点击了卡片
            for t in tags:
                if t.startswith("card:"):
                    player = t.split(":", 1)[1]
                    self.pending_canvas_action = {
                        "kind": "card",
                        "player": player,
                        "state": event.state,
                        "start_x": cx,
                        "start_y": cy,
                        "event": event,
                    }
                    return
        
        self.pending_canvas_action = {
            "kind": "select",
            "state": event.state,
            "start_x": cx,
            "start_y": cy,
        }
    
    def _on_left_move(self, event):
        """左键移动"""
        # 获取画布坐标并转换为逻辑坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        if self.drag_data:
            self._do_drag(cx, cy)
            self._update_canvas_drag_preview(event)
        elif self.select_box:
            self._update_select_box(cx, cy)
        elif self.pending_canvas_action:
            self._maybe_start_pending_canvas_action(event, cx, cy)
    
    def _on_left_up(self, event):
        """左键释放"""
        # 获取画布坐标并转换为逻辑坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        if self.drag_data:
            self._end_drag(cx, cy, event.x_root, event.y_root)
        elif self.select_box:
            self._finish_select_box()
        elif self.pending_canvas_action:
            self._finish_pending_canvas_action(event)
    
    def _on_ctrl_click(self, event):
        """Ctrl+点击 多选"""
        # 获取画布坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        
        item = self.canvas.find_closest(raw_cx, raw_cy)
        if item:
            tags = self.canvas.gettags(item)
            for t in tags:
                if t.startswith("card:"):
                    player = t.split(":", 1)[1]
                    if player in self.selected:
                        self._deselect(player)
                    else:
                        self._select(player)
                    return

    def _maybe_start_pending_canvas_action(self, event, cx: float, cy: float):
        """根据鼠标移动距离启动主画布拖拽或框选。"""
        action = self.pending_canvas_action
        if not action:
            return

        if abs(cx - action["start_x"]) < self.DRAG_START_THRESHOLD and abs(cy - action["start_y"]) < self.DRAG_START_THRESHOLD:
            return

        self.pending_canvas_action = None
        if action["kind"] == "card":
            player = action["player"]
            if player not in self.selected:
                if not (action["state"] & 0x4):
                    self._clear_selection()
                self._select(player)
            self._start_drag(player, action["start_x"], action["start_y"], action["event"])
            self._do_drag(cx, cy)
            self._update_canvas_drag_preview(event)
        else:
            self._start_canvas_select_box(action["start_x"], action["start_y"], action["state"])
            self._update_select_box(cx, cy)

    def _finish_pending_canvas_action(self, event):
        """完成未超过拖动阈值的主画布点击。"""
        action = self.pending_canvas_action
        self.pending_canvas_action = None
        if not action:
            return

        if action["kind"] == "card":
            player = action["player"]
            if action["state"] & 0x4:
                if player in self.selected:
                    self._deselect(player)
                else:
                    self._select(player)
            elif player not in self.selected:
                self._clear_selection()
                self._select(player)
        else:
            if not (action["state"] & 0x4):
                self._clear_selection()

    def _start_canvas_select_box(self, x: float, y: float, state: int = 0):
        """开始主画布框选。"""
        if not (state & 0x4):
            self._clear_selection()

        sel_sx1, sel_sy1 = self._to_screen(x, y)
        self.select_box = {
            "x1": x, "y1": y,
            "x2": x, "y2": y,
            "rect": self.canvas.create_rectangle(
                sel_sx1, sel_sy1, sel_sx1, sel_sy1,
                outline=COLORS["gold"],
                width=1,
                dash=(4, 2),
                tags="select_box"
            )
        }
    
    def _on_right_down(self, event):
        """右键按下 - 检查是否点击卡片显示菜单，否则开始平移"""
        # 获取画布坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        
        # 检查是否点击了卡片
        item = self.canvas.find_closest(raw_cx, raw_cy)
        if item:
            tags = self.canvas.gettags(item)
            for t in tags:
                if t.startswith("card:"):
                    player = t.split(":", 1)[1]
                    self._show_card_menu(event, player)
                    return
        
        # 否则开始平移
        self.pan_data = {"x": event.x, "y": event.y}
        self.pan_accum = {"x": 0.0, "y": 0.0}
        self.canvas.config(cursor="fleur")
    
    def _on_right_move(self, event):
        """右键移动 - 平移画布（流畅滑动模式）"""
        if not self.pan_data:
            return

        # 计算位移（鼠标移动量）
        dx = event.x - self.pan_data["x"]
        dy = event.y - self.pan_data["y"]

        # 获取当前视口位置
        current_x = self.canvas.xview()[0]
        current_y = self.canvas.yview()[0]

        # 获取滚动区域大小（使用缩放后的大小）
        region_width = self.canvas_size * self.zoom
        region_height = self.canvas_size * self.zoom

        # 计算相对位移（像素 -> 0-1比例）
        # 添加负号使移动方向正确：鼠标向右拖，画布向左滚
        scale = 0.6
        delta_x = -dx / region_width * scale
        delta_y = -dy / region_height * scale

        # 计算新的视口位置
        new_x = current_x + delta_x
        new_y = current_y + delta_y

        # 限制在有效范围内
        new_x = max(0, min(1, new_x))
        new_y = max(0, min(1, new_y))

        # 使用 moveto 实现平滑滑动
        self.canvas.xview_moveto(new_x)
        self.canvas.yview_moveto(new_y)

        self.pan_data["x"] = event.x
        self.pan_data["y"] = event.y
    
    def _on_right_up(self, event):
        """右键释放"""
        self.pan_data = None
        self.canvas.config(cursor="arrow")
    
    def _on_double_click(self, event):
        """双击 - 自动整理区域"""
        # 获取画布坐标并转换为逻辑坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        # 找到点击的区域
        for name, zone in self.zones.items():
            if (zone["x"] <= cx <= zone["x"] + zone["w"] and
                zone["y"] <= cy <= zone["y"] + zone["h"]):
                self._auto_align_zone(name)
                return
    
    def _on_mousewheel(self, event):
        """滚轮缩放"""
        # 判断滚轮方向
        if hasattr(event, 'delta'):
            # Windows
            if event.delta > 0:
                # 向上滚动，放大
                new_index = self.zoom_index - 1
            else:
                # 向下滚动，缩小
                new_index = self.zoom_index + 1
        else:
            # Linux/Unix (Button-4 放大, Button-5 缩小)
            if event.num == 4:
                new_index = self.zoom_index - 1
            else:
                new_index = self.zoom_index + 1
        
        # 限制范围
        new_index = max(0, min(len(self.ZOOM_LEVELS) - 1, new_index))
        
        # 如果缩放级别变化，应用新缩放
        if new_index != self.zoom_index:
            self._set_zoom(new_index)
    
    def _on_zoom_wheel(self, event):
        """Ctrl+滚轮 缩放"""
        # 判断滚轮方向
        if hasattr(event, 'delta'):
            # Windows
            if event.delta > 0:
                # 向上滚动，放大
                new_index = self.zoom_index - 1
            else:
                # 向下滚动，缩小
                new_index = self.zoom_index + 1
        else:
            # Linux/Unix (Button-4 放大, Button-5 缩小)
            if event.num == 4:
                new_index = self.zoom_index - 1
            else:
                new_index = self.zoom_index + 1
        
        # 限制范围
        new_index = max(0, min(len(self.ZOOM_LEVELS) - 1, new_index))
        
        # 如果缩放级别变化，应用新缩放
        if new_index != self.zoom_index:
            self._set_zoom(new_index)
    
    # ==================== 拖拽逻辑 ====================
    
    def _start_drag(self, player: str, cx: float, cy: float, event):
        """开始拖拽"""
        # 如果不在选中列表，先选中它
        if player not in self.selected:
            if not (event.state & 0x4):  # 不是Ctrl
                self._clear_selection()
            self._select(player)
        
        card = self.cards.get(player)
        if not card:
            return
        
        # 记录所有选中卡片的初始位置和偏移
        offsets = {}
        for name in self.selected:
            c = self.cards.get(name)
            if c:
                offsets[name] = {
                    "dx": c["x"] - cx, 
                    "dy": c["y"] - cy,
                    "orig_x": c["x"],  # 保存原始位置用于返回
                    "orig_y": c["y"],
                    "orig_group": c["group"]
                }
        
        self.drag_data = {
            "primary": player,
            "offsets": offsets,
            "start_group": card["group"]
        }
        
        # 提升所有选中卡片
        for name in self.selected:
            c = self.cards.get(name)
            if c:
                self.canvas.tag_raise(c["tag"])
    
    def _do_drag(self, cx: float, cy: float):
        """执行拖拽"""
        if not self.drag_data:
            return
        
        for name, offset in self.drag_data["offsets"].items():
            card = self.cards.get(name)
            if not card:
                continue
            
            new_x = cx + offset["dx"]
            new_y = cy + offset["dy"]
            
            # 计算逻辑坐标位移
            dx = new_x - card["x"]
            dy = new_y - card["y"]
            
            # 转换为屏幕坐标位移（考虑缩放）
            dx_screen = dx * self.zoom
            dy_screen = dy * self.zoom
            
            self.canvas.move(card["tag"], dx_screen, dy_screen)
            card["x"] = new_x
            card["y"] = new_y
    
    def _end_drag(self, cx: float, cy: float, screen_x: int = None, screen_y: int = None):
        """结束拖拽（使用严格占用系统）- 目标被占用时返回原位"""
        if not self.drag_data:
            return

        if screen_x is not None and screen_y is not None:
            floating_target = None
            if self._is_over_leave_sidebar(screen_x, screen_y):
                floating_target = "请假"
            elif self._is_over_ungroup_panel(screen_x, screen_y):
                floating_target = "未分团"

            if floating_target:
                players = list(self.selected)
                self.drag_data = None
                self._deactivate_canvas_drag_preview(show_cards=False)
                self._move_players_to_floating_zone(players, floating_target)
                return
            self._deactivate_canvas_drag_preview(show_cards=True)
        
        # 找到目标区域
        target_zone = None
        for name, zone in self.zones.items():
            if (zone["x"] <= cx <= zone["x"] + zone["w"] and
                zone["y"] <= cy <= zone["y"] + zone["h"]):
                target_zone = name
                break
        
        # 获取原始位置信息
        original_positions = {}
        for player in self.selected:
            card = self.cards.get(player)
            if card:
                original_positions[player] = {
                    "x": self.drag_data["offsets"][player].get("orig_x", card["x"]),
                    "y": self.drag_data["offsets"][player].get("orig_y", card["y"]),
                    "group": self.drag_data["offsets"][player].get("orig_group", card["group"])
                }
        
        is_single = len(self.selected) == 1
        
        if is_single:
            # ===== 单选模式：支持换位，否则返回原位 =====
            player = list(self.selected)[0]
            card = self.cards.get(player)
            if not card:
                self.drag_data = None
                return
            
            orig = original_positions.get(player, {})
            orig_group = orig.get("group", card["group"])
            orig_x = orig.get("x", card["x"])
            orig_y = orig.get("y", card["y"])
            orig_zone = self.zones.get(orig_group)
            
            if target_zone:
                zone = self.zones[target_zone]
                # 计算目标格子（用当前拖拽位置）
                target_col, target_row = self._pos_to_cell(zone, card["x"], card["y"])
                max_cols, max_rows = self._get_zone_max_cells(zone)
                target_col = min(max(0, target_col), max_cols - 1)
                target_row = min(max(0, target_row), max_rows - 1)
                
                # 检查目标格子是否被其他玩家占用
                occupant = self._get_cell_occupant(target_zone, target_col, target_row)
                
                if occupant and occupant != player:
                    # ===== 触发换位：player移到occupant位置，occupant移到player原始位置 =====
                    occupant_card = self.cards.get(occupant)
                    if occupant_card and orig_zone:
                        # 获取occupant当前位置（也就是player的目标位置）
                        occ_x, occ_y = occupant_card["x"], occupant_card["y"]
                        occ_col, occ_row = self._pos_to_cell(zone, occ_x, occ_y)
                        
                        # 获取player的原始格子位置
                        orig_col, orig_row = self._pos_to_cell(orig_zone, orig_x, orig_y)
                        orig_max_cols, orig_max_rows = self._get_zone_max_cells(orig_zone)
                        orig_col = min(max(0, orig_col), orig_max_cols - 1)
                        orig_row = min(max(0, orig_row), orig_max_rows - 1)
                        
                        # 释放两个位置
                        self._release_player_all_zones(player)
                        self._release_player_all_zones(occupant)
                        
                        # player 移到 occupant 的位置
                        self._occupy_cell(target_zone, occ_col, occ_row, player)
                        px, py = self._cell_to_pos(zone, occ_col, occ_row)
                        card["x"], card["y"], card["group"] = px, py, target_zone
                        self._move_card_to(player, px, py)

                        # occupant 移到 player 的原始位置
                        self._occupy_cell(orig_group, orig_col, orig_row, occupant)
                        ox, oy = self._cell_to_pos(orig_zone, orig_col, orig_row)
                        occupant_card["x"], occupant_card["y"], occupant_card["group"] = ox, oy, orig_group
                        self._move_card_to(occupant, ox, oy)

                        # 验证并清理可能的多余元素
                        self._validate_card_elements()
                    else:
                        # 无法交换，返回原位
                        self._return_to_original(player, orig, card)
                else:
                    # 正常移动：释放旧位置，占用新位置
                    self._release_player_all_zones(player)
                    self._occupy_cell(target_zone, target_col, target_row, player)
                    
                    px, py = self._cell_to_pos(zone, target_col, target_row)
                    card["x"], card["y"] = px, py
                    card["group"] = target_zone
                    self._move_card_to(player, px, py)
            else:
                # 回到原区域
                self._return_to_original(player, orig, card)
        
        else:
            # ===== 多选模式：能放的放进去，放不下的返回原位 =====
            if target_zone:
                zone = self.zones[target_zone]
                max_cols, max_rows = self._get_zone_max_cells(zone)
                
                # 先释放所有选中玩家的占用
                for player in self.selected:
                    self._release_player_all_zones(player)
                
                # 记录已使用的目标格子（本次拖拽中）
                used_cells = set()
                placed_players = []
                return_players = []
                
                for player in self.selected:
                    card = self.cards.get(player)
                    if not card:
                        continue
                    
                    # 计算目标格子
                    target_col, target_row = self._pos_to_cell(zone, card["x"], card["y"])
                    target_col = min(max(0, target_col), max_cols - 1)
                    target_row = min(max(0, target_row), max_rows - 1)
                    
                    # 检查目标格子是否可用
                    cell_available = False
                    final_col, final_row = target_col, target_row
                    
                    # 检查是否被非选中玩家占用，或已被本次拖拽使用
                    if (target_col, target_row) not in used_cells:
                        occupant = self._get_cell_occupant(target_zone, target_col, target_row)
                        if not occupant or occupant in self.selected:
                            cell_available = True
                    
                    # 如果目标格子不可用，尝试找最近的空闲格子
                    if not cell_available:
                        for distance in range(1, max(max_cols, max_rows) + 1):
                            found = False
                            for dc in range(-distance, distance + 1):
                                for dr in range(-distance, distance + 1):
                                    if abs(dc) != distance and abs(dr) != distance:
                                        continue
                                    
                                    new_col = target_col + dc
                                    new_row = target_row + dr
                                    
                                    if 0 <= new_col < max_cols and 0 <= new_row < max_rows:
                                        if (new_col, new_row) not in used_cells:
                                            occupant = self._get_cell_occupant(target_zone, new_col, new_row)
                                            if not occupant or occupant in self.selected:
                                                final_col, final_row = new_col, new_row
                                                cell_available = True
                                                found = True
                                                break
                                if found:
                                    break
                            if found:
                                break
                    
                    if cell_available:
                        # 可以放置
                        used_cells.add((final_col, final_row))
                        placed_players.append((player, final_col, final_row))
                    else:
                        # 放不下，加入返回列表
                        return_players.append(player)
                
                # 执行放置
                for player, col, row in placed_players:
                    card = self.cards.get(player)
                    if card:
                        self._occupy_cell(target_zone, col, row, player)
                        px, py = self._cell_to_pos(zone, col, row)
                        card["x"], card["y"] = px, py
                        card["group"] = target_zone
                        self._move_card_to(player, px, py)
                
                # 放不下的返回原位
                for player in return_players:
                    orig = original_positions.get(player)
                    card = self.cards.get(player)
                    if orig and card:
                        self._return_to_original(player, orig, card)
            else:
                # 没有目标区域，全部返回原位
                for player, orig in original_positions.items():
                    card = self.cards.get(player)
                    if card:
                        self._return_to_original(player, orig, card)
        
        self.drag_data = None
        
        # 验证并修复占用记录
        self._rebuild_occupancy_from_cards()
        
        # 刷新所有区域标签（团队检查、统计数据）
        self._update_zone_labels()

        # 自动保存
        self._auto_save_config()
    
    def _return_to_original(self, player: str, orig: dict, card: dict):
        """返回原位置（检查原位置是否可用）"""
        orig_group = orig.get("group", card["group"])
        orig_zone = self.zones.get(orig_group)
        
        if not orig_zone:
            # 原区域不存在，放到未分团
            self._safe_move_card(player, "未分团", 0, 0)
            return
        
        # 计算原位置的格子
        orig_col, orig_row = self._pos_to_cell(orig_zone, orig.get("x", card["x"]), orig.get("y", card["y"]))
        max_cols, max_rows = self._get_zone_max_cells(orig_zone)
        orig_col = min(max(0, orig_col), max_cols - 1)
        orig_row = min(max(0, orig_row), max_rows - 1)
        
        # 检查原位置是否被占用（排除自己）
        if self._is_cell_free(orig_group, orig_col, orig_row, exclude_player=player):
            # 原位置空闲，直接返回
            self._release_player_all_zones(player)
            self._occupy_cell(orig_group, orig_col, orig_row, player)
            px, py = self._cell_to_pos(orig_zone, orig_col, orig_row)
            card["x"], card["y"] = px, py
            card["group"] = orig_group
            self._move_card_to(player, px, py)
        else:
            # 原位置被占用，寻找该区域的空闲格子
            free_cell = self._find_free_cell(orig_group, orig_col, orig_row)
            if free_cell:
                self._release_player_all_zones(player)
                self._occupy_cell(orig_group, free_cell[0], free_cell[1], player)
                px, py = self._cell_to_pos(orig_zone, free_cell[0], free_cell[1])
                card["x"], card["y"] = px, py
                card["group"] = orig_group
                self._move_card_to(player, px, py)
            else:
                # 原区域满了，放到未分团
                self._safe_move_card(player, "未分团", 0, 0)
    
    def _safe_move_card(self, player: str, target_zone: str, col: int, row: int):
        """
        安全移动卡片到指定区域（支持未分团和请假区域）
        对于不在画布上显示的区域（未分团、请假），只更新卡片数据，不渲染
        """
        card = self.cards.get(player)
        if not card:
            return
        
        # 释放旧位置
        self._release_player_all_zones(player)
        
        # 如果目标区域在画布上（有zones），使用正常逻辑
        if target_zone in self.zones:
            zone = self.zones[target_zone]
            self._occupy_cell(target_zone, col, row, player)
            px, py = self._cell_to_pos(zone, col, row)
            card["x"], card["y"] = px, py
            card["group"] = target_zone
            self._save_card_position_state(player, target_zone, px, py)
            self._move_card_to(player, px, py)
        else:
            # 目标区域不在画布上（未分团、请假），设置特殊标记
            # 使用画布中心作为占位坐标
            center_x = self.canvas_size / 2
            center_y = self.canvas_size / 2
            card["x"] = center_x
            card["y"] = center_y
            card["group"] = target_zone
            self._save_card_position_state(player, target_zone, center_x, center_y)
            # 在画布上隐藏该卡片
            self._hide_card(player)
        
        # 更新悬浮面板
        self._render_leave_cards()
        self._render_ungroup_cards()
    
    def _hide_card(self, player: str):
        """隐藏卡片（用于不在画布上显示的区域）"""
        card = self.cards.get(player)
        if not card or "items" not in card:
            return
        for item_id in card["items"].values():
            if isinstance(item_id, (list, tuple)):
                for sub_item_id in item_id:
                    self.canvas.itemconfigure(sub_item_id, state="hidden")
            elif isinstance(item_id, int):
                self.canvas.itemconfigure(item_id, state="hidden")
    
    def _show_card(self, player: str):
        """显示卡片"""
        card = self.cards.get(player)
        if not card or "items" not in card:
            return
        for item_id in card["items"].values():
            if isinstance(item_id, (list, tuple)):
                for sub_item_id in item_id:
                    self.canvas.itemconfigure(sub_item_id, state="normal")
            elif isinstance(item_id, int):
                self.canvas.itemconfigure(item_id, state="normal")
    
    def _swap_cards_safe(self, player1: str, player2: str, zone1: str, zone2: str):
        """安全交换两张卡片的位置（使用占用系统）"""
        card1 = self.cards.get(player1)
        card2 = self.cards.get(player2)
        
        if not card1 or not card2:
            return
        
        z1 = self.zones.get(zone1)
        z2 = self.zones.get(zone2)
        if not z1 or not z2:
            return
        
        # 获取两个卡片的格子位置
        col1, row1 = self._pos_to_cell(z1, card1["x"], card1["y"])
        col2, row2 = self._pos_to_cell(z2, card2["x"], card2["y"])
        
        # 释放两个位置
        self._release_player_all_zones(player1)
        self._release_player_all_zones(player2)
        
        # 交换占用
        self._occupy_cell(zone2, col2, row2, player1)
        self._occupy_cell(zone1, col1, row1, player2)
        
        # 交换位置
        x1, y1 = self._cell_to_pos(z2, col2, row2)
        x2, y2 = self._cell_to_pos(z1, col1, row1)
        
        card1["x"], card1["y"], card1["group"] = x1, y1, zone2
        card2["x"], card2["y"], card2["group"] = x2, y2, zone1
        
        self._move_card_to(player1, x1, y1)
        self._move_card_to(player2, x2, y2)
    
    def _get_card_at_position(self, x: float, y: float, zone_name: str, 
                               exclude: str = None, exclude_set: set = None) -> Optional[str]:
        """获取指定位置的卡片"""
        card_w = self.CARD_W + self.RATING_W
        card_h = self.CARD_H + self.DATA_H + 4
        threshold = 10  # 位置容差
        
        excludes = exclude_set or set()
        if exclude:
            excludes.add(exclude)
        
        for name, card in self.cards.items():
            if name in excludes:
                continue
            if card["group"] != zone_name:
                continue
            
            # 检查位置是否接近
            if abs(card["x"] - x) < threshold and abs(card["y"] - y) < threshold:
                return name
        
        return None
    
    def _swap_cards(self, player1: str, player2: str):
        """交换两张卡片的位置（使用占用系统）"""
        card1 = self.cards.get(player1)
        card2 = self.cards.get(player2)
        
        if not card1 or not card2:
            return
        
        g1, g2 = card1["group"], card2["group"]
        z1, z2 = self.zones.get(g1), self.zones.get(g2)
        
        if not z1 or not z2:
            return
        
        # 获取格子位置
        col1, row1 = self._pos_to_cell(z1, card1["x"], card1["y"])
        col2, row2 = self._pos_to_cell(z2, card2["x"], card2["y"])
        
        # 释放两个位置
        self._release_player_all_zones(player1)
        self._release_player_all_zones(player2)
        
        # 交换占用
        self._occupy_cell(g2, col2, row2, player1)
        self._occupy_cell(g1, col1, row1, player2)
        
        # 交换位置
        x1, y1 = self._cell_to_pos(z2, col2, row2)
        x2, y2 = self._cell_to_pos(z1, col1, row1)
        
        card1["x"], card1["y"], card1["group"] = x1, y1, g2
        card2["x"], card2["y"], card2["group"] = x2, y2, g1
        
        # 移动卡片
        self._move_card_to(player1, x1, y1)
        self._move_card_to(player2, x2, y2)
    
    def _show_card_menu(self, event, player: str):
        """显示卡片右键菜单（简化版，直接显示选项）"""
        menu = tk.Menu(self.canvas, tearoff=0, 
                       bg="#2a2f3a", fg="#ffffff",
                       activebackground=COLORS["gold_dark"],
                       activeforeground="#ffffff",
                       font=("Microsoft YaHei UI", 10))
        
        card = self.cards.get(player)
        if not card:
            return
        
        # 获取玩家门派和当前职业
        member = self.data_service.active_members.get(player)
        sect = member.sect if member else ""
        current_role = self.player_roles.get(player, "")
        group_name = card["group"]
        is_leader = self.group_leaders.get(group_name) == player
        
        # 设为团长
        check = "✅ " if is_leader else ""
        menu.add_command(
            label=f"{check}设为团长",
            command=lambda: self._toggle_leader(player, group_name)
        )
        
        # 设为录像
        check = "✅ " if current_role == "录像" else ""
        menu.add_command(
            label=f"{check}设为录像",
            command=lambda: self._set_player_role(player, "录像")
        )
        
        menu.add_separator()
        
        # 门派特定职业（只显示对应门派的选项）
        if sect == "灵汐阁":
            check = "✅ " if current_role == "灵汐阁D" else ""
            menu.add_command(
                label=f"{check}设为灵汐D",
                command=lambda: self._set_player_role(player, "灵汐阁D")
            )
        elif sect == "天音阁":
            check = "✅ " if current_role == "天音阁N" else ""
            menu.add_command(
                label=f"{check}设为天音N",
                command=lambda: self._set_player_role(player, "天音阁N")
            )
        elif sect == "鬼王宗":
            check_d = "✅ " if current_role == "鬼王宗D" else ""
            check_t = "✅ " if current_role == "鬼王宗T" else ""
            menu.add_command(
                label=f"{check_d}设为鬼王D",
                command=lambda: self._set_player_role(player, "鬼王宗D")
            )
            menu.add_command(
                label=f"{check_t}设为鬼王T",
                command=lambda: self._set_player_role(player, "鬼王宗T")
            )
        
        # 清除职业
        if current_role or is_leader:
            menu.add_separator()
            menu.add_command(
                label="🗑️ 清除职业",
                command=lambda: self._clear_player_role(player, group_name)
            )
        
        menu.tk_popup(event.x_root, event.y_root)
    
    def _set_player_role(self, player: str, role: str):
        """设置玩家职业"""
        if role:
            self.player_roles[player] = role
        elif player in self.player_roles:
            del self.player_roles[player]
        
        # 更新卡片显示
        self._update_card_display(player)
        self._render_leave_cards()
        self._render_ungroup_cards()
        # 更新区域标签（检查缺少职业）
        self._update_zone_labels()

        # 自动保存
        self._auto_save_config()
    
    def _clear_player_role(self, player: str, group: str):
        """清除玩家的职业和团长设置"""
        # 清除职业
        if player in self.player_roles:
            del self.player_roles[player]
        # 清除团长
        if self.group_leaders.get(group) == player:
            del self.group_leaders[group]
        
        # 更新显示
        self._update_card_display(player)
        self._render_leave_cards()
        self._render_ungroup_cards()
        self._update_zone_labels()

        # 自动保存
        self._auto_save_config()
    
    def _toggle_leader(self, player: str, group: str):
        """切换团长"""
        if self.group_leaders.get(group) == player:
            del self.group_leaders[group]
        else:
            self.group_leaders[group] = player
        
        # 更新卡片显示
        self._update_card_display(player)
        self._render_leave_cards()
        self._render_ungroup_cards()
        self._update_zone_labels()

        # 自动保存
        self._auto_save_config()
    
    def _update_card_display(self, player: str):
        """更新卡片显示（名称+职业标记）"""
        card = self.cards.get(player)
        if not card:
            return

        # 使用 _format_name 直接获取完整的显示名称（包含团长和职业标记）
        display = self._format_name(player)

        # 更新名称文字
        n_text = card["items"].get("n_text")
        if n_text:
            self.canvas.itemconfigure(n_text, text=display)

        # 更新描边文字
        stroke_ids = card["items"].get("stroke_ids", [])
        for stroke_id in stroke_ids:
            self.canvas.itemconfigure(stroke_id, text=display)
        
        # 更新描边
        strokes = card["items"].get("n_strokes", [])
        for stroke_id in strokes:
            self.canvas.itemconfigure(stroke_id, text=display)
    
    def _snap_position(self, player: str, x: float, y: float, group: str) -> Tuple[float, float]:
        """智能吸附位置"""
        zone = self.zones.get(group)
        if not zone:
            return x, y

        snap_x, snap_y = x, y
        card_w = self.CARD_W + self.RATING_W
        card_h = self.CARD_H + self.DATA_H + get_px(4)

        # 边缘吸附距离（根据分辨率调整）
        edge_pad = get_px(5)
        top_pad = get_px(25)

        # 吸附到区域边缘
        if abs(x - (zone["x"] + edge_pad)) < self.SNAP_DISTANCE:
            snap_x = zone["x"] + edge_pad
        if abs(x + card_w - (zone["x"] + zone["w"] - edge_pad)) < self.SNAP_DISTANCE:
            snap_x = zone["x"] + zone["w"] - edge_pad - card_w
        if abs(y - (zone["y"] + top_pad)) < self.SNAP_DISTANCE:
            snap_y = zone["y"] + top_pad
        if abs(y + card_h - (zone["y"] + zone["h"] - edge_pad)) < self.SNAP_DISTANCE:
            snap_y = zone["y"] + zone["h"] - edge_pad - card_h
        
        # 吸附到其他卡片
        for name, card in self.cards.items():
            if name == player or card["group"] != group:
                continue
            
            cx, cy = card["x"], card["y"]
            
            # 水平对齐
            if abs(x - cx) < self.SNAP_DISTANCE:
                snap_x = cx
            if abs(x + card_w - (cx + card_w)) < self.SNAP_DISTANCE:
                snap_x = cx
            
            # 垂直对齐
            if abs(y - cy) < self.SNAP_DISTANCE:
                snap_y = cy
            if abs(y - (cy + card_h + 4)) < self.SNAP_DISTANCE:
                snap_y = cy + card_h + 4
            if abs(y + card_h + 4 - cy) < self.SNAP_DISTANCE:
                snap_y = cy - card_h - 4
        
        return snap_x, snap_y
    
    # ==================== 选择逻辑 ====================
    
    def _select(self, player: str):
        """选中卡片"""
        if player not in self.cards:
            return
        
        self.selected.add(player)
        card = self.cards[player]
        n_rect = card.get("items", {}).get("n_rect")
        if n_rect:
            self.canvas.itemconfigure(n_rect, outline=COLORS["gold"], width=2)
        self._refresh_floating_selection_states()
    
    def _deselect(self, player: str):
        """取消选中"""
        if player not in self.cards:
            return
        
        self.selected.discard(player)
        card = self.cards[player]
        n_rect = card.get("items", {}).get("n_rect")
        if n_rect:
            self.canvas.itemconfigure(n_rect, outline="#3a3f4a", width=1)
        self._refresh_floating_selection_states()
    
    def _clear_selection(self):
        """清除所有选择"""
        for player in list(self.selected):
            self._deselect(player)
        self.selected.clear()
        self._refresh_floating_selection_states()

    def _start_floating_select_box(self, canvas: tk.Canvas, zone_name: str, x: float, y: float):
        """开始在悬浮栏框选。"""
        self._floating_select_box = {
            "canvas": canvas,
            "zone": zone_name,
            "additive": False,
            "x1": x,
            "y1": y,
            "x2": x,
            "y2": y,
            "rect": canvas.create_rectangle(
                x, y, x, y,
                outline=COLORS["gold"],
                width=1,
                dash=(4, 2),
                tags="floating_select_box"
            )
        }

    def _update_floating_select_box(self, event):
        """更新悬浮栏框选框。"""
        box = getattr(self, "_floating_select_box", None)
        if not box:
            return

        canvas = box["canvas"]
        x = canvas.canvasx(event.x)
        y = canvas.canvasy(event.y)
        box["x2"] = x
        box["y2"] = y

        x1 = min(box["x1"], x)
        y1 = min(box["y1"], y)
        x2 = max(box["x1"], x)
        y2 = max(box["y1"], y)
        canvas.coords(box["rect"], x1, y1, x2, y2)

    def _finish_floating_select_box(self, event=None):
        """完成悬浮栏框选。"""
        box = getattr(self, "_floating_select_box", None)
        if not box:
            return

        x1 = min(box["x1"], box["x2"])
        y1 = min(box["y1"], box["y2"])
        x2 = max(box["x1"], box["x2"])
        y2 = max(box["y1"], box["y2"])
        _canvas, card_map = self._get_floating_context(box["zone"])

        for player_name, card_info in card_map.items():
            card_x1 = card_info["x"]
            card_y1 = card_info["y"]
            card_x2 = card_info["x"] + card_info["w"]
            card_y2 = card_info["y"] + card_info["h"]

            if x1 <= card_x1 <= x2 and y1 <= card_y1 <= y2:
                self._select(player_name)
                continue

            overlap_x1 = max(x1, card_x1)
            overlap_y1 = max(y1, card_y1)
            overlap_x2 = min(x2, card_x2)
            overlap_y2 = min(y2, card_y2)
            if overlap_x2 > overlap_x1 and overlap_y2 > overlap_y1:
                overlap_area = (overlap_x2 - overlap_x1) * (overlap_y2 - overlap_y1)
                card_area = card_info["w"] * card_info["h"]
                if overlap_area >= card_area * 0.3:
                    self._select(player_name)

        box["canvas"].delete(box["rect"])
        self._floating_select_box = None
    
    def _update_select_box(self, cx: float, cy: float):
        """更新框选框（应用缩放）"""
        if not self.select_box:
            return
        
        self.select_box["x2"] = cx
        self.select_box["y2"] = cy
        
        x1 = min(self.select_box["x1"], cx)
        y1 = min(self.select_box["y1"], cy)
        x2 = max(self.select_box["x1"], cx)
        y2 = max(self.select_box["y1"], cy)
        
        # 转换为屏幕坐标
        sx1, sy1 = self._to_screen(x1, y1)
        sx2, sy2 = self._to_screen(x2, y2)
        
        self.canvas.coords(self.select_box["rect"], sx1, sy1, sx2, sy2)
    
    def _finish_select_box(self):
        """完成框选"""
        if not self.select_box:
            return
        
        x1 = min(self.select_box["x1"], self.select_box["x2"])
        y1 = min(self.select_box["y1"], self.select_box["y2"])
        x2 = max(self.select_box["x1"], self.select_box["x2"])
        y2 = max(self.select_box["y1"], self.select_box["y2"])
        
        # 逻辑坐标
        card_w = self.CARD_W + self.RATING_W
        card_h = self.CARD_H + self.DATA_H + 4
        
        # 选中卡片：卡片左上角在框内，或重叠面积超过30%
        for name, card in self.cards.items():
            card_x1 = card["x"]
            card_y1 = card["y"]
            card_x2 = card["x"] + card_w
            card_y2 = card["y"] + card_h
            
            # 方法1：卡片左上角在框内
            if x1 <= card_x1 <= x2 and y1 <= card_y1 <= y2:
                self._select(name)
                continue
            
            # 方法2：计算重叠面积
            overlap_x1 = max(x1, card_x1)
            overlap_y1 = max(y1, card_y1)
            overlap_x2 = min(x2, card_x2)
            overlap_y2 = min(y2, card_y2)
            
            if overlap_x2 > overlap_x1 and overlap_y2 > overlap_y1:
                overlap_area = (overlap_x2 - overlap_x1) * (overlap_y2 - overlap_y1)
                card_area = card_w * card_h
                if overlap_area >= card_area * 0.3:  # 30%重叠
                    self._select(name)
        
        # 删除选择框
        self.canvas.delete(self.select_box["rect"])
        self.select_box = None
    
    # ==================== 区域大小调整 ====================
    
    def _start_resize(self, zone_name: str, event):
        """开始调整区域大小"""
        # 获取屏幕坐标并转换为逻辑坐标（统一使用逻辑坐标）
        raw_start_x = self.canvas.canvasx(event.x)
        raw_start_y = self.canvas.canvasy(event.y)
        start_x, start_y = self._to_logical(raw_start_x, raw_start_y)

        self.resize_data = {
            "zone": zone_name,
            "start_x": start_x,
            "start_y": start_y,
            "orig_size": self.zone_sizes.get(zone_name, {"cols": self.DEFAULT_COLS, "rows": self.DEFAULT_ROWS}).copy()
        }
        self.canvas.config(cursor="sizing")
    
    def _do_resize(self, zone_name: str, event):
        """执行调整区域大小（应用缩放）"""
        if not hasattr(self, 'resize_data') or not self.resize_data:
            return
        
        # 获取画布坐标并转换为逻辑坐标
        raw_cx = self.canvas.canvasx(event.x)
        raw_cy = self.canvas.canvasy(event.y)
        cx, cy = self._to_logical(raw_cx, raw_cy)
        
        dx = cx - self.resize_data["start_x"]
        dy = cy - self.resize_data["start_y"]
        
        # 计算新的列数和行数（使用逻辑尺寸）
        orig = self.resize_data["orig_size"]
        new_cols = max(2, orig["cols"] + int(dx / self.CELL_W))
        new_rows = max(2, orig["rows"] + int(dy / self.CELL_H))
        
        # 限制最大值
        if zone_name == "未分团":
            new_cols = min(30, new_cols)
            new_rows = min(30, new_rows)
        else:
            new_cols = min(15, new_cols)
            new_rows = min(15, new_rows)
        
        # 更新区域大小
        self.zone_sizes[zone_name] = {"cols": new_cols, "rows": new_rows}
        
        # 更新区域显示
        zone = self.zones.get(zone_name)
        if zone:
            new_w = new_cols * self.CELL_W + 20
            new_h = new_rows * self.CELL_H + 20
            
            # 应用缩放
            sx, sy = self._to_screen(zone["x"], zone["y"])
            sw = new_w * self.zoom
            sh = new_h * self.zoom
            
            items = self.zone_items.get(zone_name)
            if items:
                # 更新背景
                self.canvas.coords(items["bg"], sx, sy, sx + sw, sy + sh)
                
                # 更新第一行：团名（字号随缩放变化）
                font_size = max(10, int(14 * self.zoom))
                self.canvas.itemconfigure(items["label"], text=zone_name,
                                        font=("Microsoft YaHei UI", font_size, "bold"))
                line1_y = sy - 50 * self.zoom
                self.canvas.coords(items["label"], sx + sw / 2, line1_y)
                
                # 更新图标位置
                if items.get("icon"):
                    label_bbox = self.canvas.bbox(items["label"])
                    if label_bbox:
                        icon_x = label_bbox[0] - 27 * self.zoom
                        icon_y = line1_y + 3 * self.zoom
                        self.canvas.coords(items["icon"], icon_x, icon_y)
                
                # 更新统计数据位置
                if items.get("stats_label"):
                    label_bbox = self.canvas.bbox(items["label"])
                    if label_bbox:
                        stats_x = label_bbox[2] + 20 * self.zoom
                        self.canvas.coords(items["stats_label"], stats_x, line1_y)
                
                # 更新第二行：职业检查（字号随缩放变化）
                line2_y = sy - 20 * self.zoom
                if items.get("role_label"):
                    self.canvas.coords(items["role_label"], sx + sw / 2, line2_y)
                
                # 更新手柄位置
                handle_size = 16 * self.zoom
                self.canvas.coords(items["handle"],
                    sx + sw - handle_size, sy + sh - handle_size,
                    sx + sw, sy + sh)
                self.canvas.coords(items["handle_icon"],
                    sx + sw - handle_size / 2, sy + sh - handle_size / 2)
            
            zone["w"] = new_w
            zone["h"] = new_h
    
    def _end_resize(self, zone_name: str, event):
        """结束调整区域大小"""
        # 实时保存区域大小
        zone = self.zones.get(zone_name)
        if zone:
            # 计算新的行列数（使用与 _build_zones 中相同的公式）
            # CELL_W = CARD_W + RATING_W + 8 = 152
            # CELL_H = CARD_H + DATA_H + 6 = 52
            cell_w = self.CELL_W  # 152
            cell_h = self.CELL_H  # 52
            margin = 20

            # 减去边距后计算
            new_cols = max(1, int((zone["w"] - margin + cell_w - 1) / cell_w))
            new_rows = max(1, int((zone["h"] - margin + cell_h - 1) / cell_h))

            self.zone_sizes[zone_name] = {"cols": new_cols, "rows": new_rows}

        self.resize_data = None
        self.canvas.config(cursor="arrow")

        # 自动保存
        self._auto_save_config()
    
    # ==================== 工具功能 ====================
    
    def _toggle_rating(self):
        """切换评级显示"""
        self.hide_rating = not self.hide_rating
        state = "hidden" if self.hide_rating else "normal"
        self.canvas.itemconfigure("rating_box", state=state)
        self.canvas.itemconfigure("rating_text", state=state)
        
        # 更新按钮状态（亮/灰）
        if self.hide_rating:
            self.rating_btn.configure(text_color="#555555")
        else:
            self.rating_btn.configure(text_color=COLORS["gold"])
    
    def _auto_align_zone(self, zone_name: str):
        """自动对齐某个区域的卡片（新规则：团长1-1，其他按职业横向排序，同职业按赛季平均分排序）"""
        zone = self.zones.get(zone_name)
        if not zone:
            return

        # 收集该区域的卡片
        zone_cards = [(n, c) for n, c in self.cards.items() if c["group"] == zone_name]
        if not zone_cards:
            return

        # 获取团长
        leader_name = self.group_leaders.get(zone_name)

        members = self.data_service.active_members

        def sort_key(item):
            name, card = item
            member = members.get(name)

            # 如果是团长，排在最前面
            if name == leader_name:
                return (0, -float('inf'))  # 最高优先级

            if not member:
                return (len(self.SECT_ORDER), 0, 0)

            sect = member.sect or ""
            sect_idx = self.SECT_ORDER.index(sect) if sect in self.SECT_ORDER else len(self.SECT_ORDER)
            score = member.season_avg_score if member.season_avg_score else 0
            # 职业优先（横向排序），同职业按分数降序
            return (1, sect_idx, -score)  # 1 表示非团长

        zone_cards.sort(key=sort_key)

        # 清空该区域的占用记录
        self._init_zone_occupancy(zone_name)
        self.cell_occupancy[zone_name].clear()

        max_cols, max_rows = self._get_zone_max_cells(zone)

        # 按顺序放置卡片（横向排序：1-1, 1-2, 1-3, 1-4, 1-5, 2-1...）
        for idx, (name, card) in enumerate(zone_cards):
            row = idx // max_cols
            col = idx % max_cols

            # 如果超出区域范围，跳过
            if row >= max_rows:
                continue

            # 占用格子
            self._occupy_cell(zone_name, col, row, name)

            # 计算坐标并移动
            new_x, new_y = self._cell_to_pos(zone, col, row)
            card["x"] = new_x
            card["y"] = new_y
            self._move_card_to(name, new_x, new_y)

        # 自动保存
        self._auto_save_config()
    
    def _move_card_to(self, name: str, new_x: float, new_y: float):
        """移动卡片到指定位置（应用缩放）"""
        card = self.cards.get(name)
        if not card:
            return
        
        # 更新逻辑坐标
        card["x"] = new_x
        card["y"] = new_y
        
        # 转换为屏幕坐标
        sx, sy = self._to_screen(new_x, new_y)
        
        # 缩放尺寸
        scaled_rating_w = self.RATING_W * self.zoom
        scaled_card_w = self.CARD_W * self.zoom
        scaled_card_h = self.CARD_H * self.zoom
        scaled_data_w = (self.RATING_W + self.CARD_W) * self.zoom
        scaled_data_h = self.DATA_H * self.zoom
        metrics = self._get_floating_card_metrics()
        
        items = card["items"]
        
        # 字号与未分团/请假栏统一
        r_font_size = metrics["rating_font"]
        text_font_size = metrics["name_font"]
        d_font_size = metrics["data_font"]
        stroke_offset = max(0.5, 1 * self.zoom)
        
        # 评级格
        self.canvas.coords(items["r_rect"],
            sx, sy,
            sx + scaled_rating_w, sy + scaled_card_h)
        self.canvas.coords(items["r_text"],
            sx + scaled_rating_w / 2, sy + scaled_card_h / 2)
        
        # 更新评级文字字号
        self.canvas.itemconfigure(items["r_text"], font=("Microsoft YaHei UI", r_font_size, "bold"))
        
        # 名称格
        self.canvas.coords(items["n_rect"],
            sx + scaled_rating_w, sy,
            sx + scaled_rating_w + scaled_card_w, sy + scaled_card_h)
        
        # 名称文字和描边
        text_x = sx + scaled_rating_w + metrics["pad_x"]
        text_y = sy + scaled_card_h / 2
        
        text_font = ("Microsoft YaHei UI", text_font_size, "bold")
        self.canvas.coords(items["n_text"], text_x, text_y)
        self.canvas.itemconfigure(items["n_text"], font=text_font)
        
        # 移动描边文字（4个方向偏移）
        if "n_strokes" in items:
            offsets = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
            for i, stroke_id in enumerate(items["n_strokes"]):
                dx, dy = offsets[i]
                self.canvas.coords(stroke_id, text_x + dx * stroke_offset, text_y + dy * stroke_offset)
                self.canvas.itemconfigure(stroke_id, font=text_font)
        
        # 数据格（间距缩小）
        if "d_rect" in items:
            data_y = sy + scaled_card_h + 1 * self.zoom
            self.canvas.coords(items["d_rect"],
                sx, data_y,
                sx + scaled_data_w, data_y + scaled_data_h)
            self.canvas.coords(items["d_text"],
                sx + scaled_data_w / 2, data_y + scaled_data_h / 2)
            self.canvas.itemconfigure(items["d_text"], font=("Microsoft YaHei UI", d_font_size))
    
    def _validate_card_elements(self):
        """验证并清理可能多余的元素（防止拖动后出现重复数据文本）"""
        # 获取所有带有 data_text 标签的元素
        all_data_texts = self.canvas.find_withtag("data_text")

        # 统计每个玩家名对应的 data_text 数量
        player_data_texts = {}
        for item_id in all_data_texts:
            tags = self.canvas.gettags(item_id)
            for tag in tags:
                if tag.startswith("card:"):
                    player_name = tag.split(":", 1)[1]
                    if player_name not in player_data_texts:
                        player_data_texts[player_name] = []
                    player_data_texts[player_name].append(item_id)
                    break

        # 删除每个玩家多余的数据文本（保留最早创建的）
        for player_name, items in player_data_texts.items():
            if len(items) > 1:
                # 按创建顺序排序，保留第一个，删除其余的
                items_to_delete = sorted(items)[1:]
                for item_id in items_to_delete:
                    self.canvas.delete(item_id)

        # 验证所有卡片的元素是否在正确位置
        for name, card in self.cards.items():
            if "items" not in card:
                continue
            items = card["items"]
            sx, sy = self._to_screen(card["x"], card["y"])

            # 检查数据文本位置是否正确
            if "d_text" in items:
                expected_x = sx + (self.RATING_W + self.CARD_W) * self.zoom / 2
                expected_y = sy + self.CARD_H * self.zoom + self.DATA_H * self.zoom / 2 + 1 * self.zoom
                actual_coords = self.canvas.coords(items["d_text"])
                if actual_coords:
                    # 如果位置偏差太大，修复位置
                    ax, ay = actual_coords
                    if abs(ax - expected_x) > 100 or abs(ay - expected_y) > 100:
                        self.canvas.coords(items["d_text"], expected_x, expected_y)

    def _auto_align_all(self):
        """自动对齐所有区域"""
        for zone_name in self.zones:
            self._auto_align_zone(zone_name)
        # 自动保存
        self._auto_save_config()
    
    def _apply_groups(self):
        """应用分团"""
        if not self.cards:
            messagebox.showwarning("提示", "没有可应用的分团数据", parent=self)
            return
        
        result = messagebox.askyesno(
            "确认应用",
            "确定将当前分团应用到数据吗？\n此操作会覆盖之前的配置。",
            parent=self
        )
        
        if not result:
            return
        
        # 收集需要更新的数据
        updates = []  # [(player_name, col_name, new_value), ...]
        leave_updates = []  # [(player_name, match_name), ...] 请假同步
        
        for name, card in self.cards.items():
            new_group = card["group"]
            
            # 检查是否被移入请假分区
            if new_group == "请假" and self.current_match_name:
                # 记录请假同步信息
                leave_updates.append((name, self.current_match_name))
            
            # 更新数据模型（不触发通知）
            self.data_service.update_member_group(name, new_group, notify=False)
            # 收集表格更新
            updates.append((name, "所属团", new_group))
        
        # 处理请假同步：如果有人在请假分区，更新考勤状态
        if leave_updates and self.current_match_name:
            for player_name, match_name in leave_updates:
                self.data_service.update_attendance(
                    player_name, 
                    match_name, 
                    "请假",  # 使用字符串，data_service会处理转换
                    notify=False
                )
        
        # 使用回调批量更新表格（如果设置了回调）
        if self.on_apply_groups_callback and updates:
            self.on_apply_groups_callback(updates)
        
        # 通知分团统计变更（轻量级）
        self.data_service._notify_group_stats_changed()
        
        # 如果有请假同步，刷新联赛面板
        if leave_updates and self.on_leave_sync_callback:
            self.on_leave_sync_callback(leave_updates)
        
        leave_count = len(leave_updates)
        if leave_count > 0:
            messagebox.showinfo("成功", f"分团已应用！\n另有 {leave_count} 人标记为请假。", parent=self)
        else:
            messagebox.showinfo("成功", "分团已应用！", parent=self)
    
