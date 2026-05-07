"""
篮球视频分析主模块
整合所有功能：视频处理、目标检测、跟踪、行为识别、战术识别、可视化
"""
import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional, Generator
import logging
import json
import os
from datetime import datetime

from .video_processor import VideoProcessor
from .detector import YOLODetector, Detection
from .tracker import ByteTrackTracker, Track
from .behavior_recognizer import BehaviorRecognizer, BasketballAction
from .tactic_recognizer import TacticRecognizer, BasketballTactic
from .visualizer import BasketballVisualizer

logger = logging.getLogger(__name__)


class BasketballAnalyzer:
    """篮球视频分析器主类"""
    
    def __init__(self, config: Dict = None):
        """
        初始化篮球分析器
        
        Args:
            config: 配置字典
        """
        # 默认配置
        self.config = {
            'video_processor': {
                'target_size': (640, 640),
                'frame_interval': 1  # 处理每一帧
            },
            'detector': {
                'model_path': 'yolov8n.pt',
                'confidence_threshold': 0.5,
                'device': 'cpu',
                'enable_ball_candidate_compensation': True
            },
            'tracker': {
                'max_age': 30,
                'min_hits': 3,
                'iou_threshold': 0.3
            },
            'behavior_recognizer': {
                'court_width': 640,
                'court_height': 480
            },
            'tactic_recognizer': {
                'court_width': 640,
                'court_height': 480
            },
            'visualizer': {
                'court_width': 640,
                'court_height': 480
            },
            'analysis': {
                'batch_size': 10,
                'save_results': True,
                'output_dir': 'analysis_results',
                'visualize': True,
                'save_video': True
            }
        }
        
        # 更新用户配置
        if config:
            self._update_config(config)
        
        # 初始化组件
        self.video_processor = None
        self.detector = None
        self.tracker = None
        self.behavior_recognizer = None
        self.tactic_recognizer = None
        self.visualizer = None
        
        # 分析结果
        self.video_info = None
        self.all_detections = {}  # frame_index -> List[Detection]
        self.all_tracks = []      # List[Track]
        self.all_actions = []     # List[BasketballAction]
        self.all_tactics = []     # List[BasketballTactic]
        self.ball_detection_summary = {}
        self.possession_summary = {}
        self.statistics = {}      # 统计信息
        
        # 分析状态
        self.is_analyzed = False
        self.analysis_progress = 0.0
        self.runtime_issues = []
        self.sampled_frame_count = 0
        self.adaptive_sampled_frame_count = 0
        
    def _update_config(self, config: Dict):
        """更新配置"""
        def deep_update(source, updates):
            for key, value in updates.items():
                if key in source and isinstance(source[key], dict) and isinstance(value, dict):
                    deep_update(source[key], value)
                else:
                    source[key] = value
        
        deep_update(self.config, config)
    
    def initialize_components(self):
        """初始化所有组件"""
        logger.info("初始化分析组件...")
        
        # 初始化视频处理器
        self.video_processor = VideoProcessor("")
        
        # 初始化目标检测器
        detector_config = self.config['detector']
        self.detector = YOLODetector(
            model_path=detector_config['model_path'],
            confidence_threshold=detector_config['confidence_threshold'],
            device=detector_config['device'],
            enable_ball_candidate_compensation=detector_config.get('enable_ball_candidate_compensation', True),
        )
        
        # 初始化跟踪器
        tracker_config = self.config['tracker']
        self.tracker = ByteTrackTracker(
            max_age=tracker_config['max_age'],
            min_hits=tracker_config['min_hits'],
            iou_threshold=tracker_config['iou_threshold']
        )
        
        # 初始化行为识别器
        behavior_config = self.config['behavior_recognizer']
        self.behavior_recognizer = BehaviorRecognizer(
            court_width=behavior_config['court_width'],
            court_height=behavior_config['court_height']
        )
        
        # 初始化战术识别器
        tactic_config = self.config['tactic_recognizer']
        self.tactic_recognizer = TacticRecognizer(
            court_width=tactic_config['court_width'],
            court_height=tactic_config['court_height']
        )
        
        # 初始化可视化器
        visualizer_config = self.config['visualizer']
        self.visualizer = BasketballVisualizer(
            court_width=visualizer_config['court_width'],
            court_height=visualizer_config['court_height']
        )
        
        logger.info("所有组件初始化完成")
    
    def analyze_video(self, video_path: str) -> bool:
        """
        分析篮球视频
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            bool: 分析是否成功
        """
        logger.info(f"开始分析视频: {video_path}")
        
        try:
            # 初始化组件（如果尚未初始化）
            if not self.video_processor:
                self.initialize_components()
            
            # 打开视频
            self.video_processor.video_path = video_path
            if not self.video_processor.open():
                logger.error(f"无法打开视频文件: {video_path}")
                return False
            
            # 获取视频信息
            self.video_info = self.video_processor.get_video_info()
            logger.info(f"视频信息: {self.video_info}")
            self._sync_component_dimensions_with_video()
            
            # 重置分析状态
            self._reset_analysis()
            
            # 加载YOLO模型
            if not self.detector.load_model():
                logger.error("YOLO模型加载失败")
                self.video_processor.close()
                return False
            
            # 分析视频
            analysis_config = self.config['analysis']
            video_processor_config = self.config['video_processor']
            batch_size = analysis_config['batch_size']
            frame_interval = max(1, int(video_processor_config.get('frame_interval', 1)))
            fps = self.video_info['fps']
            
            total_frames = self.video_info['frame_count']
            next_frame_index = 0
            self.sampled_frame_count = 0
            
            logger.info(f"开始处理视频，总帧数: {total_frames}, 采样间隔: {frame_interval}")
            
            # 批量处理视频帧
            while next_frame_index < total_frames:
                # 读取一批帧
                frames = []
                frame_indices = []
                
                for _ in range(batch_size):
                    if next_frame_index >= total_frames:
                        break

                    frame = self.video_processor.get_frame(next_frame_index)
                    if frame is None:
                        break
                    
                    frames.append(frame)
                    frame_indices.append(next_frame_index)
                    next_frame_index += frame_interval
                    self.sampled_frame_count += 1
                
                if not frames:
                    break
                
                # 批量检测
                batch_detections = self.detector.detect_batch(
                    frames, start_frame=frame_indices[0], fps=fps, frame_indices=frame_indices
                )
                
                # 更新跟踪器
                for frame_idx, detections in batch_detections.items():
                    # 过滤检测结果
                    filtered_detections = self.detector.filter_detections(detections)
                    
                    # 更新跟踪器
                    updated_tracks = self.tracker.update(filtered_detections, frame_index=frame_idx)
                    
                    # 保存检测结果
                    self.all_detections[frame_idx] = filtered_detections
                
                # 更新进度
                last_processed_frame = frame_indices[-1] if frame_indices else 0
                self.analysis_progress = min((last_processed_frame + 1) / total_frames, 1.0)
                
                # 每处理100帧打印一次进度
                if self.sampled_frame_count % 100 == 0:
                    logger.info(f"处理进度: {last_processed_frame + 1}/{total_frames} "
                               f"({self.analysis_progress*100:.1f}%)")

            self._run_adaptive_resampling(
                total_frames=total_frames,
                fps=fps,
                frame_interval=frame_interval,
                batch_size=batch_size,
            )
             
            # 关闭视频
            self.video_processor.close()
            
            # 获取所有轨迹
            self.all_tracks = self.tracker.get_active_tracks(include_inactive=True)
            logger.info(
                "基础检测完成: detections=%s, tracks=%s, player_tracks=%s",
                len(self.all_detections),
                len(self.all_tracks),
                len(self.tracker.get_player_tracks(include_inactive=True)) if self.tracker else 0,
            )

            if not self._has_valid_base_results():
                logger.error("基础检测结果无效，无法生成稳定分析结果")
                return False

            # 识别篮球动作
            self._run_behavior_recognition(fps)
            
            # 识别篮球战术
            self._run_tactic_recognition(fps)
            
            # 计算统计信息
            self._calculate_statistics(fps)
            logger.info("统计信息生成完成: %s", self.get_runtime_metadata())

            if not self._has_valid_analysis_output():
                logger.error("分析输出为空或无效")
                return False
            
            # 标记分析完成
            self.is_analyzed = True
            
            # 保存分析结果
            if analysis_config['save_results']:
                self._save_analysis_results(video_path)
            
            logger.info(f"视频分析完成: {video_path}")
            return True
            
        except Exception as e:
            logger.error(f"视频分析失败: {str(e)}")
            if self.video_processor:
                self.video_processor.close()
            return False
    
    def analyze_video_stream(self, video_path: str) -> Generator[Tuple[int, np.ndarray, Dict], None, None]:
        """
        流式分析视频，逐帧返回分析结果
        
        Args:
            video_path: 视频文件路径
            
        Yields:
            Tuple[int, np.ndarray, Dict]: (帧索引, 分析后的帧图像, 分析结果)
        """
        logger.info(f"开始流式分析视频: {video_path}")
        
        try:
            # 初始化组件
            if not self.video_processor:
                self.initialize_components()
            
            # 打开视频
            self.video_processor.video_path = video_path
            if not self.video_processor.open():
                logger.error(f"无法打开视频文件: {video_path}")
                return
            
            # 获取视频信息
            self.video_info = self.video_processor.get_video_info()
            fps = self.video_info['fps']
            self._sync_component_dimensions_with_video()
            
            # 重置分析状态
            self._reset_analysis()
            
            # 加载YOLO模型
            if not self.detector.load_model():
                logger.error("YOLO模型加载失败")
                self.video_processor.close()
                return
            
            frame_index = 0
            
            # 逐帧处理
            while True:
                # 读取帧
                frame = self.video_processor.get_frame()
                if frame is None:
                    break
                
                # 检测目标
                detections = self.detector.detect(frame, frame_index, frame_index / fps)
                filtered_detections = self.detector.filter_detections(detections)
                
                # 更新跟踪器
                updated_tracks = self.tracker.update(filtered_detections, frame_index=frame_index)
                
                # 保存检测结果
                self.all_detections[frame_index] = filtered_detections
                
                # 获取当前帧的分析结果
                frame_result = {
                    'frame_index': frame_index,
                    'detections': [det.to_dict() for det in filtered_detections],
                    'tracks': [track.to_dict() for track in updated_tracks],
                    'timestamp': frame_index / fps if fps > 0 else 0.0
                }
                
                # 可视化分析结果
                if self.config['analysis']['visualize']:
                    # 获取当前帧的动作和战术
                    current_actions = self.behavior_recognizer.get_actions_in_range(
                        frame_index, frame_index
                    )
                    current_tactics = self.tactic_recognizer.get_tactics_in_range(
                        frame_index, frame_index
                    )
                    
                    # 创建可视化叠加层
                    visualized_frame = self.visualizer.create_analysis_overlay(
                        frame=frame,
                        detections=filtered_detections,
                        tracks=updated_tracks,
                        actions=current_actions,
                        tactics=current_tactics,
                        stats=self.statistics,
                        current_frame=frame_index
                    )
                else:
                    visualized_frame = frame
                
                # 更新进度
                self.analysis_progress = frame_index / self.video_info['frame_count']
                
                # 每100帧打印一次进度
                if frame_index % 100 == 0:
                    logger.info(f"流式处理进度: {frame_index}/{self.video_info['frame_count']} "
                               f"({self.analysis_progress*100:.1f}%)")
                
                yield frame_index, visualized_frame, frame_result
                
                frame_index += 1
            
            # 关闭视频
            self.video_processor.close()
            
            # 最终分析
            self.all_tracks = self.tracker.get_active_tracks(include_inactive=True)
            self.all_actions = self.behavior_recognizer.analyze_tracks(self.tracker, fps)
            self.all_tactics = self.tactic_recognizer.analyze_tracks_and_actions(
                self.tracker, self.all_actions, fps
            )
            
            self._calculate_statistics(fps)
            self.is_analyzed = True
            
            logger.info(f"流式分析完成: {video_path}")
            
        except Exception as e:
            logger.error(f"流式分析失败: {str(e)}")
            if self.video_processor:
                self.video_processor.close()
    
    def _reset_analysis(self):
        """重置分析状态"""
        self.all_detections.clear()
        self.all_tracks.clear()
        self.all_actions.clear()
        self.all_tactics.clear()
        self.statistics.clear()
        self.is_analyzed = False
        self.analysis_progress = 0.0
        self.runtime_issues.clear()
        self.sampled_frame_count = 0
        self.adaptive_sampled_frame_count = 0
        
        if self.tracker:
            self.tracker.reset()
        if self.behavior_recognizer:
            self.behavior_recognizer.clear_actions()
        if self.tactic_recognizer:
            self.tactic_recognizer.clear_tactics()

    def _sync_component_dimensions_with_video(self):
        """将真实视频尺寸同步给后续依赖空间位置的组件。"""
        if not self.video_info:
            return

        width = int(self.video_info.get('width') or 0)
        height = int(self.video_info.get('height') or 0)
        if width <= 0 or height <= 0:
            return

        if self.behavior_recognizer and hasattr(self.behavior_recognizer, "set_court_dimensions"):
            self.behavior_recognizer.set_court_dimensions(width, height)
        if self.tactic_recognizer:
            self._try_set_component_dimension(self.tactic_recognizer, "court_width", width)
            self._try_set_component_dimension(self.tactic_recognizer, "court_height", height)
        if self.visualizer:
            self._try_set_component_dimension(self.visualizer, "court_width", width)
            self._try_set_component_dimension(self.visualizer, "court_height", height)

    def _try_set_component_dimension(self, component, attribute: str, value: int):
        """尽量同步组件尺寸，但不破坏测试 stub 或只读对象。"""
        try:
            setattr(component, attribute, value)
        except (AttributeError, TypeError):
            return

    def _run_behavior_recognition(self, fps: float):
        """安全执行动作识别，失败时保留基础检测结果。"""
        self.all_actions = []
        if not self.behavior_recognizer:
            return

        try:
            logger.info("开始识别篮球动作...")
            self.all_actions = self.behavior_recognizer.analyze_tracks(self.tracker, fps) or []
            logger.info("动作识别完成: action_count=%s", len(self.all_actions))
        except Exception as e:
            logger.warning(f"动作识别失败，保留基础检测结果: {str(e)}")
            self.runtime_issues.append(
                {
                    'stage': 'behavior_recognition',
                    'severity': 'warning',
                    'message': str(e),
                }
            )
            self.all_actions = []

    def _run_tactic_recognition(self, fps: float):
        """安全执行战术识别，失败时不影响基础统计。"""
        self.all_tactics = []
        if not self.tactic_recognizer:
            return

        try:
            logger.info("开始识别篮球战术...")
            self.all_tactics = self.tactic_recognizer.analyze_tracks_and_actions(
                self.tracker, self.all_actions, fps
            ) or []
            logger.info("战术识别完成: tactic_count=%s", len(self.all_tactics))
        except Exception as e:
            logger.warning(f"战术识别失败，保留基础检测结果: {str(e)}")
            self.runtime_issues.append(
                {
                    'stage': 'tactic_recognition',
                    'severity': 'warning',
                    'message': str(e),
                }
            )
            self.all_tactics = []

    def _has_valid_base_results(self) -> bool:
        """判断基础检测和跟踪结果是否足以进入结果格式化阶段。"""
        if not self.video_info:
            return False
        if not self.all_detections:
            return False

        player_tracks = self.tracker.get_player_tracks(include_inactive=True) if self.tracker else []
        if player_tracks:
            return True

        detection_stats = self.detector.get_detection_statistics(self.all_detections)
        return detection_stats.get('player_detections', 0) > 0

    def _has_valid_analysis_output(self) -> bool:
        """判断当前分析输出是否可用于主流程落库。"""
        if not self.statistics:
            return False

        player_tracks = self.tracker.get_player_tracks(include_inactive=True) if self.tracker else []
        if player_tracks:
            return True

        player_summaries = self.statistics.get('player_summaries') or []
        if player_summaries:
            return True

        tracking_stats = self.statistics.get('tracking_stats') or {}
        return tracking_stats.get('player_tracks', 0) > 0

    def _run_adaptive_resampling(
        self,
        total_frames: int,
        fps: float,
        frame_interval: int,
        batch_size: int,
    ):
        """在关键帧附近追加局部补采样，增强动作上下文。"""
        target_frames = self._collect_adaptive_resampling_targets(total_frames, frame_interval)
        if not target_frames:
            return

        logger.info("开始局部加密采样: target_frames=%s", len(target_frames))
        self.adaptive_sampled_frame_count = 0

        for batch_start in range(0, len(target_frames), batch_size):
            frame_indices = target_frames[batch_start: batch_start + batch_size]
            frames = []
            valid_indices = []

            for frame_index in frame_indices:
                frame = self.video_processor.get_frame(frame_index)
                if frame is None:
                    continue
                frames.append(frame)
                valid_indices.append(frame_index)

            if not frames:
                continue

            batch_detections = self.detector.detect_batch(
                frames,
                start_frame=valid_indices[0],
                fps=fps,
                frame_indices=valid_indices,
            )

            for frame_idx, detections in batch_detections.items():
                filtered_detections = self.detector.filter_detections(detections)
                self.tracker.update(filtered_detections, frame_index=frame_idx)
                self.all_detections[frame_idx] = filtered_detections

            self.adaptive_sampled_frame_count += len(valid_indices)
            self.sampled_frame_count += len(valid_indices)

        logger.info("局部加密采样完成: added_frames=%s", self.adaptive_sampled_frame_count)

    def _collect_adaptive_resampling_targets(
        self,
        total_frames: int,
        frame_interval: int,
    ) -> List[int]:
        """基于已有检测结果选择需要补采样的帧。"""
        if frame_interval <= 1 or len(self.all_detections) < 2:
            return []

        sampled_frames = set(self.all_detections.keys())
        ball_seed_frames = []
        player_dense_frames = []

        for frame_idx, detections in self.all_detections.items():
            player_count = sum(1 for det in detections if det.class_id == 0)
            has_ball = any(det.class_id == 32 for det in detections)
            if has_ball:
                ball_seed_frames.append(frame_idx)
            if player_count >= 4:
                player_dense_frames.append(frame_idx)

        seed_frames = ball_seed_frames or player_dense_frames[:3]
        if not seed_frames:
            return []

        window = max(2, min(120, frame_interval // 8))
        step = max(1, min(30, frame_interval // 25))
        candidate_frames = set()

        for seed in seed_frames:
            start = max(0, seed - window)
            end = min(total_frames - 1, seed + window)
            for frame_index in range(start, end + 1, step):
                if frame_index not in sampled_frames:
                    candidate_frames.add(frame_index)

        return sorted(candidate_frames)
    
    def _calculate_statistics(self, fps: float):
        """计算统计信息"""
        # 检测统计
        detection_stats = self.detector.get_detection_statistics(self.all_detections)
        
        # 跟踪统计
        tracking_stats = self.tracker.get_track_statistics()
        player_tracks = self.tracker.get_player_tracks(include_inactive=True)
        player_track_lengths = [track.get_length() for track in player_tracks]
        latest_confidences = [
            track.get_latest_detection().confidence
            for track in player_tracks
            if track.get_latest_detection() is not None
        ]
        tracking_stats["average_track_length"] = (
            round(sum(player_track_lengths) / len(player_track_lengths), 2)
            if player_track_lengths
            else 0.0
        )
        tracking_stats["longest_track_length"] = max(player_track_lengths, default=0)
        tracking_stats["average_latest_confidence"] = (
            round(sum(latest_confidences) / len(latest_confidences), 4)
            if latest_confidences
            else 0.0
        )
        
        # 动作统计
        action_stats = self.behavior_recognizer.get_action_statistics()
        action_confidences = [action.confidence for action in self.all_actions]
        action_stats["average_confidence"] = (
            round(sum(action_confidences) / len(action_confidences), 4)
            if action_confidences
            else 0.0
        )
        action_stats["max_confidence"] = round(max(action_confidences), 4) if action_confidences else 0.0
        action_stats["unique_player_count"] = len(
            {
                participant
                for action in self.all_actions
                for participant in (action.participants or [])
            }
        )
        possession_summary = (
            self.behavior_recognizer.get_possession_summary()
            if self.behavior_recognizer and hasattr(self.behavior_recognizer, "get_possession_summary")
            else {}
        )
        ball_detection_summary = self._build_ball_detection_summary(detection_stats, tracking_stats)
        
        # 战术统计
        tactic_stats = {
            'total_tactics': len(self.all_tactics),
            'tactic_types': {}
        }
        
        for tactic in self.all_tactics:
            tactic_type = tactic.tactic_type
            tactic_stats['tactic_types'][tactic_type] = tactic_stats['tactic_types'].get(tactic_type, 0) + 1
        
        # 总体统计
        total_stats = {
            'video_info': self.video_info,
            'detection_stats': detection_stats,
            'tracking_stats': tracking_stats,
            'action_stats': action_stats,
            'tactic_stats': tactic_stats,
            'ball_detection_summary': ball_detection_summary,
            'possession_summary': possession_summary,
            'player_summaries': self._build_enriched_track_results(player_tracks),
            'analysis_time': datetime.now().isoformat(),
            'total_frames_processed': len(self.all_detections),
            'total_tracks_identified': len(self.all_tracks),
            'total_actions_recognized': len(self.all_actions),
            'total_tactics_recognized': len(self.all_tactics)
        }
        
        self.statistics = total_stats
        self.ball_detection_summary = ball_detection_summary
        self.possession_summary = possession_summary

    def _build_ball_detection_summary(self, detection_stats: Dict, tracking_stats: Dict) -> Dict:
        model_count = int(detection_stats.get('model_ball_detections', 0) or 0)
        rule_count = int(detection_stats.get('rule_ball_detections', 0) or 0)
        total_ball_detections = int(detection_stats.get('ball_detections', 0) or 0)
        stable_ball_tracks = int(tracking_stats.get('ball_tracks', 0) or 0)

        if model_count and rule_count:
            source_mix = 'model+rule'
        elif rule_count:
            source_mix = 'rule'
        elif model_count:
            source_mix = 'model'
        else:
            source_mix = 'none'

        return {
            'model_detections': model_count,
            'rule_detections': rule_count,
            'candidate_frames': total_ball_detections,
            'stable_ball_tracks': stable_ball_tracks,
            'average_candidate_confidence': round(float(detection_stats.get('average_ball_confidence', 0.0) or 0.0), 4),
            'source_mix': source_mix,
            'ball_detected_by_model': model_count > 0,
            'ball_detected_by_rule': rule_count > 0,
        }

    def get_runtime_metadata(self) -> Dict:
        """返回任务层可复用的轻量运行元数据。"""
        detection_stats = self.statistics.get('detection_stats') or {}
        tracking_stats = self.statistics.get('tracking_stats') or {}
        action_stats = self.statistics.get('action_stats') or {}
        tactic_stats = self.statistics.get('tactic_stats') or {}

        return {
            'video_info': {
                'frame_count': (self.video_info or {}).get('frame_count', 0),
                'fps': (self.video_info or {}).get('fps', 0),
                'duration': (self.video_info or {}).get('duration', 0),
                'resolution': (self.video_info or {}).get('resolution', ''),
            },
            'detection': {
                'frames_with_detections': len(self.all_detections),
                'sampled_frame_count': self.sampled_frame_count,
                'adaptive_sampled_frame_count': self.adaptive_sampled_frame_count,
                'player_detections': detection_stats.get('player_detections', 0),
                'ball_detections': detection_stats.get('ball_detections', 0),
            },
            'sampling': {
                'frame_interval': self.config.get('video_processor', {}).get('frame_interval', 1),
                'sampled_frame_count': self.sampled_frame_count,
                'adaptive_sampled_frame_count': self.adaptive_sampled_frame_count,
            },
            'tracking': {
                'total_tracks': tracking_stats.get('total_tracks', 0),
                'player_tracks': tracking_stats.get('player_tracks', 0),
                'ball_tracks': tracking_stats.get('ball_tracks', 0),
                'active_tracks': tracking_stats.get('active_tracks', 0),
            },
            'ball_detection_summary': self.ball_detection_summary or {},
            'possession_summary': self.possession_summary or {},
            'actions': {
                'total_actions': action_stats.get('total_actions', len(self.all_actions)),
                'unique_player_count': action_stats.get('unique_player_count', 0),
            },
            'tactics': {
                'total_tactics': tactic_stats.get('total_tactics', len(self.all_tactics)),
            },
            'issues': list(self.runtime_issues),
            'degradation': {
                'behavior_recognition_failed': any(
                    issue.get('stage') == 'behavior_recognition'
                    for issue in self.runtime_issues
                ),
                'tactic_recognition_failed': any(
                    issue.get('stage') == 'tactic_recognition'
                    for issue in self.runtime_issues
                ),
            },
        }
    
    def _save_analysis_results(self, video_path: str):
        """保存分析结果"""
        analysis_config = self.config['analysis']
        output_dir = analysis_config['output_dir']
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 生成结果文件名
        video_name = os.path.splitext(os.path.basename(video_path))[0]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"{video_name}_{timestamp}"
        
        # 保存统计信息
        stats_file = os.path.join(output_dir, f"{base_name}_stats.json")
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.statistics, f, ensure_ascii=False, indent=2)
        logger.info(f"统计信息已保存: {stats_file}")
        
        # 保存动作数据
        if self.all_actions:
            actions_file = os.path.join(output_dir, f"{base_name}_actions.json")
            actions_data = [action.to_dict() for action in self.all_actions]
            with open(actions_file, 'w', encoding='utf-8') as f:
                json.dump(actions_data, f, ensure_ascii=False, indent=2)
            logger.info(f"动作数据已保存: {actions_file}")
        
        # 保存战术数据
        if self.all_tactics:
            tactics_file = os.path.join(output_dir, f"{base_name}_tactics.json")
            tactics_data = [tactic.to_dict() for tactic in self.all_tactics]
            with open(tactics_file, 'w', encoding='utf-8') as f:
                json.dump(tactics_data, f, ensure_ascii=False, indent=2)
            logger.info(f"战术数据已保存: {tactics_file}")
        
        # 保存轨迹数据
        if self.all_tracks:
            tracks_file = os.path.join(output_dir, f"{base_name}_tracks.json")
            tracks_data = [track.to_dict() for track in self.all_tracks]
            with open(tracks_file, 'w', encoding='utf-8') as f:
                json.dump(tracks_data, f, ensure_ascii=False, indent=2)
            logger.info(f"轨迹数据已保存: {tracks_file}")
        
        # 生成分析报告
        report_file = os.path.join(output_dir, f"{base_name}_report.txt")
        self._generate_report(report_file)
        logger.info(f"分析报告已保存: {report_file}")
    
    def _generate_report(self, report_file: str):
        """生成分析报告"""
        report_lines = [
            "=== 篮球视频分析报告 ===",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            ""
        ]
        
        # 视频信息
        if self.video_info:
            report_lines.append("视频信息:")
            for key, value in self.video_info.items():
                report_lines.append(f"  {key}: {value}")
            report_lines.append("")
        
        # 检测统计
        if 'detection_stats' in self.statistics:
            stats = self.statistics['detection_stats']
            report_lines.append("检测统计:")
            for key, value in stats.items():
                if isinstance(value, dict):
                    report_lines.append(f"  {key}:")
                    for sub_key, sub_value in value.items():
                        report_lines.append(f"    {sub_key}: {sub_value}")
                else:
                    report_lines.append(f"  {key}: {value}")
            report_lines.append("")
        
        # 跟踪统计
        if 'tracking_stats' in self.statistics:
            stats = self.statistics['tracking_stats']
            report_lines.append("跟踪统计:")
            for key, value in stats.items():
                report_lines.append(f"  {key}: {value}")
            report_lines.append("")
        
        # 动作统计
        if 'action_stats' in self.statistics:
            stats = self.statistics['action_stats']
            report_lines.append("动作统计:")
            for key, value in stats.items():
                if isinstance(value, dict):
                    report_lines.append(f"  {key}:")
                    for sub_key, sub_value in value.items():
                        report_lines.append(f"    {sub_key}: {sub_value}")
                else:
                    report_lines.append(f"  {key}: {value}")
            report_lines.append("")
        
        # 战术统计
        if 'tactic_stats' in self.statistics:
            stats = self.statistics['tactic_stats']
            report_lines.append("战术统计:")
            for key, value in stats.items():
                if isinstance(value, dict):
                    report_lines.append(f"  {key}:")
                    for sub_key, sub_value in value.items():
                        report_lines.append(f"    {sub_key}: {sub_value}")
                else:
                    report_lines.append(f"  {key}: {value}")
            report_lines.append("")
        
        # 总体统计
        report_lines.append("总体统计:")
        report_lines.append(f"  处理总帧数: {len(self.all_detections)}")
        report_lines.append(f"  识别轨迹数: {len(self.all_tracks)}")
        report_lines.append(f"  识别动作数: {len(self.all_actions)}")
        report_lines.append(f"  识别战术数: {len(self.all_tactics)}")
        
        # 写入文件
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
    
    def get_analysis_results(self) -> Dict:
        """获取分析结果"""
        player_tracks = self.tracker.get_player_tracks(include_inactive=True) if self.tracker else []
        ball_tracks = self.tracker.get_ball_tracks(include_inactive=True) if self.tracker else []

        return {
            'video_info': self.video_info,
            'statistics': self.statistics,
            'tracks': self._build_enriched_track_results(player_tracks),
            'ball_tracks': [track.to_dict() for track in ball_tracks],
            'ball_detection_summary': self.ball_detection_summary or (self.statistics.get('ball_detection_summary') if isinstance(self.statistics, dict) else {}),
            'possession_summary': self.possession_summary or (self.statistics.get('possession_summary') if isinstance(self.statistics, dict) else {}),
            'actions': [action.to_dict() for action in self.all_actions],
            'tactics': [tactic.to_dict() for tactic in self.all_tactics],
            'is_analyzed': self.is_analyzed,
            'progress': self.analysis_progress
        }

    def _build_enriched_track_results(self, tracks: List[Track]) -> List[Dict]:
        """构建面向结果适配层的增强球员轨迹数据。"""
        fps = (self.video_info or {}).get('fps') or 30.0
        court_width = (self.video_info or {}).get('width') or 0
        action_index = self._build_action_index()

        enriched_tracks = []
        for track in tracks:
            enriched_tracks.append(
                self._build_single_track_result(
                    track=track,
                    fps=fps,
                    court_width=court_width,
                    action_summary=action_index.get(track.track_id, {}),
                )
            )

        return enriched_tracks

    def _build_action_index(self) -> Dict[int, Dict]:
        """按球员汇总动作统计。"""
        action_index: Dict[int, Dict] = {}
        sorted_actions = sorted(self.all_actions, key=lambda action: (action.start_frame, action.end_frame))

        for action in sorted_actions:
            participants = action.participants or []
            for track_id in participants:
                summary = action_index.setdefault(track_id, self._build_empty_action_summary())

                action_type = action.action_type or 'unknown'
                if action_type in summary:
                    summary[action_type] += 1

                if action_type == 'rebound':
                    summary['rebounds'] += 1
                elif action_type == 'steal':
                    summary['steals'] += 1
                elif action_type == 'block':
                    summary['blocks'] += 1

            if action.action_type == 'shoot' and action.shooter_id is not None:
                shooter_summary = action_index.setdefault(
                    action.shooter_id,
                    self._build_empty_action_summary(),
                )

                shooter_summary['field_goal_attempted'] += 1
                is_three_point = self._is_three_point_attempt(action.position)
                if is_three_point:
                    shooter_summary['three_point_attempted'] += 1

                is_made_shot = action.confidence >= 0.75
                if is_made_shot:
                    shooter_summary['field_goal_made'] += 1
                    if is_three_point:
                        shooter_summary['three_point_made'] += 1
                        shooter_summary['points'] += 3
                    else:
                        shooter_summary['points'] += 2

        for index, action in enumerate(sorted_actions):
            if action.action_type != 'pass' or action.passer_id is None or action.receiver_id is None:
                continue

            linked_shot = self._find_assisted_shot_candidate(
                pass_action=action,
                subsequent_actions=sorted_actions[index + 1:],
            )
            if linked_shot is None:
                continue

            passer_summary = action_index.setdefault(
                action.passer_id,
                self._build_empty_action_summary(),
            )
            passer_summary['assists'] += 1

        return action_index

    def _build_empty_action_summary(self) -> Dict:
        """构建球员动作统计的默认结构。"""
        return {
            'pass': 0,
            'shoot': 0,
            'dribble': 0,
            'rebound': 0,
            'steal': 0,
            'block': 0,
            'field_goal_attempted': 0,
            'field_goal_made': 0,
            'three_point_attempted': 0,
            'three_point_made': 0,
            'free_throw_attempted': 0,
            'free_throw_made': 0,
            'assists': 0,
            'rebounds': 0,
            'steals': 0,
            'blocks': 0,
            'points': 0,
        }

    def _find_assisted_shot_candidate(
        self,
        pass_action: BasketballAction,
        subsequent_actions: List[BasketballAction],
    ) -> Optional[BasketballAction]:
        """判断一次传球后是否形成了可记为助攻的投篮。"""
        assist_window_frames = 180

        for action in subsequent_actions:
            if action.start_frame < pass_action.end_frame:
                continue
            if action.start_frame - pass_action.end_frame > assist_window_frames:
                break
            if action.action_type != 'shoot':
                continue
            if action.shooter_id != pass_action.receiver_id:
                continue
            return action

        return None

    def _build_single_track_result(
        self,
        track: Track,
        fps: float,
        court_width: int,
        action_summary: Dict,
    ) -> Dict:
        """生成单个球员轨迹的增强结果。"""
        latest_detection = track.get_latest_detection()
        trajectory = track.get_trajectory()
        frames = track.get_frames()
        speed_samples = self._calculate_speed_samples(trajectory, frames, fps)
        total_distance = round(sum(speed_samples) / fps, 2) if fps > 0 else 0.0
        avg_speed = round(sum(speed_samples) / len(speed_samples), 2) if speed_samples else 0.0
        max_speed = round(max(speed_samples), 2) if speed_samples else 0.0

        result = track.to_dict()
        result['id'] = track.track_id
        result['team'] = self._estimate_team(track, court_width)
        result['trajectory_points'] = len(trajectory)
        result['average_speed'] = avg_speed
        result['max_speed'] = max_speed
        result['total_distance'] = total_distance
        result['field_goal_attempted'] = action_summary.get('field_goal_attempted', 0)
        result['field_goal_made'] = action_summary.get('field_goal_made', 0)
        result['three_point_attempted'] = action_summary.get('three_point_attempted', 0)
        result['three_point_made'] = action_summary.get('three_point_made', 0)
        result['free_throw_attempted'] = action_summary.get('free_throw_attempted', 0)
        result['free_throw_made'] = action_summary.get('free_throw_made', 0)
        result['assists'] = action_summary.get('assists', 0)
        result['rebounds'] = action_summary.get('rebounds', 0)
        result['steals'] = action_summary.get('steals', 0)
        result['blocks'] = action_summary.get('blocks', 0)
        result['points'] = action_summary.get('points', 0)
        result['action_counts'] = {
            'pass': action_summary.get('pass', 0),
            'shoot': action_summary.get('shoot', 0),
            'dribble': action_summary.get('dribble', 0),
            'rebound': action_summary.get('rebound', 0),
            'steal': action_summary.get('steal', 0),
            'block': action_summary.get('block', 0),
        }

        if latest_detection is not None:
            result['latest_bbox'] = latest_detection.bbox
            result['latest_confidence'] = latest_detection.confidence

        return result

    def _calculate_speed_samples(
        self,
        trajectory: List[Tuple[float, float]],
        frames: List[int],
        fps: float,
    ) -> List[float]:
        """根据轨迹计算速度样本。"""
        if len(trajectory) < 2 or len(frames) < 2:
            return []

        speed_samples = []
        for index in range(1, len(trajectory)):
            dx = trajectory[index][0] - trajectory[index - 1][0]
            dy = trajectory[index][1] - trajectory[index - 1][1]
            distance = float(np.sqrt(dx ** 2 + dy ** 2))
            frame_delta = frames[index] - frames[index - 1]
            if frame_delta <= 0 or fps <= 0:
                continue
            speed_samples.append(distance / (frame_delta / fps))

        return speed_samples

    def _estimate_team(self, track: Track, court_width: int) -> str:
        """根据球员平均位置粗略估计球队归属。"""
        trajectory = track.get_trajectory()
        if not trajectory or court_width <= 0:
            return 'team_a' if track.track_id % 2 == 0 else 'team_b'

        average_x = sum(point[0] for point in trajectory) / len(trajectory)
        return 'team_a' if average_x <= court_width / 2 else 'team_b'

    def _is_three_point_attempt(self, position: Optional[Tuple[float, float]]) -> bool:
        """基于出手位置做简化三分判断。"""
        if position is None:
            return False

        court_width = (self.video_info or {}).get('width') or self.config['behavior_recognizer']['court_width']
        court_height = (self.video_info or {}).get('height') or self.config['behavior_recognizer']['court_height']
        hoop_x = court_width / 2
        hoop_y = min(50, court_height * 0.1)

        dx = position[0] - hoop_x
        dy = position[1] - hoop_y
        distance = float(np.sqrt(dx ** 2 + dy ** 2))
        return distance >= max(court_width * 0.28, 180)
    
    def get_progress(self) -> float:
        """获取分析进度"""
        return self.analysis_progress
    
    def is_analysis_complete(self) -> bool:
        """检查分析是否完成"""
        return self.is_analyzed
    
    def export_results(self, format: str = 'json') -> Optional[str]:
        """
        导出分析结果
        
        Args:
            format: 导出格式 ('json', 'csv', 'txt')
            
        Returns:
            Optional[str]: 导出的文件路径
        """
        if not self.is_analyzed:
            logger.warning("分析未完成，无法导出结果")
            return None
        
        analysis_config = self.config['analysis']
        output_dir = analysis_config['output_dir']
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"basketball_analysis_{timestamp}"
        
        if format == 'json':
            # 导出为JSON
            export_file = os.path.join(output_dir, f"{base_name}.json")
            results = self.get_analysis_results()
            
            with open(export_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            logger.info(f"结果已导出为JSON: {export_file}")
            return export_file
        
        elif format == 'csv':
            # 导出为CSV（简化版）
            export_file = os.path.join(output_dir, f"{base_name}.csv")
            
            import csv
            with open(export_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # 写入统计信息
                writer.writerow(["统计类型", "指标", "值"])
                
                if 'detection_stats' in self.statistics:
                    stats = self.statistics['detection_stats']
                    for key, value in stats.items():
                        if isinstance(value, dict):
                            for sub_key, sub_value in value.items():
                                writer.writerow(["检测统计", f"{key}.{sub_key}", sub_value])
                        else:
                            writer.writerow(["检测统计", key, value])
                
                # 写入动作统计
                if 'action_stats' in self.statistics:
                    stats = self.statistics['action_stats']
                    for key, value in stats.items():
                        if isinstance(value, dict):
                            for sub_key, sub_value in value.items():
                                writer.writerow(["动作统计", f"{key}.{sub_key}", sub_value])
                        else:
                            writer.writerow(["动作统计", key, value])
            
            logger.info(f"结果已导出为CSV: {export_file}")
            return export_file
        
        else:
            # 导出为文本
            export_file = os.path.join(output_dir, f"{base_name}.txt")
            self._generate_report(export_file)
            logger.info(f"结果已导出为文本: {export_file}")
            return export_file
    
    def visualize_frame(self, frame_index: int) -> Optional[np.ndarray]:
        """
        可视化指定帧的分析结果
        
        Args:
            frame_index: 帧索引
            
        Returns:
            Optional[np.ndarray]: 可视化后的帧图像
        """
        if not self.is_analyzed:
            logger.warning("分析未完成，无法可视化")
            return None
        
        # 获取原始帧
        if not self.video_processor:
            logger.error("视频处理器未初始化")
            return None
        
        # 重新打开视频（如果需要）
        if not self.video_processor.is_opened():
            if not self.video_processor.open():
                logger.error("无法重新打开视频")
                return None
        
        # 跳转到指定帧
        self.video_processor.set_frame_position(frame_index)
        frame = self.video_processor.get_frame()
        
        if frame is None:
            logger.error(f"无法读取帧 {frame_index}")
            return None
        
        # 获取该帧的检测结果
        detections = self.all_detections.get(frame_index, [])
        
        # 获取该帧的轨迹
        tracks = []
        for track in self.all_tracks:
            if track.has_detection_at_frame(frame_index):
                tracks.append(track)
        
        # 获取该帧的动作和战术
        current_actions = self.behavior_recognizer.get_actions_in_range(frame_index, frame_index)
        current_tactics = self.tactic_recognizer.get_tactics_in_range(frame_index, frame_index)
        
        # 创建可视化
        visualized_frame = self.visualizer.create_analysis_overlay(
            frame=frame,
            detections=detections,
            tracks=tracks,
            actions=current_actions,
            tactics=current_tactics,
            stats=self.statistics,
            current_frame=frame_index
        )
        
        return visualized_frame
    
    def create_summary_video(self, output_path: str, fps: int = 30) -> bool:
        """
        创建分析摘要视频
        
        Args:
            output_path: 输出视频路径
            fps: 输出视频帧率
            
        Returns:
            bool: 是否成功
        """
        if not self.is_analyzed:
            logger.warning("分析未完成，无法创建摘要视频")
            return False
        
        logger.info(f"开始创建摘要视频: {output_path}")
        
        try:
            # 获取视频信息
            if not self.video_info:
                logger.error("视频信息不可用")
                return False
            
            # 重新打开视频
            if not self.video_processor.open():
                logger.error("无法打开视频")
                return False
            
            # 创建视频写入器
            frame_width = self.video_info['width']
            frame_height = self.video_info['height']
            
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(output_path, fourcc, fps, (frame_width, frame_height))
            
            if not out.isOpened():
                logger.error(f"无法创建视频写入器: {output_path}")
                self.video_processor.close()
                return False
            
            # 处理每一帧
            total_frames = min(len(self.all_detections), self.video_info['frame_count'])
            
            for frame_index in range(total_frames):
                # 可视化帧
                visualized_frame = self.visualize_frame(frame_index)
                
                if visualized_frame is not None:
                    out.write(visualized_frame)
                
                # 更新进度
                if frame_index % 100 == 0:
                    progress = frame_index / total_frames
                    logger.info(f"创建摘要视频进度: {frame_index}/{total_frames} ({progress*100:.1f}%)")
            
            # 释放资源
            out.release()
            self.video_processor.close()
            
            logger.info(f"摘要视频创建完成: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"创建摘要视频失败: {str(e)}")
            if self.video_processor:
                self.video_processor.close()
            return False


# 示例使用
if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO)
    
    print("=== 篮球视频分析器示例 ===")
    
    # 创建分析器
    analyzer = BasketballAnalyzer()
    
    # 初始化组件
    analyzer.initialize_components()
    
    # 示例视频路径（需要替换为实际路径）
    video_path = "test_video.mp4"
    
    if os.path.exists(video_path):
        # 分析视频
        success = analyzer.analyze_video(video_path)
        
        if success:
            print("视频分析成功！")
            
            # 获取分析结果
            results = analyzer.get_analysis_results()
            print(f"识别到 {len(results['tracks'])} 个轨迹")
            print(f"识别到 {len(results['actions'])} 个动作")
            print(f"识别到 {len(results['tactics'])} 个战术")
            
            # 导出结果
            export_file = analyzer.export_results('json')
            if export_file:
                print(f"结果已导出到: {export_file}")
        else:
            print("视频分析失败")
    else:
        print(f"测试视频不存在: {video_path}")
        print("请准备一个篮球视频进行测试")
