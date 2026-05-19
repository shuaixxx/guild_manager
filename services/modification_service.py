# -*- coding: utf-8 -*-
"""修改记录服务"""
import os
import json
from datetime import datetime
from typing import Dict, Any, List, Callable, Optional

SAVES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "saves")
os.makedirs(SAVES_DIR, exist_ok=True)


class ModificationRecord:
    """单条修改记录"""
    TYPE_SECT = "门派"
    TYPE_RATING = "评级"
    TYPE_GROUP = "所属团"
    TYPE_JOIN_TIME = "入帮时间"
    TYPE_QUIT_TIME = "退帮时间"
    TYPE_STATUS = "成员状态"
    TYPE_RENAME = "重命名"
    TYPE_MERGE = "合并"
    TYPE_MATCH_ATTENDANCE = "场次状态"
    TYPE_MATCH_SCORE = "场次得分"

    def __init__(self, player_name: str, field: str, old_value: str, new_value: str, 
                 timestamp: str = None, mod_type: str = None, extra_info: str = None):
        self.player_name = player_name
        self.field = field
        self.old_value = old_value
        self.new_value = new_value
        self.timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.mod_type = mod_type or field
        self.extra_info = extra_info

    def to_dict(self) -> Dict[str, Any]:
        return {
            "player_name": self.player_name,
            "field": self.field,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "timestamp": self.timestamp,
            "mod_type": self.mod_type,
            "extra_info": self.extra_info
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ModificationRecord':
        return cls(
            player_name=data.get("player_name", ""),
            field=data.get("field", ""),
            old_value=data.get("old_value", ""),
            new_value=data.get("new_value", ""),
            timestamp=data.get("timestamp", ""),
            mod_type=data.get("mod_type"),
            extra_info=data.get("extra_info")
        )

    def get_display_text(self) -> str:
        if self.field == self.TYPE_MERGE:
            return f"将 {self.old_value} 合并到 {self.new_value}"
        elif self.field == self.TYPE_RENAME:
            return f"{self.player_name}: {self.old_value} → {self.new_value}"
        elif self.field == self.TYPE_MATCH_ATTENDANCE:
            return f"{self.player_name} ({self.extra_info}): {self.old_value} → {self.new_value}"
        elif self.field == self.TYPE_MATCH_SCORE:
            return f"{self.player_name} ({self.extra_info}): {self.old_value} → {self.new_value}"
        else:
            return f"{self.player_name}: {self.old_value} → {self.new_value}"

    def __eq__(self, other):
        if not isinstance(other, ModificationRecord):
            return False
        return (self.player_name == other.player_name and 
                self.field == other.field and 
                self.old_value == other.old_value and 
                self.new_value == other.new_value and 
                self.timestamp == other.timestamp)

    def __hash__(self):
        return hash((self.player_name, self.field, self.old_value, self.new_value, self.timestamp))


class ModificationService:
    """修改记录服务"""
    MOD_FILE = os.path.join(SAVES_DIR, "modifications.json")

    def __init__(self, revert_callback: Callable = None):
        self._records: List[ModificationRecord] = []
        self._revert_callback = revert_callback
        self._load_from_file()

    def record_modification(self, player_name: str, field: str, old_value: str, new_value: str,
                           mod_type: str = None, extra_info: str = None) -> bool:
        """记录修改"""
        if old_value == new_value:
            return False

        record = ModificationRecord(
            player_name=player_name,
            field=field,
            old_value=str(old_value),
            new_value=str(new_value),
            mod_type=mod_type,
            extra_info=extra_info
        )
        self._records.append(record)
        self._save_to_file()
        return True

    def record_merge(self, primary_name: str, secondary_name: str) -> bool:
        """记录合并"""
        record = ModificationRecord(
            player_name=primary_name,
            field=ModificationRecord.TYPE_MERGE,
            old_value=secondary_name,
            new_value=primary_name,
            mod_type=ModificationRecord.TYPE_MERGE
        )
        self._records.append(record)
        self._save_to_file()
        return True

    def record_rename(self, old_name: str, new_name: str) -> bool:
        """记录重命名"""
        return self.record_modification(
            player_name=new_name,
            field=ModificationRecord.TYPE_RENAME,
            old_value=old_name,
            new_value=new_name,
            mod_type=ModificationRecord.TYPE_RENAME
        )

    def record_match_attendance(self, player_name: str, match_name: str, old_status: str, new_status: str) -> bool:
        """记录场次状态修改"""
        return self.record_modification(
            player_name=player_name,
            field=ModificationRecord.TYPE_MATCH_ATTENDANCE,
            old_value=old_status,
            new_value=new_status,
            mod_type=ModificationRecord.TYPE_MATCH_ATTENDANCE,
            extra_info=match_name
        )

    def record_match_score(self, player_name: str, match_name: str, old_score: str, new_score: str) -> bool:
        """记录场次得分修改"""
        return self.record_modification(
            player_name=player_name,
            field=ModificationRecord.TYPE_MATCH_SCORE,
            old_value=old_score,
            new_value=new_score,
            mod_type=ModificationRecord.TYPE_MATCH_SCORE,
            extra_info=match_name
        )

    def get_all_records(self) -> List[ModificationRecord]:
        """获取所有记录（倒序）"""
        return list(reversed(self._records))

    def revert_latest(self, record: ModificationRecord) -> bool:
        """回退最新记录（回退成功后删除该记录）"""
        if self._revert_callback:
            result = self._revert_callback(record)
            if result:
                # 回退成功后删除对应的记录
                self._remove_record(record)
            return result
        return False

    def _remove_record(self, record: ModificationRecord):
        """删除指定记录"""
        # 找到匹配的记录（使用 __eq__ 方法比较）
        original_records = list(self._records)  # 使用原始顺序
        for i, r in enumerate(original_records):
            if r == record:
                # 找到对应记录（在原始列表中的位置）
                self._records.pop(i)
                self._save_to_file()
                return True
        return False

    def clear_all(self):
        """清空所有记录"""
        self._records = []
        self._save_to_file()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "records": [r.to_dict() for r in self._records]
        }

    def from_dict(self, data: Dict[str, Any]):
        if data and "records" in data:
            self._records = [ModificationRecord.from_dict(r) for r in data["records"]]
        else:
            self._records = []

    def _load_from_file(self):
        """从文件加载"""
        import logging
        logger = logging.getLogger(__name__)

        if os.path.exists(self.MOD_FILE):
            try:
                with open(self.MOD_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.from_dict(data)
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                logger.warning(f"加载修改记录文件失败: {e}")
                # 尝试备份损坏的文件
                try:
                    backup_file = self.MOD_FILE + ".bak"
                    with open(backup_file, 'w', encoding='utf-8') as f:
                        f.write("")  # 创建空备份文件
                except Exception:
                    pass
            except Exception as e:
                logger.error(f"加载修改记录时发生未知错误: {e}")

    def _save_to_file(self):
        """保存到文件"""
        with open(self.MOD_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    def get_stats(self) -> Dict[str, int]:
        """获取统计"""
        stats = {}
        for r in self._records:
            t = r.mod_type or r.field
            stats[t] = stats.get(t, 0) + 1
        return stats

    def count(self) -> int:
        """获取记录数量"""
        return len(self._records)
