# -*- coding: utf-8 -*-
"""
Excel服务模块
处理Excel文件的导入和导出
"""
from typing import Dict, List, Optional, Any, Tuple
import logging
import pandas as pd
import os
from datetime import datetime

from models.member import MemberData, MemberStatus, AttendanceStatus
from models.match import MatchData
from config import COLUMN_KEYWORDS, EXPORTS_DIR

logger = logging.getLogger(__name__)


class ExcelService:
    """Excel服务类"""
    
    def __init__(self, data_service):
        """
        初始化
        
        Args:
            data_service: DataService实例
        """
        self.data_service = data_service
        # 沙盘面板引用（用于导入场次后通知创建配置）
        self.sandbox_panel = None
    
    def set_sandbox_panel(self, sandbox_panel):
        """设置沙盘面板引用"""
        self.sandbox_panel = sandbox_panel
    
    def import_excel(self, file_path: str) -> Tuple[bool, str]:
        """
        导入Excel文件
        
        导入逻辑：
        1. 从"帮会成员名单"读取在帮成员基本信息
        2. 从"退帮成员名单"读取退帮成员信息
        3. 从所有场次sheet中收集玩家名称，若不在名单中则添加为"在帮"
        4. 处理场次数据
        
        Args:
            file_path: Excel文件路径
        
        Returns:
            (是否成功, 消息)
        """
        if not os.path.exists(file_path):
            return False, f"文件不存在：{file_path}"
        
        try:
            excel_file = pd.ExcelFile(file_path)
            sheet_names = excel_file.sheet_names
            
            if len(sheet_names) < 1:
                return False, "Excel文件没有任何工作表"
            
            # 保存现有状态（必须在clear_data之前！用于导入后恢复评级、不计入场次等手动改动）
            saved_state = self.data_service.save_import_state()

            # 清空现有数据（保留权重系数和分团管理等配置）
            self.data_service.clear_data()
            
            # 识别各类sheet
            member_sheet = None  # 帮会成员名单
            quit_sheet = None    # 退帮成员名单
            match_sheets = []    # 场次数据sheet
            
            for sheet_name in sheet_names:
                if "成员" in sheet_name and "退帮" not in sheet_name:
                    member_sheet = sheet_name
                elif "退帮" in sheet_name:
                    quit_sheet = sheet_name
                elif "联赛数据" in sheet_name or "联赛考勤" in sheet_name:
                    # 跳过汇总表
                    continue
                else:
                    # 其他sheet视为场次数据
                    match_sheets.append(sheet_name)
            
            # 第一步：从帮会成员名单读取在帮成员
            if member_sheet:
                self._import_members_sheet(file_path, member_sheet)
            
            # 第二步：从退帮成员名单读取退帮成员
            if quit_sheet:
                self._import_quit_members_sheet(file_path, quit_sheet)
            
            # 注意：不再从场次数据中收集新玩家，只保留sheet1和sheet2中的成员
            
            # 第三步：处理场次数据
            for sheet_name in match_sheets:
                self._import_match_sheet(file_path, sheet_name)
            
            # 恢复手动修改过的状态（成员场次状态、场次不计入状态等）
            self.data_service.restore_import_state(saved_state)
            
            # 重新计算所有统计数据
            self.data_service.recalculate_all_stats()
            
            # 第四步：为每个场次创建沙盘配置（按需创建，不覆盖已有配置）
            self._create_match_configs_for_import()
            
            member_count = len(self.data_service.members)
            active_count = len(self.data_service.active_members)
            quit_count = len(self.data_service.quit_members)
            match_count = len(self.data_service.matches)
            
            msg = f"导入成功！\n在帮成员：{active_count}人\n退帮成员：{quit_count}人\n场次数据：{match_count}场"
            
            return True, msg
            
        except Exception as e:
            return False, f"导入失败：{str(e)}"
    
    def _create_match_configs_for_import(self):
        """为导入的每个场次创建沙盘配置（如果沙盘面板存在且配置不存在）"""
        if not self.sandbox_panel:
            return

        for match_name in self.data_service.match_names:
            # 如果配置不存在，创建它
            if match_name not in self.sandbox_panel.sandbox_configs:
                try:
                    self.sandbox_panel._create_match_config(match_name)
                except Exception as e:
                    logger.warning(f"为场次 {match_name} 创建沙盘配置失败: {e}")
    
    def _import_members_sheet(self, file_path: str, sheet_name: str):
        """导入在帮成员表"""
        try:
            # 使用openpyxl直接读取以确保获取所有列（包括空的曾用名列）
            from openpyxl import load_workbook
            
            wb = load_workbook(file_path, data_only=True)
            ws = wb[sheet_name]
            
            # 获取表头（第一行）
            headers = []
            for col in range(1, ws.max_column + 1):
                cell_value = ws.cell(1, col).value
                headers.append(str(cell_value) if cell_value is not None else "")
            
            # 查找各列索引
            name_idx = None
            sect_idx = None
            join_time_idx = None
            rating_idx = None
            group_idx = None
            
            for col_idx, header in enumerate(headers, start=1):
                header_stripped = header.strip()
                # 玩家名称
                if name_idx is None and any(kw in header_stripped for kw in ["玩家名称", "名称", "名字", "玩家姓名", "姓名"]):
                    name_idx = col_idx
                # 门派
                elif sect_idx is None and any(kw in header_stripped for kw in ["门派", "职业"]):
                    sect_idx = col_idx
                # 入帮时间
                elif join_time_idx is None and any(kw in header_stripped for kw in ["入帮时间", "加入时间", "入会时间"]):
                    join_time_idx = col_idx
                # 评级
                elif rating_idx is None and any(kw in header_stripped for kw in ["评级", "等级", "评分"]):
                    rating_idx = col_idx
                # 所属团
                elif group_idx is None and any(kw in header_stripped for kw in ["所属团", "所属分团", "团", "分团"]):
                    group_idx = col_idx
            
            # 找不到玩家名称列则退出
            if name_idx is None:
                logger.warning("工作表未能找到玩家名称列，跳过导入: %s", sheet_name)
                return
            
            # 读取数据行
            for row_idx in range(2, ws.max_row + 1):
                player_name = ws.cell(row_idx, name_idx).value
                if not player_name or str(player_name).strip() == "":
                    continue
                
                player_name = str(player_name).strip()
                
                # 读取曾用名（列索引4-13，即Excel的第4-13列，曾用名1-10）
                old_names = []
                for col_idx in range(4, 14):  # 曾用名1-10
                    if col_idx <= ws.max_column:
                        old_name = ws.cell(row_idx, col_idx).value
                        if old_name is not None and str(old_name).strip():
                            old_names.append(str(old_name).strip())
                
                # 读取其他字段
                sect = ""
                if sect_idx and sect_idx <= ws.max_column:
                    sect_val = ws.cell(row_idx, sect_idx).value
                    if sect_val:
                        sect = str(sect_val).strip()
                
                join_time = ""
                if join_time_idx and join_time_idx <= ws.max_column:
                    join_time_val = ws.cell(row_idx, join_time_idx).value
                    if join_time_val:
                        if hasattr(join_time_val, 'strftime'):
                            join_time = join_time_val.strftime('%Y-%m-%d')
                        else:
                            join_time = str(join_time_val).split()[0]
                
                rating = "N"
                if rating_idx and rating_idx <= ws.max_column:
                    rating_val = ws.cell(row_idx, rating_idx).value
                    if rating_val:
                        rating = str(rating_val).strip()
                
                group = "未分团"
                if group_idx and group_idx <= ws.max_column:
                    group_val = ws.cell(row_idx, group_idx).value
                    if group_val:
                        group = str(group_val).strip()
                
                member = MemberData(
                    name=player_name,
                    sect=sect,
                    join_time=join_time,
                    rating=rating,
                    group=group,
                    status=MemberStatus.ACTIVE,
                    old_names=old_names
                )
                
                # 如果成员已存在，保留原有的评级
                if player_name in self.data_service._members:
                    existing_member = self.data_service._members[player_name]
                    member.rating = existing_member.rating
                
                self.data_service._members[player_name] = member
            
            wb.close()
                
        except Exception as e:
            logger.warning("导入在帮成员表失败: %s", e, exc_info=True)
    
    def _import_quit_members_sheet(self, file_path: str, sheet_name: str):
        """导入退帮成员表"""
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            if df is None or df.empty:
                return
            
            df.columns = df.columns.str.strip()
            
            # 查找各列
            name_col = self._find_column(df, COLUMN_KEYWORDS["玩家名称"])
            sect_col = self._find_column(df, COLUMN_KEYWORDS["门派"])
            join_time_col = self._find_column(df, COLUMN_KEYWORDS["入帮时间"])
            quit_time_col = self._find_column(df, COLUMN_KEYWORDS["退帮时间"])
            rating_col = self._find_column(df, COLUMN_KEYWORDS["评级"])
            group_col = self._find_column(df, COLUMN_KEYWORDS["所属团"])
            
            # 查找曾用名列（支持多个曾用名）
            old_names_cols = []
            for i in range(1, 11):  # 曾用名1到曾用名10
                col_name = f"曾用名{i}"
                # 遍历所有列名进行比较（处理可能的空格问题）
                for actual_col in df.columns:
                    if str(actual_col).strip() == col_name:
                        old_names_cols.append(actual_col)
                        break
            
            if not name_col:
                name_col = df.columns[0] if len(df.columns) > 0 else None
            
            if not name_col:
                logger.warning("工作表未能找到玩家名称列，跳过导入: %s", sheet_name)
                return
            
            for _, row in df.iterrows():
                player_name = str(row[name_col]).strip()
                if not player_name or player_name == "nan":
                    continue
                
                # 读取曾用名
                old_names = []
                for old_name_col in old_names_cols:
                    old_name = row.get(old_name_col, "")
                    if pd.notna(old_name) and old_name:
                        old_names.append(str(old_name).strip())
                
                member = MemberData(
                    name=player_name,
                    sect=str(row.get(sect_col, "")).strip() if sect_col else "",
                    join_time=self._format_date(row.get(join_time_col)) if join_time_col else "",
                    quit_time=self._format_date(row.get(quit_time_col)) if quit_time_col else "",
                    rating=str(row.get(rating_col, "N")).strip() if rating_col else "N",
                    group=str(row.get(group_col, "未分团")).strip() if group_col else "未分团",
                    status=MemberStatus.QUIT,
                    old_names=old_names
                )
                
                # 如果成员已存在，保留原有的评级
                if player_name in self.data_service._members:
                    existing_member = self.data_service._members[player_name]
                    member.rating = existing_member.rating
                
                self.data_service._members[player_name] = member
                
        except Exception as e:
            logger.warning("导入退帮成员表失败: %s", e, exc_info=True)
    
    def _import_match_sheet(self, file_path: str, sheet_name: str):
        """导入场次数据表"""
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            if df is None or df.empty:
                return
            
            df.columns = df.columns.str.strip()
            
            # 创建场次数据
            match = MatchData(name=sheet_name)
            match.raw_df = df
            
            self.data_service._matches[sheet_name] = match
            if sheet_name not in self.data_service._match_order:
                self.data_service._match_order.append(sheet_name)
            
            # 处理场次数据
            self.data_service.process_match_data(sheet_name, df)
            
        except Exception as e:
            logger.warning("导入场次数据表 %s 失败: %s", sheet_name, e, exc_info=True)
    
    def export_excel(self, file_path: Optional[str] = None) -> Tuple[bool, str]:
        """
        导出Excel文件

        Args:
            file_path: 导出路径，默认为exports目录下的带时间戳文件

        Returns:
            (是否成功, 消息或文件路径)
        """
        if not file_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(EXPORTS_DIR, f"帮会数据导出_{timestamp}.xlsx")
        
        try:
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                # Sheet1: 联赛数据
                self._export_data_sheet(writer)
                
                # Sheet2: 联赛考勤
                self._export_attendance_sheet(writer)
                
                # Sheet3: 退帮人员
                self._export_quit_sheet(writer)
                
                # Sheet4+: 场次数据
                self._export_match_sheets(writer)
            
            return True, file_path
            
        except PermissionError:
            return False, "导出失败！请先关闭目标Excel文件后再试"
        except Exception as e:
            return False, f"导出失败：{str(e)}"
    
    def _export_data_sheet(self, writer: pd.ExcelWriter):
        """导出联赛数据表"""
        rows = []
        match_names = self.data_service.match_names
        
        for member in self.data_service.active_members.values():
            row = {
                "玩家姓名": member.name,
                "门派": member.sect,
                "入帮时间": member.join_time,
                "评级": member.rating,
                "所属团": member.group,
                "平均数据": int(round(member.season_avg_score))
            }
            
            # 添加曾用名（如果有）
            if member.old_names:
                for i, old_name in enumerate(member.old_names[:10], 1):  # 最多10个曾用名
                    row[f"曾用名{i}"] = old_name
            
            for match_name in match_names:
                score = member.get_match_score(match_name)
                row[match_name] = int(round(score))
            
            rows.append(row)
        
        if rows:
            # 基础列
            base_columns = ["玩家姓名", "门派", "入帮时间", "评级", "所属团", "平均数据"]
            # 曾用名列
            old_name_columns = [f"曾用名{i}" for i in range(1, 11)]
            # 场次列
            match_columns = match_names
            
            columns = base_columns + old_name_columns + match_columns
            df = pd.DataFrame(rows)
            df = df[[col for col in columns if col in df.columns]]
            df.to_excel(writer, sheet_name="联赛数据", index=False)
    
    def _export_attendance_sheet(self, writer: pd.ExcelWriter):
        """导出联赛考勤表"""
        rows = []
        match_names = self.data_service.match_names
        
        for member in self.data_service.active_members.values():
            row = {
                "玩家姓名": member.name,
                "门派": member.sect,
                "入帮时间": member.join_time,
                "评级": member.rating,
                "所属团": member.group,
                "平均考勤": f"{int(round(member.season_avg_attendance))}%"
            }
            
            for match_name in match_names:
                attendance = member.get_match_attendance(match_name)
                row[match_name] = attendance.value
            
            rows.append(row)
        
        if rows:
            columns = ["玩家姓名", "门派", "入帮时间", "评级", "所属团", "平均考勤"] + match_names
            df = pd.DataFrame(rows)
            df = df[[col for col in columns if col in df.columns]]
            df.to_excel(writer, sheet_name="联赛考勤", index=False)
    
    def _export_quit_sheet(self, writer: pd.ExcelWriter):
        """导出退帮人员表"""
        rows = []
        match_names = self.data_service.match_names
        
        for member in self.data_service.quit_members.values():
            row = {
                "玩家姓名": member.name,
                "门派": member.sect,
                "入帮时间": member.join_time,
                "退帮时间": member.quit_time,
                "评级": member.rating,
                "所属团": member.group,
                "平均数据": int(round(member.season_avg_score)),
                "平均考勤": f"{int(round(member.season_avg_attendance))}%"
            }
            
            # 添加曾用名（如果有）
            if member.old_names:
                for i, old_name in enumerate(member.old_names[:10], 1):  # 最多10个曾用名
                    row[f"曾用名{i}"] = old_name
            
            for match_name in match_names:
                score = member.get_match_score(match_name)
                row[match_name] = int(round(score))
            
            rows.append(row)
        
        if rows:
            # 基础列
            base_columns = ["玩家姓名", "门派", "入帮时间", "退帮时间", "评级", "所属团", "平均数据", "平均考勤"]
            # 曾用名列
            old_name_columns = [f"曾用名{i}" for i in range(1, 11)]
            # 场次列
            match_columns = match_names
            
            columns = base_columns + old_name_columns + match_columns
            df = pd.DataFrame(rows)
            df = df[[col for col in columns if col in df.columns]]
            df.to_excel(writer, sheet_name="退帮人员", index=False)
    
    def _export_match_sheets(self, writer: pd.ExcelWriter):
        """导出场次数据表"""
        for match_name in self.data_service.match_names:
            match = self.data_service.matches.get(match_name)
            if match and match.raw_df is not None:
                # 复制数据
                df = match.raw_df.copy()
                
                # 过滤掉请假和未参加的玩家
                status_col = self._find_column(df, COLUMN_KEYWORDS["状态"])
                if status_col:
                    mask = ~df[status_col].astype(str).str.strip().isin(["请假", "未参加"])
                    df = df[mask]
                    # 移除状态列
                    df = df.drop(columns=[status_col])
                
                if not df.empty:
                    df.to_excel(writer, sheet_name=match_name, index=False)
    
    def _find_column(self, df: pd.DataFrame, keywords: List[str]) -> Optional[str]:
        """在DataFrame中查找匹配关键词的列"""
        for col in df.columns:
            col_str = str(col).strip()
            for keyword in keywords:
                if keyword in col_str:
                    return col
        return None
    
    def _format_date(self, value: Any) -> str:
        """格式化日期（只保留年月日）"""
        if pd.isna(value) or value == "":
            return ""

        try:
            if isinstance(value, pd.Timestamp):
                return value.strftime("%Y-%m-%d")
            elif isinstance(value, datetime):
                return value.strftime("%Y-%m-%d")
            else:
                text = str(value).strip()
                if " " in text:
                    return text.split(" ")[0]
                return text
        except (ValueError, TypeError, AttributeError):
            return str(value).strip()

    def import_single_match(self, file_path: str) -> Tuple[bool, str]:
        """
        导入单场联赛数据（追加模式）

        功能：
        1. 不清空现有数据
        2. 只处理场次数据sheet
        3. 不再从场次中收集新玩家，只更新已有成员的场次数据

        Args:
            file_path: Excel文件路径

        Returns:
            (是否成功, 消息)
        """
        if not os.path.exists(file_path):
            return False, f"文件不存在：{file_path}"

        try:
            excel_file = pd.ExcelFile(file_path)
            sheet_names = excel_file.sheet_names

            if len(sheet_names) < 1:
                return False, "Excel文件没有任何工作表"

            # 识别场次数据sheet（排除成员名单sheet）
            match_sheets = []
            excluded_keywords = ["成员", "退帮", "联赛数据", "联赛考勤", "汇总"]

            for sheet_name in sheet_names:
                # 检查是否是场次数据sheet
                is_excluded = any(keyword in sheet_name for keyword in excluded_keywords)
                if not is_excluded:
                    match_sheets.append(sheet_name)

            if not match_sheets:
                return False, "未找到场次数据sheet（请确保Excel包含场次数据表）"

            # 统计信息
            updated_matches = set()

            # 处理每个场次sheet（不再收集新玩家）
            for sheet_name in match_sheets:
                try:
                    df = pd.read_excel(file_path, sheet_name=sheet_name)
                    if df is None or df.empty:
                        continue

                    df.columns = df.columns.str.strip()

                    # 查找玩家名称列
                    name_col = self._find_column(df, COLUMN_KEYWORDS["玩家名称"])
                    if not name_col:
                        name_col = df.columns[0] if len(df.columns) > 0 else None

                    if not name_col:
                        continue

                    sect_col = self._find_column(df, COLUMN_KEYWORDS["门派"])

                    # 只更新已有成员的门派信息（如果为空）
                    for _, row in df.iterrows():
                        player_name = str(row[name_col]).strip()
                        if not player_name or player_name == "nan":
                            continue

                        # 只处理已在名单中的玩家
                        if player_name in self.data_service._members and sect_col and pd.notna(row.get(sect_col)):
                            existing = self.data_service._members[player_name]
                            if not existing.sect:
                                existing.sect = str(row.get(sect_col, "")).strip()

                except Exception as e:
                    logger.warning("扫描场次sheet %s 失败: %s", sheet_name, e, exc_info=True)
                    continue

            # 处理场次数据
            for sheet_name in match_sheets:
                self._import_match_sheet(file_path, sheet_name)
                updated_matches.add(sheet_name)

            # 重新计算所有统计数据
            self.data_service.recalculate_all_stats()

            # 为每个导入的场次创建沙盘配置
            self._create_match_configs_for_import()

            msg = f"导入成功！\n更新场次：{len(updated_matches)}场"

            return True, msg

        except Exception as e:
            return False, f"导入失败：{str(e)}"
