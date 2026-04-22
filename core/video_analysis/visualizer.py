"""
可视化模块
负责将分析结果可视化：绘制轨迹、动作、战术等
"""
import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from .detector import Detection
from .tracker import Track
from .behavior_recognizer import BasketballAction
from .tactic_recognizer import BasketballTactic

logger = logging.getLogger(__name__)


class BasketballVisualizer:
    """篮球分析可视化器类"""
    
    def __init__(self, court_width: int = 640, court_height: int = 480):
        """
        初始化可视化器
        
        Args:
            court_width: 球场宽度（像素）
            court_height: 球场高度（像素）
        """
        self.court_width = court_width
        self.court_height = court_height
        
        # 颜色定义
        self.colors = {
            'player': (0, 255, 0),      # 绿色 - 球员
            'ball': (0, 0, 255),        # 红色 - 篮球
            'trajectory': (255, 255, 0), # 黄色 - 轨迹
            'pass': (0, 255, 255),      # 青色 - 传球
            'shoot': (255, 0, 255),     # 紫色 - 投篮
            'dribble': (255, 165, 0),   # 橙色 - 运球
            'rebound': (255, 255, 255), # 白色 - 篮板
            'pick_and_roll': (0, 128, 255), # 蓝色 - 挡拆
            'fast_break': (255, 0, 0),  # 蓝色 - 快攻
            'zone_defense': (128, 0, 128), # 紫色 - 区域防守
            'man_to_man': (0, 128, 128), # 青色 - 人盯人
            'isolation': (255, 128, 0), # 橙色 - 单打
            'text': (255, 255, 255),    # 白色 - 文本
            'court_line': (200, 200, 200) # 灰色 - 球场线
        }
        
        # 轨迹ID到颜色的映射
        self.track_colors = {}
        
    def draw_court(self, frame: np.ndarray) -> np.ndarray:
        """
        在帧上绘制篮球场
        
        Args:
            frame: 原始帧图像
            
        Returns:
            np.ndarray: 绘制球场后的帧图像
        """
        result = frame.copy()
        height, width = frame.shape[:2]
        
        # 绘制边界线
        cv2.rectangle(result, (10, 10), (width-10, height-10), 
                     self.colors['court_line'], 2)
        
        # 绘制中线
        cv2.line(result, (width//2, 10), (width//2, height-10), 
                self.colors['court_line'], 1)
        
        # 绘制三分线（简化）
        three_point_radius = min(width, height) // 4
        cv2.circle(result, (width//2, height//2), three_point_radius, 
                  self.colors['court_line'], 1)
        
        # 绘制罚球区（简化）
        free_throw_width = width // 3
        free_throw_height = height // 6
        free_throw_x = width // 2 - free_throw_width // 2
        free_throw_y = height - free_throw_height - 20
        
        cv2.rectangle(result, (free_throw_x, free_throw_y),
                     (free_throw_x + free_throw_width, free_throw_y + free_throw_height),
                     self.colors['court_line'], 1)
        
        # 绘制篮筐（简化）
        hoop_radius = 10
        hoop_x = width // 2
        hoop_y = 50
        
        cv2.circle(result, (hoop_x, hoop_y), hoop_radius, 
                  (255, 0, 0), -1)  # 蓝色篮筐
        
        return result
    
    def draw_detections(self, frame: np.ndarray, detections: List[Detection],
                        show_labels: bool = True) -> np.ndarray:
        """
        在帧上绘制检测结果
        
        Args:
            frame: 原始帧图像
            detections: 检测结果列表
            show_labels: 是否显示标签
            
        Returns:
            np.ndarray: 绘制检测后的帧图像
        """
        result = frame.copy()
        
        for detection in detections:
            # 根据类别选择颜色
            if detection.class_id == 0:  # person
                color = self.colors['player']
                label_prefix = "球员"
            else:  # sports ball
                color = self.colors['ball']
                label_prefix = "篮球"
            
            # 绘制边界框
            x1, y1, x2, y2 = map(int, detection.bbox)
            cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
            
            # 绘制中心点
            center_x, center_y = map(int, detection.get_center())
            cv2.circle(result, (center_x, center_y), 3, color, -1)
            
            # 绘制标签
            if show_labels:
                label = f"{label_prefix} {detection.confidence:.2f}"
                self._draw_text_with_background(result, label, (x1, y1 - 5), color)
        
        return result
    
    def draw_tracks(self, frame: np.ndarray, tracks: List[Track],
                    show_ids: bool = True, show_trajectory: bool = True,
                    trajectory_length: int = 20) -> np.ndarray:
        """
        在帧上绘制跟踪轨迹
        
        Args:
            frame: 原始帧图像
            tracks: 轨迹列表
            show_ids: 是否显示轨迹ID
            show_trajectory: 是否显示轨迹线
            trajectory_length: 轨迹线长度（点数）
            
        Returns:
            np.ndarray: 绘制轨迹后的帧图像
        """
        result = frame.copy()
        
        for track in tracks:
            # 为每个轨迹分配颜色
            if track.track_id not in self.track_colors:
                # 生成随机但可区分的颜色
                hue = (track.track_id * 50) % 180  # 使用Hue值确保颜色区分
                color = self._hsv_to_bgr(hue, 255, 255)
                self.track_colors[track.track_id] = color
            else:
                color = self.track_colors[track.track_id]
            
            # 获取最新检测
            latest_det = track.get_latest_detection()
            if not latest_det:
                continue
            
            # 绘制边界框
            x1, y1, x2, y2 = map(int, latest_det.bbox)
            cv2.rectangle(result, (x1, y1), (x2, y2), color, 2)
            
            # 绘制中心点
            center_x, center_y = map(int, latest_det.get_center())
            cv2.circle(result, (center_x, center_y), 4, color, -1)
            
            # 绘制轨迹ID
            if show_ids:
                label = f"ID:{track.track_id}"
                self._draw_text_with_background(result, label, (x1, y1 - 25), color)
            
            # 绘制轨迹线
            if show_trajectory and len(track.detections) > 1:
                trajectory_points = track.get_trajectory()
                
                # 限制轨迹长度
                if len(trajectory_points) > trajectory_length:
                    trajectory_points = trajectory_points[-trajectory_length:]
                
                # 绘制轨迹线
                for i in range(1, len(trajectory_points)):
                    pt1 = tuple(map(int, trajectory_points[i-1]))
                    pt2 = tuple(map(int, trajectory_points[i]))
                    
                    # 根据轨迹长度调整线宽
                    line_width = max(1, 3 - i // 5)
                    cv2.line(result, pt1, pt2, color, line_width)
        
        return result
    
    def draw_actions(self, frame: np.ndarray, actions: List[BasketballAction],
                     current_frame: int, show_all: bool = False) -> np.ndarray:
        """
        在帧上绘制篮球动作
        
        Args:
            frame: 原始帧图像
            actions: 动作列表
            current_frame: 当前帧索引
            show_all: 是否显示所有动作（否则只显示当前帧附近的动作）
            
        Returns:
            np.ndarray: 绘制动作后的帧图像
        """
        result = frame.copy()
        
        for action in actions:
            # 检查是否显示该动作
            if not show_all and not (action.start_frame <= current_frame <= action.end_frame):
                continue
            
            # 获取动作颜色
            action_color = self.colors.get(action.action_type, self.colors['text'])
            
            # 获取动作位置
            if action.position:
                pos_x, pos_y = map(int, action.position)
                
                # 绘制动作标记
                marker_size = 15
                cv2.drawMarker(result, (pos_x, pos_y), action_color, 
                              cv2.MARKER_TILTED_CROSS, marker_size, 2)
                
                # 绘制动作标签
                action_labels = {
                    'pass': '传球',
                    'shoot': '投篮',
                    'dribble': '运球',
                    'rebound': '篮板',
                    'steal': '抢断',
                    'block': '盖帽'
                }
                
                label = action_labels.get(action.action_type, action.action_type)
                if action.confidence > 0.5:
                    label += f" {action.confidence:.1f}"
                
                self._draw_text_with_background(result, label, 
                                               (pos_x + 10, pos_y - 10), 
                                               action_color)
            
            # 如果是传球，绘制传球线
            if action.action_type == 'pass' and action.passer_id and action.receiver_id:
                # 这里需要从轨迹中获取传球者和接球者的位置
                # 简化实现：使用动作位置
                if action.position:
                    # 假设有接球者位置信息
                    # 在实际实现中，需要从轨迹数据中获取
                    pass_x, pass_y = map(int, action.position)
                    cv2.circle(result, (pass_x, pass_y), 8, action_color, -1)
        
        return result
    
    def draw_tactics(self, frame: np.ndarray, tactics: List[BasketballTactic],
                     current_frame: int) -> np.ndarray:
        """
        在帧上绘制篮球战术
        
        Args:
            frame: 原始帧图像
            tactics: 战术列表
            current_frame: 当前帧索引
            
        Returns:
            np.ndarray: 绘制战术后帧图像
        """
        result = frame.copy()
        
        for tactic in tactics:
            # 只显示当前帧的战术
            if not (tactic.start_frame <= current_frame <= tactic.end_frame):
                continue
            
            # 获取战术颜色
            tactic_color = self.colors.get(tactic.tactic_type, self.colors['text'])
            
            # 绘制战术区域
            if tactic.key_positions and len(tactic.key_positions) >= 2:
                # 绘制战术区域边界
                points = np.array([tuple(map(int, p)) for p in tactic.key_positions], 
                                 dtype=np.int32)
                
                if len(points) >= 3:
                    # 绘制多边形
                    cv2.polylines(result, [points], True, tactic_color, 2)
                    
                    # 绘制半透明填充
                    overlay = result.copy()
                    cv2.fillPoly(overlay, [points], tactic_color)
                    cv2.addWeighted(overlay, 0.2, result, 0.8, 0, result)
            
            # 绘制战术标签
            tactic_labels = {
                'pick_and_roll': '挡拆',
                'fast_break': '快攻',
                'zone_defense': '区域防守',
                'man_to_man': '人盯人',
                'isolation': '单打'
            }
            
            label = tactic_labels.get(tactic.tactic_type, tactic.tactic_type)
            if tactic.description:
                label = f"{label}: {tactic.description}"
            
            # 在左上角绘制战术信息
            self._draw_text_with_background(result, label, (20, 40), tactic_color)
        
        return result
    
    def draw_statistics(self, frame: np.ndarray, stats: Dict,
                        position: Tuple[int, int] = (20, 20)) -> np.ndarray:
        """
        在帧上绘制统计信息
        
        Args:
            frame: 原始帧图像
            stats: 统计信息字典
            position: 绘制位置
            
        Returns:
            np.ndarray: 绘制统计信息后的帧图像
        """
        result = frame.copy()
        x, y = position
        
        # 绘制统计信息背景
        stats_bg = np.zeros((150, 300, 3), dtype=np.uint8)
        stats_bg[:, :] = (40, 40, 40)  # 深灰色背景
        
        # 添加统计信息文本
        lines = ["=== 篮球分析统计 ==="]
        
        # 添加检测统计
        if 'detection_stats' in stats:
            det_stats = stats['detection_stats']
            lines.append(f"检测帧数: {det_stats.get('total_frames', 0)}")
            lines.append(f"总检测数: {det_stats.get('total_detections', 0)}")
            lines.append(f"球员检测: {det_stats.get('player_detections', 0)}")
            lines.append(f"篮球检测: {det_stats.get('ball_detections', 0)}")
        
        # 添加跟踪统计
        if 'tracking_stats' in stats:
            track_stats = stats['tracking_stats']
            lines.append(f"总轨迹数: {track_stats.get('total_tracks', 0)}")
            lines.append(f"活跃轨迹: {track_stats.get('active_tracks', 0)}")
            lines.append(f"球员轨迹: {track_stats.get('player_tracks', 0)}")
            lines.append(f"篮球轨迹: {track_stats.get('ball_tracks', 0)}")
        
        # 添加动作统计
        if 'action_stats' in stats:
            action_stats = stats['action_stats']
            lines.append(f"总动作数: {action_stats.get('total_actions', 0)}")
            
            if 'action_counts' in action_stats:
                for action_type, count in action_stats['action_counts'].items():
                    lines.append(f"{action_type}: {count}")
        
        # 添加战术统计
        if 'tactic_stats' in stats:
            tactic_stats = stats['tactic_stats']
            lines.append(f"总战术数: {tactic_stats.get('total_tactics', 0)}")
        
        # 将统计信息绘制到背景上
        for i, line in enumerate(lines):
            cv2.putText(stats_bg, line, (10, 20 + i * 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # 将统计信息背景叠加到原图上
        bg_height, bg_width = stats_bg.shape[:2]
        result[y:y+bg_height, x:x+bg_width] = stats_bg
        
        return result
    
    def create_analysis_overlay(self, frame: np.ndarray, 
                               detections: List[Detection] = None,
                               tracks: List[Track] = None,
                               actions: List[BasketballAction] = None,
                               tactics: List[BasketballTactic] = None,
                               stats: Dict = None,
                               current_frame: int = 0) -> np.ndarray:
        """
        创建完整的分析叠加层
        
        Args:
            frame: 原始帧图像
            detections: 检测结果
            tracks: 跟踪轨迹
            actions: 篮球动作
            tactics: 篮球战术
            stats: 统计信息
            current_frame: 当前帧索引
            
        Returns:
            np.ndarray: 包含所有可视化元素的帧图像
        """
        result = frame.copy()
        
        # 绘制球场
        result = self.draw_court(result)
        
        # 绘制检测结果
        if detections:
            result = self.draw_detections(result, detections)
        
        # 绘制跟踪轨迹
        if tracks:
            result = self.draw_tracks(result, tracks)
        
        # 绘制篮球动作
        if actions:
            result = self.draw_actions(result, actions, current_frame)
        
        # 绘制篮球战术
        if tactics:
            result = self.draw_tactics(result, tactics, current_frame)
        
        # 绘制统计信息
        if stats:
            result = self.draw_statistics(result, stats)
        
        # 绘制帧信息
        frame_info = f"帧: {current_frame}"
        cv2.putText(result, frame_info, (result.shape[1] - 150, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.colors['text'], 2)
        
        return result
    
    def create_trajectory_visualization(self, tracks: List[Track], 
                                       frame_size: Tuple[int, int] = (640, 480),
                                       show_speed: bool = False) -> np.ndarray:
        """
        创建轨迹可视化图
        
        Args:
            tracks: 轨迹列表
            frame_size: 图像尺寸
            show_speed: 是否显示速度信息
            
        Returns:
            np.ndarray: 轨迹可视化图像
        """
        # 创建空白图像
        result = np.zeros((frame_size[1], frame_size[0], 3), dtype=np.uint8)
