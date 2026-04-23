"""
多目标跟踪模块
基于ByteTrack算法实现球员和篮球的跟踪
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from dataclasses import dataclass
from .detector import Detection

logger = logging.getLogger(__name__)


@dataclass
class Track:
    """跟踪轨迹数据类"""
    track_id: int
    class_id: int
    class_name: str
    detections: List[Detection]  # 按时间顺序的检测结果
    start_frame: int
    end_frame: int
    
    def __post_init__(self):
        """初始化后处理"""
        if self.detections:
            # 按帧索引排序
            self.detections.sort(key=lambda d: d.frame_index)
            self.start_frame = self.detections[0].frame_index
            self.end_frame = self.detections[-1].frame_index
    
    def get_latest_detection(self) -> Optional[Detection]:
        """获取最新的检测结果"""
        if not self.detections:
            return None
        return self.detections[-1]
    
    def get_position_at_frame(self, frame_index: int) -> Optional[Tuple[float, float]]:
        """获取指定帧的位置（插值）"""
        if not self.detections:
            return None
        
        # 查找最近的检测
        for i, detection in enumerate(self.detections):
            if detection.frame_index >= frame_index:
                if i == 0:
                    return detection.get_center()
                else:
                    # 线性插值
                    prev_det = self.detections[i-1]
                    curr_det = detection
                    
                    if curr_det.frame_index == prev_det.frame_index:
                        return curr_det.get_center()
                    
                    # 计算插值权重
                    alpha = (frame_index - prev_det.frame_index) / (curr_det.frame_index - prev_det.frame_index)
                    prev_center = prev_det.get_center()
                    curr_center = curr_det.get_center()
                    
                    interp_x = prev_center[0] + alpha * (curr_center[0] - prev_center[0])
                    interp_y = prev_center[1] + alpha * (curr_center[1] - prev_center[1])
                    
                    return (interp_x, interp_y)
        
        # 如果请求的帧在所有检测之后，返回最后一个检测的位置
        return self.detections[-1].get_center()
    
    def get_trajectory(self) -> List[Tuple[float, float]]:
        """获取轨迹点列表"""
        return [det.get_center() for det in self.detections]
    
    def get_frames(self) -> List[int]:
        """获取有检测的帧索引列表"""
        return [det.frame_index for det in self.detections]
    
    def get_length(self) -> int:
        """获取轨迹长度（帧数）"""
        if not self.detections:
            return 0
        return self.end_frame - self.start_frame + 1
    
    def is_active(self, current_frame: int, max_gap: int = 10) -> bool:
        """检查轨迹是否活跃（最近有检测）"""
        if not self.detections:
            return False
        return current_frame - self.end_frame <= max_gap
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'track_id': self.track_id,
            'class_id': self.class_id,
            'class_name': self.class_name,
            'start_frame': self.start_frame,
            'end_frame': self.end_frame,
            'length': self.get_length(),
            'detection_count': len(self.detections),
            'latest_position': self.get_latest_detection().get_center() if self.detections else None
        }


class ByteTrackTracker:
    """ByteTrack多目标跟踪器（简化实现）"""
    
    def __init__(self, max_age: int = 30, min_hits: int = 3, 
                 iou_threshold: float = 0.3):
        """
        初始化ByteTrack跟踪器
        
        Args:
            max_age: 最大丢失帧数
            min_hits: 最小匹配次数
            iou_threshold: IOU匹配阈值
        """
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold
        
        self.tracks: Dict[int, Track] = {}  # track_id -> Track
        self.next_track_id = 1
        self.frame_count = 0
        self.current_max_gap = max_age
    
    def update(self, detections: List[Detection], frame_index: Optional[int] = None) -> List[Track]:
        """
        更新跟踪器状态
        
        Args:
            detections: 当前帧的检测结果
            
        Returns:
            List[Track]: 活跃的轨迹列表
        """
        previous_frame = self.frame_count
        current_frame = self._resolve_current_frame_index(detections, frame_index)
        observed_gap = max(1, current_frame - previous_frame) if self.tracks else 1
        self.current_max_gap = max(self.max_age, observed_gap * 2)
        self.frame_count = current_frame
        
        # 分离球员和篮球
        player_dets = [d for d in detections if d.class_id == 0]
        ball_dets = [d for d in detections if d.class_id == 32]
        
        # 分别跟踪球员和篮球
        updated_tracks = []
        
        # 跟踪球员
        player_tracks = self._update_for_class(
            player_dets,
            class_id=0,
            current_frame=current_frame,
            max_gap=self.current_max_gap,
        )
        updated_tracks.extend(player_tracks)
        
        # 跟踪篮球
        ball_tracks = self._update_for_class(
            ball_dets,
            class_id=32,
            current_frame=current_frame,
            max_gap=self.current_max_gap,
        )
        updated_tracks.extend(ball_tracks)
        
        # 清理过期的轨迹
        self._cleanup_old_tracks()
        
        return updated_tracks
    
    def _update_for_class(
        self,
        detections: List[Detection],
        class_id: int,
        current_frame: int,
        max_gap: int,
    ) -> List[Track]:
        """更新特定类别的跟踪"""
        if not detections:
            # 没有检测，更新现有轨迹状态
            for track in self.tracks.values():
                if track.class_id == class_id:
                    # 标记为丢失一帧
                    pass
            return []
        
        # 获取该类别的活跃轨迹
        active_tracks = [
            track for track in self.tracks.values() 
            if track.class_id == class_id and track.is_active(current_frame, max_gap)
        ]
        
        if not active_tracks and not detections:
            return []
        
        # 计算检测和轨迹之间的IOU矩阵
        iou_matrix = self._compute_iou_matrix(detections, active_tracks)
        
        # 匹配检测和轨迹
        matches, unmatched_detections, unmatched_tracks = self._match_detections_to_tracks(
            iou_matrix, detections, active_tracks
        )
        
        # 更新匹配的轨迹
        for det_idx, track_idx in matches:
            detection = detections[det_idx]
            track = active_tracks[track_idx]
            
            # 添加检测到轨迹
            track.detections.append(detection)
            track.end_frame = detection.frame_index
        
        # 为未匹配的检测创建新轨迹
        for det_idx in unmatched_detections:
            detection = detections[det_idx]
            new_track = self._create_new_track(detection)
            self.tracks[new_track.track_id] = new_track
        
        # 处理未匹配的轨迹（标记为丢失）
        for track_idx in unmatched_tracks:
            track = active_tracks[track_idx]
            # 轨迹丢失一帧，但可能还会恢复
        
        # 返回更新后的活跃轨迹
        return [track for track in self.tracks.values() 
                if track.class_id == class_id and track.is_active(current_frame, max_gap)]

    def _resolve_current_frame_index(
        self,
        detections: List[Detection],
        frame_index: Optional[int] = None,
    ) -> int:
        """解析当前更新对应的真实帧号。"""
        if frame_index is not None:
            return int(frame_index)
        if detections:
            return int(max(detection.frame_index for detection in detections))
        return self.frame_count + 1
    
    def _compute_iou_matrix(self, detections: List[Detection], tracks: List[Track]) -> np.ndarray:
        """计算检测和轨迹之间的IOU矩阵"""
        if not detections or not tracks:
            return np.array([])
        
        n_detections = len(detections)
        n_tracks = len(tracks)
        iou_matrix = np.zeros((n_detections, n_tracks))
        
        for i, detection in enumerate(detections):
            for j, track in enumerate(tracks):
                latest_det = track.get_latest_detection()
                if latest_det:
                    iou = self._compute_iou(detection.bbox, latest_det.bbox)
                    iou_matrix[i, j] = iou
        
        return iou_matrix
    
    def _compute_iou(self, bbox1: Tuple[float, float, float, float], 
                     bbox2: Tuple[float, float, float, float]) -> float:
        """计算两个边界框的IOU"""
        # 计算交集区域
        x1 = max(bbox1[0], bbox2[0])
        y1 = max(bbox1[1], bbox2[1])
        x2 = min(bbox1[2], bbox2[2])
        y2 = min(bbox1[3], bbox2[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        
        # 计算并集区域
        area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
        area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def _match_detections_to_tracks(self, iou_matrix: np.ndarray, 
                                    detections: List[Detection], 
                                    tracks: List[Track]) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        """匹配检测到轨迹"""
        matches = []
        unmatched_detections = list(range(len(detections)))
        unmatched_tracks = list(range(len(tracks)))
        
        if iou_matrix.size == 0:
            return matches, unmatched_detections, unmatched_tracks
        
        # 简单贪婪匹配：为每个检测找到最佳匹配的轨迹
        for i in range(len(detections)):
            best_match_idx = -1
            best_iou = self.iou_threshold
            
            for j in range(len(tracks)):
                if j in unmatched_tracks and iou_matrix[i, j] > best_iou:
                    best_iou = iou_matrix[i, j]
                    best_match_idx = j
            
            if best_match_idx != -1:
                matches.append((i, best_match_idx))
                unmatched_detections.remove(i)
                unmatched_tracks.remove(best_match_idx)
        
        return matches, unmatched_detections, unmatched_tracks
    
    def _create_new_track(self, detection: Detection) -> Track:
        """创建新轨迹"""
        track_id = self.next_track_id
        self.next_track_id += 1
        
        track = Track(
            track_id=track_id,
            class_id=detection.class_id,
            class_name=detection.class_name,
            detections=[detection],
            start_frame=detection.frame_index,
            end_frame=detection.frame_index
        )
        
        logger.info(f"创建新轨迹: ID={track_id}, 类别={detection.class_name}")
        return track
    
    def _cleanup_old_tracks(self):
        """清理过期的轨迹"""
        # 保留历史轨迹片段，避免稀疏采样场景下丢失已结束的运动信息。
        return
    
    def get_active_tracks(self, include_inactive: bool = False) -> List[Track]:
        """获取所有活跃轨迹"""
        if include_inactive:
            return list(self.tracks.values())
        return [
            track for track in self.tracks.values()
            if track.is_active(self.frame_count, self.current_max_gap)
        ]
    
    def get_tracks_by_class(self, class_id: int, include_inactive: bool = False) -> List[Track]:
        """获取指定类别的轨迹"""
        tracks = [track for track in self.tracks.values() if track.class_id == class_id]
        if include_inactive:
            return tracks
        return [
            track for track in tracks
            if track.is_active(self.frame_count, self.current_max_gap)
        ]
    
    def get_player_tracks(self, include_inactive: bool = False) -> List[Track]:
        """获取球员轨迹"""
        return self.get_tracks_by_class(0, include_inactive=include_inactive)
    
    def get_ball_tracks(self, include_inactive: bool = False) -> List[Track]:
        """获取篮球轨迹"""
        return self.get_tracks_by_class(32, include_inactive=include_inactive)
    
    def get_track_statistics(self) -> Dict:
        """获取跟踪统计信息"""
        active_tracks = self.get_active_tracks()
        player_tracks = self.get_player_tracks()
        ball_tracks = self.get_ball_tracks()
        
        return {
            'total_tracks': len(self.tracks),
            'active_tracks': len(active_tracks),
            'player_tracks': len(player_tracks),
            'ball_tracks': len(ball_tracks),
            'frame_count': self.frame_count,
            'current_max_gap': self.current_max_gap,
        }
    
    def reset(self):
        """重置跟踪器"""
        self.tracks.clear()
        self.next_track_id = 1
        self.frame_count = 0
        self.current_max_gap = self.max_age
        logger.info("跟踪器已重置")


class TrajectoryBuilder:
    """轨迹构建器，用于处理和分析轨迹数据"""
    
    def __init__(self):
        self.tracks: Dict[int, Track] = {}
    
    def add_track(self, track: Track):
        """添加轨迹"""
        self.tracks[track.track_id] = track
    
    def get_trajectory_points(self, track_id: int) -> List[Tuple[float, float]]:
        """获取轨迹点列表"""
        if track_id not in self.tracks:
            return []
        return self.tracks[track_id].get_trajectory()
    
    def calculate_speed(self, track_id: int, fps: float = 30.0) -> List[float]:
        """计算轨迹速度序列"""
        if track_id not in self.tracks:
            return []
        
        track = self.tracks[track_id]
        points = track.get_trajectory()
        frames = track.get_frames()
        
        if len(points) < 2:
            return []
        
        speeds = []
        for i in range(1, len(points)):
            # 计算位移
            dx = points[i][0] - points[i-1][0]
            dy = points[i][1] - points[i-1][1]
            distance = np.sqrt(dx**2 + dy**2)
            
            # 计算时间间隔
            dt = (frames[i] - frames[i-1]) / fps if fps > 0 else 1.0
            
            # 计算速度（像素/秒）
            speed = distance / dt if dt > 0 else 0.0
            speeds.append(speed)
        
        return speeds
    
    def calculate_direction(self, track_id: int) -> List[float]:
        """计算轨迹方向序列（角度，0-360度）"""
        if track_id not in self.tracks:
            return []
        
        track = self.tracks[track_id]
        points = track.get_trajectory()
        
        if len(points) < 2:
            return []
        
        directions = []
        for i in range(1, len(points)):
            dx = points[i][0] - points[i-1][0]
            dy = points[i][1] - points[i-1][1]
            
            # 计算角度（弧度）
            angle_rad = np.arctan2(dy, dx)
            
            # 转换为角度（0-360度）
            angle_deg = np.degrees(angle_rad) % 360
            directions.append(angle_deg)
        
        return directions
    
    def get_track_summary(self, track_id: int, fps: float = 30.0) -> Dict:
        """获取轨迹摘要信息"""
        if track_id not in self.tracks:
            return {}
        
        track = self.tracks[track_id]
        speeds = self.calculate_speed(track_id, fps)
        directions = self.calculate_direction(track_id)
        
        if speeds:
            avg_speed = np.mean(speeds)
            max_speed = np.max(speeds)
            speed_std = np.std(speeds)
        else:
            avg_speed = max_speed = speed_std = 0.0
        
        return {
            'track_id': track_id,
            'class_name': track.class_name,
            'start_frame': track.start_frame,
            'end_frame': track.end_frame,
            'length_frames': track.get_length(),
            'detection_count': len(track.detections),
            'avg_speed': avg_speed,
            'max_speed': max_speed,
            'speed_std': speed_std,
            'trajectory_points': len(track.get_trajectory())
        }


if __name__ == "__main__":
    # 测试代码
    import logging
    
    # 设置日志
    logging.basicConfig(level=logging.INFO)
    
    # 创建测试检测结果
    from .detector import Detection
    
    # 模拟一些检测结果
    detections_frame1 = [
        Detection(bbox=(100, 100, 150, 200), confidence=0.9, class_id=0, class_name='person', frame_index=1),
        Detection(bbox=(300, 200, 320, 220), confidence=0.8, class_id=32, class_name='sports ball', frame_index=1),
    ]
    
    detections_frame2 = [
        Detection(bbox=(110, 105, 160, 205), confidence=0.85, class_id=0, class_name='person', frame_index=2),
        Detection(bbox=(310, 210, 330, 230), confidence=0.75, class_id=32, class_name='sports ball', frame_index=2),
    ]
    
    # 测试跟踪器
    tracker = ByteTrackTracker(max_age=10, min_hits=1, iou_threshold=0.3)
    
    print("=== 测试跟踪器 ===")
    
    # 第一帧
