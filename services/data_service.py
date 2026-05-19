# -*- coding: utf-8 -*-
"""
数据服务模块
管理所有成员数据和场次数据，提供统一的数据访问接口
"""
from typing import Dict, List, Optional, Set, Any, Callable, Tuple
from datetime import datetime
import logging
import pandas as pd

from models.member import MemberData, MemberStatus, AttendanceStatus
from models.match import MatchData
from config import (
    DEFAULT_SECT_WEIGHTS, DEFAULT_FLAG_CARRY_TIME_RATE, AFK_THRESHOLD,
    COLUMN_KEYWORDS, DEFAULT_GROUPS, GROUP_COLORS
)
from services.data_calculations import (
    calculate_score as calculate_member_score,
    parse_join_date,
    parse_match_date,
)
from services.group_statistics import calculate_group_stats
from services.modification_service import ModificationService, ModificationRecord

logger = logging.getLogger(__name__)


class DataService:
    """
    数据服务类
    统一管理所有成员和场次数据
    """
    
    def __init__(self):
        # 成员数据 {玩家名称: MemberData}
        self._members: Dict[str, MemberData] = {}
        
        # 场次数据 {场次名称: MatchData}
        self._matches: Dict[str, MatchData] = {}

        # 加载状态标志（防止加载时回调触发重复应用列配置）
        self._is_loading = False
        
        # 场次顺序（用于显示）
        self._match_order: List[str] = []
        
        # 手动标记的最新场次（优先级高于时间判断）
        self._latest_match_override: Optional[str] = None
        
        # 不计入统计的场次集合
        self._excluded_matches: Set[str] = set()
        
        # 分团列表
        self._groups: List[str] = DEFAULT_GROUPS.copy()
        
        # 分团图标（已废弃）
        self._group_icons: Dict[str, str] = {}
        
        # 分团颜色（用于 Unicode 垂直条染色）
        self._group_colors: Dict[str, str] = {}
        
        # 权重配置
        self._sect_weights: Dict[str, Dict[str, float]] = {
            k: v.copy() for k, v in DEFAULT_SECT_WEIGHTS.items()
        }
        
        # 持旗时间转化率
        self._flag_carry_time_rate: float = DEFAULT_FLAG_CARRY_TIME_RATE
        
        # 挂机判定阈值
        self._afk_threshold: float = AFK_THRESHOLD

        # 分团统计数据缓存（用于提升性能）
        self._group_stats_cache: Optional[Dict[str, Dict[str, Any]]] = None

        # 数据变更回调函数列表
        self._on_data_changed_callbacks: List[Callable] = []
        
        # 分团统计变更回调（轻量级，不会触发全局刷新）
        self._on_group_stats_changed_callbacks: List[Callable] = []
        
        # 自动保存回调（由main_window设置）
        self._auto_save_callback: Optional[Callable] = None
        
        # 初始化修改记录服务
        self.mod_service = ModificationService(revert_callback=self._on_revert_modification)
        
        # 存储被合并的玩家（用于回退）
        self._merged_players: Dict[str, MemberData] = {}
    
    # ==================== 属性访问 ====================
    
    @property
    def members(self) -> Dict[str, MemberData]:
        """获取所有成员数据"""
        return self._members
    
    @property
    def active_members(self) -> Dict[str, MemberData]:
        """获取在帮成员"""
        return {name: m for name, m in self._members.items() if m.is_active}
    
    @property
    def quit_members(self) -> Dict[str, MemberData]:
        """获取退帮成员"""
        return {name: m for name, m in self._members.items() if m.is_quit}
    
    @property
    def matches(self) -> Dict[str, MatchData]:
        """获取所有场次数据"""
        return self._matches
    
    @property
    def match_names(self) -> List[str]:
        """获取场次名称列表（按顺序）"""
        return self._match_order.copy()
    
    @property
    def latest_match(self) -> Optional[str]:
        """获取最新场次名称（优先使用手动标记，否则取最后一场非不计入场次）"""
        # 优先使用手动标记的最新场次
        if self._latest_match_override and self._latest_match_override in self._matches:
            return self._latest_match_override
        # 否则从后往前找第一个不在不计入集合中的场次
        for match_name in reversed(self._match_order):
            if match_name not in self._excluded_matches:
                return match_name
        # 所有场次都被不计入时，回退到最后一场
        return self._match_order[-1] if self._match_order else None
    
    @property
    def latest_match_override(self) -> Optional[str]:
        """获取手动标记的最新场次"""
        return self._latest_match_override
    
    def set_latest_match_override(self, match_name: Optional[str]) -> bool:
        """设置手动标记的最新场次"""
        if match_name is not None and match_name not in self._matches:
            return False
        self._latest_match_override = match_name
        self._notify_group_stats_changed()
        self._notify_data_changed()
        return True
    
    @property
    def excluded_matches(self) -> Set[str]:
        """获取不计入统计的场次"""
        return self._excluded_matches.copy()
    
    @property
    def groups(self) -> List[str]:
        """获取分团列表"""
        return self._groups.copy()
    
    @property
    def sect_weights(self) -> Dict[str, Dict[str, float]]:
        """获取权重配置"""
        return self._sect_weights.copy()
    
    @property
    def flag_carry_time_rate(self) -> float:
        """获取持旗时间转化率"""
        return self._flag_carry_time_rate
    
    @property
    def afk_threshold(self) -> float:
        """获取挂机判定阈值"""
        return self._afk_threshold
    
    # ==================== 数据变更通知 ====================
    
    def add_data_changed_callback(self, callback: Callable):
        """添加数据变更回调"""
        if callback not in self._on_data_changed_callbacks:
            self._on_data_changed_callbacks.append(callback)
    
    def remove_data_changed_callback(self, callback: Callable):
        """移除数据变更回调"""
        if callback in self._on_data_changed_callbacks:
            self._on_data_changed_callbacks.remove(callback)
    
    def _notify_data_changed(self):
        """通知数据变更"""
        # 清除分团统计数据缓存
        self._group_stats_cache = None

        if self._is_loading:
            return

        for callback in self._on_data_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.warning("数据变更回调执行失败: %s", e, exc_info=True)
    
    def add_group_stats_changed_callback(self, callback: Callable):
        """添加分团统计变更回调（轻量级）"""
        if callback not in self._on_group_stats_changed_callbacks:
            self._on_group_stats_changed_callbacks.append(callback)
    
    def _notify_group_stats_changed(self):
        """通知分团统计变更（不会触发全局刷新）"""
        # 清除缓存
        self._group_stats_cache = None

        for callback in self._on_group_stats_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.warning("分团统计变更回调执行失败: %s", e, exc_info=True)
    
    def set_auto_save_callback(self, callback: Callable):
        """
        设置自动保存回调（由main_window调用）
        
        Args:
            callback: 无参数的回调函数，用于保存数据
        """
        self._auto_save_callback = callback
    
    # ==================== 成员管理 ====================
    
    def get_member(self, name: str) -> Optional[MemberData]:
        """获取成员数据"""
        return self._members.get(name)

    def _resolve_member_name(self, name: str) -> Optional[str]:
        """
        通过当前名或曾用名找到成员的当前名。
        先精确匹配当前名，再遍历所有成员的曾用名列表。
        返回当前名，找不到返回 None。
        """
        if name in self._members:
            return name
        for current_name, member in self._members.items():
            if name in member.old_names:
                return current_name
        return None

    def add_member(self, member: MemberData) -> bool:
        """
        添加成员
        
        Args:
            member: 成员数据
        
        Returns:
            是否添加成功
        """
        if member.name in self._members:
            return False
        
        # 记录入帮时已有的场次
        member.join_existing_matches = self._match_order.copy()
        
        # 为新成员在所有已有场次中添加"不计入"记录
        for match_name in self._match_order:
            member.set_match_record(
                match_name=match_name,
                score=0,
                attendance=AttendanceStatus.EXCLUDED
            )
        
        self._members[member.name] = member
        self._notify_data_changed()
        return True
    
    def remove_member(self, name: str, quit_time: Optional[str] = None, notify: bool = True) -> bool:
        """
        移出成员（标记为退帮）
        
        Args:
            name: 玩家名称
            quit_time: 退帮时间，默认为当前时间
            notify: 是否触发数据变更通知
        
        Returns:
            是否操作成功
        """
        if name not in self._members:
            return False
        
        member = self._members[name]
        old_quit_time = member.quit_time
        member.status = MemberStatus.QUIT
        member.quit_time = quit_time or datetime.now().strftime("%Y-%m-%d")
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_QUIT_TIME,
            old_value=old_quit_time or "",
            new_value=member.quit_time
        )
        
        if notify:
            self._notify_data_changed()
        return True
    
    def restore_member(self, name: str) -> bool:
        """
        恢复成员（从退帮恢复为在帮）
        
        Args:
            name: 玩家名称
        
        Returns:
            是否操作成功
        """
        if name not in self._members:
            return False
        
        member = self._members[name]
        old_status = member.status.value if hasattr(member.status, 'value') else str(member.status)
        member.status = MemberStatus.ACTIVE
        member.quit_time = ""
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_STATUS,
            old_value="退帮",
            new_value="在帮"
        )
        
        self._notify_data_changed()
        return True
    
    def rename_member(self, old_name: str, new_name: str, notify: bool = True) -> bool:
        """
        重命名成员

        Args:
            old_name: 旧名称
            new_name: 新名称
            notify: 是否触发全局刷新

        Returns:
            是否操作成功
        """
        if old_name not in self._members or new_name in self._members:
            return False

        member = self._members.pop(old_name)

        # 记录曾用名（最多保留10个），同时保留旧名称对应的评级
        if old_name not in member.old_names:
            member.old_names.append(old_name)
            # 限制最多10个曾用名
            if len(member.old_names) > 10:
                member.old_names = member.old_names[-10:]

        member.name = new_name
        self._members[new_name] = member

        # 更新场次数据中的玩家名称
        for match in self._matches.values():
            if old_name in match.player_scores:
                match.player_scores[new_name] = match.player_scores.pop(old_name)

        # 记录修改
        self.mod_service.record_rename(old_name, new_name)

        if notify:
            self._notify_data_changed()
        return True
    
    def get_member_old_names(self, name: str) -> List[str]:
        """获取成员曾用名列表"""
        if name in self._members:
            return self._members[name].old_names.copy()
        return []
    
    def merge_members(self, primary_name: str, secondary_name: str) -> bool:
        """
        合并两个玩家数据（将 secondary 合并到 primary）
        
        规则：
        - 玩家名称：使用 primary 的名称
        - 门派：使用 primary 的门派
        - 入帮时间：优先使用有值的，都有则用 primary
        - 评级：使用 primary 的评级
        - 所属团：使用 primary 的所属团
        - 场次数据：取两者最大值
        - 赛季平均数据：重新计算
        - secondary 的名称加入 primary 的曾用名
        - 删除 secondary 玩家
        
        Args:
            primary_name: 主玩家名称（保留）
            secondary_name: 次玩家名称（被合并后删除）
        
        Returns:
            是否操作成功
        """
        if primary_name not in self._members or secondary_name not in self._members:
            return False
        
        if primary_name == secondary_name:
            return False
        
        primary = self._members[primary_name]
        secondary = self._members[secondary_name]
        
        # 1. 入帮时间处理
        if not primary.join_time and secondary.join_time:
            primary.join_time = secondary.join_time
        # 如果都有或都没有，保持 primary 的值
        
        # 2. 将 secondary 的名称和曾用名加入 primary 的曾用名
        if secondary_name not in primary.old_names:
            primary.old_names.append(secondary_name)
        for old_name in secondary.old_names:
            if old_name not in primary.old_names:
                primary.old_names.append(old_name)
        # 限制最多10个曾用名
        if len(primary.old_names) > 10:
            primary.old_names = primary.old_names[-10:]
        
        # 3. 合并场次记录（取最大分数）
        for match_name, secondary_record in secondary.match_records.items():
            if match_name in primary.match_records:
                # 两者都有记录，取最大分数
                primary_record = primary.match_records[match_name]
                if secondary_record.score > primary_record.score:
                    primary_record.score = secondary_record.score
                    primary_record.raw_data = secondary_record.raw_data.copy()
                # 考勤状态保持 primary 的
            else:
                # 只有 secondary 有记录，直接使用
                primary.match_records[match_name] = secondary_record
        
        # 4. 更新场次数据中的玩家名称和分数
        for match_name, match in self._matches.items():
            # 如果 secondary 在场次数据中有分数
            if secondary_name in match.player_scores:
                sec_score = match.player_scores[secondary_name]
                if primary_name in match.player_scores:
                    # 两者都有，取最大值
                    if sec_score > match.player_scores[primary_name]:
                        match.player_scores[primary_name] = sec_score
                else:
                    # 只有 secondary 有，移动到 primary
                    match.player_scores[primary_name] = sec_score
                # 删除 secondary 的记录
                del match.player_scores[secondary_name]
        
        # 5. 保存 secondary 玩家到 _merged_players（用于回退）
        self._merged_players[secondary_name] = secondary
        
        # 6. 删除 secondary 玩家
        del self._members[secondary_name]
        
        # 7. 记录合并
        self.mod_service.record_merge(primary_name, secondary_name)
        
        # 8. 重新计算 primary 的赛季统计
        primary.calculate_season_stats(self._excluded_matches)
        
        self._notify_data_changed()
        return True
    
    def update_member_rating(self, name: str, rating: str, notify: bool = True) -> bool:
        """更新成员评级（notify=False时不触发全局刷新）"""
        if name not in self._members:
            return False
        
        if rating not in ["稀世", "S", "A", "B", "C", "N"]:
            rating = "N"
        
        old_rating = self._members[name].rating
        if old_rating == rating:
            return True
        
        self._members[name].rating = rating
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_RATING,
            old_value=old_rating,
            new_value=rating
        )
        
        if notify:
            self._notify_data_changed()
        return True
    
    def update_member_group(self, name: str, group: str, notify: bool = True) -> bool:
        """更新成员所属团（notify=False时不触发全局刷新）"""
        if name not in self._members:
            return False
        
        old_group = self._members[name].group
        if old_group == group:
            return True
        
        self._members[name].group = group
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_GROUP,
            old_value=old_group,
            new_value=group
        )
        
        if notify:
            self._notify_data_changed()
        # 始终通知分团统计变更（轻量级刷新）
        self._notify_group_stats_changed()
        return True
    
    def update_member_sect(self, name: str, sect: str, notify: bool = True) -> bool:
        """更新成员门派（notify=False时不触发全局刷新）"""
        if name not in self._members:
            return False
        
        old_sect = self._members[name].sect
        if old_sect == sect:
            return True
        
        self._members[name].sect = sect
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_SECT,
            old_value=old_sect,
            new_value=sect
        )
        
        if notify:
            self._notify_data_changed()
        return True
    
    def update_member_join_time(self, name: str, join_time: str, notify: bool = True) -> bool:
        """更新成员入帮时间，同时重新计算所有场次状态"""
        if name not in self._members:
            return False
        
        old_time = self._members[name].join_time
        if old_time == join_time:
            return True
        
        self._members[name].join_time = join_time
        
        # 记录修改
        self.mod_service.record_modification(
            player_name=name,
            field=ModificationRecord.TYPE_JOIN_TIME,
            old_value=old_time,
            new_value=join_time
        )
        
        # ========== 新增：重新计算该成员所有场次的状态 ==========
        self._recalculate_member_match_status(name)
        
        if notify:
            self._notify_data_changed()
        return True
    
    def _recalculate_member_match_status(self, name: str):
        """重新计算指定成员所有场次的状态（根据入帮时间）"""
        if name not in self._members:
            return
        
        member = self._members[name]
        join_date = parse_join_date(member.join_time)
        
        for match_name in member.match_records:
            record = member.match_records[match_name]

            # 跳过已参加的场次（只重新计算未参加的）
            if record.attendance == AttendanceStatus.NORMAL:
                continue

            # 如果该场次有实际记录数据，说明成员真实参与过，不受入帮时间判断影响
            if record.raw_data:
                continue

            # 解析场次日期
            match_date = parse_match_date(match_name)
            if not match_date or not join_date:
                continue
            
            # 如果入帮时间晚于场次日期，标记为不计入
            if join_date > match_date:
                record.attendance = AttendanceStatus.EXCLUDED
            # 如果入帧时间早于或等于场次日期，且原来是不计入，改为未参加
            elif record.attendance == AttendanceStatus.EXCLUDED:
                record.attendance = AttendanceStatus.ABSENT
    
    def update_member_quit_time(self, name: str, quit_time: str, notify: bool = True) -> bool:
        """更新成员退帮时间（notify=False时不触发全局刷新）"""
        if name not in self._members:
            return False
        
        self._members[name].quit_time = quit_time
        if notify:
            self._notify_data_changed()
        return True
    
    # ==================== 场次管理 ====================
    
    def add_match(self, match: MatchData) -> bool:
        """添加场次"""
        if match.name in self._matches:
            return False
        
        self._matches[match.name] = match
        if match.name not in self._match_order:
            self._match_order.append(match.name)
        
        self._notify_data_changed()
        return True
    
    def remove_match(self, name: str) -> bool:
        """删除场次"""
        if name not in self._matches:
            return False
        
        del self._matches[name]
        if name in self._match_order:
            self._match_order.remove(name)
        
        # 从所有成员中移除该场次记录
        for member in self._members.values():
            if name in member.match_records:
                del member.match_records[name]
        
        self._notify_data_changed()
        return True
    
    def set_match_excluded(self, name: str, excluded: bool):
        """设置场次是否不计入统计"""
        if name in self._matches:
            self._matches[name].is_excluded = excluded
            if excluded:
                self._excluded_matches.add(name)
                
                # 将该场次所有成员的考勤状态改为"不计入"，保存原始状态
                for member in self._members.values():
                    if name in member.match_records:
                        record = member.match_records[name]
                        # 保存原始状态（如果还没保存过）
                        if record.original_attendance is None:
                            record.original_attendance = record.attendance
                        # 未参加/请假/正常/挂机的都需要改变状态
                        if record.attendance in [AttendanceStatus.ABSENT, AttendanceStatus.LEAVE, AttendanceStatus.NORMAL, AttendanceStatus.AFK]:
                            record.attendance = AttendanceStatus.EXCLUDED
            else:
                self._excluded_matches.discard(name)
                # 恢复为原始考勤状态
                for member in self._members.values():
                    if name in member.match_records:
                        record = member.match_records[name]
                        # 恢复原始状态
                        if record.original_attendance is not None:
                            record.attendance = record.original_attendance
                            record.original_attendance = None  # 清除保存的状态
            
            # 重新计算所有成员的统计数据
            self.recalculate_all_stats()
    
    def reorder_matches(self, new_order: List[str]) -> Tuple[bool, str]:
        """
        重新排序场次

        Args:
            new_order: 新的场次顺序

        Returns:
            (是否成功, 消息)
        """
        # 验证新顺序包含所有场次
        current_set = set(self._match_order)
        new_set = set(new_order)

        if current_set != new_set:
            missing = current_set - new_set
            extra = new_set - current_set
            if missing:
                return False, f"场次顺序无效：缺少场次 {missing}"
            else:
                return False, f"场次顺序无效：包含未知场次 {extra}"

        # 更新场次顺序
        self._match_order = new_order
        self._notify_data_changed()
        return True, "场次顺序已更新"
    
    # ==================== 分团管理 ====================
    
    def add_group(self, name: str, notify: bool = True) -> bool:
        """添加分团"""
        if name in self._groups:
            return False
        self._groups.append(name)
        if notify:
            self._notify_data_changed()
        return True
    
    def remove_group(self, name: str, notify: bool = True) -> bool:
        """删除分团"""
        if name not in self._groups or name == "未分团":
            return False
        
        # 将该团成员移到未分团
        for member in self._members.values():
            if member.group == name:
                member.group = "未分团"
        
        self._groups.remove(name)
        # 删除图标和颜色映射
        if name in self._group_icons:
            del self._group_icons[name]
        if name in self._group_colors:
            del self._group_colors[name]
        if notify:
            self._notify_data_changed()
        return True
    
    def rename_group(self, old_name: str, new_name: str, notify: bool = True) -> bool:
        """重命名分团"""
        if old_name not in self._groups or new_name in self._groups:
            return False
        
        idx = self._groups.index(old_name)
        self._groups[idx] = new_name
        
        # 更新成员的所属团
        for member in self._members.values():
            if member.group == old_name:
                member.group = new_name
        
        # 更新图标和颜色映射
        if old_name in self._group_icons:
            self._group_icons[new_name] = self._group_icons.pop(old_name)
        if old_name in self._group_colors:
            self._group_colors[new_name] = self._group_colors.pop(old_name)
        
        if notify:
            self._notify_data_changed()
        return True
    
    def get_group_icon(self, group: str) -> str:
        """获取分团图标"""
        return self._group_icons.get(group, "")
    
    def get_group_color(self, group: str) -> str:
        """获取分团颜色（用于 Unicode 垂直条染色）"""
        # 优先使用实例中设置的颜色
        if group in self._group_colors:
            return self._group_colors[group]
        # 否则使用配置中的默认颜色
        return GROUP_COLORS.get(group, "")
    
    def set_group_color(self, group: str, color: str, notify: bool = True) -> bool:
        """设置分团颜色"""
        if group not in self._groups:
            return False
        self._group_colors[group] = color
        
        # 触发自动保存
        if self._auto_save_callback:
            try:
                self._auto_save_callback()
            except Exception as e:
                logger.warning("自动保存失败: %s", e, exc_info=True)
        
        if notify:
            self._notify_data_changed()
        return True
    
    def set_group_icon(self, group: str, icon: str, notify: bool = True) -> bool:
        """设置分团图标"""
        if group not in self._groups:
            return False
        self._group_icons[group] = icon
        
        # 触发自动保存
        if self._auto_save_callback:
            try:
                self._auto_save_callback()
            except Exception as e:
                logger.warning("自动保存失败: %s", e, exc_info=True)
        
        if notify:
            self._notify_data_changed()
        return True
    
    # ==================== 权重配置 ====================
    
    def set_sect_weight(self, sect: str, weight_type: str, value: float):
        """设置门派权重"""
        if sect not in self._sect_weights:
            self._sect_weights[sect] = DEFAULT_SECT_WEIGHTS.get(sect, {}).copy()
        self._sect_weights[sect][weight_type] = value
        # 重新计算得分并通知分团面板更新
        self.recalculate_scores()
    
    def set_flag_carry_time_rate(self, rate: float):
        """设置持旗时间转化率"""
        self._flag_carry_time_rate = rate
        # 重新计算得分并通知分团面板更新
        self.recalculate_scores()
    
    def set_afk_threshold(self, threshold: float):
        """设置挂机判定阈值（百分比，如0.05表示5%）"""
        self._afk_threshold = threshold
        # 重新检测所有场次的挂机状态
        for match_name in self._match_order:
            self._detect_afk(match_name)
        self._notify_data_changed()
    
    def reset_weights(self):
        """重置所有权重为默认值"""
        self._sect_weights = {k: v.copy() for k, v in DEFAULT_SECT_WEIGHTS.items()}
        self._flag_carry_time_rate = DEFAULT_FLAG_CARRY_TIME_RATE
        # 重新计算得分并通知变更
        self.recalculate_scores()
    
    # ==================== 数据计算 ====================

    def calculate_score(self, raw_data: Dict[str, Any], sect: str) -> float:
        """
        计算得分

        Args:
            raw_data: 原始数据（包含各种伤害、治疗等）
            sect: 门派

        Returns:
            计算后的得分
        """
        return calculate_member_score(
            raw_data,
            sect,
            self._sect_weights,
            self._flag_carry_time_rate,
        )
    
    def process_match_data(self, match_name: str, df: pd.DataFrame):
        """
        处理场次数据
        
        Args:
            match_name: 场次名称
            df: 原始数据DataFrame
        """
        if df is None or df.empty:
            return
        
        # 查找玩家名称列
        name_col = self._find_column(df, COLUMN_KEYWORDS["玩家名称"])
        if not name_col:
            name_col = df.columns[0] if len(df.columns) > 0 else None
        
        if not name_col:
            return
        
        # 创建或更新场次数据
        if match_name not in self._matches:
            self._matches[match_name] = MatchData(name=match_name)
            if match_name not in self._match_order:
                self._match_order.append(match_name)
        
        match = self._matches[match_name]
        match.raw_df = df
        match.player_scores.clear()
        
        # 查找状态列
        status_col = self._find_column(df, COLUMN_KEYWORDS["状态"])
        
        # 处理每个玩家的数据
        max_score = 0.0
        for _, row in df.iterrows():
            player_name = str(row[name_col]).strip()
            if not player_name or player_name == "nan":
                continue
            
            # 获取门派
            sect = ""
            if player_name in self._members:
                sect = self._members[player_name].sect
            
            # 计算得分
            raw_data = row.to_dict()
            score = self.calculate_score(raw_data, sect)
            
            match.player_scores[player_name] = score
            if score > max_score:
                max_score = score
            
            # 更新成员的场次记录（支持曾用名匹配）
            resolved_name = self._resolve_member_name(player_name)
            if resolved_name is not None:
                member = self._members[resolved_name]

                # 如果是通过曾用名匹配到的，用当前名更新 player_scores
                if resolved_name != player_name:
                    match.player_scores[resolved_name] = match.player_scores.pop(player_name, score)

                # 获取考勤状态
                attendance = AttendanceStatus.NORMAL
                if status_col and status_col in row.index:
                    status_str = str(row[status_col]).strip()
                    try:
                        attendance = AttendanceStatus(status_str)
                    except ValueError:
                        attendance = AttendanceStatus.NORMAL

                # 成员在场次表中有实际记录，不受入帮时间判断影响，保留原始考勤状态
                member.set_match_record(
                    match_name=match_name,
                    score=score,
                    attendance=attendance,
                    raw_data=raw_data
                )
        
        match.max_score = max_score
        
        # 检测挂机（得分低于最高分的5%）
        self._detect_afk(match_name)
        
        # 为不在场次数据中的在帮成员添加"未参加"记录
        self._mark_absent_members(match_name, df, name_col)
    
    def _detect_afk(self, match_name: str):
        """检测挂机玩家"""
        if match_name not in self._matches:
            return
        
        match = self._matches[match_name]
        threshold = match.max_score * self._afk_threshold
        
        for player_name, score in match.player_scores.items():
            if player_name in self._members:
                member = self._members[player_name]
                if match_name in member.match_records:
                    record = member.match_records[match_name]
                    # 只有正常状态且得分低于阈值才标记为挂机
                    if record.attendance == AttendanceStatus.NORMAL and score < threshold:
                        record.attendance = AttendanceStatus.AFK
    
    def _mark_absent_members(self, match_name: str, df: pd.DataFrame, name_col: str):
        """标记未参加的成员"""
        # 获取参加了这场比赛的玩家名称（原始名称集合）
        participated_raw = set(df[name_col].astype(str).str.strip())

        # 扩展：将曾用名也映射到当前名，形成"当前名"参加集合
        participated_current = set()
        for raw_name in participated_raw:
            resolved = self._resolve_member_name(raw_name)
            if resolved:
                participated_current.add(resolved)
            else:
                participated_current.add(raw_name)

        # 解析场次日期
        match_date = parse_match_date(match_name)

        for name, member in self._members.items():
            if member.is_quit:
                continue

            if name not in participated_current:
                # 检查是否是入帮时已有的场次
                if match_name in member.join_existing_matches:
                    attendance = AttendanceStatus.EXCLUDED
                else:
                    # 检查入帮时间是否晚于联赛日期
                    if match_date and member.join_time:
                        join_date = parse_join_date(member.join_time)
                        if join_date and join_date > match_date:
                            # 入帮时间晚于联赛日期，标记为不计入
                            attendance = AttendanceStatus.EXCLUDED
                        else:
                            attendance = AttendanceStatus.ABSENT
                    else:
                        attendance = AttendanceStatus.ABSENT
                
                # 如果还没有记录，添加记录
                if match_name not in member.match_records:
                    member.set_match_record(
                        match_name=match_name,
                        score=0,
                        attendance=attendance
                    )
    
    def recalculate_all_stats(self):
        """重新计算所有成员的统计数据"""
        for member in self._members.values():
            member.calculate_season_stats(self._excluded_matches)
        # 先触发轻量级回调刷新分团统计
        self._notify_group_stats_changed()
        # 再触发完整回调刷新所有面板
        self._notify_data_changed()
    
    def recalculate_scores(self):
        """重新计算所有得分（权重变更后调用）"""
        # 收集所有场次的玩家得分数据
        match_player_scores: Dict[str, Dict[str, float]] = {}  # {match_name: {player_name: score}}
        
        # 方法1：如果有 raw_df，使用它来计算得分
        for match_name, match in self._matches.items():
            if match.raw_df is not None:
                self.process_match_data(match_name, match.raw_df)
                continue
            
            # 方法2：如果没有 raw_df，从成员的 raw_data 重新计算
            match_player_scores[match_name] = {}
            for member in self._members.values():
                if match_name in member.match_records:
                    record = member.match_records[match_name]
                    raw_data = record.raw_data
                    sect = member.sect
                    # 重新计算得分
                    score = self.calculate_score(raw_data, sect)
                    match_player_scores[match_name][member.name] = score
                    record.score = score
        
        # 更新 match 中的 player_scores（如果使用方案2）
        for match_name, scores in match_player_scores.items():
            if match_name in self._matches:
                self._matches[match_name].player_scores.update(scores)
                # 更新 max_score
                if scores:
                    self._matches[match_name].max_score = max(scores.values())
        
        # 重新计算统计数据
        self.recalculate_all_stats()
    
    def _find_column(self, df: pd.DataFrame, keywords: List[str]) -> Optional[str]:
        """在DataFrame中查找匹配关键词的列"""
        for col in df.columns:
            col_str = str(col).strip()
            for keyword in keywords:
                if keyword in col_str:
                    return col
        return None
    
    # ==================== 数据获取（供面板使用） ====================
    
    def get_data_panel_rows(self,
                            sect_filter=None,
                            group_filter=None) -> List[Dict[str, Any]]:
        """
        获取联赛数据面板的行数据

        Args:
            sect_filter: 门派筛选，Set[str]（空集合或 None 表示全部）
            group_filter: 分团筛选，Set[str]（空集合或 None 表示全部）
        """
        rows = []
        for member in self.active_members.values():
            if sect_filter and member.sect not in sect_filter:
                continue
            if group_filter and member.group not in group_filter:
                continue
            rows.append(member.to_data_row(self._match_order))
        return rows
    
    def get_attendance_panel_rows(self,
                                   sect_filter=None,
                                   group_filter=None) -> List[Dict[str, Any]]:
        """获取联赛考勤面板的行数据"""
        rows = []
        for member in self.active_members.values():
            if sect_filter and member.sect not in sect_filter:
                continue
            if group_filter and member.group not in group_filter:
                continue
            rows.append(member.to_attendance_row(self._match_order))
        return rows
    
    def get_quit_panel_rows(self) -> List[Dict[str, Any]]:
        """获取退帮名单面板的行数据"""
        rows = []
        for member in self.quit_members.values():
            rows.append(member.to_quit_row(self._match_order))
        return rows
    
    def get_group_stats(self, use_cache: bool = True) -> Dict[str, Dict[str, Any]]:
        """
        获取分团统计数据

        命名规范：[维度]_[指标]
        - season_total_xxx: 赛季总计（所有成员所有场次的总和）
        - season_avg_xxx: 赛季平均（赛季总计 / 总有效场次数）
        - last_total_xxx: 最新场次总计
        - last_avg_xxx: 最新场次团队平均（最新场团队总和 / 团队总人数）

        Args:
            use_cache: 是否使用缓存（默认True）

        Returns:
            {团名: {...}}
        """
        if use_cache and self._group_stats_cache is not None:
            return self._group_stats_cache

        self._group_stats_cache = calculate_group_stats(
            self._groups,
            self.active_members.values(),
            self.latest_match,
        )
        return self._group_stats_cache
    
    # ==================== 数据更新（考勤状态） ====================
    
    def update_attendance(self, player_name: str, match_name: str, status: str, notify: bool = True) -> bool:
        """
        更新考勤状态
        
        Args:
            player_name: 玩家名称
            match_name: 场次名称
            status: 考勤状态字符串
            notify: 是否触发数据变更通知（默认True）
        
        Returns:
            是否更新成功
        """
        if player_name not in self._members:
            return False
        
        try:
            attendance = AttendanceStatus(status)
        except ValueError:
            return False
        
        self._members[player_name].update_match_attendance(match_name, attendance)
        self._members[player_name].calculate_season_stats(self._excluded_matches)
        if notify:
            # 触发轻量级回调（刷新分团统计和平均数据）
            self._notify_group_stats_changed()
        return True
    
    # ==================== 数据导入导出状态 ====================
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "members": {name: m.to_dict() for name, m in self._members.items()},
            "matches": {name: m.to_dict() for name, m in self._matches.items()},
            "match_order": self._match_order,
            "latest_match_override": self._latest_match_override,
            "excluded_matches": list(self._excluded_matches),
            "groups": self._groups,
            "group_icons": self._group_icons,
            "group_colors": self._group_colors,
            "sect_weights": self._sect_weights,
            "flag_carry_time_rate": self._flag_carry_time_rate,
            "afk_threshold": self._afk_threshold
        }
    
    def from_dict(self, data: Dict[str, Any]):
        """从字典加载数据"""
        self._members.clear()
        self._matches.clear()
        
        # 加载成员
        for name, member_data in data.get("members", {}).items():
            self._members[name] = MemberData.from_dict(member_data)
        
        # 加载场次
        for name, match_data in data.get("matches", {}).items():
            self._matches[name] = MatchData.from_dict(match_data)
        
        # 加载其他配置
        self._match_order = data.get("match_order", [])
        self._latest_match_override = data.get("latest_match_override", None)
        self._excluded_matches = set(data.get("excluded_matches", []))
        self._groups = data.get("groups", DEFAULT_GROUPS.copy())
        self._group_icons = data.get("group_icons", {})
        self._group_colors = data.get("group_colors", {})
        self._sect_weights = data.get("sect_weights", {k: v.copy() for k, v in DEFAULT_SECT_WEIGHTS.items()})
        self._flag_carry_time_rate = data.get("flag_carry_time_rate", DEFAULT_FLAG_CARRY_TIME_RATE)
        self._afk_threshold = data.get("afk_threshold", AFK_THRESHOLD)
        
        self._notify_data_changed()
    
    def clear_data(self):
        """清空数据但保留配置（权重系数、分团管理等）"""
        self._members.clear()
        self._matches.clear()
        self._match_order.clear()
        self._excluded_matches.clear()
        self._notify_data_changed()
    
    def save_import_state(self) -> Dict[str, Any]:
        """
        保存导入前需要保留的状态（必须在clear_data之前调用）

        Returns:
            保存的状态字典
        """
        # 保存成员评级和分团（手动改动的不应被Excel覆盖）
        saved_ratings = {name: m.rating for name, m in self._members.items()}
        saved_groups = {name: m.group for name, m in self._members.items()}

        # 保存成员的场次记录（手动修改的考勤状态）
        saved_match_records = {}
        for member_name, member in self._members.items():
            saved_match_records[member_name] = {
                match_name: record.to_dict()
                for match_name, record in member.match_records.items()
            }

        # 保存场次不计入状态
        saved_excluded_matches = self._excluded_matches.copy()

        # 保存曾用名对应的评级（用于改名后恢复评级）
        # 格式：{名称: 评级}，包括当前名称和所有曾用名
        saved_name_ratings = {}
        for name, member in self._members.items():
            # 保存当前名称的评级
            saved_name_ratings[name] = member.rating
            # 保存所有曾用名的评级
            for old_name in member.old_names:
                saved_name_ratings[old_name] = member.rating

        return {
            "ratings": saved_ratings,
            "groups": saved_groups,
            "match_records": saved_match_records,
            "excluded_matches": saved_excluded_matches,
            "name_ratings": saved_name_ratings
        }

    def restore_import_state(self, saved_state: Dict[str, Any]):
        """
        恢复导入前的状态

        Args:
            saved_state: 保存的状态字典
        """
        saved_ratings = saved_state.get("ratings", {})
        saved_groups = saved_state.get("groups", {})
        saved_match_records = saved_state.get("match_records", {})
        saved_excluded_matches = saved_state.get("excluded_matches", set())
        saved_name_ratings = saved_state.get("name_ratings", {})

        # 恢复场次不计入状态（set集合）
        self._excluded_matches = saved_excluded_matches.copy()

        # 恢复 MatchData 上的 is_excluded 标志（UI显示和统计依赖此标志）
        for match_name, match in self._matches.items():
            match.is_excluded = match_name in saved_excluded_matches

        # 恢复成员评级和分团（手动改动优先于Excel中的值）
        for member_name, rating in saved_ratings.items():
            if member_name in self._members:
                self._members[member_name].rating = rating

        # 恢复曾用名对应的评级（改名后恢复评级，例如玩家改回曾用名时）
        # 曾用名的评级优先级更高，用于处理玩家改名后改回来的情况
        for member_name, member in self._members.items():
            # 检查当前名称是否在保存的名称评级中（玩家改回之前的名字）
            if member_name in saved_name_ratings:
                member.rating = saved_name_ratings[member_name]
            # 检查曾用名列表中是否有保存的评级
            elif member.old_names:
                for old_name in member.old_names:
                    if old_name in saved_name_ratings:
                        # 找到曾用名对应的评级，恢复它
                        member.rating = saved_name_ratings[old_name]
                        break

        for member_name, group in saved_groups.items():
            if member_name in self._members:
                self._members[member_name].group = group

        # 恢复成员的场次记录（手动修改的考勤状态）
        for member_name, member in self._members.items():
            if member_name not in saved_match_records:
                continue
            
            saved_member_records = saved_match_records[member_name]
            for match_name, saved_record in saved_member_records.items():
                if match_name not in member.match_records:
                    # 新场次，不需要恢复
                    continue
                
                current_record = member.match_records[match_name]
                saved_attendance = saved_record.get("attendance")
                current_attendance = current_record.attendance.value if current_record.attendance else None
                
                # 如果保存的状态与当前状态不同，说明被手动修改过，恢复它
                if saved_attendance != current_attendance:
                    # 特殊情况：保存的状态为"不计入"，但当前记录有实际参战数据，
                    # 且该场次并非整场被标记为不计入——说明这是时间自动判断产生的
                    # 错误状态（如入帮时间晚于场次日期但成员实际有记录），不应恢复
                    if (saved_attendance == AttendanceStatus.EXCLUDED.value
                            and current_record.raw_data
                            and match_name not in saved_excluded_matches):
                        pass
                    else:
                        current_record.attendance = AttendanceStatus(saved_attendance)

                # 恢复 original_attendance（不计入场次取消时需要依赖此字段还原考勤）
                saved_original = saved_record.get("original_attendance")
                if saved_original:
                    try:
                        current_record.original_attendance = AttendanceStatus(saved_original)
                    except ValueError:
                        current_record.original_attendance = None
                else:
                    current_record.original_attendance = None

                # 恢复原始数据（如果有）
                if saved_record.get("raw_data"):
                    current_record.raw_data = saved_record["raw_data"]
        
        # 重新计算所有成员的统计数据
        self.recalculate_all_stats()
    
    def clear(self):
        """清空所有数据（包括配置）"""
        self._members.clear()
        self._matches.clear()
        self._match_order.clear()
        self._excluded_matches.clear()
        self._groups = DEFAULT_GROUPS.copy()
        self._group_icons.clear()
        self._group_colors.clear()
        self._sect_weights = {k: v.copy() for k, v in DEFAULT_SECT_WEIGHTS.items()}
        self._flag_carry_time_rate = DEFAULT_FLAG_CARRY_TIME_RATE
        self._afk_threshold = AFK_THRESHOLD
        self._notify_data_changed()
    
    def _on_revert_modification(self, record) -> bool:
        """处理修改回退"""
        import logging
        logger = logging.getLogger(__name__)

        field = record.field
        player_name = record.player_name
        old_value = record.old_value
        new_value = record.new_value

        logger.info(f"开始回退修改: 玩家={player_name}, 字段={field}, 旧值={old_value}, 新值={new_value}")

        if field == ModificationRecord.TYPE_SECT:
            # 回退门派修改
            if player_name in self._members:
                self._members[player_name].sect = old_value
                self._members[player_name].calculate_season_stats(self._excluded_matches)
                self._notify_data_changed()
                logger.info(f"成功回退门派修改: {player_name}的门派已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退门派修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_RATING:
            # 回退评级修改
            if player_name in self._members:
                self._members[player_name].rating = old_value
                self._notify_data_changed()
                logger.info(f"成功回退评级修改: {player_name}的评级已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退评级修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_GROUP:
            # 回退所属团修改
            if player_name in self._members:
                self._members[player_name].group = old_value
                self._notify_data_changed()
                logger.info(f"成功回退所属团修改: {player_name}的所属团已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退所属团修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_JOIN_TIME:
            # 回退入帮时间修改
            if player_name in self._members:
                self._members[player_name].join_time = old_value
                self._notify_data_changed()
                logger.info(f"成功回退入帮时间修改: {player_name}的入帮时间已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退入帮时间修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_QUIT_TIME:
            # 回退退帮时间修改
            if player_name in self._members:
                self._members[player_name].quit_time = old_value
                if old_value:
                    self._members[player_name].status = MemberStatus.QUIT
                else:
                    self._members[player_name].status = MemberStatus.ACTIVE
                self._notify_data_changed()
                logger.info(f"成功回退退帮时间修改: {player_name}的退帮时间已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退退帮时间修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_STATUS:
            # 回退成员状态修改
            if player_name in self._members:
                self._members[player_name].status = MemberStatus(old_value)
                self._notify_data_changed()
                logger.info(f"成功回退成员状态修改: {player_name}的状态已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退成员状态修改失败: 玩家{player_name}不存在")

        elif field == ModificationRecord.TYPE_RENAME:
            # 回退重命名
            found_old = old_value in self._members
            found_new = new_value in self._members

            if found_old and found_new:
                # 两个记录都存在：合并到旧名称，删除新名称
                if new_value in self._members[old_value].old_names:
                    self._members[old_value].old_names.remove(new_value)
                del self._members[new_value]
                self._notify_data_changed()
                logger.info(f"成功回退重命名: 已从{new_value}恢复为{old_value}")
                return True
            elif found_old and not found_new:
                # 只有旧名称存在：清理曾用名列表
                if new_value in self._members[old_value].old_names:
                    self._members[old_value].old_names.remove(new_value)
                self._notify_data_changed()
                logger.info(f"成功回退重命名: 已清理{old_value}的曾用名列表中的{new_value}")
                return True
            elif not found_old and found_new:
                # 只有新名称存在：正常重命名回退
                member = self._members.pop(new_value)
                member.name = old_value
                self._members[old_value] = member
                self._notify_data_changed()
                logger.info(f"成功回退重命名: 已将{new_value}改回{old_value}")
                return True
            else:
                logger.warning(f"回退重命名失败: 玩家{old_value}和{new_value}都不存在")
                return False

        elif field == ModificationRecord.TYPE_MERGE:
            # 回退合并：将 secondary_name 恢复
            secondary_name = old_value  # old_value 存储的是被合并的玩家名称
            primary_name = new_value    # new_value 存储的是主玩家名称

            if secondary_name in self._merged_players:
                restored_member = self._merged_players.pop(secondary_name)
                self._members[secondary_name] = restored_member
                # 移除 primary 玩家的曾用名中的 secondary_name
                if primary_name in self._members:
                    if secondary_name in self._members[primary_name].old_names:
                        self._members[primary_name].old_names.remove(secondary_name)
                    self._members[primary_name].calculate_season_stats(self._excluded_matches)
                restored_member.calculate_season_stats(self._excluded_matches)
                self._notify_data_changed()
                logger.info(f"成功回退合并: 已将{secondary_name}从{primary_name}中分离")
                return True
            else:
                logger.warning(f"回退合并失败: 被合并的玩家{secondary_name}不在记录中")

        elif field == ModificationRecord.TYPE_MATCH_ATTENDANCE:
            # 回退场次状态修改
            match_name = record.extra_info
            if player_name in self._members and match_name in self._members[player_name].match_records:
                self._members[player_name].match_records[match_name].attendance = AttendanceStatus(old_value)
                self._members[player_name].calculate_season_stats(self._excluded_matches)
                self._notify_data_changed()
                logger.info(f"成功回退场次状态修改: {player_name}在{match_name}的状态已恢复为{old_value}")
                return True
            else:
                logger.warning(f"回退场次状态修改失败: 玩家{player_name}或场次{match_name}不存在")

        else:
            logger.warning(f"回退失败: 未知的字段类型 {field}")

        return False
