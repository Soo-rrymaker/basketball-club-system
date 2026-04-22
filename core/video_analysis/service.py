"""
视频分析服务主类
整合所有模块，提供完整的视频分析功能
"""

import cv2
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
import os
import time
from datetime import datetime

from .utils import VideoInfoExtractor, save_results_to_json
from .detection import YOLODetector
from .tracking import SimpleTracker
from .analysis import ActionAnalyzer, TacticAnalyzer
from .visualization import Visualizer


class VideoAnalysisService:
    """视频分析服务"""
    
    def __init__(self, 
                 output_dir: str = "analysis_results",
                 confidence_threshold: float = 0.5,
                 skip_frames: int = 1,
                 device: str = 'cpu'):
        """
        初始化视频分析服务
        
        Args:
            output_dir: 输出目录
            confidence_threshold: 检测置信度阈值
            skip_frames: 跳帧处理（1表示处理每一帧）
            device: 运行设备 ('cpu' 或 'cuda')
        """
        self.output_dir = output_dir
        self.confidence_threshold = confidence_threshold
        self.skip_frames = skip_frames
        self.device = device
        
        # 初始化各个模块
        self.info_extractor = VideoInfoExtractor()
        self.detector = YOLODetector(device=device)
        self.tracker = SimpleTracker(max_distance=50.0, max_missed_frames=10)
        self.action_analyzer = ActionAnalyzer()
        self.tactic_analyzer = TacticAnalyzer()
        self.visualizer = Visualizer(output_dir=output_dir)
        
        # 分析结果
        self.video_info = {}
        self.analysis_results = {
            'video_info': {},
            'detections': [],
            'tracks': [],
            'actions': [],
            'tactics': [],
            'statistics': {},
            'processing_time': 0.0
        }
        
        # 处理状态
        self.is_processing = False
        self.current_frame_idx = 0
        self.total_frames = 0
        self.start_time = 0
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
    
    def analyze_video(self, video_path: str, visualize: bool = True) -> Dict[str, Any]:
        """
        分析视频
        
        Args:
            video_path: 视频文件路径
            visualize: 是否生成可视化结果
            
        Returns:
            分析结果字典
        """
        print(f"开始分析视频: {video_path}")
        
        # 重置状态
        self._reset_state()
        
        # 提取视频信息
        print("提取视频信息...")
        self.video_info = self.info_extractor.extract_info(video_path)
        self.analysis_results['video_info'] = self.video_info
        
        print(f"视频信息: {self.video_info}")
        
        # 打开视频
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"无法打开视频文件: {video_path}")
        
        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        # 初始化可视化器
        if visualize:
            ret, first_frame = cap.read()
            if ret:
                video_name = os.path.splitext(os.path.basename(video_path))[0]
                self.visualizer.initialize_video_writer(first_frame, video_name, fps)
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # 重置到第一帧
        
        # 开始处理
        self.is_processing = True
        self.start_time = time.time()
        
        print(f"开始处理视频，共{self.total_frames}帧，跳帧率: {self.skip_frames}")
        
        frame_idx = 0
        processed_frames = 0
        
        while self.is_processing:
            ret, frame = cap.read()
            if not ret:
                break
            
            # 跳帧处理
            if frame_idx % self.skip_frames != 0:
                frame_idx += 1
                continue
            
            # 处理当前帧
            self._process_frame(frame, frame_idx, visualize)
            
            # 更新进度
            processed_frames += 1
            if processed_frames % 100 == 0:
                elapsed_time = time.time() - self.start_time
                fps_processed = processed_frames / elapsed_time if elapsed_time > 0 else 0
                remaining_frames = self.total_frames - frame_idx
                estimated_time = remaining_frames / fps_processed if fps_processed > 0 else 0
                
                print(f"进度: {frame_idx}/{self.total_frames} 帧 "
                      f"({frame_idx/self.total_frames*100:.1f}%) "
                      f"处理速度: {fps_processed:.1f} FPS "
                      f"预计剩余时间: {estimated_time:.1f}秒")
            
            frame_idx += 1
        
        # 完成处理
        cap.release()
        
        # 保存可视化视频
        if visualize:
            annotated_video_path = self.visualizer.save_video()
            if annotated_video_path:
                self.analysis_results['annotated_video'] = annotated_video_path
        
        # 计算处理时间
        processing_time = time.time() - self.start_time
        self.analysis_results['processing_time'] = processing_time
        
        # 生成统计信息
        self._generate_statistics()
        
        # 保存分析结果
        self._save_results(video_path)
        
        print(f"视频分析完成！总处理时间: {processing_time:.2f}秒")
        print(f"检测到动作: {len(self.analysis_results['actions'])}个")
        print(f"检测到战术: {len(self.analysis_results['tactics'])}个")
        
        return self.analysis_results
    
    def _process_frame(self, frame: np.ndarray, frame_idx: int, visualize: bool):
        """
        处理单帧
        
        Args:
            frame: 当前帧图像
            frame_idx: 帧索引
            visualize: 是否可视化
        """
        # 1. 目标检测
        detections = self.detector.detect_frame(frame, self.confidence_threshold)
        
        # 2. 目标跟踪
        tracked_objects = self.tracker.update(detections)
        
        # 3. 获取轨迹
        player_trajectories = self.tracker.get_player_trajectories()
        ball_trajectory = self.tracker.get_ball_trajectory()
        
        # 4. 行为识别
        actions = self.action_analyzer.detect_actions(
            ball_trajectory, player_trajectories, frame_idx
        )
        
        # 5. 战术分析
        tactics = self.tactic_analyzer.detect_tactics(
            player_trajectories, ball_trajectory, frame_idx
        )
        
        # 保存结果
        frame_result = {
            'frame_idx': frame_idx,
            'detections': detections,
            'tracked_objects': tracked_objects,
            'actions': actions,
            'tactics': tactics
        }
        
        self.analysis_results['detections'].append(frame_result)
        
        # 更新动作和战术列表
        self.analysis_results['actions'].extend(actions)
        self.analysis_results['tactics'].extend(tactics)
        
        # 6. 可视化
        if visualize:
            # 获取所有轨迹
            all_trajectories = self.tracker.get_trajectories()
            
            # 绘制帧
            annotated_frame = self.visualizer.draw_frame(
                frame, tracked_objects, all_trajectories, actions, tactics, frame_idx
            )
            
            # 写入视频
            self.visualizer.write_frame(annotated_frame)
            
            # 可选：保存关键帧
            if actions or tactics:
                self.visualizer.save_frame(annotated_frame, frame_idx, "keyframe")
    
    def _generate_statistics(self):
        """生成统计信息"""
        stats = {
            'total_frames': self.total_frames,
            'processed_frames': len(self.analysis_results['detections']),
            'total_players_detected': 0,
            'total_balls_detected': 0,
            'total_passes': 0,
            'total_shots': 0,
            'total_pick_and_rolls': 0,
            'average_players_per_frame': 0,
            'average_confidence': 0.0
        }
        
        # 统计检测结果
        total_confidence = 0.0
        total_detections = 0
        
        for frame_result in self.analysis_results['detections']:
            detections = frame_result['detections']
            tracked_objects = frame_result['tracked_objects']
            
            # 统计球员和篮球数量
            players_in_frame = len([obj for obj in tracked_objects if obj['class'] == 'player'])
            balls_in_frame = len([obj for obj in tracked_objects if obj['class'] == 'ball'])
            
            stats['total_players_detected'] = max(stats['total_players_detected'], players_in_frame)
            stats['total_balls_detected'] = max(stats['total_balls_detected'], balls_in_frame)
            stats['average_players_per_frame'] += players_in_frame
            
            # 统计置信度
            for det in detections:
                total_confidence += det.get('confidence', 0)
                total_detections += 1
        
        # 统计动作和战术
        for action in self.analysis_results['actions']:
            if action['type'] == 'pass':
                stats['total_passes'] += 1
            elif action['type'] == 'shot':
                stats['total_shots'] += 1
        
        for tactic in self.analysis_results['tactics']:
            if tactic['type'] == 'pick_and_roll':
                stats['total_pick_and_rolls'] += 1
        
        # 计算平均值
        if len(self.analysis_results['detections']) > 0:
            stats['average_players_per_frame'] /= len(self.analysis_results['detections'])
        
        if total_detections > 0:
            stats['average_confidence'] = total_confidence / total_detections
        
        self.analysis_results['statistics'] = stats
    
    def _save_results(self, video_path: str):
        """保存分析结果"""
        # 创建时间戳
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_name = os.path.splitext(os.path.basename(video_path))[0]
        
        # 保存JSON结果
        json_filename = f"{video_name}_analysis_{timestamp}.json"
        json_path = os.path.join(self.output_dir, json_filename)
        save_results_to_json(self.analysis_results, json_path)
        
        # 创建总结图像
        summary_path = self.visualizer.create_summary_image(
            self.video_info,
            self.tracker.get_player_trajectories(),
            self.analysis_results['actions'],
            self.analysis_results['tactics']
        )
        
        # 更新结果
        self.analysis_results['json_path'] = json_path
        self.analysis_results['summary_image'] = summary_path
        
        print(f"分析结果已保存到: {json_path}")
        print(f"总结图像已保存到: {summary_path}")
    
    def _reset_state(self):
        """重置处理状态"""
        self.is_processing = False
        self.current_frame_idx = 0
        self.total_frames = 0
        self.start_time = 0
        
        # 重置各个模块
        self.tracker.reset()
        self.action_analyzer = ActionAnalyzer()
        self.tactic_analyzer = TacticAnalyzer()
        
        # 重置分析结果
        self.analysis_results = {
            'video_info': {},
            'detections': [],
            'tracks': [],
            'actions': [],
            'tactics': [],
            'statistics': {},
            'processing_time': 0.0
        }
    
    def stop_processing(self):
        """停止处理"""
        self.is_processing = False
    
    def get_progress(self) -> Dict[str, Any]:
        """
        获取处理进度
        
        Returns:
            进度信息字典
        """
        if not self.is_processing:
            return {'is_processing': False}
        
        elapsed_time = time.time() - self.start_time
        progress_percentage = (self.current_frame_idx / self.total_frames * 100) if self.total_frames > 0 else 0
        
        return {
            'is_processing': True,
            'current_frame': self.current_frame_idx,
            'total_frames': self.total_frames,
            'progress_percentage': progress_percentage,
            'elapsed_time': elapsed_time,
            'estimated_time_remaining': self._estimate_remaining_time()
        }
    
    def _estimate_remaining_time(self) -> float:
        """估计剩余时间"""
        if self.current_frame_idx == 0:
            return 0.0
        
        elapsed_time = time.time() - self.start_time
        frames_per_second = self.current_frame_idx / elapsed_time if elapsed_time > 0 else 0
        
        if frames_per_second == 0:
            return 0.0
        
        remaining_frames = self.total_frames - self.current_frame_idx
        return remaining_frames / frames_per_second
    
    def analyze_frame(self, frame: np.ndarray, frame_idx: int = 0) -> Dict[str, Any]:
        """
        分析单帧图像
        
        Args:
            frame: 输入图像
            frame_idx: 帧索引
            
        Returns:
            单帧分析结果
        """
        # 目标检测
        detections = self.detector.detect_frame(frame, self.confidence_threshold)
        
        # 目标跟踪
        tracked_objects = self.tracker.update(detections)
        
        # 获取轨迹
        player_trajectories = self.tracker.get_player_trajectories()
        ball_trajectory = self.tracker.get_ball_trajectory()
        
        # 行为识别
        actions = self.action_analyzer.detect_actions(
            ball_trajectory, player_trajectories, frame_idx
        )
        
        # 战术分析
        tactics = self.tactic_analyzer.detect_tactics(
            player_trajectories, ball_trajectory, frame_idx
        )
        
        return {
            'frame_idx': frame_idx,
            'detections': detections,
            'tracked_objects': tracked_objects,
            'actions': actions,
            'tactics': tactics,
            'player_trajectories': player_trajectories,
            'ball_trajectory': ball_trajectory
        }
    
    def get_realtime_visualization(self, frame: np.ndarray) -> np.ndarray:
        """
        获取实时可视化图像
        
        Args:
            frame: 输入图像
            
        Returns:
            可视化后的图像
        """
        # 分析当前帧
        analysis_result = self.analyze_frame(frame, self.current_frame_idx)
        
        # 获取轨迹
        all_trajectories = self.tracker.get_trajectories()
        
        # 绘制可视化
        visualized_frame = self.visualizer.draw_frame(
            frame,
            analysis_result['tracked_objects'],
            all_trajectories,
            analysis_result['actions'],
            analysis_result['tactics'],
            self.current_frame_idx
        )
        
        self.current_frame_idx += 1
        
        return visualized_frame