import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Event, Match, VideoAnalysis, VideoClipAnalysis
from .serializers import VideoClipAnalysisCreateSerializer
from .tasks import _build_analyzer_config, _build_clip_analyzer_config, _normalize_video_info, analyze_video
from .video_analysis.analyzer import BasketballAnalyzer
from .video_analysis.behavior_recognizer import BehaviorRecognizer
from .video_analysis.behavior_recognizer import BasketballAction
from .video_analysis.detector import Detection
from .video_analysis.result_formatter import build_default_result, format_analysis_result
from .video_analysis.tactic_recognizer import BasketballTactic, TacticRecognizer
from .video_analysis.tracker import ByteTrackTracker, Track


class VideoAnalysisResultFormatterTests(SimpleTestCase):
    def test_build_default_result_returns_frontend_safe_shape(self):
        result = build_default_result()

        self.assertEqual(result["player_count"], 0)
        self.assertEqual(result["action_count"], 0)
        self.assertEqual(result["player_stats"], [])
        self.assertIn("team_a", result["team_stats"])
        self.assertIn("team_b", result["team_stats"])
        self.assertIn("tactics_recognized", result)
        self.assertIn("action_events", result)
        self.assertIn("tactic_events", result)
        self.assertIn("event_timeline", result)
        self.assertIn("analysis_explanations", result)
        self.assertIn("result_reliability", result)
        self.assertIn("clip_effectiveness", result)
        self.assertIn("is_low_value_clip", result)
        self.assertIn("clip_feedback", result)
        self.assertIn("suggested_next_step", result)
        self.assertIn("effectiveness_reasons", result)
        self.assertIn("diagnostics", result)
        self.assertIn("sampling_interval", result["diagnostics"])
        self.assertIn("confidence_summary", result["diagnostics"])
        self.assertIn("analysis_summary", result)
        self.assertIn("key_insights", result["analysis_summary"])
        self.assertIn("recommendations", result["analysis_summary"])

    def test_format_analysis_result_maps_real_output_to_frontend_schema(self):
        analysis_results = {
            "video_info": {
                "duration": 96.5,
                "frame_count": 2400,
                "resolution": "1920x1080",
            },
            "statistics": {
                "total_frames_processed": 2400,
                "total_tracks_identified": 2,
                "total_actions_recognized": 3,
            },
            "tracks": [
                {
                    "track_id": 7,
                    "team": "team_a",
                    "points": 12,
                    "rebounds": 6,
                    "assists": 4,
                    "steals": 2,
                    "blocks": 1,
                    "field_goal_made": 5,
                    "field_goal_attempted": 10,
                    "three_point_made": 2,
                    "three_point_attempted": 5,
                    "free_throw_made": 0,
                    "free_throw_attempted": 0,
                },
                {
                    "track_id": 12,
                    "team": "team_b",
                    "points": 8,
                    "rebounds": 5,
                    "assists": 3,
                    "steals": 1,
                    "blocks": 0,
                    "field_goal_made": 4,
                    "field_goal_attempted": 8,
                    "three_point_made": 1,
                    "three_point_attempted": 3,
                    "free_throw_made": 1,
                    "free_throw_attempted": 2,
                },
            ],
            "actions": [
                {"action_type": "shoot"},
                {"action_type": "pass"},
                {"action_type": "pass"},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_count"], 2)
        self.assertEqual(result["action_count"], 3)
        self.assertEqual(result["players_detected"], 2)
        self.assertEqual(result["total_frames"], 2400)
        self.assertEqual(result["duration_seconds"], 96.5)
        self.assertEqual(result["max_points"], 12)
        self.assertEqual(result["max_assists"], 4)
        self.assertEqual(result["max_rebounds"], 6)
        self.assertEqual(result["actions_recognized"]["passing"], 2)
        self.assertEqual(len(result["player_stats"]), 2)
        self.assertAlmostEqual(result["player_stats"][0]["field_goal_percentage"], 0.5)
        self.assertAlmostEqual(result["team_field_goal_percentage"], 0.5)
        self.assertAlmostEqual(result["three_point_percentage"], 0.3665, places=4)
        self.assertGreaterEqual(result["turnovers"], 10)
        self.assertGreater(result["accuracy"], 0.65)
        self.assertLess(result["accuracy"], 0.75)
        self.assertEqual(result["team_comparison"]["leading_team"], "team_a")
        self.assertEqual(result["team_comparison"]["score_gap"], 4)
        self.assertEqual(result["team_comparison"]["leaders"]["points"]["leader"], "team_a")
        self.assertEqual(result["player_highlights"]["top_scorer"]["player_name"], "Player 7")
        self.assertEqual(result["player_highlights"]["top_playmaker"]["player_name"], "Player 7")
        self.assertTrue(result["analysis_summary"]["key_insights"])
        self.assertTrue(result["analysis_summary"]["recommendations"])
        self.assertEqual(result["clip_effectiveness"], "high")
        self.assertFalse(result["is_low_value_clip"])
        self.assertIn("diagnostics", result)
        self.assertEqual(result["diagnostics"]["total_frames"], 2400)

    def test_format_analysis_result_includes_diagnostics_from_runtime_metadata(self):
        analysis_results = {
            "video_info": {"duration": 18.0, "frame_count": 540},
            "statistics": {
                "tracking_stats": {"average_latest_confidence": 0.84, "player_tracks": 4},
                "action_stats": {"average_confidence": 0.72, "total_actions": 3},
                "tactic_stats": {"total_tactics": 1},
            },
            "runtime_metadata": {
                "sampling": {
                    "frame_interval": 1,
                    "sampled_frame_count": 540,
                },
                "detection": {
                    "frames_with_detections": 320,
                    "player_detections": 92,
                    "ball_detections": 7,
                },
                "tracking": {"player_tracks": 4},
                "actions": {"total_actions": 3},
                "tactics": {"total_tactics": 1},
            },
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_a",
                    "trajectory_points": 8,
                    "total_distance": 120.0,
                    "action_counts": {"dribble": 1, "shoot": 1},
                }
            ],
            "actions": [
                {"action_type": "dribble", "start_frame": 90, "end_frame": 110},
                {"action_type": "pass", "start_frame": 112, "end_frame": 118},
                {"action_type": "shoot", "start_frame": 130, "end_frame": 136},
            ],
            "tactics": [
                {"tactic_type": "fast_break", "start_frame": 88, "end_frame": 138},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["diagnostics"]["sampling_interval"], 1)
        self.assertEqual(result["diagnostics"]["processed_frames"], 540)
        self.assertEqual(result["diagnostics"]["player_detections"], 92)
        self.assertEqual(result["diagnostics"]["ball_detections"], 7)
        self.assertEqual(result["diagnostics"]["stable_tracks"], 4)
        self.assertEqual(result["diagnostics"]["action_candidates"], 3)
        self.assertEqual(result["diagnostics"]["tactic_candidates"], 1)
        self.assertTrue(result["diagnostics"]["confidence_summary"]["summary"])

    def test_format_analysis_result_surfaces_ball_detection_and_possession_summaries(self):
        analysis_results = {
            "runtime_metadata": {
                "ball_detection_summary": {
                    "model_detections": 2,
                    "rule_detections": 3,
                    "candidate_frames": 5,
                    "stable_ball_tracks": 1,
                    "average_candidate_confidence": 0.36,
                    "source_mix": "model+rule",
                },
                "possession_summary": {
                    "handlers": [
                        {"player_id": 9, "start_frame": 10, "end_frame": 18, "confidence": 0.42}
                    ],
                    "primary_handler": {"player_id": 9, "confidence": 0.42},
                    "handler_changes": 1,
                    "supports_passing": True,
                    "supports_dribbling": True,
                    "supports_shooting": False,
                },
            }
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["ball_detection_summary"]["model_detections"], 2)
        self.assertEqual(result["ball_detection_summary"]["rule_detections"], 3)
        self.assertEqual(result["ball_detection_summary"]["source_mix"], "model+rule")
        self.assertEqual(result["possession_summary"]["handler_changes"], 1)
        self.assertTrue(result["possession_summary"]["supports_passing"])

    def test_format_analysis_result_marks_empty_action_clip_as_low_value(self):
        analysis_results = {
            "video_info": {"duration": 20.0, "frame_count": 600},
            "tracks": [
                {
                    "track_id": 2,
                    "player_name": "Player 2",
                    "team": "team_a",
                    "trajectory_points": 1,
                    "total_distance": 0.0,
                    "action_counts": {},
                }
            ],
            "actions": [],
            "tactics": [],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["clip_effectiveness"], "low")
        self.assertTrue(result["is_low_value_clip"])
        self.assertIn("有效攻防事件较少", result["clip_feedback"])
        self.assertTrue(result["suggested_next_step"])

    def test_format_analysis_result_marks_sparse_clip_as_medium_value(self):
        analysis_results = {
            "video_info": {"duration": 24.0, "frame_count": 720},
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_a",
                    "trajectory_points": 5,
                    "total_distance": 65.0,
                    "action_counts": {"dribble": 1},
                },
                {
                    "track_id": 11,
                    "player_name": "Player 11",
                    "team": "team_b",
                    "trajectory_points": 4,
                    "total_distance": 42.0,
                    "action_counts": {},
                },
                {
                    "track_id": 15,
                    "player_name": "Player 15",
                    "team": "team_a",
                    "trajectory_points": 3,
                    "total_distance": 36.0,
                    "action_counts": {},
                },
            ],
            "actions": [
                {"action_type": "dribble", "start_frame": 120, "end_frame": 135, "participants": [9]},
            ],
            "tactics": [],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["clip_effectiveness"], "medium")
        self.assertFalse(result["is_low_value_clip"])
        self.assertIn("辅助复盘参考", result["clip_feedback"])

    def test_format_analysis_result_keeps_typical_possession_clip_out_of_low_value(self):
        analysis_results = {
            "video_info": {"duration": 18.0, "frame_count": 540, "fps": 30.0},
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "trajectory_points": 8,
                    "total_distance": 140.0,
                    "action_counts": {"pass": 1},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "trajectory_points": 10,
                    "total_distance": 180.0,
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                },
                {
                    "track_id": 12,
                    "player_name": "Player 12",
                    "team": "team_a",
                    "trajectory_points": 6,
                    "total_distance": 96.0,
                    "action_counts": {},
                },
                {
                    "track_id": 18,
                    "player_name": "Player 18",
                    "team": "team_b",
                    "trajectory_points": 5,
                    "total_distance": 88.0,
                    "action_counts": {},
                },
            ],
            "actions": [
                {"action_type": "pass", "start_frame": 120, "end_frame": 135, "passer_id": 46, "receiver_id": 9},
                {"action_type": "shoot", "start_frame": 150, "end_frame": 156, "shooter_id": 9},
            ],
            "tactics": [
                {"tactic_type": "fast_break", "start_frame": 118, "end_frame": 158, "participants": [46, 9]},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertNotEqual(result["clip_effectiveness"], "low")
        self.assertFalse(result["is_low_value_clip"])
        self.assertGreaterEqual(result["tactics_recognized"]["fast_break"], 1)

    def test_format_analysis_result_handles_non_dict_input(self):
        result = format_analysis_result(None)

        self.assertEqual(result, build_default_result())

    def test_format_analysis_result_prefers_real_player_identity_and_scoring_fields(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 18,
                    "player_name": "Player 18",
                    "team": "team_b",
                    "field_goal_made": 3,
                    "field_goal_attempted": 6,
                    "three_point_made": 2,
                    "three_point_attempted": 4,
                    "free_throw_made": 1,
                    "free_throw_attempted": 2,
                }
            ],
            "actions": [],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_stats"][0]["player_name"], "Player 18")
        self.assertEqual(result["player_stats"][0]["team"], "team_b")
        self.assertEqual(result["player_stats"][0]["points"], 9)

    def test_format_analysis_result_can_fallback_to_statistics_summaries(self):
        analysis_results = {
            "statistics": {
                "player_summaries": [
                    {
                        "track_id": 30,
                        "player_name": "Player 30",
                        "team": "team_a",
                        "points": 11,
                        "rebounds": 7,
                        "assists": 5,
                        "field_goal_made": 4,
                        "field_goal_attempted": 9,
                        "three_point_made": 1,
                        "three_point_attempted": 3,
                        "free_throw_made": 2,
                        "free_throw_attempted": 2,
                        "latest_confidence": 0.92,
                    }
                ],
                "tracking_stats": {
                    "average_latest_confidence": 0.92,
                    "active_tracks": 1,
                    "player_tracks": 1,
                },
                "action_stats": {
                    "total_actions": 2,
                    "action_counts": {"pass": 1, "shoot": 1},
                    "average_confidence": 0.83,
                },
            }
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_count"], 1)
        self.assertEqual(result["action_count"], 2)
        self.assertEqual(result["player_stats"][0]["player_name"], "Player 30")
        self.assertEqual(result["actions_recognized"]["passing"], 1)
        self.assertEqual(result["actions_recognized"]["shooting"], 1)
        self.assertGreater(result["accuracy"], 0.8)

    def test_format_analysis_result_ignores_invalid_track_entries(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 11,
                    "player_name": "Player 11",
                    "team": "team_a",
                    "points": 14,
                    "rebounds": 5,
                    "assists": 6,
                    "field_goal_made": 6,
                    "field_goal_attempted": 11,
                },
                None,
                "bad-track",
                123,
            ],
            "actions": [],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_count"], 1)
        self.assertEqual(len(result["player_stats"]), 1)
        self.assertEqual(result["player_stats"][0]["player_name"], "Player 11")
        self.assertEqual(result["team_stats"]["team_a"]["points"], 14)
        self.assertEqual(result["team_stats"]["team_b"]["points"], 0)

    def test_format_analysis_result_accepts_dict_statistics_summary(self):
        analysis_results = {
            "statistics": {
                "player_summaries": {
                    "track_id": 21,
                    "player_name": "Player 21",
                    "team": "team_b",
                    "points": 9,
                    "rebounds": 4,
                    "assists": 3,
                    "field_goal_made": 4,
                    "field_goal_attempted": 8,
                },
                "action_stats": {
                    "total_actions": 1,
                    "action_counts": {"shoot": 1},
                },
            }
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_count"], 1)
        self.assertEqual(result["action_count"], 1)
        self.assertEqual(result["player_stats"][0]["player_name"], "Player 21")
        self.assertEqual(result["player_stats"][0]["team"], "team_b")
        self.assertEqual(result["actions_recognized"]["shooting"], 1)

    def test_format_analysis_result_generates_basketball_specific_summary(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 3,
                    "player_name": "Player 3",
                    "team": "team_a",
                    "points": 18,
                    "rebounds": 6,
                    "assists": 4,
                    "field_goal_made": 7,
                    "field_goal_attempted": 12,
                    "three_point_made": 2,
                    "three_point_attempted": 5,
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "points": 10,
                    "rebounds": 8,
                    "assists": 2,
                    "field_goal_made": 4,
                    "field_goal_attempted": 11,
                    "three_point_made": 1,
                    "three_point_attempted": 4,
                },
            ],
            "actions": [
                {"action_type": "shoot"},
                {"action_type": "shoot"},
                {"action_type": "pass"},
                {"action_type": "pass"},
                {"action_type": "dribble"},
                {"action_type": "dribble"},
                {"action_type": "dribble"},
            ],
        }

        result = format_analysis_result(analysis_results)
        key_insights = " ".join(result["analysis_summary"]["key_insights"])
        recommendations = " ".join(result["analysis_summary"]["recommendations"])

        self.assertIn("Player 3是当前片段的主要得分点", key_insights)
        self.assertIn("Player 3在组织端更活跃", key_insights)
        self.assertIn("Player 9在篮板保护上表现突出", key_insights)
        self.assertIn("整体投篮效率较好", key_insights)
        self.assertIn("出手选择", recommendations)
        self.assertIn("空间", recommendations)
        self.assertIn("持球创造与快速出球之间找到更好的平衡", recommendations)
        self.assertTrue(result["team_comparison"]["summary"])
        self.assertIn("Player 3是当前片段的主要得分点", " ".join(result["player_highlights"]["summary"]))
        self.assertEqual(result["player_highlights"]["top_rebounder"]["player_name"], "Player 9")

    def test_format_analysis_result_surfaces_tactic_summary(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "points": 0,
                    "field_goal_made": 0,
                    "field_goal_attempted": 1,
                    "action_counts": {"pass": 1},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "points": 4,
                    "field_goal_made": 2,
                    "field_goal_attempted": 3,
                    "action_counts": {"shoot": 1},
                },
            ],
            "actions": [
                {"action_type": "pass"},
                {"action_type": "shoot"},
            ],
            "tactics": [
                {"tactic_type": "pick_and_roll"},
                {"tactic_type": "fast_break"},
                {"tactic_type": "pick_and_roll"},
            ],
        }

        result = format_analysis_result(analysis_results)
        key_insights = " ".join(result["analysis_summary"]["key_insights"])
        recommendations = " ".join(result["analysis_summary"]["recommendations"])
        highlight_summary = " ".join(result["player_highlights"]["summary"])

        self.assertEqual(result["tactics_recognized"]["pick_and_roll"], 2)
        self.assertEqual(result["tactics_recognized"]["fast_break"], 1)
        self.assertIn("挡拆配合迹象", key_insights)
        self.assertIn("快攻推进迹象", key_insights)
        self.assertIn("由Player 46发起，并由Player 9完成终结", key_insights)
        self.assertIn("由Player 46发起，并由Player 9完成终结", highlight_summary)
        self.assertIn("挡拆后的出球选择", recommendations)
        self.assertIn("快攻落位和终结效率", recommendations)

    def test_format_analysis_result_builds_timeline_ready_events(self):
        analysis_results = {
            "video_info": {
                "fps": 30.0,
            },
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 1},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                },
            ],
            "actions": [
                {
                    "action_type": "dribble",
                    "start_frame": 300,
                    "end_frame": 360,
                    "participants": [9],
                    "confidence": 0.18,
                },
                {
                    "action_type": "pass",
                    "start_frame": 360,
                    "end_frame": 420,
                    "participants": [46, 9],
                    "passer_id": 46,
                    "receiver_id": 9,
                    "confidence": 0.28,
                },
            ],
            "tactics": [
                {
                    "tactic_type": "fast_break",
                    "start_frame": 360,
                    "end_frame": 420,
                    "description": "快攻候选",
                    "participants": [46, 9],
                    "confidence": 0.51,
                }
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(len(result["action_events"]), 2)
        self.assertEqual(len(result["tactic_events"]), 1)
        self.assertEqual(len(result["event_timeline"]), 3)
        self.assertEqual(result["action_events"][0]["label"], "持球推进")
        self.assertEqual(result["action_events"][0]["time_label"], "00:10 - 00:12")
        self.assertEqual(result["action_events"][0]["seek_seconds"], 10.0)
        self.assertEqual(result["action_events"][0]["reliability_level"], "low")
        self.assertEqual(result["action_events"][0]["reliability_label"], "低")
        self.assertEqual(result["action_events"][1]["description"], "球员46发起传球，目标球员9")
        self.assertEqual(result["tactic_events"][0]["label"], "快攻推进")
        self.assertEqual(result["tactic_events"][0]["time_label"], "00:12 - 00:14")
        self.assertEqual(result["tactic_events"][0]["seek_seconds"], 12.0)
        self.assertEqual(result["tactic_events"][0]["reliability_level"], "medium")
        self.assertEqual(result["tactic_events"][0]["reliability_label"], "中")
        self.assertEqual(result["event_timeline"][0]["kind"], "action")
        self.assertEqual(result["result_reliability"]["level"], "medium")
        self.assertEqual(result["result_reliability"]["label"], "中")
        self.assertTrue(result["result_reliability"]["description"])

    def test_format_analysis_result_enriches_behavior_focused_player_metrics(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "field_goal_attempted": 0,
                    "action_counts": {"pass": 2, "shoot": 0, "dribble": 0},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"pass": 1, "shoot": 1, "dribble": 1},
                },
            ],
            "tactics": [
                {"tactic_type": "fast_break", "participants": [46, 9]},
            ],
        }

        result = format_analysis_result(analysis_results)
        player_46 = next(item for item in result["player_stats"] if item["player_name"] == "Player 46")
        player_9 = next(item for item in result["player_stats"] if item["player_name"] == "Player 9")

        self.assertEqual(player_46["pass_initiations"], 2)
        self.assertEqual(player_46["shot_attempts"], 0)
        self.assertEqual(player_46["fast_break_involvement"], 1)
        self.assertEqual(player_9["ball_advances"], 1)
        self.assertEqual(player_9["shot_attempts"], 1)
        self.assertEqual(player_9["action_involvement"], 3)
        self.assertEqual(player_9["tactic_involvement"], 1)

    def test_format_analysis_result_builds_explanation_texts(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "assists": 1,
                    "field_goal_attempted": 0,
                    "action_counts": {"pass": 1},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
                {"action_type": "dribble", "participants": [9]},
            ],
            "tactics": [
                {"tactic_type": "fast_break", "participants": [46, 9]},
            ],
        }

        result = format_analysis_result(analysis_results)
        tactic_reasons = result["analysis_explanations"]["tactic_reasons"]
        player_role_reasons = result["analysis_explanations"]["player_role_reasons"]

        self.assertTrue(tactic_reasons)
        self.assertTrue(player_role_reasons)
        self.assertIn("为何判断为 fast_break", tactic_reasons[0]["label"])
        self.assertIn("Player 46", tactic_reasons[0]["reason"])
        self.assertIn("Player 9", tactic_reasons[0]["reason"])
        self.assertIn("为何判断为主要组织点", player_role_reasons[0]["label"])

    def test_format_analysis_result_surfaces_isolation_ball_handler_summary(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "points": 2,
                    "field_goal_made": 1,
                    "field_goal_attempted": 2,
                    "action_counts": {"dribble": 1, "shoot": 1},
                    "total_distance": 220.0,
                },
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "points": 0,
                    "field_goal_made": 0,
                    "field_goal_attempted": 1,
                    "action_counts": {"pass": 1},
                    "total_distance": 140.0,
                },
            ],
            "actions": [
                {"action_type": "dribble", "participants": [9]},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
            "tactics": [
                {"tactic_type": "isolation"},
            ],
        }

        result = format_analysis_result(analysis_results)
        key_insights = " ".join(result["analysis_summary"]["key_insights"])
        highlight_summary = " ".join(result["player_highlights"]["summary"])
        recommendations = " ".join(result["analysis_summary"]["recommendations"])

        self.assertEqual(result["tactics_recognized"]["isolation"], 1)
        self.assertIn("单打处理", key_insights)
        self.assertIn("Player 9在当前片段承担了更多持球单打发起", key_insights)
        self.assertIn("Player 9在当前片段承担了更多持球单打发起", highlight_summary)
        self.assertIn("平衡单打发起和外线接应", recommendations)

    def test_format_analysis_result_omits_zero_value_rebound_and_defense_highlights(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                },
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 1},
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "dribble", "participants": [9]},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_highlights"]["top_rebounder"], {})
        self.assertEqual(result["player_highlights"]["top_defender"], {})

    def test_format_analysis_result_keeps_top_scorer_as_shot_taker_when_points_are_zero(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                },
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 1},
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_highlights"]["top_scorer"]["player_name"], "Player 9")
        self.assertEqual(result["player_highlights"]["top_scorer"]["metric"], "field_goal_attempted")
        self.assertEqual(result["player_highlights"]["top_scorer"]["value"], 1)

    def test_format_analysis_result_keeps_top_playmaker_as_pass_initiator_when_assists_are_zero(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 2},
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1},
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
        }

        result = format_analysis_result(analysis_results)

        self.assertEqual(result["player_highlights"]["top_playmaker"]["player_name"], "Player 46")
        self.assertEqual(result["player_highlights"]["top_playmaker"]["metric"], "passes")
        self.assertEqual(result["player_highlights"]["top_playmaker"]["value"], 2)

    def test_format_analysis_result_uses_tracking_activity_when_actions_are_sparse(self):
        analysis_results = {
            "statistics": {
                "player_summaries": [
                    {
                        "track_id": 2,
                        "player_name": "Player 2",
                        "team": "team_a",
                        "trajectory_points": 5,
                        "average_speed": 132.5,
                        "max_speed": 188.1,
                        "total_distance": 420.4,
                    },
                    {
                        "track_id": 9,
                        "player_name": "Player 9",
                        "team": "team_b",
                        "trajectory_points": 4,
                        "average_speed": 88.0,
                        "max_speed": 120.0,
                        "total_distance": 210.2,
                    },
                ],
                "tracking_stats": {
                    "average_latest_confidence": 0.86,
                    "active_tracks": 2,
                    "player_tracks": 2,
                },
            }
        }

        result = format_analysis_result(analysis_results)
        key_insights = " ".join(result["analysis_summary"]["key_insights"])
        recommendations = " ".join(result["analysis_summary"]["recommendations"])
        highlight_summary = " ".join(result["player_highlights"]["summary"])

        self.assertEqual(result["action_count"], 0)
        self.assertEqual(result["player_stats"][0]["rebounds"], 0)
        self.assertIn("基础目标检测与轨迹分析", key_insights)
        self.assertIn("Player 2在跑动活跃度上更突出", key_insights)
        self.assertIn("缩小采样间隔", recommendations)
        self.assertIn("Player 2在当前片段跑动更积极", highlight_summary)

    def test_format_analysis_result_surfaces_action_driven_highlights_without_box_score(self):
        analysis_results = {
            "tracks": [
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1, "dribble": 1},
                    "total_distance": 180.0,
                },
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 1},
                    "total_distance": 150.0,
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "dribble", "participants": [9]},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
        }

        result = format_analysis_result(analysis_results)
        key_insights = " ".join(result["analysis_summary"]["key_insights"])
        highlight_summary = " ".join(result["player_highlights"]["summary"])

        self.assertEqual(result["actions_recognized"]["passing"], 1)
        self.assertEqual(result["actions_recognized"]["dribbling"], 1)
        self.assertEqual(result["actions_recognized"]["shooting"], 1)
        self.assertEqual(result["player_stats"][0]["action_counts"]["shoot"], 1)
        self.assertEqual(result["player_stats"][0]["action_counts"]["dribble"], 1)
        self.assertEqual(result["player_stats"][1]["action_counts"]["pass"], 1)
        self.assertEqual(result["player_highlights"]["top_ball_handler"]["player_name"], "Player 9")
        self.assertIn("Player 9在当前片段中承担了主要终结尝试", key_insights)
        self.assertIn("Player 9承担了更多持球推进任务", key_insights)
        self.assertIn("Player 46在球的转移中承担了更多发起任务", key_insights)
        self.assertIn("Player 46在球的转移与发起上表现较为主动", highlight_summary)
        self.assertIn("Player 9在持球推进和运球发起上更为活跃", highlight_summary)


class VideoAnalysisTaskConfigTests(SimpleTestCase):
    def test_build_analyzer_config_uses_full_frame_for_small_videos(self):
        config = _build_analyzer_config({"file_size_mb": 50, "duration": 120})

        self.assertEqual(config["video_processor"]["frame_interval"], 1)
        self.assertEqual(config["analysis"]["batch_size"], 10)
        self.assertEqual(config["runtime"]["sampling_mode"], "full_frame")

    def test_build_analyzer_config_uses_extreme_sampling_for_huge_videos(self):
        config = _build_analyzer_config({"file_size_mb": 7600, "duration": 6871})

        self.assertEqual(config["video_processor"]["frame_interval"], 100000)
        self.assertEqual(config["analysis"]["batch_size"], 2)
        self.assertEqual(config["runtime"]["sampling_mode"], "extreme_sampling")

    def test_normalize_video_info_fills_file_size_when_probe_fails(self):
        video_analysis = type(
            "VideoAnalysisStub",
            (),
            {"file_size": 7_649_167_565, "duration": None, "resolution": None},
        )()

        normalized = _normalize_video_info(
            {"success": False, "error": "probe failed"},
            video_analysis,
        )

        self.assertTrue(normalized["metadata_probe_failed"])
        self.assertGreater(normalized["file_size_mb"], 7000)
        config = _build_analyzer_config(normalized)
        self.assertEqual(config["runtime"]["sampling_mode"], "extreme_sampling")

    def test_build_clip_analyzer_config_uses_full_frame_for_short_clips(self):
        config = _build_clip_analyzer_config(24)

        self.assertEqual(config["video_processor"]["frame_interval"], 1)
        self.assertEqual(config["analysis"]["batch_size"], 10)
        self.assertEqual(config["runtime"]["sampling_mode"], "clip_dense")

    def test_build_clip_analyzer_config_uses_dense_sampling_for_mid_clips(self):
        config = _build_clip_analyzer_config(45)

        self.assertEqual(config["video_processor"]["frame_interval"], 2)
        self.assertEqual(config["analysis"]["batch_size"], 8)
        self.assertEqual(config["runtime"]["sampling_mode"], "clip_balanced_dense")

    def test_build_clip_analyzer_config_uses_medium_dense_sampling_for_long_clips(self):
        config = _build_clip_analyzer_config(90)

        self.assertEqual(config["video_processor"]["frame_interval"], 5)
        self.assertEqual(config["analysis"]["batch_size"], 8)
        self.assertEqual(config["runtime"]["sampling_mode"], "clip_medium_dense")


class ByteTrackTrackerTests(SimpleTestCase):
    def test_tracker_uses_real_frame_index_for_sparse_updates(self):
        tracker = ByteTrackTracker(max_age=3, min_hits=1, iou_threshold=0.3)

        first_detection = Detection(
            (100, 100, 150, 220), 0.9, 0, "person", frame_index=0
        )
        second_detection = Detection(
            (102, 100, 152, 220), 0.88, 0, "person", frame_index=10
        )

        first_tracks = tracker.update([first_detection], frame_index=0)
        second_tracks = tracker.update([second_detection], frame_index=10)

        self.assertEqual(len(first_tracks), 1)
        self.assertEqual(len(second_tracks), 1)
        self.assertEqual(first_tracks[0].track_id, second_tracks[0].track_id)
        self.assertEqual(second_tracks[0].start_frame, 0)
        self.assertEqual(second_tracks[0].end_frame, 10)
        self.assertEqual(tracker.frame_count, 10)
        self.assertGreaterEqual(tracker.current_max_gap, 20)
        self.assertEqual(len(tracker.get_player_tracks()), 1)

    def test_tracker_can_keep_inactive_history_for_sparse_analysis(self):
        tracker = ByteTrackTracker(max_age=3, min_hits=1, iou_threshold=0.3)

        tracker.update(
            [Detection((100, 100, 150, 220), 0.9, 0, "person", frame_index=0)],
            frame_index=0,
        )
        tracker.update(
            [Detection((300, 100, 350, 220), 0.88, 0, "person", frame_index=100)],
            frame_index=100,
        )
        tracker.update(
            [Detection((500, 100, 550, 220), 0.87, 0, "person", frame_index=500)],
            frame_index=500,
        )
        tracker.update(
            [Detection((502, 100, 552, 220), 0.86, 0, "person", frame_index=510)],
            frame_index=510,
        )

        self.assertEqual(len(tracker.get_player_tracks()), 1)
        self.assertEqual(len(tracker.get_player_tracks(include_inactive=True)), 3)


class BasketballAnalyzerResultTests(SimpleTestCase):
    def test_get_analysis_results_enriches_player_tracks_and_separates_ball_tracks(self):
        analyzer = BasketballAnalyzer()
        analyzer.video_info = {
            "width": 1280,
            "height": 720,
            "fps": 30.0,
            "duration": 10.0,
            "frame_count": 300,
            "resolution": "1280x720",
        }
        analyzer.statistics = {
            "total_frames_processed": 300,
            "total_tracks_identified": 2,
            "total_actions_recognized": 2,
        }
        analyzer.is_analyzed = True
        analyzer.analysis_progress = 1.0

        player_track = Track(
            track_id=2,
            class_id=0,
            class_name="person",
            detections=[
                Detection((100, 100, 150, 220), 0.95, 0, "person", frame_index=1),
                Detection((120, 100, 170, 220), 0.93, 0, "person", frame_index=3),
            ],
            start_frame=1,
            end_frame=3,
        )
        receiver_track = Track(
            track_id=5,
            class_id=0,
            class_name="person",
            detections=[
                Detection((900, 420, 950, 540), 0.94, 0, "person", frame_index=2),
                Detection((920, 410, 970, 530), 0.92, 0, "person", frame_index=4),
            ],
            start_frame=2,
            end_frame=4,
        )
        ball_track = Track(
            track_id=9,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((300, 120, 320, 140), 0.88, 32, "sports ball", frame_index=2),
            ],
            start_frame=2,
            end_frame=2,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            player_track.track_id: player_track,
            receiver_track.track_id: receiver_track,
            ball_track.track_id: ball_track,
        }
        tracker.frame_count = 3

        analyzer.tracker = tracker
        analyzer.all_tracks = [player_track, receiver_track, ball_track]
        analyzer.all_actions = [
            BasketballAction(
                action_type="pass",
                start_frame=1,
                end_frame=2,
                confidence=0.8,
                participants=[2, 5],
                passer_id=2,
                receiver_id=5,
                position=(150, 300),
            ),
            BasketballAction(
                action_type="shoot",
                start_frame=3,
                end_frame=5,
                confidence=0.9,
                participants=[5],
                shooter_id=5,
                position=(900, 500),
            ),
        ]

        results = analyzer.get_analysis_results()

        self.assertEqual(len(results["tracks"]), 2)
        self.assertEqual(len(results["ball_tracks"]), 1)
        track_map = {track["track_id"]: track for track in results["tracks"]}
        self.assertEqual(track_map[2]["team"], "team_a")
        self.assertEqual(track_map[2]["assists"], 1)
        self.assertEqual(track_map[2]["action_counts"]["pass"], 1)
        self.assertEqual(track_map[5]["team"], "team_b")
        self.assertEqual(track_map[5]["field_goal_attempted"], 1)
        self.assertEqual(track_map[5]["field_goal_made"], 1)
        self.assertEqual(track_map[5]["three_point_attempted"], 1)
        self.assertEqual(track_map[5]["three_point_made"], 1)
        self.assertEqual(track_map[5]["points"], 3)
        self.assertEqual(track_map[5]["action_counts"]["shoot"], 1)
        self.assertEqual(results["ball_tracks"][0]["class_name"], "sports ball")

    def test_calculate_statistics_adds_quality_and_player_summary_metrics(self):
        analyzer = BasketballAnalyzer()
        analyzer.video_info = {
            "width": 1280,
            "height": 720,
            "fps": 30.0,
            "duration": 10.0,
            "frame_count": 300,
            "resolution": "1280x720",
        }

        player_track = Track(
            track_id=4,
            class_id=0,
            class_name="person",
            detections=[
                Detection((100, 100, 150, 220), 0.91, 0, "person", frame_index=1),
                Detection((118, 100, 168, 220), 0.89, 0, "person", frame_index=4),
            ],
            start_frame=1,
            end_frame=4,
        )
        ball_track = Track(
            track_id=7,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((300, 120, 320, 140), 0.8, 32, "sports ball", frame_index=2),
            ],
            start_frame=2,
            end_frame=2,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            player_track.track_id: player_track,
            ball_track.track_id: ball_track,
        }
        tracker.frame_count = 4

        analyzer.tracker = tracker
        analyzer.detector = type(
            "DetectorStub",
            (),
            {"get_detection_statistics": staticmethod(lambda detections: {"frames": len(detections)})},
        )()
        analyzer.behavior_recognizer = type(
            "BehaviorStub",
            (),
            {
                "get_action_statistics": staticmethod(
                    lambda: {
                        "total_actions": 1,
                        "action_counts": {"shoot": 1},
                        "shoot_count": 1,
                    }
                )
            },
        )()
        analyzer.all_detections = {1: [player_track.detections[0]], 2: [ball_track.detections[0]]}
        analyzer.all_tracks = [player_track, ball_track]
        analyzer.all_actions = [
            BasketballAction(
                action_type="shoot",
                start_frame=2,
                end_frame=4,
                confidence=0.82,
                participants=[4],
                shooter_id=4,
                position=(950, 500),
            )
        ]
        analyzer.all_tactics = []

        analyzer._calculate_statistics(fps=30.0)

        self.assertIn("player_summaries", analyzer.statistics)
        self.assertEqual(len(analyzer.statistics["player_summaries"]), 1)
        self.assertEqual(analyzer.statistics["player_summaries"][0]["track_id"], 4)
        self.assertGreater(analyzer.statistics["tracking_stats"]["average_track_length"], 0)
        self.assertGreater(analyzer.statistics["tracking_stats"]["average_latest_confidence"], 0)
        self.assertAlmostEqual(analyzer.statistics["action_stats"]["average_confidence"], 0.82)
        runtime_metadata = analyzer.get_runtime_metadata()
        self.assertEqual(runtime_metadata["tracking"]["player_tracks"], 1)
        self.assertEqual(runtime_metadata["actions"]["total_actions"], 1)
        self.assertEqual(runtime_metadata["tactics"]["total_tactics"], 0)
        self.assertEqual(runtime_metadata["issues"], [])
        self.assertFalse(runtime_metadata["degradation"]["behavior_recognition_failed"])

    def test_analyze_video_keeps_base_results_when_action_and_tactic_recognition_fail(self):
        analyzer = BasketballAnalyzer()
        frame = object()
        player_detection = Detection((100, 100, 150, 220), 0.94, 0, "person", frame_index=0)
        player_track = Track(
            track_id=5,
            class_id=0,
            class_name="person",
            detections=[player_detection],
            start_frame=0,
            end_frame=0,
        )

        analyzer.video_processor = type(
            "VideoProcessorStub",
            (),
            {
                "video_path": "",
                "open": lambda self: True,
                "close": lambda self: None,
                "get_video_info": lambda self: {
                    "width": 1280,
                    "height": 720,
                    "fps": 30.0,
                    "duration": 1.0,
                    "frame_count": 1,
                    "resolution": "1280x720",
                },
                "get_frame": lambda self, frame_index=None: frame if not hasattr(self, "_used") and not setattr(self, "_used", True) else None,
            },
        )()
        analyzer.detector = type(
            "DetectorStub",
            (),
            {
                "load_model": lambda self: True,
                "detect_batch": lambda self, frames, start_frame=0, fps=30.0, frame_indices=None: {
                    (frame_indices[0] if frame_indices else 0): [player_detection]
                },
                "filter_detections": lambda self, detections: detections,
                "get_detection_statistics": lambda self, all_detections: {
                    "total_frames": len(all_detections),
                    "player_detections": 1,
                    "ball_detections": 0,
                },
            },
        )()
        analyzer.tracker = type(
            "TrackerStub",
            (),
            {
                "update": lambda self, detections, frame_index=None: [player_track],
                "get_active_tracks": lambda self, include_inactive=False: [player_track],
                "get_player_tracks": lambda self, include_inactive=False: [player_track],
                "get_ball_tracks": lambda self, include_inactive=False: [],
                "get_track_statistics": lambda self: {
                    "total_tracks": 1,
                    "active_tracks": 1,
                    "player_tracks": 1,
                    "ball_tracks": 0,
                    "frame_count": 1,
                },
                "reset": lambda self: None,
            },
        )()
        analyzer.behavior_recognizer = type(
            "BehaviorStub",
            (),
            {
                "analyze_tracks": lambda self, tracker, fps: (_ for _ in ()).throw(RuntimeError("behavior fail")),
                "get_action_statistics": lambda self: {"total_actions": 0, "action_counts": {}},
                "clear_actions": lambda self: None,
            },
        )()
        analyzer.tactic_recognizer = type(
            "TacticStub",
            (),
            {
                "analyze_tracks_and_actions": lambda self, tracker, actions, fps: (_ for _ in ()).throw(RuntimeError("tactic fail")),
                "clear_tactics": lambda self: None,
            },
        )()
        analyzer.visualizer = object()
        analyzer.config["analysis"]["save_results"] = False

        success = analyzer.analyze_video("fake.mp4")

        self.assertTrue(success)
        self.assertEqual(len(analyzer.all_tracks), 1)
        self.assertEqual(analyzer.all_actions, [])
        self.assertEqual(analyzer.all_tactics, [])
        self.assertTrue(analyzer.is_analyzed)
        runtime_metadata = analyzer.get_runtime_metadata()
        self.assertTrue(runtime_metadata["degradation"]["behavior_recognition_failed"])
        self.assertTrue(runtime_metadata["degradation"]["tactic_recognition_failed"])
        self.assertEqual(len(runtime_metadata["issues"]), 2)

    def test_analyze_video_supports_frame_interval_sampling(self):
        analyzer = BasketballAnalyzer(
            config={
                "video_processor": {"frame_interval": 2},
                "analysis": {"batch_size": 2, "save_results": False, "visualize": False},
            }
        )
        frame = object()
        captured_indices = []

        player_detection = Detection((100, 100, 150, 220), 0.9, 0, "person", frame_index=0)
        player_track = Track(
            track_id=6,
            class_id=0,
            class_name="person",
            detections=[player_detection],
            start_frame=0,
            end_frame=4,
        )

        analyzer.video_processor = type(
            "VideoProcessorStub",
            (),
            {
                "video_path": "",
                "open": lambda self: True,
                "close": lambda self: None,
                "get_video_info": lambda self: {
                    "width": 1280,
                    "height": 720,
                    "fps": 30.0,
                    "duration": 0.2,
                    "frame_count": 5,
                    "resolution": "1280x720",
                },
                "get_frame": lambda self, frame_index=None: frame if frame_index in {0, 2, 4} else None,
            },
        )()
        analyzer.detector = type(
            "DetectorStub",
            (),
            {
                "load_model": lambda self: True,
                "detect_batch": lambda self, frames, start_frame=0, fps=30.0, frame_indices=None: (
                    captured_indices.extend(frame_indices or [])
                    or {idx: [player_detection] for idx in (frame_indices or [])}
                ),
                "filter_detections": lambda self, detections: detections,
                "get_detection_statistics": lambda self, all_detections: {
                    "total_frames": len(all_detections),
                    "player_detections": len(all_detections),
                    "ball_detections": 0,
                },
            },
        )()
        analyzer.tracker = type(
            "TrackerStub",
            (),
            {
                "update": lambda self, detections, frame_index=None: [player_track],
                "get_active_tracks": lambda self, include_inactive=False: [player_track],
                "get_player_tracks": lambda self, include_inactive=False: [player_track],
                "get_ball_tracks": lambda self, include_inactive=False: [],
                "get_track_statistics": lambda self: {
                    "total_tracks": 1,
                    "active_tracks": 1,
                    "player_tracks": 1,
                    "ball_tracks": 0,
                    "frame_count": 3,
                },
                "reset": lambda self: None,
            },
        )()
        analyzer.behavior_recognizer = type(
            "BehaviorStub",
            (),
            {
                "analyze_tracks": lambda self, tracker, fps: [],
                "get_action_statistics": lambda self: {"total_actions": 0, "action_counts": {}},
                "clear_actions": lambda self: None,
            },
        )()
        analyzer.tactic_recognizer = type(
            "TacticStub",
            (),
            {
                "analyze_tracks_and_actions": lambda self, tracker, actions, fps: [],
                "clear_tactics": lambda self: None,
            },
        )()
        analyzer.visualizer = object()

        success = analyzer.analyze_video("fake.mp4")

        self.assertTrue(success)
        self.assertEqual(captured_indices, [0, 2, 4])
        runtime_metadata = analyzer.get_runtime_metadata()
        self.assertEqual(runtime_metadata["sampling"]["frame_interval"], 2)
        self.assertEqual(runtime_metadata["sampling"]["sampled_frame_count"], 3)

    def test_analyze_video_runs_adaptive_resampling_around_dense_frames(self):
        analyzer = BasketballAnalyzer(
            config={
                "video_processor": {"frame_interval": 10},
                "analysis": {"batch_size": 2, "save_results": False, "visualize": False},
            }
        )
        frame = object()
        captured_indices = []

        player_detection = Detection((100, 100, 150, 220), 0.9, 0, "person", frame_index=0)
        dense_detections = [
            Detection((100 + i * 20, 100, 150 + i * 20, 220), 0.88, 0, "person", frame_index=10)
            for i in range(4)
        ]
        player_track = Track(
            track_id=7,
            class_id=0,
            class_name="person",
            detections=[player_detection],
            start_frame=0,
            end_frame=12,
        )

        available_frames = {0, 10, 8, 9, 11, 12}
        analyzer.video_processor = type(
            "VideoProcessorStub",
            (),
            {
                "video_path": "",
                "open": lambda self: True,
                "close": lambda self: None,
                "get_video_info": lambda self: {
                    "width": 1280,
                    "height": 720,
                    "fps": 30.0,
                    "duration": 0.5,
                    "frame_count": 15,
                    "resolution": "1280x720",
                },
                "get_frame": lambda self, frame_index=None: frame if frame_index in available_frames else None,
            },
        )()
        analyzer.detector = type(
            "DetectorStub",
            (),
            {
                "load_model": lambda self: True,
                "detect_batch": lambda self, frames, start_frame=0, fps=30.0, frame_indices=None: (
                    captured_indices.extend(frame_indices or [])
                    or {
                        idx: (dense_detections if idx == 10 else [player_detection])
                        for idx in (frame_indices or [])
                    }
                ),
                "filter_detections": lambda self, detections: detections,
                "get_detection_statistics": lambda self, all_detections: {
                    "total_frames": len(all_detections),
                    "player_detections": sum(len(items) for items in all_detections.values()),
                    "ball_detections": 0,
                },
            },
        )()
        analyzer.tracker = type(
            "TrackerStub",
            (),
            {
                "update": lambda self, detections, frame_index=None: [player_track],
                "get_active_tracks": lambda self, include_inactive=False: [player_track],
                "get_player_tracks": lambda self, include_inactive=False: [player_track],
                "get_ball_tracks": lambda self, include_inactive=False: [],
                "get_track_statistics": lambda self: {
                    "total_tracks": 1,
                    "active_tracks": 1,
                    "player_tracks": 1,
                    "ball_tracks": 0,
                    "frame_count": len(captured_indices),
                },
                "reset": lambda self: None,
            },
        )()
        analyzer.behavior_recognizer = type(
            "BehaviorStub",
            (),
            {
                "analyze_tracks": lambda self, tracker, fps: [],
                "get_action_statistics": lambda self: {"total_actions": 0, "action_counts": {}},
                "clear_actions": lambda self: None,
            },
        )()
        analyzer.tactic_recognizer = type(
            "TacticStub",
            (),
            {
                "analyze_tracks_and_actions": lambda self, tracker, actions, fps: [],
                "clear_tactics": lambda self: None,
            },
        )()
        analyzer.visualizer = object()

        success = analyzer.analyze_video("fake.mp4")

        self.assertTrue(success)
        self.assertIn(10, captured_indices)
        self.assertTrue(any(index in {8, 9, 11, 12} for index in captured_indices))
        runtime_metadata = analyzer.get_runtime_metadata()
        self.assertGreater(runtime_metadata["sampling"]["adaptive_sampled_frame_count"], 0)


class TacticRecognizerTests(SimpleTestCase):
    def test_tactic_recognizer_initializes_required_helpers(self):
        recognizer = TacticRecognizer(court_width=600, court_height=400)

        self.assertTrue(recognizer.court_regions)
        self.assertIn("left_backcourt", recognizer.court_regions)
        self.assertEqual(recognizer.get_tactics_in_range(0, 10), [])

        recognizer.tactics.append(
            BasketballTactic(
                tactic_type="fast_break",
                start_frame=5,
                end_frame=15,
                confidence=0.8,
                participants=[1, 2],
            )
        )
        self.assertEqual(len(recognizer.get_tactics_in_range(0, 10)), 1)

        recognizer.clear_tactics()
        self.assertEqual(recognizer.tactics, [])

    def test_tactic_recognizer_detects_sparse_isolation_from_real_track_frames(self):
        recognizer = TacticRecognizer(court_width=600, court_height=400)

        ball_handler = Track(
            track_id=9,
            class_id=0,
            class_name="person",
            detections=[
                Detection((250, 160, 290, 240), 0.92, 0, "person", frame_index=100),
                Detection((310, 160, 350, 240), 0.92, 0, "person", frame_index=130),
            ],
            start_frame=100,
            end_frame=130,
        )
        teammate_one = Track(
            track_id=4,
            class_id=0,
            class_name="person",
            detections=[
                Detection((40, 40, 80, 120), 0.9, 0, "person", frame_index=100),
                Detection((50, 40, 90, 120), 0.9, 0, "person", frame_index=130),
            ],
            start_frame=100,
            end_frame=130,
        )
        teammate_two = Track(
            track_id=6,
            class_id=0,
            class_name="person",
            detections=[
                Detection((500, 300, 540, 380), 0.9, 0, "person", frame_index=100),
                Detection((510, 300, 550, 380), 0.9, 0, "person", frame_index=130),
            ],
            start_frame=100,
            end_frame=130,
        )
        teammate_three = Track(
            track_id=12,
            class_id=0,
            class_name="person",
            detections=[
                Detection((520, 40, 560, 120), 0.9, 0, "person", frame_index=100),
                Detection((530, 40, 570, 120), 0.9, 0, "person", frame_index=130),
            ],
            start_frame=100,
            end_frame=130,
        )
        dribble = BasketballAction(
            action_type="dribble",
            start_frame=100,
            end_frame=130,
            confidence=0.28,
            participants=[9],
            ball_track_id=21,
        )

        tactics = recognizer.analyze_tracks_and_actions(
            tracker=type(
                "TrackerStub",
                (),
                {"get_player_tracks": lambda self: [ball_handler, teammate_one, teammate_two, teammate_three]},
            )(),
            actions=[dribble],
            fps=30.0,
        )

        tactic_types = [tactic.tactic_type for tactic in tactics]
        self.assertIn("isolation", tactic_types)
        isolation = next(tactic for tactic in tactics if tactic.tactic_type == "isolation")
        self.assertEqual(isolation.participants, [9])
        self.assertGreaterEqual(isolation.confidence, 0.6)

    def test_tactic_recognizer_infers_sparse_fast_break_from_pass_shoot_sequence(self):
        recognizer = TacticRecognizer(court_width=600, court_height=400)

        player_tracks = [
            Track(
                track_id=1,
                class_id=0,
                class_name="person",
                detections=[Detection((40, 260, 80, 340), 0.9, 0, "person", frame_index=300000)],
                start_frame=300000,
                end_frame=300000,
            ),
            Track(
                track_id=2,
                class_id=0,
                class_name="person",
                detections=[Detection((120, 240, 160, 320), 0.9, 0, "person", frame_index=300000)],
                start_frame=300000,
                end_frame=300000,
            ),
            Track(
                track_id=9,
                class_id=0,
                class_name="person",
                detections=[Detection((260, 120, 300, 200), 0.9, 0, "person", frame_index=300090)],
                start_frame=300090,
                end_frame=300090,
            ),
            Track(
                track_id=46,
                class_id=0,
                class_name="person",
                detections=[Detection((400, 240, 440, 320), 0.9, 0, "person", frame_index=300000)],
                start_frame=300000,
                end_frame=300000,
            ),
        ]

        pass_action = BasketballAction(
            action_type="pass",
            start_frame=300000,
            end_frame=300060,
            confidence=0.3,
            participants=[46, 9],
            passer_id=46,
            receiver_id=9,
            position=(420.0, 260.0),
        )
        shoot_action = BasketballAction(
            action_type="shoot",
            start_frame=300090,
            end_frame=300090,
            confidence=0.24,
            participants=[9],
            shooter_id=9,
            position=(290.0, 120.0),
        )

        tactics = recognizer.analyze_tracks_and_actions(
            tracker=type(
                "TrackerStub",
                (),
                {"get_player_tracks": lambda self: player_tracks},
            )(),
            actions=[pass_action, shoot_action],
            fps=30.0,
        )

        tactic_types = [tactic.tactic_type for tactic in tactics]
        self.assertIn("fast_break", tactic_types)
        fast_break = next(tactic for tactic in tactics if tactic.tactic_type == "fast_break")
        self.assertEqual(fast_break.participants, [9, 46])
        self.assertGreater(fast_break.confidence, 0.4)


class BehaviorRecognizerTests(SimpleTestCase):
    def test_behavior_recognizer_infers_sparse_actions_when_standard_detection_is_empty(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)

        player_one = Track(
            track_id=1,
            class_id=0,
            class_name="person",
            detections=[
                Detection((80, 200, 120, 280), 0.9, 0, "person", frame_index=0),
                Detection((90, 200, 130, 280), 0.9, 0, "person", frame_index=10),
            ],
            start_frame=0,
            end_frame=10,
        )
        player_two = Track(
            track_id=2,
            class_id=0,
            class_name="person",
            detections=[
                Detection((180, 200, 220, 280), 0.9, 0, "person", frame_index=30),
                Detection((190, 200, 230, 280), 0.9, 0, "person", frame_index=40),
            ],
            start_frame=30,
            end_frame=40,
        )
        ball_track = Track(
            track_id=3,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((98, 220, 108, 230), 0.85, 32, "sports ball", frame_index=0),
                Detection((100, 220, 110, 230), 0.85, 32, "sports ball", frame_index=10),
                Detection((188, 220, 198, 230), 0.85, 32, "sports ball", frame_index=30),
                Detection((192, 220, 202, 230), 0.85, 32, "sports ball", frame_index=40),
            ],
            start_frame=0,
            end_frame=40,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            1: player_one,
            2: player_two,
            3: ball_track,
        }

        actions = recognizer.analyze_tracks(tracker, fps=30.0)
        action_types = [action.action_type for action in actions]

        self.assertIn("dribble", action_types)
        self.assertIn("pass", action_types)

    def test_behavior_recognizer_infers_actions_from_fragmented_ball_tracks(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)

        player_one = Track(
            track_id=1,
            class_id=0,
            class_name="person",
            detections=[
                Detection((80, 200, 120, 280), 0.9, 0, "person", frame_index=0),
                Detection((90, 200, 130, 280), 0.9, 0, "person", frame_index=20),
            ],
            start_frame=0,
            end_frame=20,
        )
        player_two = Track(
            track_id=2,
            class_id=0,
            class_name="person",
            detections=[
                Detection((260, 160, 300, 240), 0.9, 0, "person", frame_index=40),
                Detection((280, 120, 320, 200), 0.9, 0, "person", frame_index=60),
            ],
            start_frame=40,
            end_frame=60,
        )
        ball_track_one = Track(
            track_id=10,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((98, 220, 108, 230), 0.85, 32, "sports ball", frame_index=10),
            ],
            start_frame=10,
            end_frame=10,
        )
        ball_track_two = Track(
            track_id=11,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((288, 132, 298, 142), 0.85, 32, "sports ball", frame_index=50),
            ],
            start_frame=50,
            end_frame=50,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            1: player_one,
            2: player_two,
            10: ball_track_one,
            11: ball_track_two,
        }
        tracker.frame_count = 60
        tracker.current_max_gap = 100

        actions = recognizer.analyze_tracks(tracker, fps=30.0)
        action_types = [action.action_type for action in actions]

        self.assertIn("pass", action_types)
        self.assertIn("shoot", action_types)

    def test_behavior_recognizer_uses_real_court_dimensions_for_sparse_shot_candidates(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        recognizer.set_court_dimensions(1200, 1000)

        player = Track(
            track_id=7,
            class_id=0,
            class_name="person",
            detections=[
                Detection((560, 760, 620, 900), 0.9, 0, "person", frame_index=20),
                Detection((570, 780, 630, 920), 0.9, 0, "person", frame_index=40),
            ],
            start_frame=20,
            end_frame=40,
        )
        ball_track_one = Track(
            track_id=21,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((590, 760, 605, 775), 0.85, 32, "sports ball", frame_index=20),
            ],
            start_frame=20,
            end_frame=20,
        )
        ball_track_two = Track(
            track_id=22,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((596, 900, 611, 915), 0.85, 32, "sports ball", frame_index=40),
            ],
            start_frame=40,
            end_frame=40,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            7: player,
            21: ball_track_one,
            22: ball_track_two,
        }
        tracker.frame_count = 40
        tracker.current_max_gap = 60

        actions = recognizer.analyze_tracks(tracker, fps=30.0)

        self.assertIn("shoot", [action.action_type for action in actions])

    def test_behavior_recognizer_infers_shot_after_pass_toward_hoop(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        recognizer.set_court_dimensions(1200, 1000)

        passer = Track(
            track_id=1,
            class_id=0,
            class_name="person",
            detections=[
                Detection((920, 300, 980, 440), 0.9, 0, "person", frame_index=10),
            ],
            start_frame=10,
            end_frame=10,
        )
        receiver = Track(
            track_id=2,
            class_id=0,
            class_name="person",
            detections=[
                Detection((760, 680, 820, 820), 0.9, 0, "person", frame_index=40),
            ],
            start_frame=40,
            end_frame=40,
        )
        ball_track_one = Track(
            track_id=30,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((950, 350, 965, 365), 0.85, 32, "sports ball", frame_index=10),
            ],
            start_frame=10,
            end_frame=10,
        )
        ball_track_two = Track(
            track_id=31,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((785, 760, 800, 775), 0.85, 32, "sports ball", frame_index=40),
            ],
            start_frame=40,
            end_frame=40,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            1: passer,
            2: receiver,
            30: ball_track_one,
            31: ball_track_two,
        }
        tracker.frame_count = 40
        tracker.current_max_gap = 60

        actions = recognizer.analyze_tracks(tracker, fps=30.0)
        action_types = [action.action_type for action in actions]

        self.assertIn("pass", action_types)
        self.assertIn("shoot", action_types)

    def test_behavior_recognizer_infers_fragmented_dribble_from_player_movement(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        recognizer.set_court_dimensions(1200, 1000)

        player = Track(
            track_id=9,
            class_id=0,
            class_name="person",
            detections=[
                Detection((760, 620, 820, 760), 0.9, 0, "person", frame_index=299970),
                Detection((810, 650, 870, 790), 0.9, 0, "person", frame_index=300000),
            ],
            start_frame=299970,
            end_frame=300000,
        )
        ball_track = Track(
            track_id=57,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((830, 700, 845, 715), 0.85, 32, "sports ball", frame_index=300090),
            ],
            start_frame=300090,
            end_frame=300090,
        )

        tracker = ByteTrackTracker()
        tracker.tracks = {
            9: player,
            57: ball_track,
        }
        tracker.frame_count = 300090
        tracker.current_max_gap = 180

        actions = recognizer.analyze_tracks(tracker, fps=30.0)
        action_types = [action.action_type for action in actions]

        self.assertIn("dribble", action_types)

    def test_behavior_recognizer_returns_empty_actions_without_ball_tracks(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        tracker = ByteTrackTracker()
        tracker.tracks = {}

        actions = recognizer.analyze_tracks(tracker, fps=30.0)

        self.assertEqual(actions, [])
        self.assertEqual(recognizer.get_possession_summary()["handlers"], [])

    def test_behavior_recognizer_builds_possession_summary_from_rule_candidates(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        player = Track(
            track_id=9,
            class_id=0,
            class_name="person",
            detections=[
                Detection((100, 100, 160, 240), 0.9, 0, "person", frame_index=10),
                Detection((104, 100, 164, 240), 0.9, 0, "person", frame_index=14),
            ],
            start_frame=10,
            end_frame=14,
        )
        ball_track = Track(
            track_id=20,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((118, 132, 130, 144), 0.28, 32, "sports ball", frame_index=10, source="rule"),
                Detection((120, 134, 132, 146), 0.3, 32, "sports ball", frame_index=14, source="rule"),
            ],
            start_frame=10,
            end_frame=14,
        )
        tracker = ByteTrackTracker()
        tracker.tracks = {9: player, 20: ball_track}

        recognizer.analyze_tracks(tracker, fps=30.0)
        summary = recognizer.get_possession_summary()

        self.assertTrue(summary["handlers"])
        self.assertEqual(summary["primary_handler"]["player_id"], 9)
        self.assertTrue(summary["supports_dribbling"])

    def test_behavior_recognizer_detects_pass_from_handler_change(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        player_one = Track(
            track_id=1,
            class_id=0,
            class_name="person",
            detections=[
                Detection((80, 160, 140, 300), 0.9, 0, "person", frame_index=10),
            ],
            start_frame=10,
            end_frame=10,
        )
        player_two = Track(
            track_id=2,
            class_id=0,
            class_name="person",
            detections=[
                Detection((240, 150, 300, 290), 0.9, 0, "person", frame_index=20),
            ],
            start_frame=20,
            end_frame=20,
        )
        first_ball = Track(
            track_id=30,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((104, 190, 116, 202), 0.3, 32, "sports ball", frame_index=10, source="rule"),
            ],
            start_frame=10,
            end_frame=10,
        )
        second_ball = Track(
            track_id=31,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((264, 186, 276, 198), 0.3, 32, "sports ball", frame_index=20, source="rule"),
            ],
            start_frame=20,
            end_frame=20,
        )
        tracker = ByteTrackTracker()
        tracker.tracks = {1: player_one, 2: player_two, 30: first_ball, 31: second_ball}

        actions = recognizer.analyze_tracks(tracker, fps=30.0)
        passing = [action for action in actions if action.action_type == "pass"]

        self.assertTrue(passing)
        self.assertLessEqual(max(action.confidence for action in passing), 0.42)

    def test_behavior_recognizer_does_not_overstate_low_confidence_ball_candidates(self):
        recognizer = BehaviorRecognizer(court_width=600, court_height=400)
        player = Track(
            track_id=5,
            class_id=0,
            class_name="person",
            detections=[
                Detection((100, 120, 160, 260), 0.9, 0, "person", frame_index=10),
                Detection((102, 122, 162, 262), 0.9, 0, "person", frame_index=14),
            ],
            start_frame=10,
            end_frame=14,
        )
        ball_track = Track(
            track_id=40,
            class_id=32,
            class_name="sports ball",
            detections=[
                Detection((150, 180, 162, 192), 0.12, 32, "sports ball", frame_index=10, source="rule"),
                Detection((151, 181, 163, 193), 0.12, 32, "sports ball", frame_index=14, source="rule"),
            ],
            start_frame=10,
            end_frame=14,
        )
        tracker = ByteTrackTracker()
        tracker.tracks = {5: player, 40: ball_track}

        actions = recognizer.analyze_tracks(tracker, fps=30.0)

        self.assertFalse(any(action.confidence > 0.5 for action in actions))


@override_settings(MEDIA_ROOT=tempfile.gettempdir())
class AnalyzeVideoTaskTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="coach_test", password="test123456")
        self.event = Event.objects.create(
            name="毕业设计测试赛事",
            type="5v5",
            start_date=timezone.now().date(),
            end_date=timezone.now().date(),
            location="测试球馆",
            max_teams=8,
            registered_teams=2,
            entry_fee=0,
            status="registering",
        )
        self.match = Match.objects.create(
            event=self.event,
            round="group",
            team_a="Lakers",
            team_b="Celtics",
            match_time=timezone.now(),
            venue="Court A",
            status="pending",
        )
        self.video_analysis = VideoAnalysis.objects.create(
            match=self.match,
            video_file=SimpleUploadedFile(
                "sample.mp4", b"fake video bytes", content_type="video/mp4"
            ),
            original_filename="sample.mp4",
            file_size=1024,
            created_by=self.user,
        )

    @patch("core.tasks.cloud_storage_service.upload_video")
    @patch("core.video_compression.video_compression_service.compress_video")
    @patch("core.video_compression.video_compression_service.get_video_info")
    @patch("core.video_analysis.analyzer.BasketballAnalyzer")
    def test_analyze_video_updates_record_on_real_analysis_success(
        self,
        analyzer_cls,
        get_video_info,
        compress_video,
        upload_video,
    ):
        get_video_info.return_value = {
            "duration": 120.0,
            "resolution": "1280x720",
            "file_size_mb": 10,
        }
        compress_video.return_value = {
            "success": False,
            "error": "skip compression in tests",
        }
        upload_video.return_value = {"url": "https://example.com/video.mp4"}

        analyzer = analyzer_cls.return_value
        analyzer.analyze_video.return_value = True
        analyzer.get_analysis_results.return_value = {
            "video_info": {
                "duration": 96.5,
                "frame_count": 2400,
                "resolution": "1920x1080",
            },
            "statistics": {
                "total_frames_processed": 2400,
                "total_tracks_identified": 2,
                "total_actions_recognized": 2,
            },
            "tracks": [
                {
                    "track_id": 8,
                    "team": "team_a",
                    "points": 10,
                    "rebounds": 4,
                    "assists": 3,
                    "field_goal_made": 4,
                    "field_goal_attempted": 8,
                    "three_point_made": 1,
                    "three_point_attempted": 3,
                },
                {
                    "track_id": 12,
                    "team": "team_b",
                    "points": 6,
                    "rebounds": 5,
                    "assists": 2,
                    "field_goal_made": 3,
                    "field_goal_attempted": 7,
                    "three_point_made": 1,
                    "three_point_attempted": 4,
                },
            ],
            "actions": [
                {"action_type": "shooting"},
                {"action_type": "passing"},
            ],
        }

        success = analyze_video(self.video_analysis.id)

        self.assertTrue(success)
        self.video_analysis.refresh_from_db()
        analyzer_cls.assert_called_once()
        called_config = analyzer_cls.call_args.kwargs["config"]
        self.assertEqual(called_config["video_processor"]["frame_interval"], 1)
        self.assertEqual(called_config["runtime"]["sampling_mode"], "full_frame")
        self.assertEqual(self.video_analysis.status, "completed")
        self.assertEqual(self.video_analysis.duration, 96.5)
        self.assertEqual(self.video_analysis.resolution, "1920x1080")
        self.assertIsNotNone(self.video_analysis.completed_at)
        self.assertEqual(self.video_analysis.detection_results["player_count"], 2)
        self.assertEqual(self.video_analysis.analysis_result["action_count"], 2)
        self.assertEqual(self.video_analysis.detection_results["source"], "real")
        self.assertFalse(self.video_analysis.detection_results["fallback_used"])
        self.assertEqual(self.video_analysis.detection_results["failure_reason"], "")
        self.assertIn("metadata", self.video_analysis.detection_results)
        self.assertEqual(self.video_analysis.detection_results["stage"], "completed")
        self.assertTrue(self.video_analysis.detection_results["processing_started_at"])
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["video_analysis_id"],
            self.video_analysis.id,
        )
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["sampling_mode"],
            "full_frame",
        )


class VideoClipAnalysisSerializerTests(SimpleTestCase):
    def test_clip_serializer_rejects_invalid_time_range(self):
        serializer = VideoClipAnalysisCreateSerializer(
            data={"start_time": 30, "end_time": 20}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("end_time", serializer.errors)

    def test_clip_serializer_rejects_too_short_duration(self):
        serializer = VideoClipAnalysisCreateSerializer(
            data={"start_time": 10, "end_time": 12}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("duration", serializer.errors)

    def test_clip_serializer_rejects_too_long_duration(self):
        serializer = VideoClipAnalysisCreateSerializer(
            data={"start_time": 0, "end_time": 200}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("duration", serializer.errors)


@override_settings(ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"])
class VideoClipAnalysisApiTests(TestCase):
    def setUp(self):
        self.temp_media_dir = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.temp_media_dir)
        self.override.enable()

        self.client = APIClient()
        self.user = User.objects.create_user(
            username="clip_user",
            password="testpass123",
            is_staff=True,
        )
        self.client.force_authenticate(user=self.user)

        self.event = Event.objects.create(
            name="片段分析测试赛事",
            type="5v5",
            start_date=timezone.now().date(),
            end_date=timezone.now().date(),
            location="测试球馆",
            max_teams=8,
            registered_teams=2,
            entry_fee=0,
            status="ongoing",
        )
        self.match = Match.objects.create(
            event=self.event,
            round="group",
            team_a="Alpha",
            team_b="Beta",
            match_time=timezone.now(),
            venue="主场馆",
            status="ended",
        )
        self.video_analysis = VideoAnalysis.objects.create(
            match=self.match,
            video_file=SimpleUploadedFile("game.mp4", b"fake-video-content", content_type="video/mp4"),
            original_filename="game.mp4",
            file_size=1024,
            duration=180.0,
            resolution="1280x720",
            status="completed",
            created_by=self.user,
            detection_results=build_default_result(),
            analysis_result=build_default_result(),
        )

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.temp_media_dir, ignore_errors=True)

    def test_analyze_clip_rejects_duration_longer_than_limit(self):
        response = self.client.post(
            f"/api/video-analysis/{self.video_analysis.id}/analyze_clip/",
            {"start_time": 0, "end_time": 130},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        payload = response.json()
        self.assertEqual(payload["code"], 400)
        self.assertEqual(VideoClipAnalysis.objects.count(), 0)

    @patch("core.views.process_video_clip_async")
    def test_analyze_clip_creates_clip_record(self, mocked_process):
        response = self.client.post(
            f"/api/video-analysis/{self.video_analysis.id}/analyze_clip/",
            {"start_time": 12, "end_time": 30},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()["data"]
        clip_analysis = VideoClipAnalysis.objects.get(id=payload["clip_analysis_id"])

        self.assertEqual(clip_analysis.start_time, 12)
        self.assertEqual(clip_analysis.end_time, 30)
        self.assertEqual(clip_analysis.duration, 18)
        self.assertEqual(clip_analysis.status, "pending")
        mocked_process.assert_called_once_with(clip_analysis.id)

    @patch("core.video_compression.video_compression_service.extract_clip")
    def test_clip_analysis_marks_failed_when_extraction_fails(self, mocked_extract):
        mocked_extract.return_value = {
            "success": False,
            "error": "ffmpeg clip extraction failed",
            "message": "clip extraction failed",
        }
        clip_analysis = VideoClipAnalysis.objects.create(
            source_video_analysis=self.video_analysis,
            start_time=10,
            end_time=25,
            duration=15,
            status="pending",
            created_by=self.user,
        )

        from .tasks import analyze_video_clip

        result = analyze_video_clip(clip_analysis.id)
        clip_analysis.refresh_from_db()

        self.assertFalse(result)
        self.assertEqual(clip_analysis.status, "failed")
        self.assertIn("ffmpeg clip extraction failed", clip_analysis.failure_reason)

    def test_clip_analysis_detail_returns_stable_shape(self):
        clip_analysis = VideoClipAnalysis.objects.create(
            source_video_analysis=self.video_analysis,
            start_time=20,
            end_time=40,
            duration=20,
            status="completed",
            clip_file=SimpleUploadedFile("clip.mp4", b"clip-video-content", content_type="video/mp4"),
            detection_results=build_default_result(),
            analysis_result=build_default_result(),
            created_by=self.user,
            completed_at=timezone.now(),
        )

        response = self.client.get(
            f"/api/video-analysis/{self.video_analysis.id}/clip_analyses/{clip_analysis.id}/"
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["id"], clip_analysis.id)
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["start_time"], 20.0)
        self.assertEqual(data["end_time"], 40.0)
        self.assertIn("clip_video_url", data)
        self.assertIn("is_browser_playable", data)
        self.assertIn("detection_results", data)
        self.assertIn("match_info", data)

    @patch("core.tasks.cloud_storage_service.upload_video")
    @patch("core.video_compression.video_compression_service.compress_video")
    @patch("core.video_compression.video_compression_service.get_video_info")
    @patch("core.video_analysis.analyzer.BasketballAnalyzer")
    def test_analyze_video_persists_action_driven_summary_from_real_result(
        self,
        analyzer_cls,
        get_video_info,
        compress_video,
        upload_video,
    ):
        get_video_info.return_value = {
            "duration": 120.0,
            "resolution": "1920x1080",
            "file_size_mb": 10,
        }
        compress_video.return_value = {
            "success": False,
            "error": "skip compression in tests",
        }
        upload_video.return_value = {"url": "https://example.com/video.mp4"}

        analyzer = analyzer_cls.return_value
        analyzer.analyze_video.return_value = True
        analyzer.get_runtime_metadata.return_value = {
            "tracking": {"player_tracks": 2},
            "actions": {"total_actions": 2, "unique_player_count": 2},
        }
        analyzer.get_analysis_results.return_value = {
            "video_info": {
                "duration": 30.0,
                "frame_count": 300,
                "resolution": "1920x1080",
            },
            "statistics": {
                "total_frames_processed": 300,
                "total_tracks_identified": 2,
                "total_actions_recognized": 2,
            },
            "tracks": [
                {
                    "track_id": 46,
                    "player_name": "Player 46",
                    "team": "team_a",
                    "action_counts": {"pass": 1},
                    "total_distance": 150.0,
                },
                {
                    "track_id": 9,
                    "player_name": "Player 9",
                    "team": "team_b",
                    "field_goal_attempted": 1,
                    "action_counts": {"shoot": 1},
                    "total_distance": 180.0,
                },
            ],
            "actions": [
                {"action_type": "pass", "participants": [46, 9], "passer_id": 46, "receiver_id": 9},
                {"action_type": "shoot", "participants": [9], "shooter_id": 9},
            ],
        }

        success = analyze_video(self.video_analysis.id)

        self.assertTrue(success)
        self.video_analysis.refresh_from_db()
        key_insights = " ".join(
            self.video_analysis.detection_results["analysis_summary"]["key_insights"]
        )
        player_highlights = " ".join(
            self.video_analysis.detection_results["player_highlights"]["summary"]
        )

        self.assertEqual(self.video_analysis.detection_results["source"], "real")
        self.assertEqual(self.video_analysis.detection_results["actions_recognized"]["passing"], 1)
        self.assertEqual(self.video_analysis.detection_results["actions_recognized"]["shooting"], 1)
        self.assertIn("Player 46在球的转移中承担了更多发起任务", key_insights)
        self.assertIn("Player 9在当前片段中承担了主要终结尝试", key_insights)
        self.assertIn("Player 46", player_highlights)
        self.assertIn("转移", player_highlights)

    @patch("core.tasks._generate_simulated_result")
    @patch("core.tasks.cloud_storage_service.upload_video")
    @patch("core.video_compression.video_compression_service.compress_video")
    @patch("core.video_compression.video_compression_service.get_video_info")
    @patch("core.video_analysis.analyzer.BasketballAnalyzer")
    def test_analyze_video_falls_back_to_simulated_result_when_real_analysis_fails(
        self,
        analyzer_cls,
        get_video_info,
        compress_video,
        upload_video,
        generate_simulated_result,
    ):
        get_video_info.return_value = {
            "duration": 88.0,
            "resolution": "854x480",
            "file_size_mb": 5,
        }
        compress_video.return_value = {
            "success": False,
            "error": "skip compression in tests",
        }
        upload_video.return_value = {"url": "https://example.com/video.mp4"}
        analyzer = analyzer_cls.return_value
        analyzer.analyze_video.side_effect = RuntimeError("mock analyzer failure")
        analyzer.get_runtime_metadata.return_value = {
            "tracking": {"player_tracks": 1},
            "issues": [{"stage": "behavior_recognition", "message": "mock analyzer failure"}],
            "degradation": {"behavior_recognition_failed": True, "tactic_recognition_failed": False},
        }
        generate_simulated_result.return_value = {
            "player_count": 3,
            "action_count": 0,
            "accuracy": 0.0,
            "player_stats": [],
            "team_stats": {"team_a": {}, "team_b": {}},
            "analysis_summary": {"key_insights": ["fallback"], "recommendations": []},
        }

        success = analyze_video(self.video_analysis.id)

        self.assertTrue(success)
        self.video_analysis.refresh_from_db()
        analyzer_cls.assert_called_once()
        self.assertEqual(self.video_analysis.status, "completed")
        self.assertEqual(self.video_analysis.duration, 88.0)
        self.assertEqual(self.video_analysis.resolution, "854x480")
        self.assertIsNotNone(self.video_analysis.completed_at)
        self.assertEqual(self.video_analysis.detection_results["player_count"], 3)
        self.assertEqual(self.video_analysis.detection_results["source"], "fallback")
        self.assertTrue(self.video_analysis.detection_results["fallback_used"])
        self.assertEqual(self.video_analysis.detection_results["stage"], "fallback_completed")
        self.assertIn("mock analyzer failure", self.video_analysis.detection_results["failure_reason"])
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["video_analysis_id"],
            self.video_analysis.id,
        )
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["fallback_trigger"],
            "real_analysis_exception_or_invalid_result",
        )
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["sampling_mode"],
            "full_frame",
        )
        self.assertTrue(
            self.video_analysis.detection_results["metadata"]["analyzer"]["degradation"]["behavior_recognition_failed"]
        )
        self.assertEqual(
            self.video_analysis.analysis_result["analysis_summary"]["key_insights"],
            ["fallback"],
        )

    @patch("core.tasks._generate_simulated_result")
    @patch("core.tasks.cloud_storage_service.upload_video")
    @patch("core.video_compression.video_compression_service.compress_video")
    @patch("core.video_compression.video_compression_service.get_video_info")
    @patch("core.video_analysis.analyzer.BasketballAnalyzer")
    def test_analyze_video_falls_back_when_real_result_is_empty(
        self,
        analyzer_cls,
        get_video_info,
        compress_video,
        upload_video,
        generate_simulated_result,
    ):
        get_video_info.return_value = {
            "duration": 66.0,
            "resolution": "1280x720",
            "file_size_mb": 8,
        }
        compress_video.return_value = {
            "success": False,
            "error": "skip compression in tests",
        }
        upload_video.return_value = {"url": "https://example.com/video.mp4"}

        analyzer = analyzer_cls.return_value
        analyzer.analyze_video.return_value = True
        analyzer.get_runtime_metadata.return_value = {
            "tracking": {"player_tracks": 0},
            "issues": [{"stage": "result_validation", "message": "empty result"}],
            "degradation": {"behavior_recognition_failed": False, "tactic_recognition_failed": False},
        }
        analyzer.get_analysis_results.return_value = {
            "video_info": {
                "duration": 66.0,
                "frame_count": 1200,
                "resolution": "1280x720",
            },
            "statistics": {},
            "tracks": [],
            "actions": [],
        }
        generate_simulated_result.return_value = {
            "player_count": 3,
            "action_count": 0,
            "accuracy": 0.0,
            "player_stats": [],
            "team_stats": {"team_a": {}, "team_b": {}},
            "analysis_summary": {"key_insights": ["fallback"], "recommendations": []},
        }

        success = analyze_video(self.video_analysis.id)

        self.assertTrue(success)
        self.video_analysis.refresh_from_db()
        analyzer_cls.assert_called_once()
        self.assertEqual(self.video_analysis.detection_results["source"], "fallback")
        self.assertTrue(self.video_analysis.detection_results["fallback_used"])
        self.assertEqual(self.video_analysis.detection_results["stage"], "fallback_completed")
        self.assertIn("真实分析结果为空或无效", self.video_analysis.detection_results["failure_reason"])
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["video_analysis_id"],
            self.video_analysis.id,
        )
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["fallback_trigger"],
            "real_analysis_exception_or_invalid_result",
        )
        self.assertEqual(
            self.video_analysis.detection_results["metadata"]["pipeline"]["sampling_mode"],
            "full_frame",
        )
