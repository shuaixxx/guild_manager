# -*- coding: utf-8 -*-
"""
配置管理模块
存储所有配置常量和默认值
黑金主题 (Black & Gold) - CustomTkinter
诛仙世界帮会联赛分析管理系统
"""
import os
import sys
import json
import re
import logging
import pandas as pd
from typing import Dict, Any

logger = logging.getLogger(__name__)

# ==================== 路径配置 ====================

def get_app_data_dir() -> str:
    """获取应用程序数据目录"""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    
    data_dir = os.path.join(base_dir, "帮会管理数据")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

APP_DATA_DIR = get_app_data_dir()
SAVES_DIR = os.path.join(APP_DATA_DIR, "saves")
CONFIG_DIR = os.path.join(APP_DATA_DIR, "config")
EXPORTS_DIR = os.path.join(APP_DATA_DIR, "exports")

# 用户设置文件路径
USER_SETTINGS_FILE = os.path.join(CONFIG_DIR, "user_settings.json")

# 创建必要的子目录
for dir_path in [SAVES_DIR, CONFIG_DIR, EXPORTS_DIR]:
    os.makedirs(dir_path, exist_ok=True)

# ==================== 窗口配置 ====================
WINDOW_TITLE = "诛仙世界 V5.1"
WINDOW_MIN_SIZE = (1400, 700)

# 窗口默认尺寸（设计稿尺寸，基于1920x1080）
# 在运行时会自动根据 BaseScale 缩放
_DESIGN_WINDOW_WIDTH = 1920
_DESIGN_WINDOW_HEIGHT = 1000

def get_window_default_size() -> str:
    """获取缩放后的窗口默认尺寸字符串"""
    return f"{get_px(_DESIGN_WINDOW_WIDTH)}x{get_px(_DESIGN_WINDOW_HEIGHT)}"

def get_window_min_size() -> tuple:
    """获取缩放后的窗口最小尺寸"""
    return (get_px(1400), get_px(700))

# 动态计算窗口尺寸（在 init_screen_scale 之后使用）
WINDOW_DEFAULT_SIZE = "1920x1000"  # 初始值，会在 main_window 中被覆盖

# ==================== CustomTkinter 主题配置 ====================
CTK_APPEARANCE_MODE = "Dark"
CTK_COLOR_THEME = "green"  # 绿色主题

# ==================== 黑金主题颜色定义 ====================
COLORS = {
    # 基础背景色 - 深黑系列
    "bg_darkest": "#0A0A0A",        # 最深背景
    "bg_dark": "#0F0F0F",            # 深色背景
    "bg_primary": "#141414",         # 主背景
    "bg_secondary": "#1A1A1A",       # 次级背景
    "bg_card": "#1E1E1E",            # 卡片背景
    "bg_hover": "#252525",           # 悬停背景
    "bg_active": "#2A2A2A",          # 激活背景
    
    # 侧边栏
    "sidebar_bg": "#0D0D0D",         # 侧边栏背景
    "sidebar_active": "#1A1A1A",     # 侧边栏活动项
    "sidebar_hover": "#1F1F1F",      # 侧边栏悬停
    
    # 金色强调色系列
    "gold": "#FFD700",               # 标准金色
    "gold_light": "#FFE55C",         # 亮金色
    "gold_dark": "#B8860B",          # 深金色
    "gold_muted": "#9A7B0A",         # 暗金色
    "gold_hover": "#FFDF40",         # 悬停金色
    "accent": "#FFD700",             # 强调色（金色）
    
    # 文字颜色
    "text_primary": "#F0F0F0",       # 主要文字（白色）
    "text_secondary": "#A0A0A0",     # 次要文字（浅灰）
    "text_muted": "#606060",         # 弱化文字
    "text_gold": "#FFD700",          # 金色文字
    "text_dark": "#141414",          # 深色文字（用于亮背景）
    
    # 功能色
    "success": "#4CAF50",            # 成功 - 绿色
    "info": "#29B6F6",              # 信息 - 蓝色
    "warning": "#FFA726",            # 警告 - 橙色
    "danger": "#EF5350",            # 危险 - 红色
    "error": "#F44336",             # 错误 - 红色
    
    # 边框
    "border": "#2A2A2A",            # 普通边框
    "border_gold": "#FFD700",        # 金色边框
    "border_light": "#3A3A3A",       # 亮边框
    "border_focus": "#FFD700",       # 聚焦边框
    
    # 表格颜色
    "table_bg": "#141414",           # 表格背景
    "table_header_bg": "#1E1E1E",    # 表头背景
    "table_header_fg": "#FFD700",    # 表头文字（金色）
    "table_row_bg": "#181818",       # 表格行背景
    "table_row_alt_bg": "#1C1C1C",   # 表格交替行背景
    "table_row_hover": "#252525",    # 表格行悬停
    "table_row_selected": "#2A2510", # 表格行选中（深金色调）
    "table_fg": "#D0D0D0",          # 表格文字
    "table_grid": "#2A2A2A",        # 表格网格线
    
    # 按钮颜色
    "btn_primary_bg": "#FFD700",     # 主按钮背景（金色）
    "btn_primary_fg": "#0A0A0A",    # 主按钮文字（黑色）
    "btn_primary_hover": "#FFDF40", # 主按钮悬停
    "btn_secondary_bg": "#2A2A2A",  # 次按钮背景
    "btn_secondary_fg": "#E0E0E0",  # 次按钮文字
    "btn_secondary_hover": "#353535",# 次按钮悬停
    "btn_outline_border": "#FFD700", # 轮廓按钮边框
    "btn_danger_bg": "#B71C1C",     # 危险按钮背景
    "btn_danger_hover": "#C62828",   # 危险按钮悬停
    
    # 输入框
    "input_bg": "#1A1A1A",          # 输入框背景
    "input_fg": "#E0E0E0",          # 输入框文字
    "input_border": "#2A2A2A",       # 输入框边框
    "input_border_focus": "#FFD700", # 输入框聚焦边框
    "input_placeholder": "#606060",  # 占位符文字
    
    # 滚动条
    "scrollbar_bg": "#141414",       # 滚动条背景
    "scrollbar_thumb": "#3A3A3A",    # 滚动条滑块
    "scrollbar_thumb_hover": "#4A4A4A", # 滚动条滑块悬停
}

# ==================== 字体配置 ====================
FONTS = {
    "title": ("Microsoft YaHei UI", 20, "bold"),           # 主标题
    "subtitle": ("Microsoft YaHei UI", 14, "bold"),       # 副标题
    "heading": ("Microsoft YaHei UI", 16, "bold"),        # 板块标题
    "body": ("Microsoft YaHei UI", 10),                   # 正文（小字）
    "body_bold": ("Microsoft YaHei UI", 10, "bold"),      # 正文粗体
    "small": ("Microsoft YaHei UI", 10),                 # 小字
    "small_bold": ("Microsoft YaHei UI", 10, "bold"),    # 小字粗体
    "button": ("Microsoft YaHei UI", 10),                 # 按钮
    "button_large": ("Microsoft YaHei UI", 12, "bold"),  # 按钮大
    "table_header": ("Microsoft YaHei UI", 10, "bold"),  # 表格表头
    "table_body": ("Microsoft YaHei UI", 10),             # 表格正文
    "table_body_large": ("Microsoft YaHei UI", 12),        # 表格正文大字
    "sidebar": ("Microsoft YaHei UI", 14),                # 侧边栏导航
    "sidebar_title": ("Microsoft YaHei UI", 16, "bold"),  # 侧边栏标题
    "icon": ("Segoe UI Emoji", 14),
    "mono": ("Consolas", 10),
}

# ==================== 门派配置（诛仙世界）====================

# 门派列表
SECTS = ["青云门", "鬼王宗", "焚香谷", "天音阁", "灵汐阁", "合欢派"]

# 门派颜色配置（用于名字染色、筛选按钮等）
SECT_COLORS: Dict[str, str] = {
    "青云门": "#4FC3F7",  # 天蓝色
    "鬼王宗": "#EF5350",  # 红色
    "焚香谷": "#FF9149",  # 橙色（介于红色和黄色之间）
    "天音阁": "#FFD54F",  # 金黄色
    "灵汐阁": "#4CAF50",  # 浅绿色（与导出按钮一致）
    "合欢派": "#BA68C8"   # 紫色
}

# 门派权重系数默认值
DEFAULT_SECT_WEIGHTS: Dict[str, Dict[str, float]] = {
    "青云门": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0},
    "鬼王宗": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0},
    "焚香谷": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0},
    "天音阁": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0},
    "灵汐阁": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0},
    "合欢派": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "kills": 1.0, "assists": 1.0}
}

# 权重字段中英文映射（用于前端显示）
WEIGHT_FIELD_DISPLAY_NAMES = {
    "p_damage": "角色伤害",
    "b_damage": "建筑伤害",
    "healing": "治疗量",
    "kills": "击败",
    "assists": "助攻"
}

# 权重字段英文键名列表（与后台数据一致）
WEIGHT_FIELDS = ["p_damage", "b_damage", "healing", "kills", "assists"]

# 门派权重配置（运行时可修改）- 包含持旗时间转化
SECT_WEIGHT_CONFIG: Dict[str, Dict[str, float]] = {
    "青云门": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0},
    "鬼王宗": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0},
    "焚香谷": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0},
    "天音阁": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0},
    "灵汐阁": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0},
    "合欢派": {"p_damage": 1.0, "b_damage": 1.0, "healing": 1.0, "flag_carry_time": 1.0, "kills": 1.0, "assists": 1.0}
}

# ==================== 评级配置 ====================

# 评级列表
RATINGS = ["稀世", "S", "A", "B", "C", "N"]

# 评级颜色配置（用于名字染色、表格显示等）
RATING_COLORS: Dict[str, str] = {
    "稀世": "#FFD700",  # 金色（最高评级）
    "S": "#FFD700",     # 金色
    "A": "#E040FB",     # 紫色
    "B": "#42A5F5",     # 蓝色
    "C": "#FF5252",     # 红色
    "N": "#9E9E9E"      # 灰色
}

# ==================== 考勤配置 ====================

# 考勤状态
ATTENDANCE_STATUS = ["正常", "挂机", "请假", "未参加", "不计入"]

# 考勤状态颜色（用于表格染色）
ATTENDANCE_COLORS: Dict[str, str] = {
    "正常": "#66BB6A",      # 绿色
    "挂机": "#FFA726",      # 橙色
    "请假": "#42A5F5",      # 蓝色
    "未参加": "#EF5350",    # 红色
    "不计入": "#78909C"     # 灰色
}

# 挂机判定阈值（低于最高分的百分比）
AFK_THRESHOLD = 0.05  # 5%

# ==================== 分团配置 ====================

# 默认分团列表
DEFAULT_GROUPS = ["未分团"]

# 团颜色配置（用于 Unicode 垂直条染色）- 5 个预设团
GROUP_COLORS = {
    "1团": "#FFD700",      # 金色
    "2团": "#4FC3F7",      # 浅蓝色
    "3团": "#81C784",      # 浅绿色
    "4团": "#FF8A65",      # 浅橙色
    "5团": "#BA68C8",      # 浅紫色
    "未分团": "#78909C"    # 灰灰色
}

# 可选颜色列表（用于分团管理面板选择）
GROUP_COLOR_OPTIONS = [
    "#FFD700",      # 金色
    "#4FC3F7",      # 浅蓝色
    "#81C784",      # 浅绿色
    "#FF8A65",      # 浅橙色
    "#BA68C8",      # 浅紫色
    "#F06292",      # 浅粉色
    "#4DB6AC",      # 青色
    "#FFD54F",      # 琥珀色
    "#90A4AE",      # 灰蓝色
    "#78909C",      # 灰灰色
    "#EF5350",      # 红色
    "#42A5F5",      # 蓝色
]

# ==================== 用户设置管理 ====================

def load_user_settings() -> Dict[str, Any]:
    """加载用户设置"""
    try:
        if os.path.exists(USER_SETTINGS_FILE):
            with open(USER_SETTINGS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning("加载用户设置失败: %s", e, exc_info=True)
    return {}

def save_user_settings(settings: Dict[str, Any]):
    """保存用户设置"""
    try:
        with open(USER_SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning("保存用户设置失败: %s", e, exc_info=True)

def get_user_setting(key: str, default=None):
    """获取用户设置"""
    settings = load_user_settings()
    return settings.get(key, default)

def set_user_setting(key: str, value: Any):
    """设置用户设置"""
    settings = load_user_settings()
    settings[key] = value
    save_user_settings(settings)

def get_user_sidebar_width() -> int:
    """获取用户保存的侧边栏宽度（1080p基准值）"""
    return get_user_setting("sidebar_width", 220)

def set_user_sidebar_width(width_1080p: int):
    """保存用户调整的侧边栏宽度（1080p基准值）"""
    set_user_setting("sidebar_width", width_1080p)

def get_user_default_col_width() -> int:
    """获取用户设置的默认列宽（1080p基准值）"""
    return get_user_setting("default_col_width", _TABLE_CONFIG_BASE["default_col_width"])

def set_user_default_col_width(width_1080p: int):
    """保存用户设置的默认列宽（1080p基准值）"""
    set_user_setting("default_col_width", width_1080p)

def get_user_table_row_height() -> int:
    """获取用户设置的行高（1080p基准值）"""
    return get_user_setting("table_row_height", _TABLE_CONFIG_BASE["row_height"])

def set_user_table_row_height(row_height_1080p: int):
    """保存用户设置的行高（1080p基准值）"""
    set_user_setting("table_row_height", row_height_1080p)

def get_user_col_widths() -> Dict[str, int]:
    """获取用户保存的列宽（1080p基准值）"""
    return get_user_setting("col_widths", {})

def set_user_col_width(col_name: str, width_1080p: int):
    """保存用户调整的列宽（1080p基准值）"""
    settings = load_user_settings()
    if "col_widths" not in settings:
        settings["col_widths"] = {}
    settings["col_widths"][col_name] = width_1080p
    save_user_settings(settings)


# ==================== 表格配置 ====================
# 基础表格配置（1080p基准值）
_TABLE_CONFIG_BASE = {
    "row_height": 32,           # 行高（适配12号字，垂直居中）
    "header_height": 36,        # 表头高度（适配12号字）
    "default_col_width": 80,     # 默认列宽
    "auto_col_width": True,      # 是否自动调整列宽
    "col_widths": {
        "序号": 40,
        "玩家名称": 100,
        "门派": 60,
        "入帮时间": 80,
        "退帮时间": 80,
        "评级": 50,
        "所属团": 60,
        "平均数据": 80,
        "平均考勤": 80,
    },
    "min_col_width": {
        "序号": 35,
        "玩家名称": 60,
        "门派": 45,
        "入帮时间": 60,
        "退帮时间": 60,
        "评级": 40,
        "所属团": 45,
        "平均数据": 60,
        "平均考勤": 60,
    },
    "max_col_width": {
        "玩家名称": 150,
        "入帮时间": 120,
        "退帮时间": 120,
    }
}

# 默认 TABLE_CONFIG（会被动态计算覆盖）
TABLE_CONFIG = _TABLE_CONFIG_BASE.copy()

def get_table_config_value(key: str, default=None):
    """
    动态获取表格配置值（已由 _update_table_config 缩放）

    Args:
        key: 配置键名
        default: 默认值

    Returns:
        缩放后的值
    """
    return TABLE_CONFIG.get(key, default)


def _update_table_config():
    """
    更新 TABLE_CONFIG（供 init_screen_scale 结束后调用）

    所有尺寸根据 BaseScale 进行缩放，确保在不同分辨率下有合适的大小。
    保存时使用基准值（1080p），加载时转换到当前分辨率。
    """
    global TABLE_CONFIG

    # 获取用户设置的行高（1080p基准）
    user_row_height = get_user_table_row_height()
    # 获取用户设置的默认列宽（1080p基准）
    user_default_col_width = get_user_default_col_width()

    # 行高应用 BaseScale 缩放（保持适当的大小）
    # 2K: row_height * 1.333 ≈ 43
    # 4K/150%: row_height * 1.333 ≈ 43（相同）
    scaled_row_height = round(user_row_height * BaseScale)

    # 表头高度应用 BaseScale 缩放
    scaled_header_height = round(_TABLE_CONFIG_BASE["header_height"] * BaseScale)

    # 默认列宽应用 BaseScale 缩放
    scaled_default_col_width = round(user_default_col_width * BaseScale)

    # 获取用户保存的列宽（1080p基准）
    user_col_widths = get_user_col_widths()

    TABLE_CONFIG = {
        "row_height": scaled_row_height,
        "header_height": scaled_header_height,
        "default_col_width": scaled_default_col_width,
        "auto_col_width": _TABLE_CONFIG_BASE["auto_col_width"],
        # 列宽应用 BaseScale 缩放
        "col_widths": {k: round(v * BaseScale) for k, v in _TABLE_CONFIG_BASE["col_widths"].items()},
        # 最小列宽应用 BaseScale 缩放
        "min_col_width": {k: round(v * BaseScale) for k, v in _TABLE_CONFIG_BASE["min_col_width"].items()},
        # 最大列宽应用 BaseScale 缩放
        "max_col_width": {k: round(v * BaseScale) for k, v in _TABLE_CONFIG_BASE["max_col_width"].items()},
    }

    # 合并用户保存的列宽（优先使用用户设置，已是1080p基准）
    for col_name, width_1080p in user_col_widths.items():
        TABLE_CONFIG["col_widths"][col_name] = round(width_1080p * BaseScale)

# ==================== 间距配置 ====================
SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
}

# ==================== 圆角配置 ====================
RADIUS = {
    "sm": 4,
    "md": 8,
    "lg": 12,
    "xl": 16,
}

# ==================== 数据列配置 ====================

# 统一原始数据映射表（用于从各种中文别名映射到标准字段名）
# 格式: 标准字段名 -> [可能的别名列表]
# 命名规范: [维度]_[指标]
# 维度: season(赛季), last(最新场)
# 指标: kills, p_damage(玩家伤害), b_damage(建筑伤害), healing, assists, d_taken, flag_carry_time, flags_captured
RAW_DATA_MAPPING = {
    "kills": ["击败", "击杀", "杀敌"],
    "p_damage": ["对玩家伤害", "玩家伤害", "角色伤害", "对角色攻击"],
    "b_damage": ["对建筑伤害", "建筑伤害"],
    "healing": ["治疗量", "治疗", "heal"],
    "flag_carry_time": ["持旗时间", "持旗", "旗帜时间", "持旗时长", "flag_time"],
    "flags_captured": ["交旗数", "交旗", "旗帜夺取", "夺旗", "captures"],
    "assists": ["助攻", "协助"],
    "d_taken": ["承受伤害", "受伤", "被攻击伤害", "dmg_taken"],
}

# 衍生指标：输出 = 玩家伤害 + 建筑伤害
DERIVED_METRICS = {
    "damage": ["p_damage", "b_damage"],  # 输出 = p_damage + b_damage
}

# 反向映射：从别名到标准字段名（运行时生成）
RAW_DATA_ALIAS_TO_STD = {}

def _build_raw_data_alias_map():
    """构建反向映射表"""
    global RAW_DATA_ALIAS_TO_STD
    RAW_DATA_ALIAS_TO_STD = {}
    for std_name, aliases in RAW_DATA_MAPPING.items():
        for alias in aliases:
            RAW_DATA_ALIAS_TO_STD[alias] = std_name

_build_raw_data_alias_map()

def get_raw_data_value(raw_data: dict, std_key: str, default=0):
    """
    从原始数据中获取标准化的值

    Args:
        raw_data: 原始数据字典
        std_key: 标准字段名 (kills, p_damage, b_damage, healing, flag_carry_time, flags_captured, assists, d_taken)
        default: 默认值

    Returns:
        解析后的数值
    """
    if std_key not in RAW_DATA_MAPPING:
        return default

    aliases = RAW_DATA_MAPPING[std_key]
    for alias in aliases:
        if alias in raw_data:
            value = raw_data[alias]
            # 持旗时间需要特殊处理
            if std_key == "flag_carry_time":
                return _parse_flag_carry_time_str(value)
            # 处理空值
            if value is None or (isinstance(value, str) and not value.strip()):
                return default
            try:
                return float(str(value).replace(",", "").replace(" ", ""))
            except (ValueError, TypeError):
                return default
    return default

def _parse_flag_carry_time_str(value) -> float:
    """解析持旗时间字符串（如 "1分30秒"）返回秒数"""
    if not value:
        return 0.0
    try:
        value = str(value)
        total_seconds = 0
        # 匹配 "X分Y秒" 格式
        min_match = re.search(r'(\d+)\s*分', value)
        sec_match = re.search(r'(\d+)\s*秒', value)
        if min_match:
            total_seconds += int(min_match.group(1)) * 60
        if sec_match:
            total_seconds += int(sec_match.group(1))
        # 如果只有数字，假设是秒
        if total_seconds == 0:
            if pd.isna(value):
                return 0.0
            return float(value.replace(",", ""))
        return float(total_seconds)
    except (ValueError, TypeError):
        return 0.0

# 数据列关键词映射（用于自动识别Excel列）
COLUMN_KEYWORDS = {
    "玩家名称": ["玩家名称", "名称", "名字", "玩家姓名", "姓名"],
    "门派": ["门派", "职业"],
    "入帮时间": ["入帮时间", "加入时间", "入会时间"],
    "退帮时间": ["退帮时间", "离开时间", "退会时间"],
    "评级": ["评级", "等级", "评分"],
    "所属团": ["所属团", "所属分团", "团", "分团"],
    "曾用名": ["曾用名", "曾用名1", "曾用名2", "曾用名3", "曾用名4", "曾用名5"],
    "角色伤害": ["对角色攻击", "对玩家伤害", "角色攻击", "玩家伤害", "角色伤害"],
    "治疗量": ["治疗量", "治疗"],
    "建筑伤害": ["对建筑伤害", "建筑伤害", "建筑"],
    "持旗时间": ["持旗时间", "持旗", "旗帜时间", "持旗时长"],
    "击败": ["击败", "击杀", "杀敌"],
    "助攻": ["助攻", "协助"],
    "承受伤害": ["承受伤害", "受伤", "被攻击伤害"],
    "状态": ["状态", "考勤", "参加", "出勤"],
}

# 持旗时间转化系数默认值（1秒=多少积分）
DEFAULT_FLAG_CARRY_TIME_RATE = 1.0

# ==================== 屏幕缩放配置 ====================
# 基础分辨率
BASE_WIDTH = 1920
BASE_HEIGHT = 1080
BASE_SCALE = 1.0  # 默认缩放比例（4K下为2.0）

# 动态缩放系数（运行时根据实际屏幕分辨率计算）
# 使用全局变量确保在模块级别可访问
BaseScale: float = BASE_SCALE  # 类型标注


def get_system_dpi() -> int:
    """
    获取 Windows 系统 DPI（每英寸点数数）

    注意：DPI 感知已在 main.py 中通过 SetProcessDpiAwareness(2) 设置，
          此函数不应再次设置，避免与已设置的 DPI 感知冲突。

    Returns:
        系统 DPI 值（100%缩放=96, 150%缩放=144, 200%缩放=192）
        如果获取失败，返回 96（默认100%缩放）
    """
    import ctypes
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        # 获取屏幕 DC
        hdc = user32.GetDC(0)
        try:
            # LOGPIXELSX = 88, LOGPIXELSY = 90
            dpi_x = gdi32.GetDeviceCaps(hdc, 88)
            # 返回水平 DPI（与垂直相同）
            return dpi_x if dpi_x > 0 else 96
        finally:
            user32.ReleaseDC(0, hdc)
    except Exception as e:
        logger.warning("获取系统 DPI 失败: %s", e)
        return 96  # 默认返回 96（DPI 100%）


def get_dpi_scale() -> float:
    """
    获取基于 Windows 系统 DPI 的缩放比例

    Returns:
        缩放比例（100%缩放=1.0, 150%缩放=1.5, 200%缩放=2.0）
    """
    dpi = get_system_dpi()
    return dpi / 96.0


def get_primary_screen_size() -> tuple:
    """
    获取主显示器的分辨率

    Returns:
        (width, height): 主屏幕的宽和高
    """
    import ctypes
    try:
        # 方法1：使用 Windows API 获取主显示器工作区
        user32 = ctypes.windll.user32
        width = user32.GetSystemMetrics(0)   # SM_CXSCREEN
        height = user32.GetSystemMetrics(1)   # SM_CYSCREEN
        return (width, height)
    except Exception:
        # 备用方案：返回默认值
        return (1920, 1080)


def init_screen_scale(screen_width: int = None, screen_height: int = None):
    """
    初始化屏幕缩放比例
    基于 1920x1080 标准分辨率

    计算策略：
    1. 计算物理分辨率相对于基准分辨率(1920x1080)的比例
    2. 同时考虑 Windows 系统 DPI 缩放
    3. 最终 BaseScale = (物理宽度 / 1920) / dpi_scale

    这样可以确保：
    - 2K/100% (2560宽, DPI=96): BaseScale ≈ 1.333
    - 4K/150% (3840宽, DPI=144): BaseScale ≈ 1.333
    - UI 元素在两种配置下显示大小一致

    Args:
        screen_width: 屏幕宽度（可选，如果不传则自动获取主屏幕）
        screen_height: 屏幕高度（可选，如果不传则自动获取主屏幕）

    Returns:
        dict: 包含检测到的分辨率和 BaseScale 的信息
    """
    global BaseScale

    # 如果未传入参数，自动获取主屏幕分辨率
    if screen_width is None or screen_height is None:
        screen_width, screen_height = get_primary_screen_size()

    # ========== 获取系统 DPI 缩放比例 ==========
    dpi_scale = get_dpi_scale()
    dpi = get_system_dpi()

    # ========== 计算 BaseScale ==========
    # BaseScale = (物理宽度 / 基准宽度) / dpi_scale
    # 这样可以让 2K/100% 和 4K/150% 有相同的 BaseScale
    raw_scale = screen_width / BASE_WIDTH

    # 修正 BaseScale：除以 DPI 缩放比例
    # 2K/100%: raw_scale=1.333, dpi_scale=1.0, BaseScale=1.333
    # 4K/150%: raw_scale=2.0, dpi_scale=1.5, BaseScale=1.333
    BaseScale = raw_scale / dpi_scale

    # ========== 鲁棒性处理 ==========
    # 确保 BaseScale 在合理范围内
    if BaseScale < 0.8 or BaseScale > 2.0:
        logger.warning("BaseScale 异常 (%s)，fallback 到 1.333", BaseScale)
        BaseScale = 1.333

    # ========== 兼容性问题修复 ==========
    # 如果 DPI 获取失败（返回96），BaseScale 可能变成原始值
    if abs(dpi - 96) < 1 and BaseScale > 1.8:
        # 可能是 4K 但 DPI 获取失败，使用备用方案
        logger.warning("DPI 可能获取失败，使用物理宽度计算 BaseScale")
        BaseScale = raw_scale
        BaseScale = max(0.8, min(BaseScale, 2.0))

    # 更新表格配置（应用缩放 + 用户保存的列宽）
    _update_table_config()

    # 返回信息字典，供启动时打印
    return {
        "screen_width": screen_width,
        "screen_height": screen_height,
        "base_scale": BaseScale,
        "scaled_window": (get_px(1280), get_px(800)),
        "table_row_height": TABLE_CONFIG["row_height"],
        "table_header_height": TABLE_CONFIG["header_height"],
        "font_compensation": _get_font_compensation(),
        "is_4k": BaseScale >= 2.0,
        "system_dpi": dpi,
        "dpi_scale": dpi_scale,
        "raw_scale": raw_scale,
    }


def get_px(design_px: int) -> int:
    """
    动态像素计算函数（正向转换）- 支持字体补偿
    
    公式：final_px = round(design_px * BaseScale * font_compensation)
    - 1080p: BaseScale=1.0, font_compensation=1.0 → 直接缩放
    - 4K: BaseScale=2.0, font_compensation=0.85 → 字体更清爽
    
    Args:
        design_px: 设计稿像素值（基于1920x1080）
    
    Returns:
        实际像素值（根据当前屏幕动态计算，使用round舍入）
    """
    # 4K环境下字体补偿系数（防止文字过大）
    font_compensation = _get_font_compensation()
    return round(design_px * BaseScale * font_compensation)


def get_line_px(design_px: int) -> int:
    """
    边框/线条专用像素计算 - 保持纤细感
    
    公式：final_px = max(1, round(design_px * 1.2))
    - 避免线条随BaseScale线性放大
    - 始终保持至少1px的细线
    
    Args:
        design_px: 设计稿像素值（基于1920x1080）
    
    Returns:
        实际像素值（保持纤细，最小1px）
    """
    # 边框线条使用较弱的缩放系数，保持纤细
    return max(1, round(design_px * 1.2))


def get_content_pad(design_px: int) -> int:
    """
    内容区内边距 - 4K专属增加20%
    
    公式：final_px = round(design_px * BaseScale * 1.2) if BaseScale >= 2.0 else get_px(design_px)
    - 4K下增加20%呼吸感
    - 其他分辨率保持正常缩放
    
    Args:
        design_px: 设计稿像素值（基于1920x1080）
    
    Returns:
        实际像素值（4K下增加20%）
    """
    if BaseScale >= 2.0:
        # 4K专属：增加20%呼吸感
        return round(design_px * BaseScale * 1.2)
    else:
        return get_px(design_px)


def _get_font_compensation() -> float:
    """
    获取字体补偿系数
    - 极高缩放 (BaseScale > 1.6): 0.85 防止文字过大
    - 高缩放 (BaseScale > 1.3): 0.92 稍微清爽
    - 其他: 1.0 保持原样
    """
    if BaseScale > 1.6:
        return 0.85
    elif BaseScale > 1.3:
        return 0.92
    return 1.0


def revert_px(actual_px: int) -> int:
    """
    逆向像素转换函数（反向转换）
    
    公式：design_px = round(actual_px / BaseScale)
    等价于：design_px = round(actual_px / (current_screen_width / 1920))
    
    用于：将高分屏的实际坐标转换回 1080p 基准值
    （例如：记忆辅助线位置，存入 config.py 确保跨设备同步）
    
    Args:
        actual_px: 实际屏幕像素值（高分屏）
    
    Returns:
        设计稿像素值（基于1920x1080，使用round舍入）
    """
    if BaseScale == 0:
        return actual_px
    return round(actual_px / BaseScale)


# 为了兼容性，保留原有的函数别名
def get_w(value: int) -> int:
    """根据屏幕缩放获取宽度值（兼容旧代码）"""
    return get_px(value)

def get_h(value: int) -> int:
    """根据屏幕缩放获取高度值（兼容旧代码）"""
    return get_px(value)

def get_sp(value: int) -> int:
    """根据屏幕缩放获取间距值（兼容旧代码）"""
    return get_px(value)

def get_font(size: int, weight: str = "normal"):
    """
    根据屏幕缩放获取字体
    size: 基础字体大小
    weight: 字体权重 ("normal" 或 "bold")
    """
    scaled_size = round(size * BaseScale)
    scaled_size = max(10, scaled_size)  # 确保最小字体为10
    
    font_name = "Microsoft YaHei"
    
    if weight == "bold":
        return (font_name, scaled_size, "bold")
    return (font_name, scaled_size)

def enable_dpi_awareness():
    """启用高DPI感知"""
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

def get_table_config(key: str, default=None):
    """获取表格配置"""
    return TABLE_CONFIG.get(key, default)


# ==================== 截图框坐标示例 ====================
# 
# 【使用说明】
# 
# 假设在 1920x1080 分辨率下，截图框的坐标是：
#   x=100, y=50, width=800, height=600
# 
# 硬编码方式（❌ 不推荐）：
#     SCREENSHOT_BOX = {"x": 100, "y": 50, "width": 800, "height": 600}
# 
# 动态方式（✅ 推荐）：
#     # 先定义 1080p 基准坐标
#     _SCREENSHOT_BOX_BASE = {"x": 100, "y": 50, "width": 800, "height": 600}
#     
#     # 在运行时转换为当前屏幕的实际坐标
#     def get_screenshot_box():
#         return {
#             "x": get_px(_SCREENSHOT_BOX_BASE["x"]),
#             "y": get_px(_SCREENSHOT_BOX_BASE["y"]),
#             "width": get_px(_SCREENSHOT_BOX_BASE["width"]),
#             "height": get_px(_SCREENSHOT_BOX_BASE["height"])
#         }
#     
#     # 场景：在高分屏调整后，需要将坐标存回基准值
#     # 假设当前 4K 屏 (3840x2160) 实际坐标是 x=200, y=100
#     # 使用 revert_px 转换回基准值: revert_px(200) = 100, revert_px(100) = 50
#     def update_screenshot_box_base(actual_x: int, actual_y: int, actual_w: int, actual_h: int):
#         _SCREENSHOT_BOX_BASE["x"] = revert_px(actual_x)
#         _SCREENSHOT_BOX_BASE["y"] = revert_px(actual_y)
#         _SCREENSHOT_BOX_BASE["width"] = revert_px(actual_w)
#         _SCREENSHOT_BOX_BASE["height"] = revert_px(actual_h)
# 
# 【缩放计算示例】
# 
# | 屏幕分辨率 | BaseScale | get_px(100) | revert_px(实际值) |
# |-----------|-----------|-------------|-------------------|
# | 1920x1080 | 1.0       | 100         | 100               |
# | 2560x1440 | 1.33      | 133         | 75                |
# | 3840x2160 | 2.0       | 200         | 50                |
