"""
行为识别和战术分析模块
基于规则的简单分析，不使用深度学习模型
"""

import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict, deque
from .utils import euclidean_distance, get_center


class ActionAnalyzer:
    """行为识别器（基于规则）"""
    
    def __init__(self, 
                 pass_distance_threshold: float = 100.0,
                 shot_upward_threshold: float = -5.0,
                 shot_basket_proximity: float = 150.0):
        """
        初始化行为识别器
        
        Args:
            pass_distance_threshold: 传球距离阈值（像素）
            shot_upward_threshold: 投篮向上移动阈值（负值表示向上）
            shot_basket_proximity: 投篮篮筐接近阈值（像素）
        """
        self.pass_distance_threshold = pass_distance_threshold
        self.shot_upward_threshold = shot_upward_threshold
        self.shot_basket_proximity = shot_basket_proximity
        
        # 篮筐位置（假设在画面顶部中央）
        self.basket_position = None
        
        # 历史动作记录
        self.action_history = []
        
        # 缓冲区用于多帧验证
        self.pass_buffer = deque(maxlen=5)
        self.shot_buffer = deque(maxlen=5)
    
    def set_basket_position(self, position: Tuple[float, float]):
        """
        设置篮筐位置
        
        Args:
            position: (x, y) 篮筐位置坐标
        """
        self.basket_position = position
    
    def detect_actions(self, 
                      ball_trajectory: Dict[int, List[Tuple[float, float, int]]],
                      player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                      current_frame: int,
                      frame_window: int = 10) -> List[Dict]:
        """
        检测行为动作
        
        Args:
            ball_trajectory: 篮球轨迹
            player_trajectories: 球员轨迹
            current_frame: 当前帧索引
            frame_window: 分析窗口大小（帧数）
            
        Returns:
            检测到的动作列表
        """
        actions = []
        
        if not ball_trajectory:
            return actions
        
        # 获取篮球轨迹
        ball_track_id = list(ball_trajectory.keys())[0]
        ball_points = ball_trajectory[ball_track_id]
        
        if len(ball_points) < 2:
            return actions
        
        # 1. 检测传球
        pass_action = self._detect_pass(ball_points, player_trajectories, current_frame, frame_window)
        if pass_action:
            actions.append(pass_action)
        
        # 2. 检测投篮
        shot_action = self._detect_shot(ball_points, current_frame, frame_window)
        if shot_action:
            actions.append(shot_action)
        
        # 保存到历史
        for action in actions:
            self.action_history.append(action)
        
        return actions
    
    def _detect_pass(self, 
                    ball_points: List[Tuple[float, float, int]],
                    player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                    current_frame: int,
                    frame_window: int) -> Optional[Dict]:
        """
        检测传球动作
        
        规则：球在短时间内从一个球员附近移动到另一个球员附近
        
        Args:
            ball_points: 篮球轨迹点
            player_trajectories: 球员轨迹
            current_frame: 当前帧索引
            frame_window: 分析窗口
            
        Returns:
            传球动作信息或None
        """
        if len(ball_points) < frame_window:
            return None
        
        # 获取最近frame_window帧的篮球位置
        recent_ball_points = [p for p in ball_points if current_frame - frame_window <= p[2] <= current_frame]
        if len(recent_ball_points) < 2:
            return None
        
        # 计算篮球移动距离
        start_point = recent_ball_points[0]
        end_point = recent_ball_points[-1]
        ball_distance = euclidean_distance(start_point[:2], end_point[:2])
        
        # 如果篮球移动距离太小，不是传球
        if ball_distance < 20:
            return None
        
        # 查找最近的球员（在开始和结束时）
        start_players = self._find_nearby_players(start_point[:2], player_trajectories, current_frame)
        end_players = self._find_nearby_players(end_point[:2], player_trajectories, current_frame)
        
        # 需要有两个不同的球员
        if len(start_players) > 0 and len(end_players) > 0:
            start_player = start_players[0]
            end_player = end_players[0]
            
            # 确保是不同的球员
            if start_player['track_id'] != end_player['track_id']:
                # 多帧验证
                self.pass_buffer.append({
                    'from_player': start_player['track_id'],
                    'to_player': end_player['track_id'],
                    'frame': current_frame,
                    'distance': ball_distance
                })
                
                # 检查缓冲区中是否有连续确认
                if len(self.pass_buffer) >= 3:
                    recent_passes = list(self.pass_buffer)
                    # 检查最近3次检测是否一致
                    if all(p['from_player'] == start_player['track_id'] and 
                           p['to_player'] == end_player['track_id'] 
                           for p in recent_passes[-3:]):
                        
                        # 计算置信度
                        confidence = min(ball_distance / self.pass_distance_threshold, 1.0)
                        
                        return {
                            'type': 'pass',
                            'frame': current_frame,
                            'from_player': start_player['track_id'],
                            'to_player': end_player['track_id'],
                            'ball_distance': float(ball_distance),
                            'confidence': float(confidence),
                            'description': f"球员{start_player['track_id']}传球给球员{end_player['track_id']}"
                        }
        
        return None
    
    def _detect_shot(self, 
                    ball_points: List[Tuple[float, float, int]],
                    current_frame: int,
                    frame_window: int) -> Optional[Dict]:
        """
        检测投篮动作
        
        规则：球出现明显向上移动趋势并接近篮筐区域
        
        Args:
            ball_points: 篮球轨迹点
            current_frame: 当前帧索引
            frame_window: 分析窗口
            
        Returns:
            投篮动作信息或None
        """
        if len(ball_points) < frame_window:
            return None
        
        # 获取最近frame_window帧的篮球位置
        recent_ball_points = [p for p in ball_points if current_frame - frame_window <= p[2] <= current_frame]
        if len(recent_ball_points) < 2:
            return None
        
        # 计算垂直移动（y坐标减小表示向上移动）
        y_coords = [p[1] for p in recent_ball_points]
        y_diff = y_coords[-1] - y_coords[0]
        
        # 检查是否向上移动
        is_upward = y_diff < self.shot_upward_threshold
        
        # 检查是否接近篮筐
        is_near_basket = False
        if self.basket_position:
            last_ball_pos = recent_ball_points[-1][:2]
            distance_to_basket = euclidean_distance(last_ball_pos, self.basket_position)
            is_near_basket = distance_to_basket < self.shot_basket_proximity
        
        # 如果没有设置篮筐位置，使用简单的规则
        if not self.basket_position:
            # 假设篮筐在画面顶部，检查是否在顶部区域
            is_near_basket = recent_ball_points[-1][1] < 100  # 在画面顶部100像素内
        
        if is_upward and is_near_basket:
            # 多帧验证
            self.shot_buffer.append({
                'frame': current_frame,
                'upward_movement': y_diff,
                'is_near_basket': is_near_basket
            })
            
            # 检查缓冲区中是否有连续确认
            if len(self.shot_buffer) >= 3:
                recent_shots = list(self.shot_buffer)
                # 检查最近3次检测是否都有向上移动
                if all(s['upward_movement'] < 0 for s in recent_shots[-3:]):
                    
                    # 计算置信度
                    upward_strength = abs(y_diff) / 10.0  # 标准化
                    confidence = min(upward_strength, 1.0)
                    
                    # 判断投篮结果（简化：如果继续向上移动可能是命中的投篮）
                    result = "made" if y_diff < -15 else "attempted"
                    
                    return {
                        'type': 'shot',
                        'frame': current_frame,
                        'upward_movement': float(y_diff),
                        'result': result,
                        'confidence': float(confidence),
                        'description': f"投篮{'命中' if result == 'made' else '尝试'}"
                    }
        
        return None
    
    def _find_nearby_players(self, 
                           position: Tuple[float, float],
                           player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                           current_frame: int,
                           max_distance: float = 100.0) -> List[Dict]:
        """
        查找附近的球员
        
        Args:
            position: 参考位置
            player_trajectories: 球员轨迹
            current_frame: 当前帧索引
            max_distance: 最大距离阈值
            
        Returns:
            附近球员列表
        """
        nearby_players = []
        
        for track_id, trajectory in player_trajectories.items():
            # 获取球员在当前帧的位置
            player_points = [p for p in trajectory if p[2] == current_frame]
            if not player_points:
                # 如果没有精确匹配，使用最近的位置
                player_points = trajectory[-5:]  # 使用最近5个点
            
            if player_points:
                player_pos = player_points[-1][:2]  # 使用最新的位置
                distance = euclidean_distance(position, player_pos)
                
                if distance <= max_distance:
                    nearby_players.append({
                        'track_id': track_id,
                        'distance': distance,
                        'position': player_pos
                    })
        
        # 按距离排序
        nearby_players.sort(key=lambda x: x['distance'])
        
        return nearby_players
    
    def get_action_history(self, frame_window: int = None) -> List[Dict]:
        """
        获取动作历史
        
        Args:
            frame_window: 时间窗口（帧数），如果为None则返回所有
            
        Returns:
            动作历史列表
        """
        if frame_window is None:
            return self.action_history.copy()
        
        # 过滤指定时间窗口内的动作
        if self.action_history:
            latest_frame = max(action['frame'] for action in self.action_history)
            return [action for action in self.action_history 
                   if latest_frame - action['frame'] <= frame_window]
        
        return []


class TacticAnalyzer:
    """战术分析器（基于规则）"""
    
    def __init__(self,
                 pick_roll_distance: float = 80.0,
                 pick_roll_angle_threshold: float = 45.0):
        """
        初始化战术分析器
        
        Args:
            pick_roll_distance: 挡拆球员距离阈值
            pick_roll_angle_threshold: 挡拆角度变化阈值（度）
        """
        self.pick_roll_distance = pick_roll_distance
        self.pick_angle_threshold = pick_roll_angle_threshold
        
        # 战术历史记录
        self.tactic_history = []
        
        # 挡拆检测缓冲区
        self.pick_roll_buffer = deque(maxlen=5)
    
    def detect_tactics(self,
                      player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                      ball_trajectory: Dict[int, List[Tuple[float, float, int]]],
                      current_frame: int,
                      frame_window: int = 15) -> List[Dict]:
        """
        检测战术
        
        Args:
            player_trajectories: 球员轨迹
            ball_trajectory: 篮球轨迹
            current_frame: 当前帧索引
            frame_window: 分析窗口大小
            
        Returns:
            检测到的战术列表
        """
        tactics = []
        
        # 1. 检测挡拆
        pick_roll = self._detect_pick_and_roll(player_trajectories, ball_trajectory, current_frame, frame_window)
        if pick_roll:
            tactics.append(pick_roll)
        
        # 保存到历史
        for tactic in tactics:
            self.tactic_history.append(tactic)
        
        return tactics
    
    def _detect_pick_and_roll(self,
                            player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                            ball_trajectory: Dict[int, List[Tuple[float, float, int]]],
                            current_frame: int,
                            frame_window: int) -> Optional[Dict]:
        """
        检测挡拆战术
        
        规则：两个球员距离较近，持球人绕过另一人发生明显方向变化
        
        Args:
            player_trajectories: 球员轨迹
            ball_trajectory: 篮球轨迹
            current_frame: 当前帧索引
            frame_window: 分析窗口
            
        Returns:
            挡拆战术信息或None
        """
        if len(player_trajectories) < 2:
            return None
        
        # 查找持球球员
        ball_handler = self._find_ball_handler(player_trajectories, ball_trajectory, current_frame)
        if ball_handler is None:
            return None
        
        ball_handler_id = ball_handler['track_id']
        ball_handler_trajectory = player_trajectories[ball_handler_id]
        
        if len(ball_handler_trajectory) < frame_window:
            return None
        
        # 获取持球球员最近的位置
        recent_ball_handler_points = [
            p for p in ball_handler_trajectory 
            if current_frame - frame_window <= p[2] <= current_frame
        ]
        
        if len(recent_ball_handler_points) < 2:
            return None
        
        # 查找附近的球员（可能的掩护者）
        ball_handler_pos = recent_ball_handler_points[-1][:2]
        nearby_players = []
        
        for track_id, trajectory in player_trajectories.items():
            if track_id == ball_handler_id:
                continue
            
            # 获取球员在当前帧附近的位置
            player_points = [p for p in trajectory if current_frame - 5 <= p[2] <= current_frame]
            if player_points:
                player_pos = player_points[-1][:2]
                distance = euclidean_distance(ball_handler_pos, player_pos)
                
                if distance <= self.pick_roll_distance:
                    nearby_players.append({
                        'track_id': track_id,
                        'distance': distance,
                        'position': player_pos,
                        'trajectory': trajectory
                    })
        
        if not nearby_players:
            return None
        
        # 对每个附近的球员检查是否发生挡拆
        for screener_info in nearby_players:
            screener_id = screener_info['track_id']
            screener_trajectory = screener_info['trajectory']
            
            # 检查持球球员的方向变化
            direction_change = self._calculate_direction_change(
                recent_ball_handler_points, 
                frame_window // 2
            )
            
            # 检查掩护球员是否保持相对静止
            screener_movement = self._calculate_movement(screener_trajectory, current_frame, frame_window)
            
            # 挡拆条件：
            # 1. 持球球员有明显方向变化
            # 2. 掩护球员移动较少
            # 3. 两人距离较近
            if (direction_change > self.pick_angle_threshold and 
                screener_movement < 30.0):  # 掩护球员移动小于30像素
                
                # 多帧验证
                self.pick_roll_buffer.append({
                    'ball_handler': ball_handler_id,
                    'screener': screener_id,
                    'frame': current_frame,
                    'direction_change': direction_change
                })
                
                # 检查缓冲区中是否有连续确认
                if len(self.pick_roll_buffer) >= 3:
                    recent_picks = list(self.pick_roll_buffer)
                    # 检查最近3次检测是否一致
                    if all(p['ball_handler'] == ball_handler_id and 
                           p['screener'] == screener_id 
                           for p in recent_picks[-3:]):
                        
                        # 计算置信度
                        confidence = min(direction_change / 90.0, 1.0)  # 最大90度变化
                        
                        return {
                            'type': 'pick_and_roll',
                            'frame': current_frame,
                            'players': [ball_handler_id, screener_id],
                            'ball_handler': ball_handler_id,
                            'screener': screener_id,
                            'direction_change': float(direction_change),
                            'screener_movement': float(screener_movement),
                            'confidence': float(confidence),
                            'description': f"球员{ball_handler_id}与球员{screener_id}进行挡拆配合"
                        }
        
        return None
    
    def _find_ball_handler(self,
                          player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                          ball_trajectory: Dict[int, List[Tuple[float, float, int]]],
                          current_frame: int) -> Optional[Dict]:
        """
        查找持球球员
        
        Args:
            player_trajectories: 球员轨迹
            ball_trajectory: 篮球轨迹
            current_frame: 当前帧索引
            
        Returns:
            持球球员信息或None
        """
        if not ball_trajectory:
            return None
        
        ball_track_id = list(ball_trajectory.keys())[0]
        ball_points = ball_trajectory[ball_track_id]
        
        # 获取篮球在当前帧附近的位置
        recent_ball_points = [p for p in ball_points if current_frame - 3 <= p[2] <= current_frame]
        if not recent_ball_points:
            return None
        
        ball_pos = recent_ball_points[-1][:2]
        
        # 查找距离篮球最近的球员
        closest_player = None
        min_distance = float('inf')
        
        for track_id, trajectory in player_trajectories.items():
            # 获取球员在当前帧附近的位置
            player_points = [p for p in trajectory if current_frame - 3 <= p[2] <= current_frame]
            if player_points:
                player_pos = player_points[-1][:2]
                distance = euclidean_distance(ball_pos, player_pos)
                
                if distance < min_distance and distance < 50.0:  # 50像素内认为是持球
                    min_distance = distance
                    closest_player = {
                        'track_id': track_id,
                        'distance': distance,
                        'position': player_pos
                    }
        
        return closest_player
    
    def _calculate_direction_change(self, 
                                  trajectory_points: List[Tuple[float, float, int]],
                                  half_window: int) -> float:
        """
        计算方向变化角度
        
        Args:
            trajectory_points: 轨迹点列表
            half_window: 半窗口大小
            
        Returns:
            方向变化角度（度）
        """
        if len(trajectory_points) < half_window * 2:
            return 0.0
        
        # 前半段方向
        start_point = trajectory_points[0]
        mid_point = trajectory_points[half_window - 1]
        
        # 后半段方向
        mid2_point = trajectory_points[half_window]
        end_point = trajectory_points[-1]
        
        # 计算向量
        vec1 = (mid_point[0] - start_point[0], mid_point[1] - start_point[1])
        vec2 = (end_point[0] - mid2_point[0], end_point[1] - mid2_point[1])
        
        # 计算角度变化
        dot_product = vec1[0] * vec2[0] + vec1[1] * vec2[1]
        norm1 = np.sqrt(vec1[0]**2 + vec1[1]**2)
        norm2 = np.sqrt(vec2[0]**2 + vec2[1]**2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        cos_angle = dot_product / (norm1 * norm2)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        angle = np.degrees(np.arccos(cos_angle))
        
        return angle
    
    def _calculate_movement(self, 
                          trajectory: List[Tuple[float, float, int]],
                          current_frame: int,
                          frame_window: int) -> float:
        """
        计算移动距离
        
        Args:
            trajectory: 轨迹点列表
            current_frame: 当前帧索引
            frame_window: 时间窗口
            
        Returns:
            总移动距离（像素）
        """
        # 获取窗口内的点
        window_points = [p for p in trajectory if current_frame - frame_window <= p[2] <= current_frame]
        if len(window_points) < 2:
            return 0.0
        
        # 计算总移动距离
        total_distance = 0.0
        for i in range(1, len(window_points)):
            p1 = window_points[i-1][:2]
            p2 = window_points[i][:2]
            total_distance += euclidean_distance(p1, p2)
        
        return total_distance
    
    def get_tactic_history(self, frame_window: int = None) -> List[Dict]:
        """
        获取战术历史
        
        Args:
            frame_window: 时间窗口（帧数），如果为None则返回所有
            
        Returns:
            战术历史列表
        """
        if frame_window is None:
            return self.tactic_history.copy()
        
        # 过滤指定时间窗口内的战术
        if self.tactic_history:
            latest_frame = max(tactic['frame'] for tactic in self.tactic_history)
            return [tactic for tactic in self.tactic_history 
                   if latest_frame - tactic['frame'] <= frame_window]
        
        return []
