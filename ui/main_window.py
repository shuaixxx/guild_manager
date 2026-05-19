# -*- coding: utf-8 -*-
"""
主窗口
使用CustomTkinter实现黑金主题现代UI
"""
import logging

import customtkinter as ctk
from tkinter import filedialog, messagebox
from typing import Dict, Optional

# 在导入其他模块之前启用高DPI感知
from config import (
    COLORS, FONTS, WINDOW_TITLE, WINDOW_DEFAULT_SIZE, WINDOW_MIN_SIZE,
    CTK_APPEARANCE_MODE, CTK_COLOR_THEME, init_screen_scale, get_font, 
    get_h, get_w, get_sp, get_px, revert_px, get_line_px, get_content_pad,
    BaseScale, enable_dpi_awareness,
    get_window_default_size, get_window_min_size, get_primary_screen_size,
    get_user_sidebar_width, set_user_sidebar_width
)
from services.data_service import DataService
from services.excel_service import ExcelService
from services.save_service import SaveService

logger = logging.getLogger(__name__)


class MainWindow:
    """
    主窗口类 - 黑金主题现代UI
    
    整合：
    - 侧边导航栏
    - 工具栏
    - 各功能面板
    - 权重配置面板
    """
    
    def __init__(self):
        # ========== 第一步：初始化屏幕缩放（在创建窗口之前）==========
        # 获取主屏幕分辨率并计算 BaseScale
        scale_info = init_screen_scale()  # 不传参数，自动获取主屏幕
        
        # 打印启动时的分辨率和缩放信息
        logger.info(
            "DPI适配初始化: screen=%sx%s raw_scale=%.4f dpi=%s dpi_scale=%.2f base_scale=%.4f font_compensation=%.2f",
            scale_info['screen_width'],
            scale_info['screen_height'],
            scale_info.get('raw_scale', 1.0),
            scale_info.get('system_dpi', 'N/A'),
            scale_info.get('dpi_scale', 1.0),
            scale_info['base_scale'],
            scale_info['font_compensation'],
        )
        
        # 设置CustomTkinter外观
        ctk.set_appearance_mode(CTK_APPEARANCE_MODE)
        ctk.set_default_color_theme(CTK_COLOR_THEME)
        
        # ========== 第二步：创建主窗口（应用缩放后的尺寸）==========
        self.root = ctk.CTk()
        self.root.title(WINDOW_TITLE)
        self.root.minsize(*get_window_min_size())
        self.root.configure(fg_color=COLORS["bg_darkest"])
        # 立即更新并最大化窗口，避免闪烁
        self.root.update()
        self.root.state("zoomed")
        
        # 初始化服务
        self.data_service = DataService()
        self.excel_service = ExcelService(self.data_service)
        self.save_service = SaveService(self.data_service)
        
        # 当前页面
        self.current_page: str = "data"
        
        # 面板引用
        self.panels: Dict[str, ctk.CTkFrame] = {}
        
        # 创建UI
        self._create_ui()
        
        # 设置Excel服务与沙盘面板的关联
        self._setup_panel_connections()
        
        # 尝试加载最新存档
        self._load_latest_save()
        
        # 注册数据变更回调（刷新分团管理面板 - 使用轻量级回调）
        self.data_service.add_group_stats_changed_callback(self.group_panel.refresh)
        
        # 自动导入桌面上的帮会总表
        self._auto_import_guild_table()
    
    def _create_ui(self):
        """创建黑金主题UI - 弹性布局"""
        # 顶部工具栏
        self._create_toolbar()
        
        # 主容器 - 使用 HBox 布局：左侧菜单 + 右侧内容
        self.main_container = ctk.CTkFrame(self.root, fg_color=COLORS["bg_dark"])
        self.main_container.pack(fill="both", expand=True)
        
        # ========== 左侧菜单（侧边栏）- 固定宽度，不允许拉伸 ==========
        self._create_sidebar()
        
        # ========== 右侧内容区 - 自动拉伸（利用4K优势）==========
        self._create_content_area()
        
        # 创建各面板
        self._create_panels()
        
        # 显示默认页面
        self._select_nav_item("data")
        self._show_page("data")
    
    def _create_toolbar(self):
        """创建顶部工具栏"""
        # 工具栏高度使用 get_px 封装
        toolbar = ctk.CTkFrame(self.root, fg_color=COLORS["bg_darkest"], height=get_px(60), corner_radius=0)
        toolbar.pack(fill="x", side="top")
        toolbar.pack_propagate(False)
        
        # 应用名称/Logo - 金色文字
        title_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        title_frame.pack(side="left", padx=get_px(20), pady=get_px(10))
        
        ctk.CTkLabel(
            title_frame,
            text="⚔️",
            font=("Segoe UI Emoji", get_px(24)),
            text_color=COLORS["gold"]
        ).pack(side="left", padx=(0, get_px(10)))
        
        ctk.CTkLabel(
            title_frame,
            text="诛仙世界",
            font=get_font(20, "bold"),
            text_color=COLORS["gold"]
        ).pack(side="left")
        
        # 工具按钮容器
        btn_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        btn_frame.pack(side="left", fill="x", expand=True, padx=get_px(30))
        
        # 导入按钮 - 金色主题
        ctk.CTkButton(
            btn_frame,
            text="📥 导入帮会总表",
            command=self._on_import,
            fg_color=COLORS["btn_secondary_bg"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["gold"],
            border_width=1,
            border_color=COLORS["gold_dark"],
            width=get_px(100),
            height=get_px(30),
            font=get_font(10)
        ).pack(side="left", padx=get_px(4))

        # 分隔线 - 使用 get_line_px 保持纤细
        ctk.CTkFrame(btn_frame, fg_color=COLORS["border"], width=get_line_px(2), height=get_px(24)).pack(side="left", padx=get_px(15))
        
        # 存档按钮
        ctk.CTkButton(
            btn_frame,
            text="💾 存档",
            command=self._on_save,
            fg_color=COLORS["btn_secondary_bg"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["warning"],
            border_width=1,
            border_color=COLORS["warning"],
            width=get_px(80),
            height=get_px(30),
            font=get_font(10)
        ).pack(side="left", padx=get_px(4))
        
        # 读档按钮
        ctk.CTkButton(
            btn_frame,
            text="📂 读档",
            command=self._on_load,
            fg_color=COLORS["btn_secondary_bg"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["info"],
            border_width=1,
            border_color=COLORS["info"],
            width=get_px(80),
            height=get_px(30),
            font=get_font(10)
        ).pack(side="left", padx=get_px(4))
        
        # 分隔线 - 使用 get_line_px 保持纤细
        ctk.CTkFrame(btn_frame, fg_color=COLORS["border"], width=get_line_px(2), height=get_px(24)).pack(side="left", padx=get_px(15))
        
        # 清空按钮
        ctk.CTkButton(
            btn_frame,
            text="🗑️ 清空数据",
            command=self._on_clear,
            fg_color=COLORS["btn_secondary_bg"],
            hover_color=COLORS["btn_danger_hover"],
            text_color=COLORS["danger"],
            border_width=1,
            border_color=COLORS["danger"],
            width=get_px(90),
            height=get_px(30),
            font=get_font(10)
        ).pack(side="left", padx=get_px(4))
        
        # 状态标签
        self.status_label = ctk.CTkLabel(
            toolbar,
            text="就绪",
            font=get_font(10),
            text_color=COLORS["text_muted"]
        )
        self.status_label.pack(side="right", padx=get_px(15))
    
    def _create_sidebar(self):
        """创建侧边导航栏 - 固定宽度，不允许拉伸"""
        # 从用户设置中获取侧边栏宽度（1080p基准值）
        sidebar_width_1080p = get_user_sidebar_width()
        sidebar_width = get_px(sidebar_width_1080p)
        
        # 侧边栏容器
        self.sidebar_container = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.sidebar_container.pack(fill="y", side="left")
        
        # 侧边栏
        sidebar = ctk.CTkFrame(
            self.sidebar_container, 
            fg_color=COLORS["sidebar_bg"],
            width=sidebar_width,  # 固定宽度
            corner_radius=0
        )
        sidebar.pack(fill="y", side="left")
        sidebar.pack_propagate(False)  # 不允许拉伸
        
        # 保存侧边栏引用，用于监听宽度变化
        self.sidebar = sidebar
        # 记录初始宽度
        self._sidebar_initial_width = sidebar_width
        
        # 绑定配置事件（等待窗口完全创建后保存）
        self.root.after(500, lambda: self._setup_sidebar_width_listener(sidebar))
        
        # 创建侧边栏拖动边线
        self._create_sidebar_resize_handle(self.sidebar_container)
        
        # 导航项
        self.nav_buttons = {}
        nav_items = [
            ("📊", "联赛数据", "data"),
            ("👥", "退帮名单", "quit_list"),
            ("🎯", "分团沙盘", "sandbox"),
        ]
        
        # 导航标题
        title_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        title_frame.pack(pady=(get_px(25), get_px(12)), padx=get_px(20), anchor="w")
        
        ctk.CTkLabel(
            title_frame,
            text="⚔️",
            font=("Segoe UI Emoji", get_px(28)),
            text_color=COLORS["gold"]
        ).pack(side="left", padx=(0, get_px(8)))
        
        ctk.CTkLabel(
            title_frame,
            text="功能导航",
            font=get_font(16, "bold"),
            text_color=COLORS["gold"]
        ).pack(side="left")
        
        # 金色分隔线 - 使用 get_line_px 保持纤细
        ctk.CTkFrame(sidebar, fg_color=COLORS["gold_dark"], height=get_line_px(2)).pack(fill="x", padx=get_px(20), pady=(0, get_px(15)))

        for icon, text, page_id in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=f"  {icon}   {text}",
                anchor="w",
                command=lambda p=page_id: self._on_nav_click(p),
                fg_color="transparent",
                hover_color=COLORS["sidebar_hover"],
                text_color=COLORS["text_secondary"],
                height=get_px(45),
                corner_radius=get_px(8),
                font=get_font(14)
            )
            btn.pack(fill="x", padx=get_px(15), pady=get_px(3))
            self.nav_buttons[page_id] = btn
        
        # 底部填充 - 自动将版本信息推到底部
        ctk.CTkFrame(sidebar, fg_color="transparent").pack(fill="both", expand=True)
        
        # 版本信息
        ctk.CTkLabel(
            sidebar,
            text="V5.1 | 黑金主题",
            font=get_font(10),
            text_color=COLORS["text_muted"]
        ).pack(side="bottom", pady=get_px(25))
    
    def _setup_sidebar_width_listener(self, sidebar):
        """设置侧边栏宽度监听器"""
        if not hasattr(self, '_sidebar_width_saved'):
            # 延迟检查侧边栏宽度（使用 Configure 事件）
            try:
                sidebar.bind("<Configure>", self._on_sidebar_resize, add=True)
            except Exception:
                pass
    
    def _on_sidebar_resize(self, event):
        """侧边栏宽度变化时保存"""
        # 忽略高度变化
        if event.height != event.width:
            return
        
        # 检查宽度是否真的变化了
        current_width = event.width
        if not hasattr(self, '_sidebar_initial_width'):
            return
        
        # 如果宽度变化超过一定阈值（比如10像素），保存新宽度
        if abs(current_width - self._sidebar_initial_width) > 10:
            # 将物理像素转换为 1080p 基准值
            width_1080p = revert_px(current_width)
            # 保存到用户设置
            set_user_sidebar_width(width_1080p)
            # 更新初始宽度，防止重复保存
            self._sidebar_initial_width = current_width
            logger.info("侧边栏宽度已保存: %spx -> %spx (1080p基准)", current_width, width_1080p)
    
    def _create_sidebar_resize_handle(self, container):
        """创建侧边栏拖动边线"""
        handle = ctk.CTkFrame(
            container,
            width=6,
            fg_color=COLORS["border"],
            cursor="sb_h_double_arrow"
        )
        handle.pack(fill="y", side="right", padx=(0, 0))
        
        self._sidebar_resize_handle = handle
        self._sidebar_resize_handle_hidden = False
        
        # 拖动状态
        handle._dragging = False
        handle._start_x = 0
        handle._start_width = 0
        
        def on_press(event):
            handle._dragging = True
            handle._start_x = event.x_root
            handle._start_width = self.sidebar.winfo_width()
            handle.configure(fg_color=COLORS["gold_dark"])
        
        def on_drag(event):
            if not handle._dragging:
                return
            delta = event.x_root - handle._start_x
            new_width = max(get_px(120), min(get_px(350), handle._start_width + delta))
            self.sidebar.configure(width=int(new_width))
        
        def on_release(event):
            if not handle._dragging:
                return
            handle._dragging = False
            handle.configure(fg_color=COLORS["border"])
            # 保存新宽度
            final_width = self.sidebar.winfo_width()
            width_1080p = revert_px(final_width)
            set_user_sidebar_width(width_1080p)
            logger.info("侧边栏宽度已调整: %spx (1080p基准: %s)", final_width, width_1080p)
        
        handle.bind("<Button-1>", on_press)
        handle.bind("<B1-Motion>", on_drag)
        handle.bind("<ButtonRelease-1>", on_release)
        
        # 悬停效果
        handle.bind("<Enter>", lambda e: handle.configure(fg_color=COLORS["gold_dark"]) if not handle._dragging else None)
        handle.bind("<Leave>", lambda e: handle.configure(fg_color=COLORS["border"]) if not handle._dragging else None)
    
    def _create_content_area(self):
        """创建右侧内容区 - 弹性拉伸 - 4K专属呼吸感"""
        # 内容区容器
        self.content_wrapper = ctk.CTkFrame(self.main_container, fg_color=COLORS["bg_primary"])
        self.content_wrapper.pack(fill="both", expand=True, side="left")
        
        # 内容区 + 右侧面板 使用网格布局
        self.content_wrapper.grid_rowconfigure(0, weight=1)
        self.content_wrapper.grid_columnconfigure(0, weight=1)  # 左侧内容区自动拉伸
        self.content_wrapper.grid_columnconfigure(1, weight=0)   # 右侧面板不拉伸
        
        # ✅ 4K专属：使用 get_content_pad 增加20%呼吸感
        content_padx = get_content_pad(2)
        content_pady = get_content_pad(2)
        
        # 中间内容区 - 自动拉伸 + 4K呼吸感
        self.content_frame = ctk.CTkFrame(self.content_wrapper, fg_color=COLORS["bg_primary"])
        self.content_frame.grid(row=0, column=0, sticky="nsew", padx=(content_padx, content_padx), pady=(content_pady, content_pady))
        
        # 右侧面板（权重配置 + 分团管理）
        self._create_right_panels()
    
    def _create_right_panels(self):
        """创建右侧面板（权重配置 + 分团管理）"""
        from ui.panels.weight_panel import WeightPanel
        from ui.panels.group_panel import GroupPanel
        
        # 右侧容器
        self.right_container = ctk.CTkFrame(self.content_wrapper, fg_color=COLORS["bg_dark"])
        self.right_container.grid(row=0, column=1, sticky="ns", padx=(0, 0))
        
        # 权重配置面板
        self.weight_panel = WeightPanel(self.right_container, self.data_service)
        self.weight_panel.pack(fill="both", expand=True, side="top")
        
        # 分隔线 - 使用 get_line_px 保持纤细
        ctk.CTkFrame(self.right_container, fg_color=COLORS["gold_dark"], height=get_line_px(2)).pack(fill="x")
        
        # 分团管理面板（传入回调以更新各面板筛选栏）
        self.group_panel = GroupPanel(
            self.right_container, 
            self.data_service,
            on_groups_changed=self._on_groups_changed
        )
        self.group_panel.pack(fill="both", expand=True, side="top")
    
    def _on_groups_changed(self, old_name: str = None, new_name: str = None):
        """分团变化回调 - 更新各面板的筛选栏和表格选项

        Args:
            old_name: 重命名时的旧团名（可选）
            new_name: 重命名时的新团名（可选）
        """
        groups = self.data_service.groups
        for panel in self.panels.values():
            # 更新筛选栏
            if hasattr(panel, 'filter_bar'):
                panel.filter_bar.update_groups(groups)
            # 更新表格的分团选项
            if hasattr(panel, 'table') and panel.table:
                if "所属团" in panel.table.option_columns:
                    panel.table.option_columns["所属团"] = groups

                # 如果是重命名操作，更新表格中所有旧团名的单元格
                if old_name and new_name:
                    updates = []
                    for row_data in panel.table.data:
                        if row_data.get("所属团") == old_name:  # 查找旧团名
                            player_name = row_data.get("玩家名称")
                            updates.append((player_name, "所属团", new_name))
                            # 同时更新内存中的数据
                            row_data["所属团"] = new_name
                    if updates:
                        panel.table.update_cells_batch(updates)
                else:
                    # 图标变化或添加/删除团时，刷新所有所属团列的显示
                    panel.table._rebuild_table()

        # 刷新分团管理的统计显示（增量刷新）
        self.group_panel.refresh()
    
    def _on_apply_groups_from_sandbox(self, updates: list):
        """从沙盘应用分团时的回调 - 批量更新表格单元格

        Args:
            updates: [(player_name, col_name, new_value), ...]
        """
        # 更新所有面板的表格
        for panel in self.panels.values():
            if hasattr(panel, 'table') and panel.table:
                # 批量更新单元格
                panel.table.update_cells_batch(updates)
                # 同时更新内存中的数据
                for player_name, col_name, new_value in updates:
                    for row_data in panel.table.data:
                        if row_data.get("玩家名称") == player_name:
                            row_data[col_name] = new_value
                            break

        # 刷新分团管理的统计显示
        self.group_panel.refresh()
    
    def _create_panels(self):
        """创建各功能面板"""
        from ui.panels.data_panel import DataPanel
        from ui.panels.quit_panel import QuitPanel
        from ui.panels.sandbox_panel import SandboxPanel

        # 联赛数据面板
        self.panels["data"] = DataPanel(self.content_frame, self.data_service)

        # 退帮名单面板
        self.panels["quit_list"] = QuitPanel(self.content_frame, self.data_service)

        # 分团沙盘面板
        self.panels["sandbox"] = SandboxPanel(self.content_frame, self.data_service)
        # 设置应用分团的回调（直接更新表格单元格，避免全局刷新）
        self.panels["sandbox"].on_apply_groups_callback = self._on_apply_groups_from_sandbox
        # 沙盘配置内部自动保存后，同步写入整体存档
        self.panels["sandbox"].auto_save_callback = self._auto_save

    def _setup_panel_connections(self):
        """设置各面板之间的连接回调"""
        # 将沙盘面板引用设置到Excel服务（用于导入时创建配置）
        self.excel_service.set_sandbox_panel(self.panels["sandbox"])

        # 设置沙盘面板的请假同步回调（沙盘请假分区→联赛面板更新考勤状态）
        self.panels["sandbox"].on_leave_sync_callback = self._on_leave_sync_from_sandbox

        # 设置联赛面板的请假同步回调（联赛面板考勤→沙盘请假分区）
        self.panels["data"].on_leave_sync_callback = self._on_leave_sync_from_data

    def _on_leave_sync_from_sandbox(self, leave_updates: list):
        """
        处理从沙盘请假分区同步来的请假请求
        leave_updates: [(player_name, match_name), ...]

        当用户在沙盘的请假分区放置人员并应用分团时：
        1. 刷新联赛数据面板中对应场次列的考勤状态显示
        """
        # 刷新联赛数据面板（只更新考勤状态，不触发全局刷新）
        if "data" in self.panels and hasattr(self.panels["data"], "refresh"):
            self.panels["data"].refresh()

    def _on_leave_sync_from_data(self, leave_updates: list):
        """
        处理从联赛数据面板同步来的请假请求
        leave_updates: [(player_name, match_name), ...]

        当用户在联赛数据面板将某人某场标记为请假时：
        1. 将该玩家移动到沙盘对应场次配置的请假分区
        """
        sandbox = self.panels.get("sandbox")
        if not sandbox:
            return

        for player_name, match_name in leave_updates:
            try:
                sandbox._sync_leave_status_to_sandbox(player_name, match_name)
            except Exception as e:
                logger.warning(f"同步请假状态到沙盘失败: 玩家={player_name}, 场次={match_name}, 错误={e}")

    def _on_nav_click(self, page_id: str):
        """导航点击"""
        self._select_nav_item(page_id)
        self._show_page(page_id)
    
    def _select_nav_item(self, page_id: str):
        """选中导航项"""
        for pid, btn in self.nav_buttons.items():
            if pid == page_id:
                # 选中状态：金色背景 + 白色文字，更明显
                btn.configure(
                    fg_color=COLORS["gold"],        # 金色背景
                    text_color="#1a1a1a",           # 深色文字以保持可读性
                    hover_color=COLORS["gold_hover"]  # 悬停也保持金色
                )
            else:
                # 未选中状态：透明背景 + 金色文字 + 左侧边框
                btn.configure(
                    fg_color="transparent",
                    text_color=COLORS["text_secondary"],
                    hover_color=COLORS["sidebar_hover"]
                )
    
    def _show_page(self, page_id: str):
        """显示指定页面"""
        import logging
        logger = logging.getLogger(__name__)

        # 保存沙盘布局
        if self.current_page == "sandbox" and page_id != "sandbox":
            if "sandbox" in self.panels:
                try:
                    sandbox_layout = self.panels["sandbox"].save_layout()
                    self._sandbox_layout = sandbox_layout
                except Exception as e:
                    logger.warning(f"保存沙盘布局失败: {e}")

        # 隐藏所有面板
        for panel in self.panels.values():
            panel.pack_forget()

        # 显示/隐藏右侧面板
        if page_id == "sandbox":
            self.right_container.grid_forget()
        else:
            try:
                self.right_container.grid(row=0, column=1, sticky="ns", padx=(0, 0))
            except Exception as e:
                logger.warning(f"显示右侧面板失败: {e}")

        # 显示目标面板
        if page_id in self.panels:
            self.panels[page_id].pack(fill="both", expand=True)
            self.current_page = page_id

            # 沙盘面板特殊处理：先加载布局，再刷新
            if page_id == "sandbox" and hasattr(self, '_sandbox_layout') and self._sandbox_layout:
                try:
                    self.panels["sandbox"].load_layout(self._sandbox_layout)
                except Exception as e:
                    logger.warning(f"加载沙盘布局失败: {e}")

            # 刷新数据
            try:
                self.panels[page_id].refresh()
            except Exception as e:
                logger.error(f"刷新面板{page_id}失败: {e}")
                from tkinter import messagebox
                messagebox.showerror("错误", f"刷新{page_id}面板失败: {e}")
    
    def _set_status(self, text: str):
        """设置状态栏文字"""
        self.status_label.configure(text=text)
    
    def _on_import(self):
        """导入Excel"""
        file_path = filedialog.askopenfilename(
            title="选择Excel文件",
            filetypes=[("Excel文件", "*.xlsx"), ("所有文件", "*.*")],
            parent=self.root
        )
        
        if file_path:
            self._set_status("正在导入...")
            self.root.update()
            
            success, message = self.excel_service.import_excel(file_path)
            
            if success:
                self._set_status(message)
                messagebox.showinfo("导入成功", message, parent=self.root)

                # 刷新当前面板（refresh方法会自动处理场次列变化）
                if self.current_page in self.panels:
                    self.panels[self.current_page].refresh()

                # 刷新右侧面板
                self.weight_panel.refresh()
                self.group_panel.refresh()
            else:
                self._set_status("导入失败")
                messagebox.showerror("导入失败", message, parent=self.root)

    def _on_save(self):
        """存档"""
        self._set_status("正在存档...")
        self.root.update()

        # 获取沙盘布局数据
        if "sandbox" in self.panels:
            try:
                self.save_service.sandbox_layout = self.panels["sandbox"].save_layout()
                # 获取沙盘配置（多个配置）
                self.save_service.sandbox_configs = self.panels["sandbox"].get_configs_for_save()
                self.save_service.active_config_name = self.panels["sandbox"].active_config_name
            except Exception as e:
                logger.warning("获取沙盘布局失败: %s", e, exc_info=True)
                self.save_service.sandbox_layout = {}
                self.save_service.sandbox_configs = {}
                self.save_service.active_config_name = None

        # 获取列配置（联赛数据和退帮名单）
        self.save_service.column_config = {}
        for panel_id in ["data", "quit_list"]:
            if panel_id in self.panels and hasattr(self.panels[panel_id], 'table') and self.panels[panel_id].table:
                try:
                    self.save_service.column_config[panel_id] = self.panels[panel_id].table.get_column_config()
                except Exception as e:
                    logger.warning("获取列配置失败 (%s): %s", panel_id, e, exc_info=True)

        success, message = self.save_service.save()

        if success:
            self._set_status("存档成功")
            messagebox.showinfo("存档成功", f"已保存到：\n{message}", parent=self.root)
        else:
            self._set_status("存档失败")
            messagebox.showerror("存档失败", message, parent=self.root)
    
    def _on_load(self):
        """读档"""
        save_infos = self.save_service.get_all_save_info()
        
        if not save_infos:
            messagebox.showinfo("提示", "没有找到存档文件", parent=self.root)
            return
        
        # 创建选择对话框
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("选择存档")
        dialog.geometry("550x450")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(fg_color=COLORS["bg_primary"])
        
        # 对话框内容
        content = ctk.CTkFrame(dialog, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=20)
        
        ctk.CTkLabel(
            content,
            text="选择要加载的存档",
            font=get_font(16, "bold"),
            text_color=COLORS["gold"]
        ).pack(anchor="w", pady=(0, 15))
        
        # 存档列表
        list_frame = ctk.CTkScrollableFrame(
            content, 
            fg_color=COLORS["bg_card"],
            corner_radius=8
        )
        list_frame.pack(fill="both", expand=True)
        
        selected_path = [None]
        buttons = []
        
        def on_select(path, btn):
            selected_path[0] = path
            for b in buttons:
                b.configure(fg_color=COLORS["bg_hover"], text_color=COLORS["text_secondary"])
            btn.configure(fg_color=COLORS["gold_dark"], text_color=COLORS["text_primary"])
        
        for info in save_infos:
            btn = ctk.CTkButton(
                list_frame,
                text=f"📄 {info['filename']}\n    修改时间: {info['modified']}",
                anchor="w",
                fg_color=COLORS["bg_hover"],
                hover_color=COLORS["sidebar_hover"],
                text_color=COLORS["text_secondary"],
                height=get_h(50),
                corner_radius=6,
                font=get_font(11),
                command=lambda p=info['path'], b=None: None
            )
            btn.configure(command=lambda p=info['path'], b=btn: on_select(p, b))
            btn.pack(fill="x", padx=get_sp(5), pady=get_h(3))
            buttons.append(btn)
        
        def do_load():
            if selected_path[0]:
                dialog.destroy()
                
                self._set_status("正在读档...")
                self.root.update()
                
                success, message = self.save_service.load(selected_path[0])
                
                if success:
                    self._set_status(message)
                    messagebox.showinfo("读档成功", message, parent=self.root)

                    # 加载沙盘配置（优先使用配置系统）
                    if "sandbox" in self.panels and self.save_service.loaded_sandbox_configs:
                        try:
                            self.panels["sandbox"].set_configs_from_load(
                                self.save_service.loaded_sandbox_configs,
                                self.save_service.loaded_active_config_name
                            )
                            # 配置加载后，不需要再加载旧的布局
                        except Exception as e:
                            logger.warning("加载沙盘配置失败: %s", e, exc_info=True)
                    # 只有在没有配置时，才使用旧的布局方式
                    elif "sandbox" in self.panels and self.save_service.loaded_sandbox_layout:
                        try:
                            self.panels["sandbox"].load_layout(self.save_service.loaded_sandbox_layout)
                            self._sandbox_layout = self.save_service.loaded_sandbox_layout.copy()
                        except Exception as e:
                            logger.warning("加载沙盘布局失败: %s", e, exc_info=True)

                    # 加载列配置
                    for panel_id, column_config in self.save_service.loaded_column_config.items():
                        if panel_id in self.panels and hasattr(self.panels[panel_id], 'table') and self.panels[panel_id].table:
                            try:
                                self.panels[panel_id].table.apply_column_config(column_config)
                            except Exception as e:
                                logger.warning("加载列配置失败 (%s): %s", panel_id, e, exc_info=True)

                    if self.current_page in self.panels:
                        self.panels[self.current_page].refresh()
                    self.weight_panel.refresh()
                    self.group_panel.refresh()
                else:
                    self._set_status("读档失败")
                    messagebox.showerror("读档失败", message, parent=self.root)
        
        # 按钮区
        btn_frame = ctk.CTkFrame(content, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(get_h(20), 0))
        
        ctk.CTkButton(
            btn_frame,
            text="取消",
            command=dialog.destroy,
            fg_color=COLORS["btn_secondary_bg"],
            hover_color=COLORS["btn_secondary_hover"],
            text_color=COLORS["text_secondary"],
            width=get_w(100),
            height=get_h(36)
        ).pack(side="right", padx=get_sp(5))
        
        ctk.CTkButton(
            btn_frame,
            text="加载",
            command=do_load,
            fg_color=COLORS["gold"],
            hover_color=COLORS["gold_hover"],
            text_color=COLORS["text_dark"],
            width=get_w(100),
            height=get_h(36)
        ).pack(side="right", padx=get_sp(5))
    
    def _auto_save(self):
        """自动保存（不弹窗提示）"""
        # 获取沙盘布局数据
        if "sandbox" in self.panels:
            try:
                self.save_service.sandbox_layout = self.panels["sandbox"].save_layout()
                self.save_service.sandbox_configs = self.panels["sandbox"].get_configs_for_save()
                self.save_service.active_config_name = self.panels["sandbox"].active_config_name
            except Exception as e:
                logger.warning("自动保存获取沙盘布局失败: %s", e, exc_info=True)
                self.save_service.sandbox_layout = {}
                self.save_service.sandbox_configs = {}
                self.save_service.active_config_name = None
        
        # 获取列配置
        self.save_service.column_config = {}
        for panel_id in ["data", "quit_list"]:
            if panel_id in self.panels and hasattr(self.panels[panel_id], 'table') and self.panels[panel_id].table:
                try:
                    self.save_service.column_config[panel_id] = self.panels[panel_id].table.get_column_config()
                except Exception as e:
                    logger.warning("自动保存获取列配置失败 (%s): %s", panel_id, e, exc_info=True)
        
        # 执行保存
        try:
            self.save_service.save()
        except Exception as e:
            logger.warning("自动保存失败: %s", e, exc_info=True)
    
    def _on_clear(self):
        """清空数据"""
        result = messagebox.askyesno(
            "确认清空",
            "确定要清空所有数据吗？\n此操作不可恢复！\n建议先存档。",
            parent=self.root
        )
        
        if result:
            self.data_service.clear()
            self._set_status("数据已清空")
            messagebox.showinfo("完成", "数据已清空", parent=self.root)

            # 清除UI层面的列隐藏配置（hidden_columns）
            for panel_id in ["data", "quit_list"]:
                if panel_id in self.panels and hasattr(self.panels[panel_id], 'table') and self.panels[panel_id].table:
                    self.panels[panel_id].table.hidden_columns = set()

            if self.current_page in self.panels:
                self.panels[self.current_page].refresh()
            self.weight_panel.refresh()
            self.group_panel.refresh()
    
    def _load_latest_save(self):
        """加载最新存档"""
        success, message = self.save_service.load_latest()
        if success:
            self._set_status(f"已加载：{message}")

            # 加载沙盘配置（优先使用配置系统）
            if "sandbox" in self.panels and self.save_service.loaded_sandbox_configs:
                try:
                    self.panels["sandbox"].set_configs_from_load(
                        self.save_service.loaded_sandbox_configs,
                        self.save_service.loaded_active_config_name
                    )
                except Exception as e:
                    logger.warning("加载沙盘配置失败: %s", e, exc_info=True)
            # 只有在没有配置时，才使用旧的布局方式
            elif "sandbox" in self.panels and self.save_service.loaded_sandbox_layout:
                try:
                    self.panels["sandbox"].load_layout(self.save_service.loaded_sandbox_layout)
                    self._sandbox_layout = self.save_service.loaded_sandbox_layout.copy()
                except Exception as e:
                    logger.warning("加载沙盘布局失败: %s", e, exc_info=True)

            # 刷新面板显示（将存档的列配置传入，避免被表格默认值覆盖）
            if self.current_page in self.panels:
                self.panels[self.current_page].refresh(self.save_service.loaded_column_config.get(self.current_page))
            self.weight_panel.refresh()
            self.group_panel.refresh()
        else:
            self._set_status("就绪（无存档）")
    
    def _auto_import_guild_table(self):
        """自动导入桌面上的帮会总表"""
        import os
        desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
        guild_table_path = os.path.join(desktop_path, "帮会总表.xlsx")

        if os.path.exists(guild_table_path):
            self._set_status("正在自动导入帮会总表...")
            self.root.update()

            success, message = self.excel_service.import_excel(guild_table_path)

            if success:
                self._set_status("已自动导入帮会总表")

                # 刷新当前面板（refresh会自动保留列配置）
                if self.current_page in self.panels:
                    self.panels[self.current_page].refresh()
                # 刷新右侧面板
                self.weight_panel.refresh()
                self.group_panel.refresh()
            else:
                self._set_status(f"自动导入失败：{message}")
    
    def run(self):
        """运行主窗口"""
        self.root.mainloop()
