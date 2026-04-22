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
                'device': 'cpu'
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
        self.statistics = {}      # 统计信息
        
        # 分析状态
        self.is_analyzed = False
        self.analysis_progress = 0.0
        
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
            device=detector_config['device']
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
            
            # 重置分析状态
            self._reset_analysis()
            
            # 加载YOLO模型
            if not self.detector.load_model():
                logger.error("YOLO模型加载失败")
                self.video_processor.close()
                return False
            
            # 分析视频
            analysis_config = self.config['analysis']
            batch_size = analysis_config['batch_size']
            fps = self.video_info['fps']
            
            total_frames = self.video_info['frame_count']
            processed_frames = 0
            
            logger.info(f"开始处理视频，总帧数: {total_frames}")
            
            # 批量处理视频帧
            while True:
                # 读取一批帧
                frames = []
                frame_indices = []
                
                for _ in range(batch_size):
                    frame = self.video_processor.get_frame()
                    if frame is None:
                        break
                    
                    frames.append(frame)
                    frame_indices.append(processed_frames)
                    processed_frames += 1
                
                if not frames:
                    break
                
                # 批量检测
                batch_detections = self.detector.detect_batch(
                    frames, start_frame=frame_indices[0], fps=fps
                )
                
                # 更新跟踪器
                for frame_idx, detections in batch_detections.items():
                    # 过滤检测结果
                    filtered_detections = self.detector.filter_detections(detections)
                    
                    # 更新跟踪器
                    updated_tracks = self.tracker.update(filtered_detections)
                    
                    # 保存检测结果
                    self.all_detections[frame_idx] = filtered_detections
                
                # 更新进度
                self.analysis_progress = processed_frames / total_frames
                
                # 每处理100帧打印一次进度
                if processed_frames % 100 == 0:
                    logger.info(f"处理进度: {processed_frames}/{total_frames} "
                               f"({self.analysis_progress*100:.1f}%)")
            
            # 关闭视频
            self.video_processor.close()
            
            # 获取所有轨迹
            self.all_tracks = self.tracker.get_active_tracks()
            
            # 识别篮球动作
            logger.info("开始识别篮球动作...")
            self.all_actions = self.behavior_recognizer.analyze_tracks(
                self.tracker, fps
            )
            
            # 识别篮球战术
            logger.info("开始识别篮球战术...")
            self.all_tactics = self.tactic_recognizer.analyze_tracks_and_actions(
                self.tracker, self.all_actions, fps
            )
            
            # 计算统计信息
            self._calculate_statistics(fps)
            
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
                updated_tracks = self.tracker.update(filtered_detections)
                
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
            self.all_tracks = self.tracker.get_active_tracks()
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
        
        if self.tracker:
            self.tracker.reset()
        if self.behavior_recognizer:
            self.behavior_recognizer.clear_actions()
        if self.tactic_recognizer:
            self.tactic_recognizer.clear_tactics()
    
    def _calculate_statistics(self, fps: float):
        """计算统计信息"""
        # 检测统计
        detection_stats = self.detector.get_detection_statistics(self.all_detections)
        
        # 跟踪统计
        tracking_stats = self.tracker.get_track_statistics()
        
        # 动作统计
        action_stats = self.behavior_recognizer.get_action_statistics()
        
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
            'analysis_time': datetime.now().isoformat(),
            'total_frames_processed': len(self.all_detections),
            'total_tracks_identified': len(self.all_tracks),
            'total_actions_recognized': len(self.all_actions),
            'total_tactics_recognized': len(self.all_tactics)
        }
        
        self.statistics = total_stats
    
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
        return {
            'video_info': self.video_info,
            'statistics': self.statistics,
            'tracks': [track.to_dict() for track in self.all_tracks],
            'actions': [action.to_dict() for action in self.all_actions],
            'tactics': [tactic.to_dict() for tactic in self.all_tactics],
            'is_analyzed': self.is_analyzed,
            'progress': self.analysis_progress
        }
    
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
