# -*- coding: utf-8 -*-
"""
沙盘格子占用与吸附逻辑。
"""
from typing import Optional, Tuple

from config import get_px


def find_nearest_free_cell(
    target_col: int,
    target_row: int,
    max_cols: int,
    max_rows: int,
    occupied: set,
) -> Tuple[int, int]:
    """寻找最近的空闲格子（螺旋搜索）"""
    for distance in range(1, max(max_cols, max_rows) + 1):
        for dc in range(-distance, distance + 1):
            for dr in range(-distance, distance + 1):
                if abs(dc) != distance and abs(dr) != distance:
                    continue

                new_col = target_col + dc
                new_row = target_row + dr

                if 0 <= new_col < max_cols and 0 <= new_row < max_rows:
                    if (new_col, new_row) not in occupied:
                        return new_col, new_row

    return target_col, target_row


class SandboxGridMixin:
    """沙盘格子坐标、占用和吸附相关行为。"""

    def _get_cell_dimensions(self) -> Tuple[float, float, float, float]:
        """获取格子尺寸参数（使用动态计算的尺寸）"""
        card_w = self.CARD_W + self.RATING_W
        card_h = self.CARD_H + self.DATA_H + get_px(4)
        gap_x = get_px(8)
        gap_y = get_px(6)
        return card_w, card_h, gap_x, gap_y

    def _pos_to_cell(self, zone: dict, x: float, y: float) -> Tuple[int, int]:
        """将坐标转换为格子索引"""
        card_w, card_h, gap_x, gap_y = self._get_cell_dimensions()
        offset_x = get_px(10)
        offset_y = get_px(30)
        rel_x = x - zone["x"] - offset_x
        rel_y = y - zone["y"] - offset_y
        col = max(0, round(rel_x / (card_w + gap_x)))
        row = max(0, round(rel_y / (card_h + gap_y)))
        return col, row

    def _cell_to_pos(self, zone: dict, col: int, row: int) -> Tuple[float, float]:
        """将格子索引转换为坐标"""
        card_w, card_h, gap_x, gap_y = self._get_cell_dimensions()
        offset_x = get_px(10)
        offset_y = get_px(30)
        x = zone["x"] + offset_x + col * (card_w + gap_x)
        y = zone["y"] + offset_y + row * (card_h + gap_y)
        return x, y

    def _get_zone_max_cells(self, zone: dict) -> Tuple[int, int]:
        """获取区域的最大格子数"""
        card_w, card_h, gap_x, gap_y = self._get_cell_dimensions()
        offset_x = get_px(20)
        offset_y = get_px(40)
        max_cols = max(1, int((zone["w"] - offset_x) // (card_w + gap_x)))
        max_rows = max(1, int((zone["h"] - offset_y) // (card_h + gap_y)))
        return max_cols, max_rows

    def _get_zone_size_for_cells(self, cols: int, rows: int) -> Tuple[float, float]:
        """根据真实格子步长计算区域尺寸，确保区域完全包住卡片。"""
        card_w, card_h, gap_x, gap_y = self._get_cell_dimensions()
        width = max(1, cols) * (card_w + gap_x) + get_px(20)
        height = max(1, rows) * (card_h + gap_y) + get_px(40)
        return width, height

    @staticmethod
    def _cell_for_vertical_order(index: int, max_cols: int, max_rows: int) -> Tuple[int, int]:
        """按竖向优先顺序把序号转换成格子坐标。"""
        max_cols = max(1, max_cols)
        max_rows = max(1, max_rows)
        col = index // max_rows
        row = index % max_rows
        return col, row

    @staticmethod
    def _iter_vertical_first_cells(max_cols: int, max_rows: int):
        """按列优先遍历格子：1-1、2-1、3-1... 再到下一列。"""
        for col in range(max(1, max_cols)):
            for row in range(max(1, max_rows)):
                yield col, row

    def _init_zone_occupancy(self, zone_name: str):
        """初始化区域的占用记录"""
        if zone_name not in self.cell_occupancy:
            self.cell_occupancy[zone_name] = {}

    def _clear_all_occupancy(self):
        """清空所有占用记录"""
        self.cell_occupancy.clear()
        for zone_name in self.zones:
            self.cell_occupancy[zone_name] = {}

    def _is_cell_free(
        self,
        zone_name: str,
        col: int,
        row: int,
        exclude_player: str = None,
    ) -> bool:
        """检查格子是否空闲"""
        self._init_zone_occupancy(zone_name)
        occupant = self.cell_occupancy[zone_name].get((col, row))
        if occupant is None:
            return True
        if exclude_player and occupant == exclude_player:
            return True
        return False

    def _get_cell_occupant(self, zone_name: str, col: int, row: int) -> Optional[str]:
        """获取占用格子的玩家"""
        self._init_zone_occupancy(zone_name)
        return self.cell_occupancy[zone_name].get((col, row))

    def _occupy_cell(self, zone_name: str, col: int, row: int, player: str):
        """占用格子"""
        self._init_zone_occupancy(zone_name)
        # 先释放该玩家可能占用的其他格子
        self._release_player_cell(zone_name, player)
        self.cell_occupancy[zone_name][(col, row)] = player

    def _release_cell(self, zone_name: str, col: int, row: int):
        """释放格子"""
        self._init_zone_occupancy(zone_name)
        if (col, row) in self.cell_occupancy[zone_name]:
            del self.cell_occupancy[zone_name][(col, row)]

    def _release_player_cell(self, zone_name: str, player: str):
        """释放玩家在指定区域占用的格子"""
        self._init_zone_occupancy(zone_name)
        to_remove = None
        for cell, occupant in self.cell_occupancy[zone_name].items():
            if occupant == player:
                to_remove = cell
                break
        if to_remove:
            del self.cell_occupancy[zone_name][to_remove]

    def _release_player_all_zones(self, player: str):
        """释放玩家在所有区域占用的格子"""
        for zone_name in self.cell_occupancy:
            self._release_player_cell(zone_name, player)

    def _find_free_cell(
        self,
        zone_name: str,
        preferred_col: int = 0,
        preferred_row: int = 0,
    ) -> Optional[Tuple[int, int]]:
        """从指定位置开始螺旋搜索空闲格子"""
        zone = self.zones.get(zone_name)
        if not zone:
            return None

        max_cols, max_rows = self._get_zone_max_cells(zone)

        # 先检查优先位置
        if self._is_cell_free(zone_name, preferred_col, preferred_row):
            return preferred_col, preferred_row

        # 螺旋搜索
        max_distance = max(max_cols, max_rows)
        for distance in range(1, max_distance + 1):
            for dc in range(-distance, distance + 1):
                for dr in range(-distance, distance + 1):
                    if abs(dc) != distance and abs(dr) != distance:
                        continue

                    new_col = preferred_col + dc
                    new_row = preferred_row + dr

                    if 0 <= new_col < max_cols and 0 <= new_row < max_rows:
                        if self._is_cell_free(zone_name, new_col, new_row):
                            return new_col, new_row

        return None

    def _find_first_free_cell(self, zone_name: str) -> Optional[Tuple[int, int]]:
        """按竖向优先顺序寻找第一个空闲格子。"""
        zone = self.zones.get(zone_name)
        if not zone:
            return None

        max_cols, max_rows = self._get_zone_max_cells(zone)
        for col, row in self._iter_vertical_first_cells(max_cols, max_rows):
            if self._is_cell_free(zone_name, col, row):
                return col, row

        return None

    def _place_card_at_cell(
        self,
        player: str,
        zone_name: str,
        col: int,
        row: int,
    ) -> bool:
        """将卡片放到指定格子（返回是否成功）"""
        zone = self.zones.get(zone_name)
        if not zone:
            return False

        max_cols, max_rows = self._get_zone_max_cells(zone)
        if col < 0 or col >= max_cols or row < 0 or row >= max_rows:
            return False

        # 检查是否被其他玩家占用
        occupant = self._get_cell_occupant(zone_name, col, row)
        if occupant and occupant != player:
            return False

        # 释放旧位置，占用新位置
        self._release_player_all_zones(player)
        self._occupy_cell(zone_name, col, row, player)

        # 更新卡片位置
        card = self.cards.get(player)
        if card:
            x, y = self._cell_to_pos(zone, col, row)
            card["x"] = x
            card["y"] = y
            card["group"] = zone_name
            self._move_card_to(player, x, y)

        return True

    def _rebuild_occupancy_from_cards(self):
        """从当前卡片位置重建占用记录"""
        self._clear_all_occupancy()

        for player, card in self.cards.items():
            zone_name = card["group"]
            zone = self.zones.get(zone_name)
            if not zone:
                continue

            col, row = self._pos_to_cell(zone, card["x"], card["y"])
            self._occupy_cell(zone_name, col, row, player)

    def _safe_move_card(
        self,
        player: str,
        target_zone: str,
        target_col: int,
        target_row: int,
    ) -> bool:
        """安全移动卡片到指定格子（如果被占用则找最近空闲格子）"""
        zone = self.zones.get(target_zone)
        if not zone:
            return False

        max_cols, max_rows = self._get_zone_max_cells(zone)
        target_col = min(max(0, target_col), max_cols - 1)
        target_row = min(max(0, target_row), max_rows - 1)

        # 如果目标格子空闲或被自己占用，直接放置
        if self._is_cell_free(target_zone, target_col, target_row, exclude_player=player):
            return self._place_card_at_cell(player, target_zone, target_col, target_row)

        # 否则找最近的空闲格子
        free_cell = self._find_free_cell(target_zone, target_col, target_row)
        if free_cell:
            return self._place_card_at_cell(player, target_zone, free_cell[0], free_cell[1])

        return False

    def _snap_to_grid(
        self,
        x: float,
        y: float,
        zone: dict,
        player: str = None,
        zone_name: str = None,
        exclude_players: set = None,
    ) -> Tuple[float, float]:
        """吸附到格子位置，避免重叠"""
        card_w = self.CARD_W + self.RATING_W
        card_h = self.CARD_H + self.DATA_H + 4  # 包含数据格
        gap_x = 8
        gap_y = 6

        # 计算相对于区域的位置
        rel_x = x - zone["x"] - 10
        rel_y = y - zone["y"] - 30

        # 计算格子索引
        col = max(0, round(rel_x / (card_w + gap_x)))
        row = max(0, round(rel_y / (card_h + gap_y)))

        # 计算格子的最大数量
        max_cols = max(1, int((zone["w"] - 20) // (card_w + gap_x)))
        max_rows = max(1, int((zone["h"] - 40) // (card_h + gap_y)))

        col = min(col, max_cols - 1)
        row = min(row, max_rows - 1)

        # 获取该区域所有已占用的格子
        occupied = set()
        exclude = exclude_players or set()
        if player:
            exclude.add(player)

        for name, card in self.cards.items():
            if name in exclude:
                continue
            if zone_name and card["group"] != zone_name:
                continue
            # 计算该卡片所在的格子
            card_rel_x = card["x"] - zone["x"] - 10
            card_rel_y = card["y"] - zone["y"] - 30
            card_col = round(card_rel_x / (card_w + gap_x))
            card_row = round(card_rel_y / (card_h + gap_y))
            occupied.add((card_col, card_row))

        # 如果目标格子被占用，寻找最近的空闲格子
        if (col, row) in occupied:
            col, row = self._find_nearest_free_cell(col, row, max_cols, max_rows, occupied)

        # 计算吸附后的坐标
        snap_x = zone["x"] + 10 + col * (card_w + gap_x)
        snap_y = zone["y"] + 30 + row * (card_h + gap_y)

        return snap_x, snap_y

    def _find_nearest_free_cell(
        self,
        target_col: int,
        target_row: int,
        max_cols: int,
        max_rows: int,
        occupied: set,
    ) -> Tuple[int, int]:
        """寻找最近的空闲格子（螺旋搜索）"""
        return find_nearest_free_cell(
            target_col,
            target_row,
            max_cols,
            max_rows,
            occupied,
        )
