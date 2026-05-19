# -*- coding: utf-8 -*-
"""
通用工具函数
"""
from typing import Any, Optional
import pandas as pd
from datetime import datetime


def format_number(value: Any, default: str = "0") -> str:
    """
    格式化数值为字符串
    
    Args:
        value: 要格式化的值
        default: 默认值
    
    Returns:
        格式化后的字符串
    """
    if pd.isna(value) or value == "" or value is None:
        return default
    
    try:
        num = float(str(value).replace(",", "").replace(" ", ""))
        if num == 0:
            return default
        return f"{int(round(num)):,}"
    except (ValueError, TypeError):
        return default


def format_percent(value: Any, default: str = "0%") -> str:
    """
    格式化百分比
    
    Args:
        value: 要格式化的值（0-100）
        default: 默认值
    
    Returns:
        格式化后的字符串
    """
    if pd.isna(value) or value == "" or value is None:
        return default
    
    try:
        num = float(str(value).replace("%", "").replace(",", "").replace(" ", ""))
        return f"{int(round(num))}%"
    except (ValueError, TypeError):
        return default


def format_date(value: Any, default: str = "") -> str:
    """
    格式化日期（只保留年月日）
    
    Args:
        value: 日期值
        default: 默认值
    
    Returns:
        格式化后的日期字符串 (YYYY-MM-DD)
    """
    if pd.isna(value) or value == "" or value is None:
        return default
    
    try:
        if isinstance(value, pd.Timestamp):
            return value.strftime("%Y-%m-%d")
        elif isinstance(value, datetime):
            return value.strftime("%Y-%m-%d")
        else:
            text = str(value).strip()
            # 如果包含时间，只取日期部分
            if " " in text:
                return text.split(" ")[0]
            return text
    except (ValueError, TypeError, AttributeError):
        return default


def parse_match_name(name: str) -> dict:
    """
    解析场次名称
    
    Args:
        name: 场次名称（如 "1.10_剑染风禾_负"）
    
    Returns:
        解析结果字典 {date, opponent, result, display_name}
    """
    result = {
        "date": "",
        "opponent": "",
        "result": "",
        "display_name": name
    }
    
    parts = name.split("_")
    if len(parts) >= 3:
        result["date"] = parts[0]
        result["opponent"] = parts[1]
        result["result"] = parts[2]
        result["display_name"] = parts[1]
    elif len(parts) == 2:
        result["date"] = parts[0]
        result["opponent"] = parts[1]
        result["display_name"] = parts[1]
    elif len(parts) == 1:
        result["opponent"] = parts[0]
        result["display_name"] = parts[0]
    
    return result


def get_result_color(result: str) -> Optional[str]:
    """
    获取结果颜色
    
    Args:
        result: 结果字符串（胜/负）
    
    Returns:
        颜色代码
    """
    if "胜" in result:
        return "#4CAF50"  # 绿色
    elif "负" in result:
        return "#F44336"  # 红色
    return None


def truncate_text(text: str, max_length: int = 20, suffix: str = "...") -> str:
    """
    截断文本
    
    Args:
        text: 要截断的文本
        max_length: 最大长度
        suffix: 后缀
    
    Returns:
        截断后的文本
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix
