# -*- coding: utf-8 -*-
"""
存档服务模块
处理JSON格式的存档和读档
"""
from typing import Dict, List, Optional, Any, Tuple
import json
import logging
import os
from datetime import datetime
from pathlib import Path

from config import SAVES_DIR

logger = logging.getLogger(__name__)


class SaveService:
    """存档服务类"""
    
    MAX_SAVES = 5  # 最多保留的存档数量
    SAVE_VERSION = "5.1"
    
    def __init__(self, data_service):
        """
        初始化

        Args:
            data_service: DataService实例
        """
        self.data_service = data_service
        self.saves_dir = Path(SAVES_DIR)

        # 沙盘布局数据（由main_window设置）
        self.sandbox_layout: Dict[str, Any] = {}
        # 读档后的沙盘布局（供main_window读取）
        self.loaded_sandbox_layout: Dict[str, Any] = {}

        # 列配置数据（由main_window设置）
        self.column_config: Dict[str, Any] = {}
        # 读档后的列配置（供main_window读取）
        self.loaded_column_config: Dict[str, Any] = {}

        # 沙盘配置数据（多个配置）
        self.sandbox_configs: Dict[str, Dict[str, Any]] = {}
        self.active_config_name: Optional[str] = None
        # 读档后的配置（供main_window读取）
        self.loaded_sandbox_configs: Dict[str, Dict[str, Any]] = {}
        self.loaded_active_config_name: Optional[str] = None

        # 确保存档目录存在
        self.saves_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_save_path(self, file_path: str) -> Path:
        """Resolve a save path and require it to stay under saves_dir."""
        path = Path(file_path)
        if not path.is_absolute():
            path = self.saves_dir / path

        resolved = path.resolve(strict=False)
        saves_root = self.saves_dir.resolve(strict=False)
        try:
            resolved.relative_to(saves_root)
        except ValueError as exc:
            raise ValueError("存档路径必须位于存档目录内") from exc
        return resolved
    
    def save(self, filename: Optional[str] = None, description: str = "") -> Tuple[bool, str]:
        """
        保存数据
        
        Args:
            filename: 文件名，默认使用时间戳
            description: 存档描述
        
        Returns:
            (是否成功, 消息或文件路径)
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"存档_{timestamp}.json"
        
        if not filename.endswith('.json'):
            filename += '.json'
        
        try:
            file_path = self._resolve_save_path(filename)

            # 构建存档数据
            save_data = {
                "version": self.SAVE_VERSION,
                "timestamp": datetime.now().isoformat(),
                "description": description,
                "data": self.data_service.to_dict(),
                "sandbox_layout": self.sandbox_layout,  # 包含沙盘布局
                "column_config": self.column_config,   # 包含列配置
                "sandbox_configs": self.sandbox_configs,  # 包含所有沙盘配置
                "active_config_name": self.active_config_name  # 当前激活的配置名
            }
            
            # 先写入临时文件，再原子替换，避免异常中断时留下半个存档。
            tmp_path = file_path.with_name(f".{file_path.name}.{os.getpid()}.tmp")
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(save_data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, file_path)
            
            # 清理旧存档
            self._cleanup_old_saves()
            
            return True, str(file_path)
            
        except ValueError as e:
            return False, str(e)
        except Exception as e:
            try:
                if 'tmp_path' in locals() and tmp_path.exists():
                    tmp_path.unlink()
            except OSError:
                logger.warning("清理临时存档失败: %s", tmp_path, exc_info=True)
            return False, f"存档失败：{str(e)}"
    
    def load(self, file_path: str) -> Tuple[bool, str]:
        """
        读取存档
        
        Args:
            file_path: 存档文件路径
        
        Returns:
            (是否成功, 消息)
        """
        try:
            resolved_path = self._resolve_save_path(file_path)
            if not resolved_path.exists():
                return False, f"存档文件不存在：{resolved_path}"

            with open(resolved_path, 'r', encoding='utf-8') as f:
                save_data = json.load(f)
            
            # 加载数据
            data = save_data.get("data", {})
            self.data_service._is_loading = True
            try:
                self.data_service.from_dict(data)
            finally:
                self.data_service._is_loading = False

            # 加载沙盘布局
            self.loaded_sandbox_layout = save_data.get("sandbox_layout", {})

            # 加载列配置
            self.loaded_column_config = save_data.get("column_config", {})

            # 加载沙盘配置
            self.loaded_sandbox_configs = save_data.get("sandbox_configs", {})
            self.loaded_active_config_name = save_data.get("active_config_name")

            filename = resolved_path.name
            return True, f"读档成功：{filename}"
            
        except ValueError as e:
            return False, str(e)
        except json.JSONDecodeError as e:
            return False, f"存档文件格式错误：{str(e)}"
        except Exception as e:
            return False, f"读档失败：{str(e)}"
    
    def load_latest(self) -> Tuple[bool, str]:
        """
        加载最新的存档
        
        Returns:
            (是否成功, 消息)
        """
        save_files = self.get_save_files()
        if not save_files:
            return False, "没有找到存档文件"
        
        # 按修改时间排序，获取最新的
        save_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        latest_save = save_files[0]
        
        return self.load(latest_save)
    
    def get_save_files(self) -> List[str]:
        """获取所有存档文件列表"""
        self.saves_dir.mkdir(parents=True, exist_ok=True)
        return [str(path) for path in self.saves_dir.glob("*.json") if path.is_file()]
    
    def get_save_info(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        获取存档信息
        
        Args:
            file_path: 存档文件路径
        
        Returns:
            存档信息字典，包含version, timestamp, description等
        """
        try:
            resolved_path = self._resolve_save_path(file_path)
            if not resolved_path.exists():
                return None

            with open(resolved_path, 'r', encoding='utf-8') as f:
                save_data = json.load(f)
            
            return {
                "filename": resolved_path.name,
                "path": str(resolved_path),
                "version": save_data.get("version", "unknown"),
                "timestamp": save_data.get("timestamp", ""),
                "description": save_data.get("description", ""),
                "modified": datetime.fromtimestamp(resolved_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "size": resolved_path.stat().st_size
            }
        except ValueError:
            return None
        except Exception:
            resolved_path = Path(file_path)
            return {
                "filename": resolved_path.name,
                "path": str(resolved_path),
                "version": "unknown",
                "timestamp": "",
                "description": "",
                "modified": datetime.fromtimestamp(resolved_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "size": resolved_path.stat().st_size
            }
    
    def get_all_save_info(self) -> List[Dict[str, Any]]:
        """获取所有存档的信息列表"""
        save_files = self.get_save_files()
        infos = []
        
        for file_path in save_files:
            info = self.get_save_info(file_path)
            if info:
                infos.append(info)
        
        # 按修改时间降序排序
        infos.sort(key=lambda x: x.get("modified", ""), reverse=True)
        return infos
    
    def delete_save(self, file_path: str) -> Tuple[bool, str]:
        """
        删除存档
        
        Args:
            file_path: 存档文件路径
        
        Returns:
            (是否成功, 消息)
        """
        try:
            resolved_path = self._resolve_save_path(file_path)
            if not resolved_path.exists():
                return False, "存档文件不存在"

            resolved_path.unlink()
            return True, f"已删除存档：{resolved_path.name}"
        except ValueError as e:
            return False, str(e)
        except Exception as e:
            return False, f"删除失败：{str(e)}"
    
    def _cleanup_old_saves(self):
        """清理旧存档，保留最多MAX_SAVES个"""
        save_files = self.get_save_files()
        
        if len(save_files) <= self.MAX_SAVES:
            return
        
        # 按修改时间排序
        save_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
        
        # 删除多余的存档
        for old_save in save_files[self.MAX_SAVES:]:
            try:
                Path(old_save).unlink()
                logger.info("已清理旧存档：%s", Path(old_save).name)
            except Exception as e:
                logger.warning("清理旧存档失败：%s", e, exc_info=True)
