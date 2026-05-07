"""
视频分析结果适配层。

将真实分析器输出的原始结果转换为当前前端页面可直接消费的
`detection_results` 结构，优先保证字段稳定和向后兼容。
"""

from typing import Any, Dict, List


def build_default_result() -> Dict[str, Any]:
    """构建当前前端兼容的默认结果模板。"""
    return {
        "player_count": 0,
        "action_count": 0,
        "accuracy": 0.0,
        "max_points": 0,
        "max_assists": 0,
        "max_rebounds": 0,
        "team_field_goal_percentage": 0.0,
        "three_point_percentage": 0.0,
        "turnovers": 0,
        "player_stats": [],
        "team_stats": {
            "team_a": _build_empty_team_stats(),
            "team_b": _build_empty_team_stats(),
        },
        "actions_recognized": {},
        "tactics_recognized": {},
        "action_events": [],
        "tactic_events": [],
        "event_timeline": [],
        "ball_detection_summary": {
            "model_detections": 0,
            "rule_detections": 0,
            "candidate_frames": 0,
            "stable_ball_tracks": 0,
            "average_candidate_confidence": 0.0,
            "source_mix": "none",
            "ball_detected_by_model": False,
            "ball_detected_by_rule": False,
        },
        "possession_summary": {
            "handlers": [],
            "primary_handler": {},
            "handler_changes": 0,
            "supports_passing": False,
            "supports_dribbling": False,
            "supports_shooting": False,
        },
        "analysis_explanations": {
            "tactic_reasons": [],
            "player_role_reasons": [],
        },
        "result_reliability": {
            "level": "low",
            "label": "低",
            "description": "当前结果更适合作为辅助参考。",
        },
        "clip_effectiveness": "low",
        "is_low_value_clip": False,
        "clip_feedback": "",
        "suggested_next_step": "",
        "effectiveness_reasons": [],
        "diagnostics": {
            "total_frames": 0,
            "processed_frames": 0,
            "sampling_interval": 1,
            "player_detections": 0,
            "ball_detections": 0,
            "stable_tracks": 0,
            "action_candidates": 0,
            "tactic_candidates": 0,
            "low_value_reason": "",
            "confidence_summary": {
                "signal_level": "low",
                "tracking_confidence": 0.0,
                "action_confidence": 0.0,
                "summary": "",
            },
        },
        "analysis_summary": {
            "key_insights": [],
            "recommendations": [],
        },
        "team_comparison": {
            "leading_team": "",
            "score_gap": 0,
            "leaders": {},
            "summary": [],
        },
        "player_highlights": {
            "top_scorer": {},
            "top_playmaker": {},
            "top_ball_handler": {},
            "top_rebounder": {},
            "top_defender": {},
            "summary": [],
        },
        "total_frames": 0,
        "duration_seconds": 0,
        "players_detected": 0,
    }


def build_ball_detection_summary(
    analysis_results: Dict[str, Any],
    statistics: Dict[str, Any],
    runtime_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    default_summary = build_default_result()["ball_detection_summary"]
    analysis_summary = analysis_results.get("ball_detection_summary") or {}
    statistics_summary = statistics.get("ball_detection_summary") or {}
    runtime_summary = runtime_metadata.get("ball_detection_summary") or {}
    merged = {
        **default_summary,
        **statistics_summary,
        **runtime_summary,
        **analysis_summary,
    }
    merged["model_detections"] = _safe_int(merged.get("model_detections"))
    merged["rule_detections"] = _safe_int(merged.get("rule_detections"))
    merged["candidate_frames"] = _safe_int(merged.get("candidate_frames") or merged.get("ball_detections"))
    merged["stable_ball_tracks"] = _safe_int(merged.get("stable_ball_tracks"))
    merged["average_candidate_confidence"] = round(_safe_float(merged.get("average_candidate_confidence")), 4)
    merged["source_mix"] = merged.get("source_mix") or "none"
    merged["ball_detected_by_model"] = bool(merged.get("ball_detected_by_model") or merged["model_detections"] > 0)
    merged["ball_detected_by_rule"] = bool(merged.get("ball_detected_by_rule") or merged["rule_detections"] > 0)
    return merged


def build_possession_summary(
    analysis_results: Dict[str, Any],
    runtime_metadata: Dict[str, Any],
) -> Dict[str, Any]:
    default_summary = build_default_result()["possession_summary"]
    analysis_summary = analysis_results.get("possession_summary") or {}
    runtime_summary = runtime_metadata.get("possession_summary") or {}
    merged = {
        **default_summary,
        **runtime_summary,
        **analysis_summary,
    }
    handlers = merged.get("handlers")
    merged["handlers"] = handlers if isinstance(handlers, list) else []
    primary_handler = merged.get("primary_handler")
    merged["primary_handler"] = primary_handler if isinstance(primary_handler, dict) else {}
    merged["handler_changes"] = _safe_int(merged.get("handler_changes"))
    merged["supports_passing"] = bool(merged.get("supports_passing"))
    merged["supports_dribbling"] = bool(merged.get("supports_dribbling"))
    merged["supports_shooting"] = bool(merged.get("supports_shooting"))
    return merged


def format_analysis_result(analysis_results: Dict[str, Any], video_analysis=None) -> Dict[str, Any]:
    """
    将真实分析结果映射为当前前端所需结构。

    说明：
    - 优先保证字段完整
    - 暂时无法精确计算的字段使用保守默认值
    - 保留与当前模拟结果一致的字段风格
    """
    result = build_default_result()

    if not isinstance(analysis_results, dict):
        return result

    video_info = analysis_results.get("video_info") or {}
    statistics = analysis_results.get("statistics") or {}
    runtime_metadata = analysis_results.get("runtime_metadata") or {}
    if not isinstance(runtime_metadata, dict):
        runtime_metadata = {}
    action_stats = statistics.get("action_stats") or {}
    tracks = _coerce_dict_list(
        analysis_results.get("tracks") or statistics.get("player_summaries") or []
    )
    actions = analysis_results.get("actions") or []
    tactics = analysis_results.get("tactics") or []

    player_stats = _normalize_player_stats(
        enrich_player_behavior_metrics(
            format_player_stats(tracks),
            tactics,
        )
    )
    team_stats = _normalize_team_stats(format_team_stats(player_stats))
    actions_recognized = format_action_summary(actions or action_stats.get("action_counts") or {})
    tactics_recognized = format_tactic_summary(
        tactics or (statistics.get("tactic_stats") or {}).get("tactic_types") or {}
    )
    action_events = format_action_events(actions, video_info)
    tactic_events = format_tactic_events(tactics, video_info)
    ball_detection_summary = build_ball_detection_summary(
        analysis_results=analysis_results,
        statistics=statistics,
        runtime_metadata=runtime_metadata,
    )
    possession_summary = build_possession_summary(
        analysis_results=analysis_results,
        runtime_metadata=runtime_metadata,
    )
    analysis_explanations = build_analysis_explanations(
        player_stats=player_stats,
        actions_recognized=actions_recognized,
        tactics_recognized=tactics_recognized,
    )
    analysis_summary = format_analysis_summary(
        player_stats=player_stats,
        team_stats=team_stats,
        actions_recognized=actions_recognized,
        tactics_recognized=tactics_recognized,
    )
    team_comparison = format_team_comparison(team_stats)
    player_highlights = format_player_highlights(
        player_stats,
        tactics_recognized=tactics_recognized,
    )

    result["player_stats"] = player_stats
    result["team_stats"] = team_stats
    result["actions_recognized"] = actions_recognized
    result["tactics_recognized"] = tactics_recognized
    result["action_events"] = action_events
    result["tactic_events"] = tactic_events
    result["event_timeline"] = build_event_timeline(action_events, tactic_events)
    result["ball_detection_summary"] = ball_detection_summary
    result["possession_summary"] = possession_summary
    result["analysis_explanations"] = analysis_explanations
    result["analysis_summary"] = analysis_summary
    result["team_comparison"] = team_comparison
    result["player_highlights"] = player_highlights

    result["player_count"] = len(player_stats) or _safe_int(
        statistics.get("total_tracks_identified") or analysis_results.get("players_detected")
    )
    result["action_count"] = sum(actions_recognized.values()) or _safe_int(
        action_stats.get("total_actions") or statistics.get("total_actions_recognized")
    )
    result["players_detected"] = result["player_count"]
    result["total_frames"] = _safe_int(
        statistics.get("total_frames_processed") or video_info.get("frame_count")
    )
    result["duration_seconds"] = _safe_float(video_info.get("duration"))

    result["max_points"] = max((item["points"] for item in player_stats), default=0)
    result["max_assists"] = max((item["assists"] for item in player_stats), default=0)
    result["max_rebounds"] = max((item["rebounds"] for item in player_stats), default=0)

    result["team_field_goal_percentage"] = _to_ratio(
        (
            team_stats["team_a"]["field_goal_percentage"]
            + team_stats["team_b"]["field_goal_percentage"]
        )
        / 2
    )
    result["three_point_percentage"] = _to_ratio(
        (
            team_stats["team_a"]["three_point_percentage"]
            + team_stats["team_b"]["three_point_percentage"]
        )
        / 2
    )
    result["turnovers"] = (
        _safe_int(team_stats["team_a"]["turnovers"])
        + _safe_int(team_stats["team_b"]["turnovers"])
    )

    result["accuracy"] = estimate_accuracy(
        analysis_results=analysis_results,
        player_stats=player_stats,
        action_count=result["action_count"],
    )
    result["result_reliability"] = build_result_reliability(
        accuracy=result["accuracy"],
        action_events=action_events,
        tactic_events=tactic_events,
    )
    clip_effectiveness = build_clip_effectiveness(
        player_count=result["player_count"],
        action_count=result["action_count"],
        actions_recognized=actions_recognized,
        tactics_recognized=tactics_recognized,
        player_stats=player_stats,
        event_timeline=result["event_timeline"],
    )
    result["clip_effectiveness"] = clip_effectiveness["level"]
    result["is_low_value_clip"] = clip_effectiveness["is_low_value_clip"]
    result["clip_feedback"] = clip_effectiveness["clip_feedback"]
    result["suggested_next_step"] = clip_effectiveness["suggested_next_step"]
    result["effectiveness_reasons"] = clip_effectiveness["effectiveness_reasons"]
    result["diagnostics"] = build_analysis_diagnostics(
        analysis_results=analysis_results,
        runtime_metadata=runtime_metadata,
        player_stats=player_stats,
        actions_recognized=actions_recognized,
        tactics_recognized=tactics_recognized,
        event_timeline=result["event_timeline"],
        clip_effectiveness=clip_effectiveness,
    )

    return result


def format_player_stats(tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从轨迹结果构建前端兼容的球员统计列表。"""
    player_stats: List[Dict[str, Any]] = []

    prioritized_tracks = sorted(tracks, key=_build_track_priority, reverse=True)

    for index, track in enumerate(prioritized_tracks[:10]):
        if not isinstance(track, dict):
            continue
        player_number = _safe_int(track.get("track_id") or track.get("id") or index + 1)
        field_goal_made = _safe_int(track.get("field_goal_made"))
        field_goal_attempted = _safe_int(track.get("field_goal_attempted"))
        three_point_made = _safe_int(track.get("three_point_made"))
        three_point_attempted = _safe_int(track.get("three_point_attempted"))
        free_throw_made = _safe_int(track.get("free_throw_made"))
        free_throw_attempted = _safe_int(track.get("free_throw_attempted"))

        points = _safe_int(track.get("points"))
        if points == 0:
            two_point_made = max(0, field_goal_made - three_point_made)
            points = two_point_made * 2 + three_point_made * 3 + free_throw_made

        team = track.get("team")
        if team not in {"team_a", "team_b"}:
            team = _determine_team_from_track(track, index)

        rebounds = _safe_int(track.get("rebounds"))
        assists = _safe_int(track.get("assists"))
        steals = _safe_int(track.get("steals"))
        blocks = _safe_int(track.get("blocks"))
        trajectory_points = _safe_int(track.get("trajectory_points"))
        average_speed = round(_safe_float(track.get("average_speed")), 2)
        max_speed = round(_safe_float(track.get("max_speed")), 2)
        total_distance = round(_safe_float(track.get("total_distance")), 2)
        raw_action_counts = track.get("action_counts") if isinstance(track.get("action_counts"), dict) else {}
        action_counts = {
            "pass": _safe_int(raw_action_counts.get("pass")),
            "shoot": _safe_int(raw_action_counts.get("shoot")),
            "dribble": _safe_int(raw_action_counts.get("dribble")),
            "rebound": _safe_int(raw_action_counts.get("rebound")),
            "steal": _safe_int(raw_action_counts.get("steal")),
            "block": _safe_int(raw_action_counts.get("block")),
        }

        player_stats.append(
            {
                "player_number": player_number,
                "player_name": track.get("player_name") or f"Player {player_number}",
                "team": team,
                "points": points,
                "rebounds": rebounds,
                "assists": assists,
                "steals": steals,
                "blocks": blocks,
                "field_goal_made": field_goal_made,
                "field_goal_attempted": field_goal_attempted,
                "three_point_made": three_point_made,
                "three_point_attempted": three_point_attempted,
                "free_throw_made": free_throw_made,
                "free_throw_attempted": free_throw_attempted,
                "field_goal_percentage": _calculate_ratio(field_goal_made, field_goal_attempted),
                "shot_attempts": max(field_goal_attempted, action_counts["shoot"]),
                "pass_initiations": action_counts["pass"],
                "ball_advances": action_counts["dribble"],
                "action_involvement": sum(action_counts.values()),
                "trajectory_points": trajectory_points,
                "average_speed": average_speed,
                "max_speed": max_speed,
                "total_distance": total_distance,
                "fast_break_involvement": 0,
                "tactic_involvement": 0,
                "action_counts": action_counts,
            }
        )

    return player_stats


def enrich_player_behavior_metrics(
    player_stats: List[Dict[str, Any]],
    tactics: Any,
) -> List[Dict[str, Any]]:
    """补充更贴近当前识别能力的行为型球员指标。"""
    if not player_stats:
        return player_stats

    tactic_participation: Dict[int, Dict[str, int]] = {}
    if isinstance(tactics, list):
        for tactic in tactics:
            if not isinstance(tactic, dict):
                continue
            tactic_type = str(tactic.get("tactic_type") or tactic.get("type") or "unknown")
            participants = tactic.get("participants") or []
            for participant in participants:
                participant_id = _safe_int(participant)
                if participant_id <= 0:
                    continue
                counts = tactic_participation.setdefault(
                    participant_id,
                    {
                        "fast_break_involvement": 0,
                        "tactic_involvement": 0,
                    },
                )
                counts["tactic_involvement"] += 1
                if tactic_type == "fast_break":
                    counts["fast_break_involvement"] += 1

    for player in player_stats:
        player_number = _safe_int(player.get("player_number"))
        tactic_counts = tactic_participation.get(
            player_number,
            {
                "fast_break_involvement": 0,
                "tactic_involvement": 0,
            },
        )
        player["shot_attempts"] = max(
            _safe_int(player.get("shot_attempts")),
            _safe_int(player.get("field_goal_attempted")),
        )
        player["pass_initiations"] = max(
            _safe_int(player.get("pass_initiations")),
            _safe_int((player.get("action_counts") or {}).get("pass")),
        )
        player["ball_advances"] = max(
            _safe_int(player.get("ball_advances")),
            _safe_int((player.get("action_counts") or {}).get("dribble")),
        )
        player["action_involvement"] = max(
            _safe_int(player.get("action_involvement")),
            sum(_safe_int(value) for value in (player.get("action_counts") or {}).values()),
        )
        player["fast_break_involvement"] = tactic_counts["fast_break_involvement"]
        player["tactic_involvement"] = tactic_counts["tactic_involvement"]

    return player_stats


def format_team_stats(player_stats: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """按球队聚合球员统计。"""
    team_stats = {
        "team_a": _build_empty_team_stats(),
        "team_b": _build_empty_team_stats(),
    }

    for player in player_stats:
        team_key = player.get("team") if player.get("team") in team_stats else "team_a"
        current = team_stats[team_key]
        current["points"] += _safe_int(player.get("points"))
        current["field_goal_made"] += _safe_int(player.get("field_goal_made"))
        current["field_goal_attempted"] += _safe_int(player.get("field_goal_attempted"))
        current["three_point_made"] += _safe_int(player.get("three_point_made"))
        current["three_point_attempted"] += _safe_int(player.get("three_point_attempted"))
        current["free_throw_made"] += _safe_int(player.get("free_throw_made"))
        current["free_throw_attempted"] += _safe_int(player.get("free_throw_attempted"))
        current["rebounds"] += _safe_int(player.get("rebounds"))
        current["assists"] += _safe_int(player.get("assists"))
        current["steals"] += _safe_int(player.get("steals"))
        current["blocks"] += _safe_int(player.get("blocks"))

    for current in team_stats.values():
        current["field_goal_percentage"] = _calculate_percent(
            current["field_goal_made"], current["field_goal_attempted"]
        )
        current["three_point_percentage"] = _calculate_percent(
            current["three_point_made"], current["three_point_attempted"]
        )
        current["free_throw_percentage"] = _calculate_percent(
            current["free_throw_made"], current["free_throw_attempted"]
        )
        current["turnovers"] = max(5, current["assists"] // 2)

    return team_stats


def format_action_summary(actions: Any) -> Dict[str, int]:
    """将动作列表或动作字典统一汇总为计数字典。"""
    action_aliases = {
        "pass": "passing",
        "shoot": "shooting",
        "dribble": "dribbling",
    }

    if isinstance(actions, dict):
        normalized: Dict[str, int] = {}
        for key, value in actions.items():
            normalized_key = action_aliases.get(str(key), str(key))
            normalized[normalized_key] = normalized.get(normalized_key, 0) + _safe_int(value)
        return normalized

    if not isinstance(actions, list):
        return {}

    summary: Dict[str, int] = {}
    for action in actions:
        if not isinstance(action, dict):
            continue
        action_type = action.get("action_type") or action.get("type") or "unknown"
        action_type = action_aliases.get(str(action_type), str(action_type))
        summary[action_type] = summary.get(action_type, 0) + 1
    return summary


def format_tactic_summary(tactics: Any) -> Dict[str, int]:
    """将战术列表或战术字典统一汇总为计数字典。"""
    tactic_aliases = {
        "pick_and_roll": "pick_and_roll",
        "fast_break": "fast_break",
        "zone_defense": "zone_defense",
        "man_to_man": "man_to_man",
        "isolation": "isolation",
    }

    if isinstance(tactics, dict):
        normalized: Dict[str, int] = {}
        for key, value in tactics.items():
            normalized_key = tactic_aliases.get(str(key), str(key))
            normalized[normalized_key] = normalized.get(normalized_key, 0) + _safe_int(value)
        return normalized

    if not isinstance(tactics, list):
        return {}

    summary: Dict[str, int] = {}
    for tactic in tactics:
        if not isinstance(tactic, dict):
            continue
        tactic_type = tactic.get("tactic_type") or tactic.get("type") or "unknown"
        tactic_type = tactic_aliases.get(str(tactic_type), str(tactic_type))
        summary[tactic_type] = summary.get(tactic_type, 0) + 1
    return summary


def format_action_events(actions: Any, video_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """将动作结果转换为前端可直接消费的时间事件。"""
    if not isinstance(actions, list):
        return []

    fps = _safe_float(video_info.get("fps")) or 0.0
    events: List[Dict[str, Any]] = []
    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            continue

        action_type = str(action.get("action_type") or action.get("type") or "unknown")
        start_frame = _safe_int(action.get("start_frame"))
        end_frame = _safe_int(action.get("end_frame") or start_frame)
        start_seconds = _frame_to_seconds(start_frame, fps)
        end_seconds = _frame_to_seconds(end_frame, fps)

        events.append(
            {
                "id": f"action-{index + 1}",
                "kind": "action",
                "event_type": action_type,
                "label": _get_action_event_label(action_type),
                "description": _build_action_event_description(action),
                "start_frame": start_frame,
                "end_frame": end_frame,
                "start_time_seconds": start_seconds,
                "end_time_seconds": end_seconds,
                "seek_seconds": start_seconds,
                "seek_time_seconds": start_seconds,
                "time_label": _format_time_range_label(start_seconds, end_seconds),
                "confidence": round(_safe_float(action.get("confidence")), 2),
                "reliability_level": _classify_reliability(_safe_float(action.get("confidence"))),
                "reliability_label": _get_reliability_label(_classify_reliability(_safe_float(action.get("confidence")))),
                "participants": action.get("participants") or [],
            }
        )

    return events


def format_tactic_events(tactics: Any, video_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """将战术结果转换为前端可直接消费的时间事件。"""
    if not isinstance(tactics, list):
        return []

    fps = _safe_float(video_info.get("fps")) or 0.0
    events: List[Dict[str, Any]] = []
    for index, tactic in enumerate(tactics):
        if not isinstance(tactic, dict):
            continue

        tactic_type = str(tactic.get("tactic_type") or tactic.get("type") or "unknown")
        start_frame = _safe_int(tactic.get("start_frame"))
        end_frame = _safe_int(tactic.get("end_frame") or start_frame)
        start_seconds = _frame_to_seconds(start_frame, fps)
        end_seconds = _frame_to_seconds(end_frame, fps)

        events.append(
            {
                "id": f"tactic-{index + 1}",
                "kind": "tactic",
                "event_type": tactic_type,
                "label": _get_tactic_event_label(tactic_type),
                "description": tactic.get("description") or _get_tactic_event_label(tactic_type),
                "start_frame": start_frame,
                "end_frame": end_frame,
                "start_time_seconds": start_seconds,
                "end_time_seconds": end_seconds,
                "seek_seconds": start_seconds,
                "seek_time_seconds": start_seconds,
                "time_label": _format_time_range_label(start_seconds, end_seconds),
                "confidence": round(_safe_float(tactic.get("confidence")), 2),
                "reliability_level": _classify_reliability(_safe_float(tactic.get("confidence"))),
                "reliability_label": _get_reliability_label(_classify_reliability(_safe_float(tactic.get("confidence")))),
                "participants": tactic.get("participants") or [],
            }
        )

    return events


def build_event_timeline(
    action_events: List[Dict[str, Any]],
    tactic_events: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """合并动作与战术事件，形成统一时间轴。"""
    timeline = [*action_events, *tactic_events]
    return sorted(
        timeline,
        key=lambda item: (
            _safe_float(item.get("seek_seconds") or item.get("seek_time_seconds")),
            0 if item.get("kind") == "action" else 1,
            str(item.get("event_type") or ""),
        ),
    )


def build_analysis_explanations(
    player_stats: List[Dict[str, Any]],
    actions_recognized: Dict[str, int],
    tactics_recognized: Dict[str, int],
) -> Dict[str, List[Dict[str, str]]]:
    """生成结构化解释文本，说明为什么会得出当前判断。"""
    tactic_reasons: List[Dict[str, str]] = []
    player_role_reasons: List[Dict[str, str]] = []

    top_passer = max(
        player_stats,
        key=lambda item: _safe_int(item.get("pass_initiations")) + _safe_int(item.get("assists")),
        default={},
    )
    top_shooter = max(
        player_stats,
        key=lambda item: _safe_int(item.get("shot_attempts")) + _safe_int((item.get("action_counts") or {}).get("shoot")),
        default={},
    )
    top_ball_handler = max(
        player_stats,
        key=lambda item: _safe_int(item.get("ball_advances")) + _safe_int((item.get("action_counts") or {}).get("dribble")),
        default={},
    )

    if tactics_recognized.get("fast_break", 0) > 0:
        tactic_reasons.append(
            {
                "label": "为何判断为 fast_break",
                "reason": (
                    f"当前片段识别到传球后快速衔接出手，并且由"
                    f"{top_passer.get('player_name', '发起球员')}发起推进、"
                    f"{top_shooter.get('player_name', '终结球员')}完成终结，符合快攻推进的短时序特征。"
                ),
            }
        )
    if tactics_recognized.get("isolation", 0) > 0:
        tactic_reasons.append(
            {
                "label": "为何判断为 isolation",
                "reason": (
                    f"{top_ball_handler.get('player_name', '持球球员')}在片段中承担了更多持球推进，"
                    "并在短时间内持续主导进攻处理，因此被解释为单打发起。"
                ),
            }
        )
    if tactics_recognized.get("pick_and_roll", 0) > 0:
        tactic_reasons.append(
            {
                "label": "为何判断为 pick_and_roll",
                "reason": "当前片段中同时出现持球推进与配合推进特征，系统据此给出挡拆候选判断。"
            }
        )

    if _safe_int(top_passer.get("pass_initiations")) > 0 or _safe_int(top_passer.get("assists")) > 0:
        player_role_reasons.append(
            {
                "label": "为何判断为主要组织点",
                "reason": (
                    f"{top_passer.get('player_name', '该球员')}在当前片段中发起了"
                    f"{_safe_int(top_passer.get('pass_initiations'))}次传球，"
                    f"并贡献了{_safe_int(top_passer.get('assists'))}次助攻参考，因此被视为主要组织点。"
                ),
            }
        )
    if _safe_int(top_shooter.get("shot_attempts")) > 0:
        player_role_reasons.append(
            {
                "label": "为何判断为主要终结点",
                "reason": (
                    f"{top_shooter.get('player_name', '该球员')}在当前片段中承担了"
                    f"{_safe_int(top_shooter.get('shot_attempts'))}次出手尝试，"
                    "因此被视为主要终结点。"
                ),
            }
        )
    if _safe_int(top_ball_handler.get("ball_advances")) > 0:
        player_role_reasons.append(
            {
                "label": "为何判断为持球推进点",
                "reason": (
                    f"{top_ball_handler.get('player_name', '该球员')}在当前片段中承担了"
                    f"{_safe_int(top_ball_handler.get('ball_advances'))}次持球推进，"
                    "因此被视为主要持球推进点。"
                ),
            }
        )

    return {
        "tactic_reasons": tactic_reasons,
        "player_role_reasons": player_role_reasons,
    }


def format_analysis_summary(
    player_stats: List[Dict[str, Any]],
    team_stats: Dict[str, Dict[str, Any]],
    actions_recognized: Dict[str, int],
    tactics_recognized: Dict[str, int],
) -> Dict[str, List[str]]:
    """生成更贴近篮球场景的分析摘要。"""
    key_insights: List[str] = []
    recommendations: List[str] = []
    player_count = len(player_stats)
    action_count = sum(actions_recognized.values())

    if player_count > 0:
        key_insights.append(f"本片段共识别到 {player_count} 名球员。")
    if action_count > 0:
        key_insights.append(f"本片段共识别到 {action_count} 次篮球动作。")

    if player_stats:
        top_scorer = max(player_stats, key=lambda item: _safe_int(item.get("points")))
        top_playmaker = max(player_stats, key=lambda item: _safe_int(item.get("assists")))
        top_rebounder = max(player_stats, key=lambda item: _safe_int(item.get("rebounds")))
        top_ball_handler = max(
            player_stats,
            key=lambda item: (
                _safe_int((item.get("action_counts") or {}).get("dribble")),
                _safe_int((item.get("action_counts") or {}).get("shoot")),
                _safe_float(item.get("total_distance")),
            ),
        )

        if _safe_int(top_scorer.get("points")) > 0:
            key_insights.append(
                f"{top_scorer.get('player_name', '该球员')}是当前片段的主要得分点，得到 "
                f"{_safe_int(top_scorer.get('points'))} 分。"
            )
        if _safe_int(top_playmaker.get("assists")) >= 3:
            key_insights.append(
                f"{top_playmaker.get('player_name', '该球员')}在组织端更活跃，贡献 "
                f"{_safe_int(top_playmaker.get('assists'))} 次助攻。"
            )
        if _safe_int(top_rebounder.get("rebounds")) >= 5:
            key_insights.append(
                f"{top_rebounder.get('player_name', '该球员')}在篮板保护上表现突出，拿到 "
                f"{_safe_int(top_rebounder.get('rebounds'))} 个篮板。"
            )
        elif actions_recognized.get("shooting", 0) > 0:
            top_shooter = max(
                player_stats,
                key=lambda item: _safe_int((item.get("action_counts") or {}).get("shoot")),
            )
            if _safe_int((top_shooter.get("action_counts") or {}).get("shoot")) > 0:
                key_insights.append(
                    f"{top_shooter.get('player_name', '该球员')}在当前片段中承担了主要终结尝试。"
                )
        elif sum(_safe_int(item.get("points")) for item in player_stats) == 0:
            top_mover = max(player_stats, key=lambda item: _safe_float(item.get("total_distance")))
            if _safe_float(top_mover.get("total_distance")) > 0:
                key_insights.append(
                    f"{top_mover.get('player_name', '该球员')}在跑动活跃度上更突出，累计移动约 "
                    f"{round(_safe_float(top_mover.get('total_distance')), 1)} 像素。"
                )

    team_a = team_stats.get("team_a") or _build_empty_team_stats()
    team_b = team_stats.get("team_b") or _build_empty_team_stats()
    total_points = _safe_int(team_a.get("points")) + _safe_int(team_b.get("points"))
    combined_turnovers = _safe_int(team_a.get("turnovers")) + _safe_int(team_b.get("turnovers"))
    average_fg_pct = (
        _safe_float(team_a.get("field_goal_percentage")) + _safe_float(team_b.get("field_goal_percentage"))
    ) / 2
    average_three_pct = (
        _safe_float(team_a.get("three_point_percentage")) + _safe_float(team_b.get("three_point_percentage"))
    ) / 2

    if total_points >= 40:
        key_insights.append("当前片段整体进攻活跃度较高。")
    if average_fg_pct >= 45:
        key_insights.append("当前片段整体投篮效率较好。")
    elif average_fg_pct > 0:
        recommendations.append("建议通过创造更清晰的出手机会来提升整体投篮效率。")

    if average_three_pct >= 35:
        key_insights.append("外线投射对当前片段进攻形成了正向贡献。")
    elif average_three_pct > 0:
        recommendations.append("建议优化外线出手选择和空间站位，提升三分效率。")

    if combined_turnovers >= 12:
        key_insights.append("当前片段的控球稳定性存在一定压力。")
        recommendations.append("建议通过简化第一传决策和优化空间分布来减少失误。")

    if actions_recognized.get("shooting", 0) > 0:
        key_insights.append("片段中存在较明确的投篮行为。")
        recommendations.append("建议结合回放进一步评估出手选择和终结质量。")
    if actions_recognized.get("passing", 0) > 0:
        key_insights.append("片段中识别到较明显的传球配合。")
        if actions_recognized.get("passing", 0) >= max(2, actions_recognized.get("shooting", 0)):
            key_insights.append("球的转移是当前回合推进的重要组成部分。")
        top_passer = max(
            player_stats,
            key=lambda item: _safe_int((item.get("action_counts") or {}).get("pass")),
            default={},
        )
        if _safe_int((top_passer.get("action_counts") or {}).get("pass")) > 0:
            key_insights.append(
                f"{top_passer.get('player_name', '该球员')}在球的转移中承担了更多发起任务。"
            )
        recommendations.append("建议结合空间和传导效率继续优化球的转移。")
    if actions_recognized.get("dribbling", 0) > 0:
        key_insights.append("片段中运球发起和持球处理较为频繁。")
        if _safe_int((top_ball_handler.get("action_counts") or {}).get("dribble")) > 0:
            key_insights.append(
                f"{top_ball_handler.get('player_name', '该球员')}承担了更多持球推进任务。"
            )
        if actions_recognized.get("dribbling", 0) > actions_recognized.get("passing", 0):
            recommendations.append("建议在持球创造与快速出球之间找到更好的平衡。")

    if tactics_recognized.get("fast_break", 0) > 0:
        key_insights.append("片段中识别到快攻推进迹象。")
        top_passer = max(
            player_stats,
            key=lambda item: _safe_int((item.get("action_counts") or {}).get("pass")),
            default={},
        )
        top_shooter = max(
            player_stats,
            key=lambda item: _safe_int((item.get("action_counts") or {}).get("shoot")),
            default={},
        )
        if (
            _safe_int((top_passer.get("action_counts") or {}).get("pass")) > 0
            and _safe_int((top_shooter.get("action_counts") or {}).get("shoot")) > 0
        ):
            key_insights.append(
                f"这次快攻更多由{top_passer.get('player_name', '该球员')}发起，并由"
                f"{top_shooter.get('player_name', '该球员')}完成终结。"
            )
        recommendations.append("建议结合回放关注快攻落位和终结效率。")
    if tactics_recognized.get("pick_and_roll", 0) > 0:
        key_insights.append("片段中识别到挡拆配合迹象。")
        recommendations.append("建议继续评估挡拆后的出球选择和顺下时机。")
    if tactics_recognized.get("zone_defense", 0) > 0:
        key_insights.append("片段中出现了区域联防站位特征。")
        recommendations.append("建议关注区域轮转与弱侧补位的及时性。")
    if tactics_recognized.get("isolation", 0) > 0:
        key_insights.append("片段中存在较明显的单打处理。")
        if _safe_int((top_ball_handler.get("action_counts") or {}).get("dribble")) > 0:
            key_insights.append(
                f"{top_ball_handler.get('player_name', '该球员')}在当前片段承担了更多持球单打发起。"
            )
        recommendations.append("建议平衡单打发起和外线接应，避免进攻停滞。")

    if action_count == 0 and total_points == 0 and player_stats:
        average_movement = sum(_safe_float(item.get("total_distance")) for item in player_stats) / max(player_count, 1)
        if average_movement > 0:
            key_insights.append("当前片段已完成基础目标检测与轨迹分析，但动作事件识别仍较少。")
            recommendations.append("建议适当缩小采样间隔或增加连续片段，以提升动作识别密度。")

    if not recommendations:
        recommendations.append("建议继续积累更稳定的视频样本，以便进行更深入的分析。")

    key_insights = _deduplicate_text_items(key_insights)
    recommendations = _deduplicate_text_items(recommendations)

    return {
        "key_insights": key_insights,
        "recommendations": recommendations,
    }


def format_team_comparison(team_stats: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """生成球队层面的对比摘要。"""
    team_a = team_stats.get("team_a") or _build_empty_team_stats()
    team_b = team_stats.get("team_b") or _build_empty_team_stats()

    leaders = {
        "points": _compare_team_metric(team_a, team_b, "points"),
        "field_goal_percentage": _compare_team_metric(team_a, team_b, "field_goal_percentage"),
        "three_point_percentage": _compare_team_metric(team_a, team_b, "three_point_percentage"),
        "assists": _compare_team_metric(team_a, team_b, "assists"),
        "rebounds": _compare_team_metric(team_a, team_b, "rebounds"),
        "turnovers": _compare_team_metric(team_a, team_b, "turnovers", lower_is_better=True),
        "steals": _compare_team_metric(team_a, team_b, "steals"),
        "blocks": _compare_team_metric(team_a, team_b, "blocks"),
    }

    score_a = _safe_int(team_a.get("points"))
    score_b = _safe_int(team_b.get("points"))
    if score_a > score_b:
        leading_team = "team_a"
    elif score_b > score_a:
        leading_team = "team_b"
    else:
        leading_team = "tie"

    summary: List[str] = []
    if leading_team == "team_a":
        summary.append(f"A队在当前片段中得分领先 {score_a - score_b} 分。")
    elif leading_team == "team_b":
        summary.append(f"B队在当前片段中得分领先 {score_b - score_a} 分。")
    else:
        summary.append("当前片段两队在得分端表现接近。")

    if leaders["field_goal_percentage"]["leader"] != "tie":
        summary.append(
            f"{_format_team_label(leaders['field_goal_percentage']['leader'])}在投篮效率上更占优。"
        )
    if leaders["assists"]["leader"] != "tie":
        summary.append(
            f"{_format_team_label(leaders['assists']['leader'])}在传导和组织上更流畅。"
        )
    if leaders["turnovers"]["leader"] != "tie":
        summary.append(
            f"{_format_team_label(leaders['turnovers']['leader'])}在控球稳定性上表现更好。"
        )

    return {
        "leading_team": leading_team,
        "score_gap": abs(score_a - score_b),
        "leaders": leaders,
        "summary": _deduplicate_text_items(summary),
    }


def format_player_highlights(
    player_stats: List[Dict[str, Any]],
    tactics_recognized: Dict[str, int] | None = None,
) -> Dict[str, Any]:
    """生成球员层面的亮点摘要。"""
    if not player_stats:
        return {
            "top_scorer": {},
            "top_playmaker": {},
            "top_ball_handler": {},
            "top_rebounder": {},
            "top_defender": {},
            "summary": [],
        }

    tactics_recognized = tactics_recognized or {}

    top_scorer = max(
        player_stats,
        key=lambda item: (
            _safe_int(item.get("points")),
            _safe_int((item.get("action_counts") or {}).get("shoot")),
            _safe_int(item.get("field_goal_attempted")),
        ),
    )
    top_playmaker = max(
        player_stats,
        key=lambda item: (
            _safe_int(item.get("assists")),
            _safe_int((item.get("action_counts") or {}).get("pass")),
        ),
    )
    top_ball_handler = max(
        player_stats,
        key=lambda item: (
            _safe_int((item.get("action_counts") or {}).get("dribble")),
            _safe_float(item.get("total_distance")),
        ),
    )
    top_rebounder = max(player_stats, key=lambda item: _safe_int(item.get("rebounds")))
    top_defender = max(
        player_stats,
        key=lambda item: _safe_int(item.get("steals")) + _safe_int(item.get("blocks")),
    )

    summary = []
    if _safe_int(top_scorer.get("points")) > 0:
        summary.append(
            f"{top_scorer.get('player_name', '该球员')}是当前片段的主要得分点，得到 "
            f"{_safe_int(top_scorer.get('points'))} 分。"
        )
    if _safe_int(top_playmaker.get("assists")) > 0:
        summary.append(
            f"{top_playmaker.get('player_name', '该球员')}承担了更多组织任务，送出 "
            f"{_safe_int(top_playmaker.get('assists'))} 次助攻。"
        )
    elif _safe_int((top_playmaker.get("action_counts") or {}).get("pass")) > 0:
        summary.append(
            f"{top_playmaker.get('player_name', '该球员')}在球的转移与发起上表现较为主动。"
        )
    if _safe_int(top_rebounder.get("rebounds")) > 0:
        summary.append(
            f"{top_rebounder.get('player_name', '该球员')}在篮板端更具影响力，拿到 "
            f"{_safe_int(top_rebounder.get('rebounds'))} 个篮板。"
        )
    elif _safe_int((top_scorer.get("action_counts") or {}).get("shoot")) > 0:
        summary.append(
            f"{top_scorer.get('player_name', '该球员')}在终结环节中承担了主要出手尝试。"
        )
    if _safe_int((top_ball_handler.get("action_counts") or {}).get("dribble")) > 0:
        summary.append(
            f"{top_ball_handler.get('player_name', '该球员')}在持球推进和运球发起上更为活跃。"
        )
    elif _safe_float(top_rebounder.get("total_distance")) > 0:
        summary.append(
            f"{top_rebounder.get('player_name', '该球员')}在当前片段跑动更积极，累计移动约 "
            f"{round(_safe_float(top_rebounder.get('total_distance')), 1)} 像素。"
        )

    if (
        tactics_recognized.get("fast_break", 0) > 0
        and _safe_int((top_playmaker.get("action_counts") or {}).get("pass")) > 0
        and _safe_int((top_scorer.get("action_counts") or {}).get("shoot")) > 0
    ):
        summary.append(
            f"快攻推进更多由{top_playmaker.get('player_name', '该球员')}发起，"
            f"并由{top_scorer.get('player_name', '该球员')}完成终结。"
        )
    if (
        tactics_recognized.get("isolation", 0) > 0
        and _safe_int((top_ball_handler.get("action_counts") or {}).get("dribble")) > 0
    ):
        summary.append(
            f"{top_ball_handler.get('player_name', '该球员')}在当前片段承担了更多持球单打发起。"
        )

    defender_score = _safe_int(top_defender.get("steals")) + _safe_int(top_defender.get("blocks"))
    if defender_score > 0:
        summary.append(
            f"{top_defender.get('player_name', '该球员')}在防守端表现突出，贡献 "
            f"{_safe_int(top_defender.get('steals'))} 次抢断和 "
            f"{_safe_int(top_defender.get('blocks'))} 次盖帽。"
        )

    return {
        "top_scorer": (
            _build_highlight_entry(top_scorer, "points")
            if _safe_int(top_scorer.get("points")) > 0
            else _build_highlight_entry_with_threshold(top_scorer, "field_goal_attempted")
        ),
        "top_playmaker": (
            _build_highlight_entry(top_playmaker, "assists")
            if _safe_int(top_playmaker.get("assists")) > 0
            else _build_custom_highlight_entry(
                top_playmaker,
                metric="passes",
                value=_safe_int((top_playmaker.get("action_counts") or {}).get("pass")),
            )
        ),
        "top_ball_handler": _build_highlight_entry(top_ball_handler, "dribbles"),
        "top_rebounder": _build_highlight_entry_with_threshold(top_rebounder, "rebounds"),
        "top_defender": (
            {
                **_build_highlight_entry_with_threshold(
                    {
                        **top_defender,
                        "steals": _safe_int(top_defender.get("steals")) + _safe_int(top_defender.get("blocks")),
                    },
                    "steals",
                ),
                "secondary_metric": "blocks",
                "secondary_value": _safe_int(top_defender.get("blocks")),
            }
            if (_safe_int(top_defender.get("steals")) + _safe_int(top_defender.get("blocks"))) > 0
            else {}
        ),
        "summary": _deduplicate_text_items(summary),
    }


def estimate_accuracy(
    analysis_results: Dict[str, Any],
    player_stats: List[Dict[str, Any]],
    action_count: int,
) -> float:
    """为当前前端结构提供基于真实输出质量的保守估算值。"""
    player_count = len(player_stats)
    if player_count <= 0:
        return 0.0

    statistics = analysis_results.get("statistics") or {}
    tracks = _coerce_dict_list(
        analysis_results.get("tracks") or statistics.get("player_summaries") or []
    )
    actions = analysis_results.get("actions") or []
    tracking_stats = statistics.get("tracking_stats") or {}

    latest_confidences = [
        _safe_float(track.get("latest_confidence"))
        for track in tracks
        if _safe_float(track.get("latest_confidence")) > 0
    ]
    if not latest_confidences:
        average_latest_confidence = _safe_float(tracking_stats.get("average_latest_confidence"))
        if average_latest_confidence > 0:
            latest_confidences = [average_latest_confidence]
    average_track_confidence = (
        sum(latest_confidences) / len(latest_confidences) if latest_confidences else 0.65
    )

    action_confidences = []
    if isinstance(actions, list):
        action_confidences = [
            _safe_float(action.get("confidence"))
            for action in actions
            if isinstance(action, dict) and _safe_float(action.get("confidence")) > 0
        ]
    if not action_confidences:
        action_stats = statistics.get("action_stats") or {}
        average_action_confidence = _safe_float(action_stats.get("average_confidence"))
        if average_action_confidence > 0:
            action_confidences = [average_action_confidence]
    average_action_confidence = (
        sum(action_confidences) / len(action_confidences) if action_confidences else 0.6
    )

    active_tracks = _safe_int(tracking_stats.get("active_tracks"))
    tracked_players = _safe_int(tracking_stats.get("player_tracks")) or player_count
    track_stability = (
        min(active_tracks / tracked_players, 1.0)
        if tracked_players > 0 and active_tracks > 0
        else 0.75
    )
    action_coverage = min(action_count / max(player_count, 1), 1.0)

    estimated = (
        average_track_confidence * 0.45
        + average_action_confidence * 0.25
        + track_stability * 0.2
        + action_coverage * 0.1
    )
    return round(max(0.0, min(estimated, 0.99)), 4)


def _build_empty_team_stats() -> Dict[str, Any]:
    return {
        "points": 0,
        "field_goal_made": 0,
        "field_goal_attempted": 0,
        "field_goal_percentage": 0.0,
        "three_point_made": 0,
        "three_point_attempted": 0,
        "three_point_percentage": 0.0,
        "free_throw_made": 0,
        "free_throw_attempted": 0,
        "free_throw_percentage": 0.0,
        "rebounds": 0,
        "assists": 0,
        "turnovers": 0,
        "steals": 0,
        "blocks": 0,
    }


def _coerce_dict_list(items: Any) -> List[Dict[str, Any]]:
    if isinstance(items, dict):
        return [items]
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def _normalize_player_stats(player_stats: Any) -> List[Dict[str, Any]]:
    if not isinstance(player_stats, list):
        return []

    normalized: List[Dict[str, Any]] = []
    for item in player_stats:
        if not isinstance(item, dict):
            continue
        normalized.append(
            {
                "player_number": _safe_int(item.get("player_number")),
                "player_name": item.get("player_name") or "",
                "team": item.get("team") if item.get("team") in {"team_a", "team_b"} else "team_a",
                "points": _safe_int(item.get("points")),
                "rebounds": _safe_int(item.get("rebounds")),
                "assists": _safe_int(item.get("assists")),
                "steals": _safe_int(item.get("steals")),
                "blocks": _safe_int(item.get("blocks")),
                "dribbles": _safe_int((item.get("action_counts") or {}).get("dribble")),
                "field_goal_made": _safe_int(item.get("field_goal_made")),
                "field_goal_attempted": _safe_int(item.get("field_goal_attempted")),
                "shot_attempts": _safe_int(item.get("shot_attempts")),
                "pass_initiations": _safe_int(item.get("pass_initiations")),
                "ball_advances": _safe_int(item.get("ball_advances")),
                "action_involvement": _safe_int(item.get("action_involvement")),
                "fast_break_involvement": _safe_int(item.get("fast_break_involvement")),
                "tactic_involvement": _safe_int(item.get("tactic_involvement")),
                "three_point_made": _safe_int(item.get("three_point_made")),
                "three_point_attempted": _safe_int(item.get("three_point_attempted")),
                "free_throw_made": _safe_int(item.get("free_throw_made")),
                "free_throw_attempted": _safe_int(item.get("free_throw_attempted")),
                "field_goal_percentage": _safe_float(item.get("field_goal_percentage")),
                "trajectory_points": _safe_int(item.get("trajectory_points")),
                "average_speed": round(_safe_float(item.get("average_speed")), 2),
                "max_speed": round(_safe_float(item.get("max_speed")), 2),
                "total_distance": round(_safe_float(item.get("total_distance")), 2),
                "action_counts": {
                    "pass": _safe_int((item.get("action_counts") or {}).get("pass")),
                    "shoot": _safe_int((item.get("action_counts") or {}).get("shoot")),
                    "dribble": _safe_int((item.get("action_counts") or {}).get("dribble")),
                    "rebound": _safe_int((item.get("action_counts") or {}).get("rebound")),
                    "steal": _safe_int((item.get("action_counts") or {}).get("steal")),
                    "block": _safe_int((item.get("action_counts") or {}).get("block")),
                },
            }
        )

    return normalized


def _normalize_team_stats(team_stats: Any) -> Dict[str, Dict[str, Any]]:
    normalized = {
        "team_a": _build_empty_team_stats(),
        "team_b": _build_empty_team_stats(),
    }
    if not isinstance(team_stats, dict):
        return normalized

    for team_key in ("team_a", "team_b"):
        source = team_stats.get(team_key)
        if not isinstance(source, dict):
            continue

        target = normalized[team_key]
        for key in target.keys():
            value = source.get(key)
            target[key] = _safe_float(value) if "percentage" in key else _safe_int(value)

    return normalized


def _determine_team_from_track(track: Dict[str, Any], index: int) -> str:
    track_id = _safe_int(track.get("track_id") or track.get("id") or index + 1)
    return "team_a" if track_id % 2 == 0 else "team_b"


def _build_track_priority(track: Dict[str, Any]) -> tuple:
    action_counts = track.get("action_counts") if isinstance(track.get("action_counts"), dict) else {}
    return (
        _safe_int(track.get("points")),
        _safe_int(track.get("assists")),
        _safe_int(track.get("rebounds")),
        _safe_int(action_counts.get("shoot")),
        _safe_int(action_counts.get("pass")),
        _safe_int(action_counts.get("dribble")),
        _safe_int(track.get("field_goal_attempted")),
        round(_safe_float(track.get("total_distance")), 2),
        _safe_int(track.get("track_id") or track.get("id")),
    )


def _safe_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _safe_float(value: Any) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _calculate_ratio(made: int, attempted: int) -> float:
    if attempted <= 0:
        return 0.0
    return round(made / attempted, 4)


def _calculate_percent(made: int, attempted: int) -> float:
    if attempted <= 0:
        return 0.0
    return round(made / attempted * 100, 1)


def _to_ratio(percent_value: float) -> float:
    return round(_safe_float(percent_value) / 100, 4)


def _deduplicate_text_items(items: List[str]) -> List[str]:
    seen = set()
    ordered_items: List[str] = []
    for item in items:
        normalized = item.strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered_items.append(normalized)
    return ordered_items


def _compare_team_metric(
    team_a: Dict[str, Any],
    team_b: Dict[str, Any],
    metric: str,
    lower_is_better: bool = False,
) -> Dict[str, Any]:
    value_a = _safe_float(team_a.get(metric))
    value_b = _safe_float(team_b.get(metric))

    if value_a == value_b:
        leader = "tie"
    elif lower_is_better:
        leader = "team_a" if value_a < value_b else "team_b"
    else:
        leader = "team_a" if value_a > value_b else "team_b"

    return {
        "leader": leader,
        "team_a": value_a,
        "team_b": value_b,
        "gap": round(abs(value_a - value_b), 4),
    }


def _format_team_label(team_key: str) -> str:
    if team_key == "team_a":
        return "Team A"
    if team_key == "team_b":
        return "Team B"
    return "Neither team"


def _build_highlight_entry(player: Dict[str, Any], primary_metric: str) -> Dict[str, Any]:
    return _build_highlight_entry_with_threshold(player, primary_metric)


def _build_custom_highlight_entry(
    player: Dict[str, Any],
    metric: str,
    value: int,
    min_value: int = 1,
) -> Dict[str, Any]:
    if value < min_value:
        return {}
    return {
        "player_name": player.get("player_name", ""),
        "team": player.get("team", ""),
        "metric": metric,
        "value": value,
    }


def _build_highlight_entry_with_threshold(
    player: Dict[str, Any],
    primary_metric: str,
    min_value: int = 1,
) -> Dict[str, Any]:
    value = _safe_int(player.get(primary_metric))
    if value < min_value:
        return {}
    return {
        "player_name": player.get("player_name", ""),
        "team": player.get("team", ""),
        "metric": primary_metric,
        "value": value,
    }


def _frame_to_seconds(frame_index: int, fps: float) -> float:
    if frame_index < 0 or fps <= 0:
        return 0.0
    return round(frame_index / fps, 2)


def _format_time_range_label(start_seconds: float, end_seconds: float) -> str:
    start_label = _format_seconds_label(start_seconds)
    end_label = _format_seconds_label(end_seconds)
    if end_seconds <= start_seconds:
        return start_label
    return f"{start_label} - {end_label}"


def _format_seconds_label(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    minutes, remain_seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{remain_seconds:02d}"
    return f"{minutes:02d}:{remain_seconds:02d}"


def _classify_reliability(confidence: float) -> str:
    if confidence >= 0.7:
        return "high"
    if confidence >= 0.35:
        return "medium"
    return "low"


def _get_reliability_label(level: str) -> str:
    return {
        "high": "高",
        "medium": "中",
        "low": "低",
    }.get(level, "低")


def build_result_reliability(
    accuracy: float,
    action_events: List[Dict[str, Any]],
    tactic_events: List[Dict[str, Any]],
) -> Dict[str, str]:
    combined_events = list(action_events) + list(tactic_events)
    if combined_events:
        average_confidence = sum(_safe_float(item.get("confidence")) for item in combined_events) / len(combined_events)
    else:
        average_confidence = 0.0

    score = accuracy * 0.7 + average_confidence * 0.3
    level = _classify_reliability(score)

    description_map = {
        "high": "当前结果稳定性较高，适合结合录像回看进行片段复盘。",
        "medium": "当前结果可用于辅助判断事件和球员角色，建议结合录像回看一起解读。",
        "low": "当前结果更适合作为事件定位和演示参考，结论需谨慎解读。",
    }

    return {
        "level": level,
        "label": _get_reliability_label(level),
        "description": description_map[level],
    }


def build_analysis_diagnostics(
    analysis_results: Dict[str, Any],
    runtime_metadata: Dict[str, Any],
    player_stats: List[Dict[str, Any]],
    actions_recognized: Dict[str, int],
    tactics_recognized: Dict[str, int],
    event_timeline: List[Dict[str, Any]],
    clip_effectiveness: Dict[str, Any],
) -> Dict[str, Any]:
    video_info = analysis_results.get("video_info") or {}
    statistics = analysis_results.get("statistics") or {}
    detection_stats = statistics.get("detection_stats") or {}
    tracking_stats = statistics.get("tracking_stats") or {}
    action_stats = statistics.get("action_stats") or {}
    tactic_stats = statistics.get("tactic_stats") or {}
    runtime_sampling = runtime_metadata.get("sampling") or {}
    runtime_detection = runtime_metadata.get("detection") or {}
    runtime_tracking = runtime_metadata.get("tracking") or {}
    runtime_actions = runtime_metadata.get("actions") or {}
    runtime_tactics = runtime_metadata.get("tactics") or {}
    runtime_ball_summary = runtime_metadata.get("ball_detection_summary") or {}
    runtime_possession_summary = runtime_metadata.get("possession_summary") or {}

    total_frames = _safe_int(video_info.get("frame_count"))
    processed_frames = _safe_int(
        runtime_sampling.get("sampled_frame_count")
        or runtime_detection.get("frames_with_detections")
        or statistics.get("total_frames_processed")
    )
    sampling_interval = max(
        1,
        _safe_int(runtime_sampling.get("frame_interval") or video_info.get("frame_interval") or 1),
    )
    player_detections = _safe_int(
        runtime_detection.get("player_detections") or detection_stats.get("player_detections")
    )
    ball_detections = _safe_int(
        runtime_detection.get("ball_detections")
        or runtime_ball_summary.get("model_detections")
        or detection_stats.get("ball_detections")
    )
    stable_tracks = _safe_int(
        runtime_tracking.get("player_tracks") or tracking_stats.get("player_tracks")
    )
    if stable_tracks <= 0:
        stable_tracks = len(
            [
                item for item in player_stats
                if _safe_int(item.get("trajectory_points")) >= 3
                or _safe_float(item.get("total_distance")) >= 20
            ]
        )

    action_candidates = _safe_int(
        runtime_actions.get("total_actions")
        or action_stats.get("total_actions")
        or sum(_safe_int(value) for value in (actions_recognized or {}).values())
    )
    tactic_candidates = _safe_int(
        runtime_tactics.get("total_tactics")
        or tactic_stats.get("total_tactics")
        or sum(_safe_int(value) for value in (tactics_recognized or {}).values())
    )

    tracking_confidence = round(
        _safe_float(tracking_stats.get("average_latest_confidence")),
        4,
    )
    action_confidence = round(
        _safe_float(action_stats.get("average_confidence")),
        4,
    )

    low_value_reason = _build_low_value_reason(
        clip_effectiveness=clip_effectiveness,
        processed_frames=processed_frames,
        total_frames=total_frames,
        sampling_interval=sampling_interval,
        player_detections=player_detections,
        ball_detections=ball_detections,
        stable_tracks=stable_tracks,
        action_candidates=action_candidates,
        tactic_candidates=tactic_candidates,
        event_count=len(event_timeline or []),
        runtime_ball_summary=runtime_ball_summary,
        runtime_possession_summary=runtime_possession_summary,
    )

    confidence_summary = build_confidence_summary(
        tracking_confidence=tracking_confidence,
        action_confidence=action_confidence,
        player_detections=player_detections,
        ball_detections=ball_detections,
        stable_tracks=stable_tracks,
        action_candidates=action_candidates,
        tactic_candidates=tactic_candidates,
    )

    return {
        "total_frames": total_frames,
        "processed_frames": processed_frames,
        "sampling_interval": sampling_interval,
        "player_detections": player_detections,
        "ball_detections": ball_detections,
        "stable_tracks": stable_tracks,
        "action_candidates": action_candidates,
        "tactic_candidates": tactic_candidates,
        "low_value_reason": low_value_reason,
        "confidence_summary": confidence_summary,
    }


def _build_low_value_reason(
    clip_effectiveness: Dict[str, Any],
    processed_frames: int,
    total_frames: int,
    sampling_interval: int,
    player_detections: int,
    ball_detections: int,
    stable_tracks: int,
    action_candidates: int,
    tactic_candidates: int,
    event_count: int,
    runtime_ball_summary: Dict[str, Any],
    runtime_possession_summary: Dict[str, Any],
) -> str:
    if clip_effectiveness.get("is_low_value_clip"):
        if action_candidates == 0 and tactic_candidates == 0:
            return "片段本身有效攻防事件较少，当前更像暂停、热身或死球等待片段。"
        if ball_detections <= 1:
            return "篮球检测结果较少，难以形成稳定的动作或战术判断。"
        if stable_tracks <= 1 or player_detections <= 2:
            return "稳定轨迹较少，当前片段缺少足够的连续攻防参与信息。"

    if total_frames > 0 and processed_frames > 0 and processed_frames < max(3, total_frames // 4):
        return "当前片段采样较稀，可能遗漏了短时动作细节。"
    if ball_detections <= 1 and action_candidates <= 1:
        return "球的检测较少，当前结果更多依赖球员轨迹推断。"
    if event_count == 0 and action_candidates == 0:
        return "当前片段未形成明显关键事件，建议优先选择更完整的活球回合。"
    return ""


def build_confidence_summary(
    tracking_confidence: float,
    action_confidence: float,
    player_detections: int,
    ball_detections: int,
    stable_tracks: int,
    action_candidates: int,
    tactic_candidates: int,
) -> Dict[str, Any]:
    score = 0.0
    if tracking_confidence > 0:
        score += tracking_confidence * 0.45
    if action_confidence > 0:
        score += action_confidence * 0.35
    if stable_tracks >= 3:
        score += 0.1
    if ball_detections >= 2:
        score += 0.05
    if action_candidates >= 2 or tactic_candidates >= 1:
        score += 0.05

    signal_level = _classify_reliability(score)
    if stable_tracks <= 1 and player_detections <= 2:
        summary = "稳定轨迹较少，当前结果更适合作为辅助回看参考。"
    elif ball_detections <= 1 and action_candidates <= 1:
        summary = "球的检测和动作候选较少，建议结合视频回看理解片段。"
    elif tactic_candidates > 0 or action_candidates >= 3:
        summary = "当前片段已形成较明确的动作或战术线索，可继续用于回合复盘。"
    else:
        summary = "当前片段可用于辅助复盘，但建议结合录像继续判断。"

    return {
        "signal_level": signal_level,
        "tracking_confidence": tracking_confidence,
        "action_confidence": action_confidence,
        "summary": summary,
    }


def build_clip_effectiveness(
    player_count: int,
    action_count: int,
    actions_recognized: Dict[str, int],
    tactics_recognized: Dict[str, int],
    player_stats: List[Dict[str, Any]],
    event_timeline: List[Dict[str, Any]],
) -> Dict[str, Any]:
    dribbling = _safe_int(actions_recognized.get("dribbling"))
    passing = _safe_int(actions_recognized.get("passing"))
    shooting = _safe_int(actions_recognized.get("shooting"))
    tactic_count = sum(_safe_int(value) for value in (tactics_recognized or {}).values())
    event_count = len(event_timeline or [])
    active_player_count = len(
        [
            item for item in player_stats
            if (
                _safe_int(item.get("action_involvement")) > 0
                or _safe_float(item.get("total_distance")) > 20
                or _safe_int(item.get("trajectory_points")) >= 3
            )
        ]
    )
    average_distance = (
        sum(_safe_float(item.get("total_distance")) for item in player_stats) / max(len(player_stats), 1)
        if player_stats
        else 0.0
    )

    reasons: List[str] = []
    score = 0

    if passing > 0:
        score += 2
        reasons.append("包含传球发起事件")
    if shooting > 0:
        score += 2
        reasons.append("包含出手尝试事件")
    if dribbling > 0:
        score += 1
        reasons.append("包含持球推进事件")
    if tactic_count > 0:
        score += 2
        reasons.append("识别到明确战术线索")
    if action_count >= 3:
        score += 2
    elif action_count >= 1:
        score += 1
    else:
        score -= 2
        reasons.append("动作事件较少")

    if player_count >= 4:
        score += 1
    elif player_count <= 2:
        score -= 1
        reasons.append("参与球员较少")

    if event_count >= 3:
        score += 1
    elif event_count == 0:
        score -= 1
        reasons.append("缺少关键事件时间轴")

    if active_player_count >= 3 or average_distance >= 80:
        score += 1
    elif average_distance <= 5 and active_player_count <= 1:
        score -= 1
        reasons.append("片段中有效移动较少")

    if passing == 0 and shooting == 0 and dribbling == 0:
        score -= 3
        reasons.append("未识别到典型进攻动作")

    if tactic_count == 0:
        reasons.append("未识别到明确战术")

    if score >= 5:
        level = "high"
        feedback = "当前片段包含较明确的攻防事件，适合用于回合分析和教练复盘。"
        suggested_next_step = "可继续结合关键事件、球员角色和 AI 辅助建议进行复盘。"
    elif score >= 2:
        level = "medium"
        feedback = "当前片段包含部分有效攻防事件，可作为辅助复盘参考，但结论仍需结合录像回看。"
        suggested_next_step = "建议优先查看关键事件时间轴，并结合视频确认传球、推进或终结是否完整。"
    else:
        level = "low"
        feedback = "当前片段有效攻防事件较少，建议重新选择包含传球、突破、投篮或攻防转换的片段。"
        suggested_next_step = "建议重新选择 10–60 秒的活球回合，优先挑选快攻、传切、挡拆或投篮终结片段。"

    return {
        "level": level,
        "is_low_value_clip": level == "low",
        "clip_feedback": feedback,
        "suggested_next_step": suggested_next_step,
        "effectiveness_reasons": _deduplicate_text_items(reasons),
    }


def _get_action_event_label(action_type: str) -> str:
    return {
        "pass": "传球事件",
        "shoot": "出手事件",
        "dribble": "持球推进",
        "rebound": "篮板事件",
        "steal": "抢断事件",
        "block": "盖帽事件",
    }.get(action_type, "动作事件")


def _get_tactic_event_label(tactic_type: str) -> str:
    return {
        "fast_break": "快攻推进",
        "pick_and_roll": "挡拆配合",
        "zone_defense": "区域联防",
        "man_to_man": "人盯人",
        "isolation": "单打处理",
    }.get(tactic_type, "战术事件")


def _build_action_event_description(action: Dict[str, Any]) -> str:
    action_type = str(action.get("action_type") or action.get("type") or "unknown")
    if action_type == "pass":
        passer_id = action.get("passer_id")
        receiver_id = action.get("receiver_id")
        if passer_id and receiver_id:
            return f"球员{passer_id}发起传球，目标球员{receiver_id}"
        if passer_id:
            return f"球员{passer_id}发起传球"
    if action_type == "shoot":
        shooter_id = action.get("shooter_id")
        if shooter_id:
            return f"球员{shooter_id}完成一次出手尝试"
    if action_type == "dribble":
        participants = action.get("participants") or []
        if participants:
            return f"球员{participants[0]}承担持球推进"
    participants = action.get("participants") or []
    if participants:
        return "相关球员：" + "、".join(f"球员{participant}" for participant in participants)
    return _get_action_event_label(action_type)
