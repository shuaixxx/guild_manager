# -*- coding: utf-8 -*-
"""
场次数据模型
管理联赛场次的原始数据和计算结果
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
import pandas as pd
import re


class MatchResult(Enum):
    """场次结果枚举"""
    WIN = "胜"
    LOSE = "负"
    UNKNOWN = "未知"


@dataclass
class MatchData:
    """
    场次数据模型
    存储单场联赛的所有数据
    """
    name: str                                  # 场次名称（如 "1.10_剑染风禾_负"）
    date: str = ""                             # 日期
    opponent: str = ""                         # 对手名称
    result: MatchResult = MatchResult.UNKNOWN  # 比赛结果
    is_excluded: bool = False                  # 是否不计入统计
    
    # 原始数据（DataFrame形式）
    raw_df: Optional[pd.DataFrame] = None
    
    # 玩家得分数据 {玩家名称: 得分}
    player_scores: Dict[str, float] = field(default_factory=dict)
    
    # 最高分（用于挂机判定）
    max_score: float = 0.0
    
    def __post_init__(self):
        """初始化后处理：解析场次名称"""
        self._parse_match_name()
    
    def _parse_match_name(self):
        """解析场次名称，提取日期、对手、结果"""
        # 格式示例：1.10_剑染风禾_负
        parts = self.name.split("_")
        if len(parts) >= 3:
            self.date = parts[0]
            self.opponent = parts[1]
            result_str = parts[2]
            if "胜" in result_str:
                self.result = MatchResult.WIN
            elif "负" in result_str:
                self.result = MatchResult.LOSE
        elif len(parts) == 2:
            self.date = parts[0]
            self.opponent = parts[1]
        elif len(parts) == 1:
            self.opponent = parts[0]
    
    @property
    def display_name(self) -> str:
        """显示名称（简化格式）"""
        return self.opponent if self.opponent else self.name
    
    @property
    def result_indicator(self) -> str:
        """结果指示符"""
        if self.result == MatchResult.WIN:
            return "●"  # 绿色显示
        elif self.result == MatchResult.LOSE:
            return "●"  # 红色显示
        return ""
    
    @property
    def result_color(self) -> Optional[str]:
        """结果颜色"""
        if self.result == MatchResult.WIN:
            return "#4CAF50"  # 绿色
        elif self.result == MatchResult.LOSE:
            return "#F44336"  # 红色
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "name": self.name,
            "date": self.date,
            "opponent": self.opponent,
            "result": self.result.value,
            "is_excluded": self.is_excluded,
            "player_scores": self.player_scores,
            "max_score": self.max_score
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MatchData':
        """从字典创建"""
        result_str = data.get("result", "未知")
        try:
            result = MatchResult(result_str)
        except ValueError:
            result = MatchResult.UNKNOWN
        
        match = cls(
            name=data.get("name", ""),
            date=data.get("date", ""),
            opponent=data.get("opponent", ""),
            result=result,
            is_excluded=data.get("is_excluded", False),
            max_score=float(data.get("max_score", 0))
        )
        match.player_scores = data.get("player_scores", {})
        return match
    
    @classmethod
    def from_dataframe(cls, name: str, df: pd.DataFrame) -> 'MatchData':
        """从DataFrame创建"""
        match = cls(name=name)
        match.raw_df = df
        return match
