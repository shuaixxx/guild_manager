# -*- coding: utf-8 -*-
"""
沙盘统计、职业检查和卡片数据文本逻辑。
"""
from typing import List, Optional, Tuple

from config import COLORS
from models.member import AttendanceStatus


ROLE_SHORT_NAMES = {
    "灵汐阁D": "灵D",
    "灵汐阁": "灵",
    "天音阁": "天音",
    "天音阁N": "天N",
    "鬼王宗D": "鬼D",
    "鬼王宗T": "鬼T",
    "合欢派": "合欢",
    "焚香谷": "焚香",
}

SPECIAL_ROLES = {"灵汐阁D", "天音阁N", "鬼王宗D", "鬼王宗T"}
BASE_SECT_ROLES = {"灵汐阁", "天音阁", "合欢派", "焚香谷"}


def get_zone_players(cards: dict, zone_name: str) -> List[str]:
    """获取沙盘中某个区域的玩家名。"""
    return [name for name, card in cards.items() if card["group"] == zone_name]


def calculate_zone_season_avg(cards: dict, members: dict, zone_name: str) -> float:
    """计算区域赛季平均分。"""
    total = 0
    count = 0
    for player_name in get_zone_players(cards, zone_name):
        member = members.get(player_name)
        if member and member.season_avg_score and member.season_avg_score > 0:
            total += member.season_avg_score
            count += 1

    return total / count if count > 0 else 0


def calculate_zone_latest_avg(
    cards: dict,
    members: dict,
    zone_name: str,
    latest_match_name: Optional[str],
) -> float:
    """计算区域最新场次平均分。"""
    if not latest_match_name:
        return 0

    total = 0
    count = 0
    for player_name in get_zone_players(cards, zone_name):
        member = members.get(player_name)
        if not member:
            continue

        record = member.match_records.get(latest_match_name)
        if record and record.score is not None and record.score > 0:
            total += record.score
            count += 1

    return total / count if count > 0 else 0


def calculate_zone_attendance_avg(cards: dict, members: dict, zone_name: str) -> float:
    """计算区域赛季平均考勤。"""
    total = 0
    count = 0
    for player_name in get_zone_players(cards, zone_name):
        member = members.get(player_name)
        if (
            member
            and member.season_avg_attendance is not None
            and member.season_avg_attendance > 0
        ):
            total += member.season_avg_attendance
            count += 1

    return total / count if count > 0 else 0


def get_member_latest_score(member, latest_match_name: Optional[str]) -> float:
    """获取成员最新场次得分。"""
    if not latest_match_name:
        return 0

    record = member.match_records.get(latest_match_name)
    if record and record.score is not None:
        return record.score
    return 0


def get_member_latest_status(member, latest_match_name: Optional[str]) -> str:
    """获取成员最新场次状态。"""
    if not latest_match_name:
        return "normal"

    record = member.match_records.get(latest_match_name)
    if not record:
        return "absent"

    if record.attendance == AttendanceStatus.ABSENT:
        return "absent"
    if record.attendance == AttendanceStatus.LEAVE:
        return "leave"
    if record.attendance == AttendanceStatus.EXCLUDED:
        return "excluded"
    if record.attendance == AttendanceStatus.AFK:
        return "afk"
    return "normal"


def format_zone_stats_text(
    data_mode: str,
    season_avg: float,
    latest_avg: float,
    attendance_avg: float = 0,
) -> str:
    """格式化区域统计文本。"""
    if data_mode == "season":
        return f"赛季平均：{int(season_avg)}" if season_avg > 0 else "赛季平均：--"
    if data_mode == "attendance":
        return f"赛季考勤：{int(attendance_avg)}%" if attendance_avg > 0 else "赛季考勤：--"
    return f"最新场次：{int(latest_avg)}" if latest_avg > 0 else "最新场次：--"


def get_attendance_color(value: float) -> str:
    """根据赛季考勤返回显示颜色。"""
    if value >= 80:
        return "#90EE90"
    if value >= 60:
        return "#FFD700"
    if value >= 40:
        return "#FFA500"
    return "#FF6B6B"


def format_member_data_text(
    data_mode: str,
    member,
    latest_match_name: Optional[str],
) -> Tuple[str, str]:
    """格式化卡片数据文本和颜色。"""
    data_color = "#aabbcc"

    if not member:
        if data_mode == "season":
            return "赛季平均：0", data_color
        if data_mode == "attendance":
            return "赛季考勤：0%", data_color
        return "最新场次：0", data_color

    if data_mode == "season":
        value = member.season_avg_score if member.season_avg_score else 0
        return f"赛季平均：{int(value)}", data_color

    if data_mode == "attendance":
        value = member.season_avg_attendance if member.season_avg_attendance else 0
        return f"赛季考勤：{int(value)}%", get_attendance_color(value)

    value = get_member_latest_score(member, latest_match_name)
    status = get_member_latest_status(member, latest_match_name)

    if status == "absent":
        return "最新场次：未参加", "#FF6B6B"
    if status == "leave":
        return "最新场次：请假", "#6B9BFF"
    if status == "excluded":
        return "最新场次：——", "#888888"
    if status == "afk":
        return f"最新场次：{int(value)}(挂)", "#FFA500"
    return f"最新场次：{int(value)}", "#90EE90"


def check_missing_roles(
    cards: dict,
    members: dict,
    player_roles: dict,
    group_leaders: dict,
    required_roles: list,
    zone_name: str,
) -> List[str]:
    """检查团队缺少的职业。"""
    zone_members = get_zone_players(cards, zone_name)

    existing_roles = set()
    for name in zone_members:
        role = player_roles.get(name)
        if role:
            existing_roles.add(role)

        if group_leaders.get(zone_name) == name:
            existing_roles.add("团长")

    # 被设置了特殊职业的玩家不能再满足基础门派需求。
    for name in zone_members:
        member = members.get(name)
        if not member:
            continue

        sect = member.sect
        player_role = player_roles.get(name)
        if player_role not in SPECIAL_ROLES and sect in BASE_SECT_ROLES:
            existing_roles.add(sect)

    missing = []
    for role in required_roles:
        if role not in existing_roles:
            missing.append(ROLE_SHORT_NAMES.get(role, role))

    return missing


class SandboxStatsMixin:
    """沙盘统计标签、数据文本和职业检查相关行为。"""

    def _calc_zone_season_avg(self, zone_name: str) -> float:
        """计算区域赛季平均分（使用沙盘中的卡片分组）"""
        return calculate_zone_season_avg(
            self.cards,
            self.data_service.active_members,
            zone_name,
        )

    def _calc_zone_latest_avg(self, zone_name: str) -> float:
        """计算区域最新场次平均分（使用沙盘中的卡片分组）"""
        latest_match = self._get_latest_match()
        latest_match_name = latest_match.name if latest_match else None
        return calculate_zone_latest_avg(
            self.cards,
            self.data_service.active_members,
            zone_name,
            latest_match_name,
        )

    def _calc_zone_attendance_avg(self, zone_name: str) -> float:
        """计算区域赛季平均考勤（使用沙盘中的卡片分组）"""
        return calculate_zone_attendance_avg(
            self.cards,
            self.data_service.active_members,
            zone_name,
        )

    def _format_member_data_text(self, member) -> Tuple[str, str]:
        """格式化当前模式下的卡片数据文本。"""
        latest_match = self._get_latest_match()
        latest_match_name = latest_match.name if latest_match else None
        return format_member_data_text(self.data_mode, member, latest_match_name)

    def _toggle_data(self):
        """切换数据格显示"""
        self.hide_data = not self.hide_data
        state = "hidden" if self.hide_data else "normal"
        self.canvas.itemconfigure("data_box", state=state)
        self.canvas.itemconfigure("data_text", state=state)
        if hasattr(self, "_update_card_selection_visual"):
            for player_name in list(getattr(self, "selected", set())):
                self._update_card_selection_visual(player_name)

        if hasattr(self, "_refresh_visibility_buttons"):
            self._refresh_visibility_buttons()
        if hasattr(self, "_auto_save_config"):
            self._auto_save_config()

    def _update_data_texts(self):
        """更新所有卡片的数据文本"""
        members = self.data_service.active_members

        for name, card in self.cards.items():
            member = members.get(name)
            if not member:
                continue

            text, data_color = self._format_member_data_text(member)

            # 更新文本和颜色
            text_id = card["items"].get("d_text")
            if text_id:
                self.canvas.itemconfigure(text_id, text=text, fill=data_color)

    def _get_latest_match(self):
        """获取最新场次（优先使用手动标记，自动模式跳过不计入场次）"""
        latest_name = self.data_service.latest_match
        if not latest_name:
            return None
        return self.data_service.matches.get(latest_name)

    def _get_latest_score(self, member) -> float:
        """获取成员最新场次得分"""
        latest_match = self._get_latest_match()
        latest_match_name = latest_match.name if latest_match else None
        return get_member_latest_score(member, latest_match_name)

    def _get_latest_status(self, member) -> str:
        """获取成员最新场次状态"""
        latest_match = self._get_latest_match()
        latest_match_name = latest_match.name if latest_match else None
        return get_member_latest_status(member, latest_match_name)

    def _update_zone_labels(self):
        """更新区域标签（包括缺少职业警告和统计数据）"""
        for zone_name in self.zones:
            # 跳过默认分区（未分团、请假），它们不进行职业检测
            if zone_name in self.DEFAULT_ZONES:
                continue

            items = self.zone_items.get(zone_name)
            if not items:
                continue

            zone = self.zones.get(zone_name)
            if not zone:
                continue

            # 更新第一行：团名（字号随缩放变化）
            font_size = max(10, int(14 * self.zoom))
            self.canvas.itemconfigure(
                items["label"],
                text=zone_name,
                font=("Microsoft YaHei UI", font_size, "bold"),
            )

            # 更新图标位置（在团名左侧）
            icon_emoji = self.data_service.get_group_icon(zone_name) or ""
            if icon_emoji:
                new_icon_image = self._get_icon_image(icon_emoji, 48)
                if new_icon_image:
                    # 更新或创建图标
                    if items.get("icon"):
                        self.canvas.itemconfigure(items["icon"], image=new_icon_image)
                        items["icon_image"] = new_icon_image
                        # 更新图标位置
                        label_bbox = self.canvas.bbox(items["label"])
                        if label_bbox:
                            icon_x = label_bbox[0] - 27
                            icon_y = zone["y"] - 50 + 3
                            self.canvas.coords(items["icon"], icon_x, icon_y)
                    else:
                        # 创建新图标
                        label_bbox = self.canvas.bbox(items["label"])
                        if label_bbox:
                            icon_x = label_bbox[0] - 27
                            icon_y = zone["y"] - 50 + 3
                            icon_item = self.canvas.create_image(
                                icon_x,
                                icon_y,
                                image=new_icon_image,
                                anchor="center",
                                tags=("zone", f"zone:{zone_name}", "zone_icon", f"icon:{zone_name}"),
                            )
                            items["icon"] = icon_item
                            items["icon_image"] = new_icon_image
            elif items.get("icon"):
                # 删除图标
                self.canvas.delete(items["icon"])
                items["icon"] = None

            # 更新统计数据（在团名右侧，根据当前模式显示）
            season_avg = self._calc_zone_season_avg(zone_name)
            latest_avg = self._calc_zone_latest_avg(zone_name)
            attendance_avg = self._calc_zone_attendance_avg(zone_name)
            stats_text = format_zone_stats_text(
                self.data_mode,
                season_avg,
                latest_avg,
                attendance_avg,
            )

            if items.get("stats_label"):
                self.canvas.itemconfigure(items["stats_label"], text=stats_text)
                # 更新位置（使用屏幕坐标）
                sx, sy = self._to_screen(zone["x"], zone["y"])
                line1_y = sy - 50 * self.zoom
                label_bbox = self.canvas.bbox(items["label"])
                if label_bbox:
                    stats_x = label_bbox[2] + 20 * self.zoom
                    self.canvas.coords(items["stats_label"], stats_x, line1_y)
            else:
                # 创建统计标签
                sx, sy = self._to_screen(zone["x"], zone["y"])
                line1_y = sy - 50 * self.zoom
                label_bbox = self.canvas.bbox(items["label"])
                if label_bbox:
                    stats_x = label_bbox[2] + 20 * self.zoom
                    stats_label = self.canvas.create_text(
                        stats_x,
                        line1_y,
                        text=stats_text,
                        fill="#aaaaaa",
                        font=("Microsoft YaHei UI", max(8, int(14 * self.zoom))),
                        anchor="w",
                        tags=("zone", f"zone:{zone_name}", "zone_stats", f"stats:{zone_name}"),
                    )
                    items["stats_label"] = stats_label

            # 更新第二行：职业检查
            missing = self._check_missing_roles(zone_name)
            if missing:
                role_text = f"⚠️ 缺少：{', '.join(missing)}"
                role_color = "#ff6b6b"
            else:
                role_text = "✅ 职业齐全"
                role_color = "#4ecdc4"

            if items.get("role_label"):
                self.canvas.itemconfigure(items["role_label"], text=role_text, fill=role_color)
            else:
                # 创建职业检查标签
                role_label = self.canvas.create_text(
                    zone["x"] + zone["w"] / 2,
                    zone["y"] - 20,
                    text=role_text,
                    fill=role_color,
                    font=("Microsoft YaHei UI", 12),
                    anchor="center",
                    tags=("zone", f"zone:{zone_name}", "zone_role", f"role:{zone_name}"),
                )
                items["role_label"] = role_label

    def _check_missing_roles(self, zone_name: str) -> List[str]:
        """检查团队缺少的职业"""
        return check_missing_roles(
            self.cards,
            self.data_service.active_members,
            self.player_roles,
            self.group_leaders,
            self.REQUIRED_ROLES,
            zone_name,
        )
