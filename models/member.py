# -*- coding: utf-8 -*-
"""
成员数据模型
统一管理所有成员的数据，支持多面板共享
"""
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
from datetime import datetime


class MemberStatus(Enum):
    """成员状态枚举"""
    ACTIVE = "在帮"      # 在帮
    QUIT = "退帮"        # 退帮


class AttendanceStatus(Enum):
    """考勤状态枚举"""
    NORMAL = "正常"      # 正常参加
    AFK = "挂机"         # 挂机（低分）
    LEAVE = "请假"       # 请假
    ABSENT = "未参加"    # 未参加
    EXCLUDED = "不计入"  # 不计入统计


@dataclass
class MatchRecord:
    """单场比赛记录"""
    match_name: str                           # 场次名称
    score: float = 0.0                        # 计算后的得分
    attendance: AttendanceStatus = AttendanceStatus.NORMAL  # 考勤状态
    original_attendance: Optional[AttendanceStatus] = None  # 原始考勤状态（用于恢复）
    raw_data: Dict[str, Any] = field(default_factory=dict)  # 原始数据（伤害、治疗等）
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "match_name": self.match_name,
            "score": self.score,
            "attendance": self.attendance.value,
            "original_attendance": self.original_attendance.value if self.original_attendance else None,
            "raw_data": self.raw_data
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MatchRecord':
        """从字典创建"""
        attendance_str = data.get("attendance", "正常")
        try:
            attendance = AttendanceStatus(attendance_str)
        except ValueError:
            attendance = AttendanceStatus.NORMAL
        
        # 加载原始考勤状态
        original_attendance = None
        original_str = data.get("original_attendance")
        if original_str:
            try:
                original_attendance = AttendanceStatus(original_str)
            except ValueError:
                pass
        
        return cls(
            match_name=data.get("match_name", ""),
            score=float(data.get("score", 0)),
            attendance=attendance,
            original_attendance=original_attendance,
            raw_data=data.get("raw_data", {})
        )


def _safe_round_float(value: float, decimals: int = 0) -> str:
    """
    安全地将浮点数转换为字符串，处理 NaN 和 None 值

    Args:
        value: 要转换的浮点数
        decimals: 保留的小数位数

    Returns:
        格式化后的字符串，如果是无效值则返回 "0"
    """
    if value is None:
        return "0"

    # 检查是否是 NaN（使用 math.isnan 它能安全处理 float("nan") 和 numpy.nan）
    try:
        if math.isnan(value):
            return "0"
    except (TypeError, ValueError):
        # 如果 value 不能被 isnan 检查（如字符串），尝试转为 float
        try:
            value = float(value)
        except (ValueError, TypeError):
            return "0"

    # 正常处理数值
    if decimals == 0:
        return str(int(round(value)))
    else:
        return f"{round(value, decimals):.{decimals}f}"


@dataclass
class MemberData:
    """
    成员数据模型
    统一存储所有成员信息，供各面板共享使用
    """
    # 基本信息
    name: str                                  # 玩家名称
    sect: str = ""                             # 所属门派
    join_time: str = ""                        # 入帮时间
    quit_time: str = ""                        # 退帮时间（仅退帮成员有）
    rating: str = "N"                          # 评级（S/A/B/C/N）
    group: str = "未分团"                       # 所属团
    status: MemberStatus = MemberStatus.ACTIVE  # 成员状态
    
    # 联赛数据
    match_records: Dict[str, MatchRecord] = field(default_factory=dict)  # 场次记录 {场次名: MatchRecord}
    
    # 统计数据（计算得出）
    season_avg_score: float = 0.0              # 平均数据
    season_avg_attendance: float = 0.0         # 平均考勤（百分比，0-100）
    season_avg_kills: float = 0.0               # 场均击败
    season_avg_damage: float = 0.0             # 场均伤害（对玩家+对建筑）
    season_avg_healing: float = 0.0             # 场均治疗
    
    # 额外信息
    old_names: List[str] = field(default_factory=list)  # 曾用名列表
    join_existing_matches: List[str] = field(default_factory=list)  # 入帮时已有的场次列表
    
    def __post_init__(self):
        """初始化后处理"""
        # 确保评级有效
        if self.rating not in ["稀世", "S", "A", "B", "C", "N"]:
            self.rating = "N"
    
    @property
    def is_active(self) -> bool:
        """是否在帮"""
        return self.status == MemberStatus.ACTIVE
    
    @property
    def is_quit(self) -> bool:
        """是否已退帮"""
        return self.status == MemberStatus.QUIT
    
    def get_match_score(self, match_name: str) -> float:
        """获取指定场次的得分"""
        if match_name in self.match_records:
            return self.match_records[match_name].score
        return 0.0
    
    def get_match_attendance(self, match_name: str) -> AttendanceStatus:
        """获取指定场次的考勤状态"""
        if match_name in self.match_records:
            return self.match_records[match_name].attendance
        return AttendanceStatus.ABSENT
    
    def set_match_record(self, match_name: str, score: float, 
                         attendance: AttendanceStatus = AttendanceStatus.NORMAL,
                         raw_data: Optional[Dict[str, Any]] = None):
        """设置场次记录"""
        self.match_records[match_name] = MatchRecord(
            match_name=match_name,
            score=score,
            attendance=attendance,
            raw_data=raw_data or {}
        )
    
    def update_match_attendance(self, match_name: str, attendance: AttendanceStatus):
        """更新场次考勤状态"""
        if match_name in self.match_records:
            self.match_records[match_name].attendance = attendance
        else:
            self.match_records[match_name] = MatchRecord(
                match_name=match_name,
                score=0.0,
                attendance=attendance
            )
    
    def calculate_season_stats(self, excluded_matches: Optional[set] = None):
        """
        计算赛季统计数据
        
        Args:
            excluded_matches: 不计入统计的场次集合
        """
        excluded = excluded_matches or set()
        
        total_score = 0.0
        total_attendance = 0.0
        total_kills = 0.0          # 总击败
        total_damage = 0.0          # 总伤害（对玩家+对建筑）
        total_healing = 0.0         # 总治疗
        valid_score_count = 0
        valid_attendance_count = 0
        
        for match_name, record in self.match_records.items():
            # 跳过不计入的场次
            if match_name in excluded:
                continue
            
            # 不计入状态的场次跳过
            if record.attendance == AttendanceStatus.EXCLUDED:
                continue
            
            # 统计得分（只统计正常参加的场次）
            if record.attendance == AttendanceStatus.NORMAL:
                total_score += record.score
                valid_score_count += 1
                
                # 从 raw_data 中提取数据
                raw = record.raw_data or {}
                total_kills += float(raw.get("击败", 0) or 0)
                total_damage += float(raw.get("对玩家伤害", 0) or 0) + float(raw.get("对建筑伤害", 0) or 0)
                total_healing += float(raw.get("治疗量", 0) or 0)
            
            # 统计考勤
            if record.attendance in [AttendanceStatus.NORMAL, AttendanceStatus.LEAVE]:
                total_attendance += 1.0  # 正常和请假计为1
            elif record.attendance in [AttendanceStatus.AFK, AttendanceStatus.ABSENT]:
                pass  # 挂机和未参加计为0
            
            # 只要不是不计入，就算有效场次
            if record.attendance != AttendanceStatus.EXCLUDED:
                valid_attendance_count += 1
        
        # 计算平均值
        self.season_avg_score = total_score / valid_score_count if valid_score_count > 0 else 0.0
        self.season_avg_attendance = (total_attendance / valid_attendance_count * 100) if valid_attendance_count > 0 else 0.0
        self.season_avg_kills = total_kills / valid_score_count if valid_score_count > 0 else 0.0
        self.season_avg_damage = total_damage / valid_score_count if valid_score_count > 0 else 0.0
        self.season_avg_healing = total_healing / valid_score_count if valid_score_count > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "name": self.name,
            "sect": self.sect,
            "join_time": self.join_time,
            "quit_time": self.quit_time,
            "rating": self.rating,
            "group": self.group,
            "status": self.status.value,
            "match_records": {k: v.to_dict() for k, v in self.match_records.items()},
            "season_avg_score": self.season_avg_score,
            "season_avg_attendance": self.season_avg_attendance,
            "season_avg_kills": self.season_avg_kills,
            "season_avg_damage": self.season_avg_damage,
            "season_avg_healing": self.season_avg_healing,
            "old_names": self.old_names,
            "join_existing_matches": self.join_existing_matches
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemberData':
        """从字典创建（用于读档）"""
        status_str = data.get("status", "在帮")
        try:
            status = MemberStatus(status_str)
        except ValueError:
            status = MemberStatus.ACTIVE
        
        member = cls(
            name=data.get("name", ""),
            sect=data.get("sect", ""),
            join_time=data.get("join_time", ""),
            quit_time=data.get("quit_time", ""),
            rating=data.get("rating", "N"),
            group=data.get("group", "未分团"),
            status=status,
            season_avg_score=float(data.get("season_avg_score", 0)),
            season_avg_attendance=float(data.get("season_avg_attendance", 0)),
            season_avg_kills=float(data.get("season_avg_kills", 0)),
            season_avg_damage=float(data.get("season_avg_damage", 0)),
            season_avg_healing=float(data.get("season_avg_healing", 0)),
            old_names=data.get("old_names", []),
            join_existing_matches=data.get("join_existing_matches", [])
        )
    
        # 加载场次记录
        match_records_data = data.get("match_records", {})
        for match_name, record_data in match_records_data.items():
            member.match_records[match_name] = MatchRecord.from_dict(record_data)
        
        return member
    
    def to_data_row(self, match_names: List[str]) -> Dict[str, Any]:
        """
        转换为联赛数据面板行数据
        
        Args:
            match_names: 场次名称列表（按顺序）
        
        Returns:
            包含所有字段的字典
        """
        row = {
            "玩家名称": self.name,
            "门派": self.sect,
            "入帮时间": self.join_time,
            "评级": self.rating,
            "所属团": self.group,
            "平均数据": _safe_round_float(self.season_avg_score),
            "平均考勤": _safe_round_float(self.season_avg_attendance) + "%",
            "场均击败": _safe_round_float(self.season_avg_kills),
            "场均伤害": _safe_round_float(self.season_avg_damage),
            "场均治疗": _safe_round_float(self.season_avg_healing),
        }
        
        # 添加各场次得分
        for match_name in match_names:
            record = self.match_records.get(match_name)
            if record:
                # 根据考勤状态显示不同内容
                if record.attendance == AttendanceStatus.EXCLUDED:
                    row[match_name] = "——"  # 不计入显示长横杠
                elif record.attendance == AttendanceStatus.ABSENT:
                    row[match_name] = "未参加"  # 未参加显示文字
                elif record.attendance == AttendanceStatus.LEAVE:
                    row[match_name] = "请假"  # 请假显示文字
                else:
                    row[match_name] = _safe_round_float(record.score)
                row[f"{match_name}_status"] = record.attendance.value
            else:
                row[match_name] = "未参加"
                row[f"{match_name}_status"] = AttendanceStatus.ABSENT.value
        
        return row
    
    def to_attendance_row(self, match_names: List[str]) -> Dict[str, Any]:
        """
        转换为联赛考勤面板行数据
        
        Args:
            match_names: 场次名称列表（按顺序）
        
        Returns:
            包含所有字段的字典
        """
        row = {
            "玩家名称": self.name,
            "门派": self.sect,
            "入帮时间": self.join_time,
            "评级": self.rating,
            "所属团": self.group,
            "平均考勤": f"{int(round(self.season_avg_attendance))}%",
        }
        
        # 添加各场次考勤状态
        for match_name in match_names:
            record = self.match_records.get(match_name)
            if record:
                row[match_name] = record.attendance.value
            else:
                row[match_name] = AttendanceStatus.ABSENT.value
        
        return row
    
    def to_quit_row(self, match_names: List[str]) -> Dict[str, Any]:
        """
        转换为退帮名单面板行数据
        
        Args:
            match_names: 场次名称列表（按顺序）
        
        Returns:
            包含所有字段的字典
        """
        row = {
            "玩家名称": self.name,
            "门派": self.sect,
            "入帮时间": self.join_time,
            "退帮时间": self.quit_time,
            "评级": self.rating,
            "所属团": self.group,
            "平均数据": _safe_round_float(self.season_avg_score),
            "平均考勤": _safe_round_float(self.season_avg_attendance) + "%",
        }
        
        # 添加各场次得分
        for match_name in match_names:
            record = self.match_records.get(match_name)
            if record:
                row[match_name] = _safe_round_float(record.score)
            else:
                row[match_name] = 0
        
        return row
