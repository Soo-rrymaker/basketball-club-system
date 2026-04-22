import tempfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from .models import Event, Match, VideoAnalysis
from .tasks import analyze_video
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
        self.assertEqual(self.video_analysis.status, "completed")
        self.assertEqual(self.video_analysis.duration, 96.5)
        self.assertEqual(self.video_analysis.resolution, "1920x1080")
        self.assertIsNotNone(self.video_analysis.completed_at)
        self.assertEqual(self.video_analysis.detection_results["player_count"], 2)
        self.assertEqual(self.video_analysis.analysis_result["action_count"], 2)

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
        self.assertEqual(self.video_analysis.status, "completed")
        self.assertEqual(self.video_analysis.duration, 88.0)
        self.assertEqual(self.video_analysis.resolution, "854x480")
        self.assertIsNotNone(self.video_analysis.completed_at)
        self.assertEqual(self.video_analysis.detection_results["player_count"], 3)
        self.assertEqual(
            self.video_analysis.analysis_result["analysis_summary"]["key_insights"],
            ["fallback"],
        )
