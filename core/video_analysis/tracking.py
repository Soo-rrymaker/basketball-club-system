"""
轻量级目标跟踪模块
基于中心点距离的简单跟踪算法
"""

import numpy as np
from typing import List, Dict, Any, Tuple
from collections import defaultdict
from .utils import get_center, euclidean_distance, calculate_iou


class Track:
    """单个目标的跟踪信息"""
    
    def __init__(self, track_id: int, detection: Dict, frame_idx: int):
        """
        初始化跟踪目标
        
        Args:
            track_id: 跟踪ID
            detection: 初始检测结果
            frame_idx: 当前帧索引
        """
        self.track_id = track_id
        self.class_name = detection['class']
        self.class_id = detection['class_id']
        self.confidence = detection['confidence']
        
        # 位置信息
        self.bbox = detection['bbox'].copy()
        self.center = get_center(self.bbox)
        
        # 轨迹历史
        self.trajectory = [(self.center[0], self.center[1], frame_idx)]
        
        # 状态信息
        self.last_seen = frame_idx
        self.age = 1  # 跟踪年龄（帧数）
        self.total_frames = 1
        
        # 运动信息
        self.speed = 0.0
        self.direction = (0.0, 0.0)
        
        # 丢失计数
        self.missed_frames = 0
        
    def update(self, detection: Dict, frame_idx: int):
        """
        更新跟踪目标
        
        Args:
            detection: 新的检测结果
            frame_idx: 当前帧索引
        """
        # 保存旧位置
        old_center = self.center
        
        # 更新位置信息
        self.bbox = detection['bbox'].copy()
        self.center = get_center(self.bbox)
        self.confidence = detection['confidence']
        
        # 更新轨迹
        self.trajectory.append((self.center[0], self.center[1], frame_idx))
        
        # 计算运动信息
        if len(self.trajectory) > 1:
            # 计算速度（像素/帧）
            dx = self.center[0] - old_center[0]
            dy = self.center[1] - old_center[1]
            self.speed = np.sqrt(dx**2 + dy**2)
            self.direction = (dx, dy)
        
        # 更新状态
        self.last_seen = frame_idx
        self.age += 1
        self.total_frames += 1
        self.missed_frames = 0
    
    def predict(self):
        """
        预测下一帧位置（简单的线性预测）
        
        Returns:
            预测的中心点位置
        """
        if len(self.trajectory) < 2:
            return self.center
        
        # 使用最近两帧计算速度
        last_point = self.trajectory[-1]
        second_last_point = self.trajectory[-2]
        
        dx = last_point[0] - second_last_point[0]
        dy = last_point[1] - second_last_point[1]
        
        predicted_x = last_point[0] + dx
        predicted_y = last_point[1] + dy
        
        return (predicted_x, predicted_y)
    
    def mark_missed(self):
        """标记目标在当前帧丢失"""
        self.missed_frames += 1
    
    def is_active(self, max_missed_frames: int = 10) -> bool:
        """
        检查目标是否仍然活跃
        
        Args:
            max_missed_frames: 最大允许丢失帧数
            
        Returns:
            是否活跃
        """
        return self.missed_frames <= max_missed_frames
    
    def get_trajectory_array(self) -> np.ndarray:
        """
        获取轨迹数组
        
        Returns:
            Nx3数组，每行包含(x, y, frame_idx)
        """
        return np.array(self.trajectory)


class SimpleTracker:
    """基于中心点距离的轻量级跟踪器"""
    
    def __init__(self, max_distance: float = 50.0, max_missed_frames: int = 10):
        """
        初始化跟踪器
        
        Args:
            max_distance: 最大匹配距离（像素）
            max_missed_frames: 最大允许丢失帧数
        """
        self.max_distance = max_distance
        self.max_missed_frames = max_missed_frames
        
        # 跟踪目标字典
        self.tracks = {}  # track_id -> Track对象
        
        # 下一个可用的track_id
        self.next_track_id = 1
        
        # 帧索引
        self.frame_idx = 0
        
        # 按类别分组的目标
        self.player_tracks = {}
        self.ball_tracks = {}
    
    def update(self, detections: List[Dict]) -> List[Dict]:
        """
        更新跟踪器状态
        
        Args:
            detections: 当前帧的检测结果
            
        Returns:
            带有track_id的检测结果列表
        """
        self.frame_idx += 1
        
        # 标记所有现有目标为丢失
        for track in self.tracks.values():
            track.mark_missed()
        
        # 匹配检测结果到现有目标
        matched_detections = []
        unmatched_detections = detections.copy()
        
        # 首先尝试匹配篮球（通常只有一个）
        ball_detections = [d for d in detections if d['class'] == 'ball']
        if ball_detections and self.ball_tracks:
            for track_id in list(self.ball_tracks.keys()):
                track = self.tracks[track_id]
                best_match = None
                min_distance = float('inf')
                
                for det in ball_detections:
                    det_center = get_center(det['bbox'])
                    distance = euclidean_distance(track.center, det_center)
                    
                    if distance < self.max_distance and distance < min_distance:
                        min_distance = distance
                        best_match = det
                
                if best_match:
                    track.update(best_match, self.frame_idx)
                    matched_detections.append((track_id, best_match))
                    unmatched_detections.remove(best_match)
        
        # 匹配球员
        player_detections = [d for d in detections if d['class'] == 'player']
        active_player_tracks = {
            track_id: track for track_id, track in self.tracks.items()
            if track.class_name == 'player' and track.is_active(self.max_missed_frames)
        }
        
        if player_detections and active_player_tracks:
            # 计算距离矩阵
            distance_matrix = self._compute_distance_matrix(active_player_tracks, player_detections)
            
            # 贪心匹配
            matched_pairs = self._greedy_match(distance_matrix, self.max_distance)
            
            for track_idx, det_idx in matched_pairs:
                track_id = list(active_player_tracks.keys())[track_idx]
                det = player_detections[det_idx]
                
                track = self.tracks[track_id]
                track.update(det, self.frame_idx)
                matched_detections.append((track_id, det))
                
                if det in unmatched_detections:
                    unmatched_detections.remove(det)
        
        # 为未匹配的检测创建新目标
        for det in unmatched_detections:
            track_id = self.next_track_id
            self.next_track_id += 1
            
            track = Track(track_id, det, self.frame_idx)
            self.tracks[track_id] = track
            
            # 按类别分组
            if det['class'] == 'player':
                self.player_tracks[track_id] = track
            else:
                self.ball_tracks[track_id] = track
            
            matched_detections.append((track_id, det))
        
        # 清理丢失的目标
        self._cleanup_lost_tracks()
        
        # 准备返回结果
        result = []
        for track_id, det in matched_detections:
            result_det = det.copy()
            result_det['track_id'] = track_id
            result.append(result_det)
        
        return result
    
    def _compute_distance_matrix(self, tracks: Dict[int, Track], detections: List[Dict]) -> np.ndarray:
        """
        计算距离矩阵
        
        Args:
            tracks: 跟踪目标字典
            detections: 检测结果列表
            
        Returns:
            距离矩阵 (n_tracks x n_detections)
        """
        n_tracks = len(tracks)
        n_detections = len(detections)
        
        distance_matrix = np.full((n_tracks, n_detections), float('inf'))
        
        for i, track in enumerate(tracks.values()):
            for j, det in enumerate(detections):
                det_center = get_center(det['bbox'])
                distance = euclidean_distance(track.center, det_center)
                distance_matrix[i, j] = distance
        
        return distance_matrix
    
    def _greedy_match(self, distance_matrix: np.ndarray, max_distance: float) -> List[Tuple[int, int]]:
        """
        贪心匹配算法
        
        Args:
            distance_matrix: 距离矩阵
            max_distance: 最大匹配距离
            
        Returns:
            匹配对列表 [(track_idx, det_idx), ...]
        """
        n_tracks, n_detections = distance_matrix.shape
        matched_pairs = []
        
        # 创建可用索引列表
        available_tracks = list(range(n_tracks))
        available_detections = list(range(n_detections))
        
        # 按距离排序所有可能的匹配
        all_matches = []
        for i in range(n_tracks):
            for j in range(n_detections):
                distance = distance_matrix[i, j]
                if distance <= max_distance:
                    all_matches.append((distance, i, j))
        
        # 按距离升序排序
        all_matches.sort(key=lambda x: x[0])
        
        # 贪心匹配
        for distance, i, j in all_matches:
            if i in available_tracks and j in available_detections:
                matched_pairs.append((i, j))
                available_tracks.remove(i)
                available_detections.remove(j)
        
        return matched_pairs
    
    def _cleanup_lost_tracks(self):
        """清理丢失的跟踪目标"""
        tracks_to_remove = []
        
        for track_id, track in self.tracks.items():
            if not track.is_active(self.max_missed_frames):
                tracks_to_remove.append(track_id)
        
        for track_id in tracks_to_remove:
            track = self.tracks.pop(track_id)
            
            # 从分组中移除
            if track.class_name == 'player' and track_id in self.player_tracks:
                del self.player_tracks[track_id]
            elif track.class_name == 'ball' and track_id in self.ball_tracks:
                del self.ball_tracks[track_id]
    
    def get_active_tracks(self) -> Dict[int, Track]:
        """
        获取活跃的跟踪目标
        
        Returns:
            活跃目标字典
        """
        return {
            track_id: track for track_id, track in self.tracks.items()
            if track.is_active(self.max_missed_frames)
        }
    
    def get_trajectories(self) -> Dict[int, List[Tuple[float, float, int]]]:
        """
        获取所有目标的轨迹
        
        Returns:
            轨迹字典 {track_id: [(x, y, frame_idx), ...]}
        """
        trajectories = {}
        for track_id, track in self.tracks.items():
            trajectories[track_id] = track.trajectory.copy()
        return trajectories
    
    def get_player_trajectories(self) -> Dict[int, List[Tuple[float, float, int]]]:
        """
        获取球员轨迹
        
        Returns:
            球员轨迹字典
        """
        trajectories = {}
        for track_id, track in self.player_tracks.items():
            if track.is_active(self.max_missed_frames):
                trajectories[track_id] = track.trajectory.copy()
        return trajectories
    
    def get_ball_trajectory(self) -> Dict[int, List[Tuple[float, float, int]]]:
        """
        获取篮球轨迹
        
        Returns:
            篮球轨迹字典（通常只有一个篮球）
        """
        trajectories = {}
        for track_id, track in self.ball_tracks.items():
            if track.is_active(self.max_missed_frames):
                trajectories[track_id] = track.trajectory.copy()
        return trajectories
    
    def reset(self):
        """重置跟踪器"""
        self.tracks.clear()
        self.player_tracks.clear()
        self.ball_tracks.clear()
        self.next_track_id = 1
        self.frame_idx = 0