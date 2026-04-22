"""
可视化模块
绘制检测结果、轨迹和行为标注
"""

import cv2
import numpy as np
from typing import List, Dict, Any, Tuple, Optional
import os
from datetime import datetime


class Visualizer:
    """可视化器"""
    
    def __init__(self, output_dir: str = "analysis_results"):
        """
        初始化可视化器
        
        Args:
            output_dir: 输出目录
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        # 颜色定义
        self.colors = {
            'player': (0, 255, 0),      # 绿色 - 球员
            'ball': (0, 0, 255),        # 红色 - 篮球
            'trajectory': (255, 255, 0), # 黄色 - 轨迹
            'pass': (255, 165, 0),      # 橙色 - 传球
            'shot': (255, 0, 255),      # 紫色 - 投篮
            'pick_and_roll': (0, 255, 255), # 青色 - 挡拆
            'text': (255, 255, 255),    # 白色 - 文本
            'background': (0, 0, 0)     # 黑色 - 背景
        }
        
        # 字体设置
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.5
        self.font_thickness = 2
        
        # 轨迹长度
        self.trajectory_length = 20
        
        # 视频写入器
        self.video_writer = None
        self.output_video_path = None
        
    def initialize_video_writer(self, frame: np.ndarray, video_name: str, fps: float = 30.0):
        """
        初始化视频写入器
        
        Args:
            frame: 第一帧图像（用于获取尺寸）
            video_name: 视频名称
            fps: 输出视频帧率
        """
        height, width = frame.shape[:2]
        
        # 创建输出文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"{video_name}_annotated_{timestamp}.mp4"
        self.output_video_path = os.path.join(self.output_dir, output_filename)
        
        # 初始化视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.video_writer = cv2.VideoWriter(
            self.output_video_path, 
            fourcc, 
            fps, 
            (width, height)
        )
        
        print(f"视频写入器初始化完成: {self.output_video_path}")
    
    def draw_frame(self, 
                  frame: np.ndarray,
                  tracked_objects: List[Dict],
                  trajectories: Dict[int, List[Tuple[float, float, int]]],
                  actions: List[Dict],
                  tactics: List[Dict],
                  frame_idx: int) -> np.ndarray:
        """
        绘制单帧图像
        
        Args:
            frame: 原始图像
            tracked_objects: 跟踪对象列表
            trajectories: 轨迹字典
            actions: 动作列表
            tactics: 战术列表
            frame_idx: 当前帧索引
            
        Returns:
            绘制后的图像
        """
        result_frame = frame.copy()
        
        # 1. 绘制轨迹
        result_frame = self._draw_trajectories(result_frame, trajectories)
        
        # 2. 绘制检测框和标签
        result_frame = self._draw_detections(result_frame, tracked_objects)
        
        # 3. 绘制动作标注
        result_frame = self._draw_actions(result_frame, actions, frame_idx)
        
        # 4. 绘制战术标注
        result_frame = self._draw_tactics(result_frame, tactics, frame_idx)
        
        # 5. 绘制帧信息和统计
        result_frame = self._draw_frame_info(result_frame, frame_idx, tracked_objects, actions, tactics)
        
        return result_frame
    
    def _draw_trajectories(self, frame: np.ndarray, trajectories: Dict[int, List[Tuple[float, float, int]]]) -> np.ndarray:
        """
        绘制轨迹
        
        Args:
            frame: 原始图像
            trajectories: 轨迹字典
            
        Returns:
            绘制了轨迹的图像
        """
        result_frame = frame.copy()
        
        for track_id, trajectory in trajectories.items():
            if len(trajectory) < 2:
                continue
            
            # 限制轨迹长度
            recent_trajectory = trajectory[-self.trajectory_length:]
            
            # 绘制轨迹线
            for i in range(1, len(recent_trajectory)):
                pt1 = (int(recent_trajectory[i-1][0]), int(recent_trajectory[i-1][1]))
                pt2 = (int(recent_trajectory[i][0]), int(recent_trajectory[i][1]))
                
                # 根据轨迹长度调整透明度
                alpha = i / len(recent_trajectory)
                color = self._adjust_color_alpha(self.colors['trajectory'], alpha)
                
                cv2.line(result_frame, pt1, pt2, color, 2)
            
            # 在轨迹末端绘制小圆点
            if recent_trajectory:
                last_point = recent_trajectory[-1]
                center = (int(last_point[0]), int(last_point[1]))
                cv2.circle(result_frame, center, 3, self.colors['trajectory'], -1)
        
        return result_frame
    
    def _draw_detections(self, frame: np.ndarray, tracked_objects: List[Dict]) -> np.ndarray:
        """
        绘制检测框和标签
        
        Args:
            frame: 原始图像
            tracked_objects: 跟踪对象列表
            
        Returns:
            绘制了检测框的图像
        """
        result_frame = frame.copy()
        
        for obj in tracked_objects:
            bbox = obj['bbox']
            class_name = obj['class']
            confidence = obj.get('confidence', 0.0)
            track_id = obj.get('track_id', 0)
            
            # 设置颜色
            if class_name == 'player':
                color = self.colors['player']
                label = f"P{track_id}: {confidence:.2f}"
            else:  # ball
                color = self.colors['ball']
                label = f"Ball: {confidence:.2f}"
            
            # 绘制边界框
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(result_frame, (x1, y1), (x2, y2), color, 2)
            
            # 绘制标签背景
            text_size = cv2.getTextSize(label, self.font, self.font_scale, self.font_thickness)[0]
            cv2.rectangle(result_frame, 
                         (x1, y1 - text_size[1] - 5),
                         (x1 + text_size[0], y1),
                         color, -1)
            
            # 绘制标签文本
            cv2.putText(result_frame, label, (x1, y1 - 5),
                       self.font, self.font_scale, self.colors['text'], self.font_thickness)
        
        return result_frame
    
    def _draw_actions(self, frame: np.ndarray, actions: List[Dict], frame_idx: int) -> np.ndarray:
        """
        绘制动作标注
        
        Args:
            frame: 原始图像
            actions: 动作列表
            frame_idx: 当前帧索引
            
        Returns:
            绘制了动作标注的图像
        """
        result_frame = frame.copy()
        
        for action in actions:
            action_type = action['type']
            action_frame = action['frame']
            
            # 只绘制最近帧的动作
            if frame_idx - action_frame > 10:  # 只显示最近10帧的动作
                continue
            
            if action_type == 'pass':
                color = self.colors['pass']
                description = action.get('description', 'Pass')
                
                # 获取传球相关球员位置
                from_player = action.get('from_player')
                to_player = action.get('to_player')
                
                # 在画面顶部显示传球信息
                text = f"{description}"
                text_size = cv2.getTextSize(text, self.font, self.font_scale, self.font_thickness)[0]
                
                # 绘制文本背景
                cv2.rectangle(result_frame,
                            (10, 10),
                            (10 + text_size[0] + 10, 10 + text_size[1] + 10),
                            color, -1)
                
                # 绘制文本
                cv2.putText(result_frame, text, (15, 15 + text_size[1]),
                           self.font, self.font_scale, self.colors['text'], self.font_thickness)
                
            elif action_type == 'shot':
                color = self.colors['shot']
                description = action.get('description', 'Shot')
                result = action.get('result', 'attempted')
                
                # 在画面顶部显示投篮信息
                text = f"{description} ({result})"
                text_size = cv2.getTextSize(text, self.font, self.font_scale, self.font_thickness)[0]
                
                # 绘制文本背景
                cv2.rectangle(result_frame,
                            (10, 40),
                            (10 + text_size[0] + 10, 40 + text_size[1] + 10),
                            color, -1)
                
                # 绘制文本
                cv2.putText(result_frame, text, (15, 45 + text_size[1]),
                           self.font, self.font_scale, self.colors['text'], self.font_thickness)
        
        return result_frame
    
    def _draw_tactics(self, frame: np.ndarray, tactics: List[Dict], frame_idx: int) -> np.ndarray:
        """
        绘制战术标注
        
        Args:
            frame: 原始图像
            tactics: 战术列表
            frame_idx: 当前帧索引
            
        Returns:
            绘制了战术标注的图像
        """
        result_frame = frame.copy()
        
        for tactic in tactics:
            tactic_type = tactic['type']
            tactic_frame = tactic['frame']
            
            # 只绘制最近帧的战术
            if frame_idx - tactic_frame > 15:  # 只显示最近15帧的战术
                continue
            
            if tactic_type == 'pick_and_roll':
                color = self.colors['pick_and_roll']
                description = tactic.get('description', 'Pick & Roll')
                
                # 获取挡拆球员
                players = tactic.get('players', [])
                ball_handler = tactic.get('ball_handler')
                screener = tactic.get('screener')
                
                if len(players) >= 2:
                    # 在球员之间绘制连线
                    # 这里需要球员位置信息，暂时用文本标注
                    pass
                
                # 在画面顶部显示挡拆信息
                text = f"{description}"
                text_size = cv2.getTextSize(text, self.font, self.font_scale, self.font_thickness)[0]
                
                # 绘制文本背景
                cv2.rectangle(result_frame,
                            (10, 70),
                            (10 + text_size[0] + 10, 70 + text_size[1] + 10),
                            color, -1)
                
                # 绘制文本
                cv2.putText(result_frame, text, (15, 75 + text_size[1]),
                           self.font, self.font_scale, self.colors['text'], self.font_thickness)
        
        return result_frame
    
    def _draw_frame_info(self, 
                        frame: np.ndarray, 
                        frame_idx: int,
                        tracked_objects: List[Dict],
                        actions: List[Dict],
                        tactics: List[Dict]) -> np.ndarray:
        """
        绘制帧信息和统计
        
        Args:
            frame: 原始图像
            frame_idx: 当前帧索引
            tracked_objects: 跟踪对象列表
            actions: 动作列表
            tactics: 战术列表
            
        Returns:
            绘制了信息的图像
        """
        result_frame = frame.copy()
        height, width = frame.shape[:2]
        
        # 统计信息
        player_count = len([obj for obj in tracked_objects if obj['class'] == 'player'])
        ball_count = len([obj for obj in tracked_objects if obj['class'] == 'ball'])
        pass_count = len([action for action in actions if action['type'] == 'pass'])
        shot_count = len([action for action in actions if action['type'] == 'shot'])
        pick_roll_count = len([tactic for tactic in tactics if tactic['type'] == 'pick_and_roll'])
        
        # 在画面右下角绘制信息面板
        info_lines = [
            f"Frame: {frame_idx}",
            f"Players: {player_count}",
            f"Balls: {ball_count}",
            f"Passes: {pass_count}",
            f"Shots: {shot_count}",
            f"Pick&Roll: {pick_roll_count}"
        ]
        
        # 计算信息面板位置
        max_text_width = 0
        total_text_height = 0
        line_heights = []
        
        for line in info_lines:
            text_size = cv2.getTextSize(line, self.font, self.font_scale, self.font_thickness)[0]
            max_text_width = max(max_text_width, text_size[0])
            line_heights.append(text_size[1])
            total_text_height += text_size[1] + 5
        
        # 信息面板位置（右下角）
        panel_x = width - max_text_width - 20
        panel_y = height - total_text_height - 20
        
        # 绘制信息面板背景
        cv2.rectangle(result_frame,
                     (panel_x - 10, panel_y - 10),
                     (width - 10, height - 10),
                     (0, 0, 0, 180), -1)  # 半透明黑色背景
        
        # 绘制信息文本
        current_y = panel_y
        for i, line in enumerate(info_lines):
            text_size = cv2.getTextSize(line, self.font, self.font_scale, self.font_thickness)[0]
            cv2.putText(result_frame, line, (panel_x, current_y + text_size[1]),
                       self.font, self.font_scale, self.colors['text'], self.font_thickness)
            current_y += text_size[1] + 5
        
        return result_frame
    
    def _adjust_color_alpha(self, color: Tuple[int, int, int], alpha: float) -> Tuple[int, int, int]:
        """
        调整颜色透明度
        
        Args:
            color: 原始颜色 (B, G, R)
            alpha: 透明度 (0-1)
            
        Returns:
            调整后的颜色
        """
        # 简单的透明度调整（实际应该使用混合）
        return tuple(int(c * alpha) for c in color)
    
    def write_frame(self, frame: np.ndarray):
        """
        写入一帧到视频
        
        Args:
            frame: 要写入的帧
        """
        if self.video_writer is not None:
            self.video_writer.write(frame)
    
    def save_video(self) -> Optional[str]:
        """
        保存视频并释放资源
        
        Returns:
            视频文件路径或None
        """
        if self.video_writer is not None:
            self.video_writer.release()
            self.video_writer = None
            print(f"视频已保存: {self.output_video_path}")
            return self.output_video_path
        
        return None
    
    def save_frame(self, frame: np.ndarray, frame_idx: int, prefix: str = "frame") -> str:
        """
        保存单帧图像
        
        Args:
            frame: 要保存的图像
            frame_idx: 帧索引
            prefix: 文件名前缀
            
        Returns:
            保存的文件路径
        """
        filename = f"{prefix}_{frame_idx:06d}.jpg"
        filepath = os.path.join(self.output_dir, filename)
        cv2.imwrite(filepath, frame)
        return filepath
    
    def create_summary_image(self, 
                           video_info: Dict[str, Any],
                           player_trajectories: Dict[int, List[Tuple[float, float, int]]],
                           actions: List[Dict],
                           tactics: List[Dict]) -> str:
        """
        创建分析总结图像
        
        Args:
            video_info: 视频信息
            player_trajectories: 球员轨迹
            actions: 动作列表
            tactics: 战术列表
            
        Returns:
            总结图像文件路径
        """
        # 创建空白图像
        width = 800
        height = 600
        summary_image = np.ones((height, width, 3), dtype=np.uint8) * 255  # 白色背景
        
        # 绘制标题
        title = "篮球视频分析总结"
        title_size = cv2.getTextSize(title, self.font, 1.0, 3)[0]
        title_x = (width - title_size[0]) // 2
        cv2.putText(summary_image, title, (title_x, 50),
                   self.font, 1.0, (0, 0, 0), 3)
        
        # 绘制视频信息
        y_offset = 100
        info_lines = [
            f"视频时长: {video_info.get('duration', 0):.1f}秒",
            f"帧率: {video_info.get('fps', 0):.1f} FPS",
            f"分辨率: {video_info.get('resolution', 'N/A')}",
            f"总帧数: {video_info.get('frame_count', 0)}"
        ]
        
        for line in info_lines:
            cv2.putText(summary_image, line, (50, y_offset),
                       self.font, 0.7, (0, 0, 0), 2)
            y_offset += 40
        
        # 绘制统计信息
        y_offset += 20
        
        # 统计球员数量
        player_count = len(player_trajectories)
        
        # 统计动作数量
        pass_count = len([a for a in actions if a['type'] == 'pass'])
        shot_count = len([a for a in actions if a['type'] == 'shot'])
        pick_roll_count = len([t for t in tactics if t['type'] == 'pick_and_roll'])
        
        stats_lines = [
            f"检测到球员: {player_count}名",
            f"传球次数: {pass_count}次",
            f"投篮次数: {shot_count}次",
            f"挡拆次数: {pick_roll_count}次"
        ]
        
        for line in stats_lines:
            cv2.putText(summary_image, line, (50, y_offset),
                       self.font, 0.7, (0, 0, 0), 2)
            y_offset += 40
        
        # 绘制动作时间线（简化版）
        y_offset += 20
        cv2.putText(summary_image, "动作时间线:", (50, y_offset),
                   self.font, 0.7, (0, 0, 0), 2)
        y_offset += 30
        
        # 绘制时间线
        timeline_y = y_offset + 20
        cv2.line(summary_image, (100, timeline_y), (700, timeline_y), (0, 0, 0), 2)
        
        # 如果有视频时长，计算时间比例
        duration = video_info.get('duration', 60)  # 默认60秒
        time_scale = 600.0 / duration  # 600像素对应整个视频时长
        
        # 绘制动作标记
        for action in actions:
            action_time = action.get('frame', 0) / video_info.get('fps', 30)  # 转换为秒
            x_pos = 100 + int(action_time * time_scale)
            
            if action['type'] == 'pass':
                color = self.colors['pass']
                marker = 'P'
            elif action['type'] == 'shot':
                color = self.colors['shot']
                marker = 'S'
            else:
                continue
            
            cv2.circle(summary_image, (x_pos, timeline_y), 5, color, -1)
            cv2.putText(summary_image, marker, (x_pos - 5, timeline_y - 10),
                       self.font, 0.5, color, 1)
        
        # 保存总结图像
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_filename = f"analysis_summary_{timestamp}.jpg"
        summary_path = os.path.join(self.output_dir, summary_filename)
        cv2.imwrite(summary_path, summary_image)
        
        print(f"分析总结图像已保存: {summary_path}")
        return summary_path
    
    def cleanup(self):
        """清理资源"""
        if self.video_writer is not None:
            self.video_writer.release()
            self.video_writer = None
