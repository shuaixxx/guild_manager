# -*- coding: utf-8 -*-
"""
Group statistics calculation helpers.
"""
from typing import Any, Dict, Iterable, List, Optional

from config import get_raw_data_value
from models.member import MemberData


PARTICIPATING_STATUSES = {"正常", "挂机"}


def calculate_group_stats(
    groups: List[str],
    active_members: Iterable[MemberData],
    latest_match: Optional[str],
) -> Dict[str, Dict[str, Any]]:
    """Calculate season and latest-match statistics for each group."""
    stats: Dict[str, Dict[str, Any]] = {}
    members_by_group = {group: [] for group in groups}

    for member in active_members:
        if member.group in members_by_group:
            members_by_group[member.group].append(member)

    for group in groups:
        members = members_by_group.get(group, [])
        team_count = len(members)

        season_total_score = 0
        season_total_kills = 0
        season_total_p_damage = 0
        season_total_b_damage = 0
        season_total_heal = 0
        season_total_assists = 0
        season_total_d_taken = 0
        season_valid_matches = 0

        for member in members:
            for record in member.match_records.values():
                if record.attendance.value not in PARTICIPATING_STATUSES:
                    continue

                season_total_score += record.score
                season_valid_matches += 1

                raw = record.raw_data
                season_total_kills += get_raw_data_value(raw, "kills", 0)
                season_total_p_damage += get_raw_data_value(raw, "p_damage", 0)
                season_total_b_damage += get_raw_data_value(raw, "b_damage", 0)
                season_total_heal += get_raw_data_value(raw, "healing", 0)
                season_total_assists += get_raw_data_value(raw, "assists", 0)
                season_total_d_taken += get_raw_data_value(raw, "d_taken", 0)

        season_avg_score = season_total_score / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_kills = season_total_kills / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_p_damage = season_total_p_damage / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_b_damage = season_total_b_damage / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_heal = season_total_heal / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_assists = season_total_assists / season_valid_matches if season_valid_matches > 0 else 0
        season_avg_d_taken = season_total_d_taken / season_valid_matches if season_valid_matches > 0 else 0

        last_total_score = 0
        last_total_kills = 0
        last_total_p_damage = 0
        last_total_b_damage = 0
        last_total_heal = 0
        last_total_assists = 0
        last_total_d_taken = 0

        if latest_match and team_count > 0:
            for member in members:
                record = member.match_records.get(latest_match)
                if not record or record.attendance.value not in PARTICIPATING_STATUSES:
                    continue

                last_total_score += record.score

                raw = record.raw_data
                last_total_kills += get_raw_data_value(raw, "kills", 0)
                last_total_p_damage += get_raw_data_value(raw, "p_damage", 0)
                last_total_b_damage += get_raw_data_value(raw, "b_damage", 0)
                last_total_heal += get_raw_data_value(raw, "healing", 0)
                last_total_assists += get_raw_data_value(raw, "assists", 0)
                last_total_d_taken += get_raw_data_value(raw, "d_taken", 0)

        last_avg_score = last_total_score / team_count if team_count > 0 else 0
        last_avg_kills = last_total_kills / team_count if team_count > 0 else 0
        last_avg_p_damage = last_total_p_damage / team_count if team_count > 0 else 0
        last_avg_b_damage = last_total_b_damage / team_count if team_count > 0 else 0
        last_avg_heal = last_total_heal / team_count if team_count > 0 else 0
        last_avg_assists = last_total_assists / team_count if team_count > 0 else 0
        last_avg_d_taken = last_total_d_taken / team_count if team_count > 0 else 0

        season_total_damage = season_total_p_damage + season_total_b_damage
        season_avg_damage = season_avg_p_damage + season_avg_b_damage
        last_total_damage = last_total_p_damage + last_total_b_damage
        last_avg_damage = last_avg_p_damage + last_avg_b_damage

        stats[group] = {
            "team_count": team_count,
            "season_avg_data": season_avg_score,
            "last_avg_data": last_avg_score,
            "season_total_score": season_total_score,
            "season_avg_score": season_avg_score,
            "last_total_score": last_total_score,
            "last_avg_score": last_avg_score,
            "season_total_kills": season_total_kills,
            "season_avg_kills": season_avg_kills,
            "last_total_kills": last_total_kills,
            "last_avg_kills": last_avg_kills,
            "season_total_p_damage": season_total_p_damage,
            "season_avg_p_damage": season_avg_p_damage,
            "last_total_p_damage": last_total_p_damage,
            "last_avg_p_damage": last_avg_p_damage,
            "season_total_b_damage": season_total_b_damage,
            "season_avg_b_damage": season_avg_b_damage,
            "last_total_b_damage": last_total_b_damage,
            "last_avg_b_damage": last_avg_b_damage,
            "season_total_damage": season_total_damage,
            "season_avg_damage": season_avg_damage,
            "last_total_damage": last_total_damage,
            "last_avg_damage": last_avg_damage,
            "season_total_heal": season_total_heal,
            "season_avg_heal": season_avg_heal,
            "last_total_heal": last_total_heal,
            "last_avg_heal": last_avg_heal,
            "season_total_assists": season_total_assists,
            "season_avg_assists": season_avg_assists,
            "last_total_assists": last_total_assists,
            "last_avg_assists": last_avg_assists,
            "season_total_d_taken": season_total_d_taken,
            "season_avg_d_taken": season_avg_d_taken,
            "last_total_d_taken": last_total_d_taken,
            "last_avg_d_taken": last_avg_d_taken,
        }

    return stats

