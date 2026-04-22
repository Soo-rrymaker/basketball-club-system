from django.test import SimpleTestCase

from .video_analysis.result_formatter import build_default_result, format_analysis_result


class VideoAnalysisResultFormatterTests(SimpleTestCase):
    def test_build_default_result_returns_frontend_safe_shape(self):
        result = build_default_result()

        self.assertEqual(result["player_count"], 0)
        self.assertEqual(result["action_count"], 0)
        self.assertEqual(result["player_stats"], [])
        self.assertIn("team_a", result["team_stats"])
        self.assertIn("team_b", result["team_stats"])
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
                {"action_type": "shooting"},
                {"action_type": "passing"},
                {"action_type": "passing"},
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
        self.assertTrue(result["analysis_summary"]["key_insights"])
        self.assertTrue(result["analysis_summary"]["recommendations"])

    def test_format_analysis_result_handles_non_dict_input(self):
        result = format_analysis_result(None)

        self.assertEqual(result, build_default_result())
