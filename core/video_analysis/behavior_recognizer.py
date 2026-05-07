"""
行为识别模块
基于规则实现篮球动作识别：传球、投篮、运球、篮板等
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from dataclasses import dataclass
from .detector import Detection
from .tracker import Track, ByteTrackTracker

logger = logging.getLogger(__name__)


@dataclass
class BasketballAction:
    """篮球动作数据类"""
    action_type: str  # 'pass', 'shoot', 'dribble', 'rebound', 'steal', 'block'
    start_frame: int
    end_frame: int
    confidence: float
    participants: List[int]  # 参与的轨迹ID
    ball_track_id: Optional[int] = None
    shooter_id: Optional[int] = None  # 投篮者ID
    passer_id: Optional[int] = None   # 传球者ID
    receiver_id: Optional[int] = None # 接球者ID
    position: Optional[Tuple[float, float]] = None  # 动作发生位置

    @property
    def duration_frames(self) -> int:
        """兼容直接以属性方式读取动作持续帧数。"""
        return self.end_frame - self.start_frame + 1
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'action_type': self.action_type,
            'start_frame': self.start_frame,
            'end_frame': self.end_frame,
            'confidence': self.confidence,
            'participants': self.participants,
            'ball_track_id': self.ball_track_id,
            'shooter_id': self.shooter_id,
            'passer_id': self.passer_id,
            'receiver_id': self.receiver_id,
            'position': self.position,
            'duration_frames': self.duration_frames
        }


class BehaviorRecognizer:
    """行为识别器类"""
    
    def __init__(self, court_width: int = 640, court_height: int = 480):
        """
        初始化行为识别器
        
        Args:
            court_width: 球场宽度（像素）
            court_height: 球场高度（像素）
        """
        self.court_width = court_width
        self.court_height = court_height
        
        # 动作识别阈值
        self.pass_distance_threshold = 100  # 像素
        self.pass_speed_threshold = 200     # 像素/秒
        self.shoot_speed_threshold = 300    # 像素/秒
        self.shoot_angle_threshold = 30     # 度（相对于垂直方向）
        self.dribble_distance_threshold = 50  # 像素
        self.rebound_distance_threshold = 100 # 像素
        
        # 篮筐位置（默认上下半场各一个）
        self.hoop_positions = self._build_hoop_positions(court_width, court_height)
        self.hoop_position = self.hoop_positions[0]
        
        # 存储识别的动作
        self.actions: List[BasketballAction] = []
        self.possession_summary: Dict = {
            "handlers": [],
            "primary_handler": {},
            "handler_changes": 0,
            "supports_passing": False,
            "supports_dribbling": False,
            "supports_shooting": False,
        }

    def set_court_dimensions(self, court_width: int, court_height: int):
        """根据真实视频尺寸更新场地与篮筐参考位置。"""
        self.court_width = court_width
        self.court_height = court_height
        self.hoop_positions = self._build_hoop_positions(court_width, court_height)
        self.hoop_position = self.hoop_positions[0]

    def _build_hoop_positions(self, court_width: int, court_height: int) -> List[Tuple[float, float]]:
        """构建上下两个半场的篮筐参考位置。"""
        rim_margin = max(50, int(court_height * 0.08))
        center_x = court_width / 2
        return [
            (center_x, rim_margin),
            (center_x, max(rim_margin, court_height - rim_margin)),
        ]
    
    def analyze_tracks(self, tracker: ByteTrackTracker, fps: float = 30.0) -> List[BasketballAction]:
        """
        分析轨迹数据，识别篮球动作
        
        Args:
            tracker: 跟踪器对象
            fps: 视频帧率
            
        Returns:
            List[BasketballAction]: 识别的动作列表
        """
        self.actions.clear()
        self.possession_summary = {
            "handlers": [],
            "primary_handler": {},
            "handler_changes": 0,
            "supports_passing": False,
            "supports_dribbling": False,
            "supports_shooting": False,
        }
        
        # 获取球员和篮球轨迹
        player_tracks = tracker.get_player_tracks(include_inactive=True)
        ball_tracks = tracker.get_ball_tracks(include_inactive=True)
        
        if not ball_tracks:
            logger.warning("未检测到篮球轨迹")
            return []
        
        possession_segments = self._build_possession_segments(player_tracks, ball_tracks)
        self.possession_summary = self._build_possession_summary(possession_segments)
        
        # 识别各种动作
        self._detect_passes(player_tracks, ball_tracks, fps)
        self._detect_shots(player_tracks, ball_tracks, fps)
        self._detect_dribbles(player_tracks, ball_tracks, fps)
        self._detect_rebounds(player_tracks, ball_tracks, fps)

        if not self.actions:
            inferred_actions = self._infer_sparse_actions(player_tracks, ball_tracks, fps)
            if inferred_actions:
                self.actions.extend(inferred_actions)
                logger.info(f"稀疏轨迹兜底推断出 {len(inferred_actions)} 个篮球动作")
        
        # 按开始帧排序
        self._append_possession_based_actions(possession_segments)
        self.actions.sort(key=lambda a: a.start_frame)
        
        logger.info(f"识别到 {len(self.actions)} 个篮球动作")
        return self.actions
    
    def _detect_passes(self, player_tracks: List[Track], ball_tracks: List[Track], fps: float):
        """检测传球动作"""
        for ball_track in ball_tracks:
            ball_positions = ball_track.get_trajectory()
            ball_frames = ball_track.get_frames()
            
            if len(ball_positions) < 2:
                continue
            
            # 计算篮球速度
            ball_speeds = self._calculate_speeds(ball_positions, ball_frames, fps)
            
            # 寻找高速移动段（可能是传球）
            for i in range(len(ball_speeds)):
                if ball_speeds[i] > self.pass_speed_threshold:
                    start_idx = max(0, i - 2)
                    end_idx = min(len(ball_speeds) - 1, i + 2)
                    
                    # 检查这段移动是否从一个球员到另一个球员
                    passer = self._find_nearest_player(player_tracks, ball_positions[start_idx], ball_frames[start_idx])
                    receiver = self._find_nearest_player(player_tracks, ball_positions[end_idx], ball_frames[end_idx])
                    
                    if passer and receiver and passer.track_id != receiver.track_id:
                        # 计算传球距离
                        pass_distance = np.sqrt(
                            (ball_positions[end_idx][0] - ball_positions[start_idx][0])**2 +
                            (ball_positions[end_idx][1] - ball_positions[start_idx][1])**2
                        )
                        
                        if pass_distance > self.pass_distance_threshold:
                            # 创建传球动作
                            action = BasketballAction(
                                action_type='pass',
                                start_frame=ball_frames[start_idx],
                                end_frame=ball_frames[end_idx],
                                confidence=min(1.0, ball_speeds[i] / 500),  # 速度越快置信度越高
                                participants=[passer.track_id, receiver.track_id],
                                ball_track_id=ball_track.track_id,
                                passer_id=passer.track_id,
                                receiver_id=receiver.track_id,
                                position=ball_positions[start_idx]
                            )
                            
                            self.actions.append(action)
                            logger.info(f"检测到传球: {passer.track_id} -> {receiver.track_id}, "
                                       f"帧 {ball_frames[start_idx]}-{ball_frames[end_idx]}")
    
    def _detect_shots(self, player_tracks: List[Track], ball_tracks: List[Track], fps: float):
        """检测投篮动作"""
        for ball_track in ball_tracks:
            ball_positions = ball_track.get_trajectory()
            ball_frames = ball_track.get_frames()
            
            if len(ball_positions) < 2:
                continue
            
            # 计算篮球速度
            ball_speeds = self._calculate_speeds(ball_positions, ball_frames, fps)
            
            # 寻找向篮筐的高速移动
            for i in range(len(ball_speeds)):
                if ball_speeds[i] > self.shoot_speed_threshold:
                    # 检查移动方向是否指向篮筐
                    if i < len(ball_positions) - 1:
                        start_pos = ball_positions[i]
                        end_pos = ball_positions[i + 1]
                        
                        # 计算移动方向
                        dx = end_pos[0] - start_pos[0]
                        dy = end_pos[1] - start_pos[1]
                        
                        target_hoop = self._get_nearest_hoop(start_pos)
                        # 计算到篮筐的方向
                        to_hoop_dx = target_hoop[0] - start_pos[0]
                        to_hoop_dy = target_hoop[1] - start_pos[1]
                        
                        # 计算角度差
                        move_angle = np.degrees(np.arctan2(dy, dx)) % 360
                        hoop_angle = np.degrees(np.arctan2(to_hoop_dy, to_hoop_dx)) % 360
                        angle_diff = abs(move_angle - hoop_angle) % 360
                        angle_diff = min(angle_diff, 360 - angle_diff)
                        
                        if angle_diff < self.shoot_angle_threshold:
                            # 寻找最近的球员（投篮者）
                            shooter = self._find_nearest_player(player_tracks, start_pos, ball_frames[i])
                            
                            if shooter:
                                # 创建投篮动作
                                action = BasketballAction(
                                    action_type='shoot',
                                    start_frame=ball_frames[i],
                                    end_frame=ball_frames[min(i + 5, len(ball_frames) - 1)],
                                    confidence=min(1.0, ball_speeds[i] / 400),
                                    participants=[shooter.track_id],
                                    ball_track_id=ball_track.track_id,
                                    shooter_id=shooter.track_id,
                                    position=start_pos
                                )
                                
                                self.actions.append(action)
                                logger.info(f"检测到投篮: 球员 {shooter.track_id}, "
                                           f"帧 {ball_frames[i]}")
    
    def _detect_dribbles(self, player_tracks: List[Track], ball_tracks: List[Track], fps: float):
        """检测运球动作"""
        for player_track in player_tracks:
            player_positions = player_track.get_trajectory()
            player_frames = player_track.get_frames()
            
            if len(player_positions) < 10:  # 需要足够长的轨迹
                continue
            
            # 寻找篮球始终靠近球员的时段
            for ball_track in ball_tracks:
                ball_positions = ball_track.get_trajectory()
                ball_frames = ball_track.get_frames()
                
                dribble_start = None
                dribble_frames = []
                
                for i, player_frame in enumerate(player_frames):
                    # 找到对应帧的篮球位置
                    ball_idx = self._find_nearest_frame_index(ball_frames, player_frame)
                    if ball_idx is None:
                        continue
                    
                    # 计算球员和篮球的距离
                    distance = np.sqrt(
                        (player_positions[i][0] - ball_positions[ball_idx][0])**2 +
                        (player_positions[i][1] - ball_positions[ball_idx][1])**2
                    )
                    
                    if distance < self.dribble_distance_threshold:
                        if dribble_start is None:
                            dribble_start = player_frame
                        dribble_frames.append(player_frame)
                    else:
                        # 运球结束
                        if dribble_start is not None and len(dribble_frames) >= 5:  # 至少5帧
                            # 创建运球动作
                            action = BasketballAction(
                                action_type='dribble',
                                start_frame=dribble_start,
                                end_frame=dribble_frames[-1],
                                confidence=min(1.0, len(dribble_frames) / 30),  # 越长置信度越高
                                participants=[player_track.track_id],
                                ball_track_id=ball_track.track_id,
                                position=player_positions[i]
                            )
                            
                            self.actions.append(action)
                            logger.info(f"检测到运球: 球员 {player_track.track_id}, "
                                       f"帧 {dribble_start}-{dribble_frames[-1]}")
                        
                        dribble_start = None
                        dribble_frames = []
    
    def _detect_rebounds(self, player_tracks: List[Track], ball_tracks: List[Track], fps: float):
        """检测篮板动作"""
        for ball_track in ball_tracks:
            ball_positions = ball_track.get_trajectory()
            ball_frames = ball_track.get_frames()
            
            if len(ball_positions) < 3:
                continue
            
            # 寻找篮球在篮筐附近改变方向的时刻
            for i in range(1, len(ball_positions) - 1):
                # 检查是否在篮筐附近
                distance_to_hoop = np.sqrt(
                    (ball_positions[i][0] - self._get_nearest_hoop(ball_positions[i])[0])**2 +
                    (ball_positions[i][1] - self._get_nearest_hoop(ball_positions[i])[1])**2
                )
                
                if distance_to_hoop < self.rebound_distance_threshold:
                    # 检查速度方向变化
                    prev_dx = ball_positions[i][0] - ball_positions[i-1][0]
                    prev_dy = ball_positions[i][1] - ball_positions[i-1][1]
                    next_dx = ball_positions[i+1][0] - ball_positions[i][0]
                    next_dy = ball_positions[i+1][1] - ball_positions[i][1]
                    
                    # 计算方向变化角度
                    prev_angle = np.degrees(np.arctan2(prev_dy, prev_dx)) % 360
                    next_angle = np.degrees(np.arctan2(next_dy, next_dx)) % 360
                    angle_diff = abs(prev_angle - next_angle) % 360
                    angle_diff = min(angle_diff, 360 - angle_diff)
                    
                    # 如果方向变化很大（>90度），可能是篮板
                    if angle_diff > 90:
                        # 寻找最近的球员（抢篮板者）
                        rebounder = self._find_nearest_player(player_tracks, ball_positions[i+1], ball_frames[i+1])
                        
                        if rebounder:
                            # 创建篮板动作
                            action = BasketballAction(
                                action_type='rebound',
                                start_frame=ball_frames[i-1],
                                end_frame=ball_frames[i+1],
                                confidence=min(1.0, angle_diff / 180),
                                participants=[rebounder.track_id],
                                ball_track_id=ball_track.track_id,
                                position=ball_positions[i]
                            )
                            
                            self.actions.append(action)
                            logger.info(f"检测到篮板: 球员 {rebounder.track_id}, "
                                       f"帧 {ball_frames[i]}")

    def _infer_sparse_actions(
        self,
        player_tracks: List[Track],
        ball_tracks: List[Track],
        fps: float,
    ) -> List[BasketballAction]:
        """当标准识别为空时，基于稀疏轨迹做保守动作推断。"""
        inferred_actions: List[BasketballAction] = []

        for ball_track in ball_tracks:
            ball_positions = ball_track.get_trajectory()
            ball_frames = ball_track.get_frames()
            if len(ball_positions) < 2 or len(ball_frames) < 2:
                continue

            possessions = []
            for frame, position in zip(ball_frames, ball_positions):
                owner = self._find_nearest_player(
                    player_tracks,
                    position,
                    frame,
                    max_distance=320,
                )
                if owner is None:
                    continue

                if possessions and possessions[-1]["player_id"] == owner.track_id:
                    possessions[-1]["end_frame"] = frame
                    possessions[-1]["observation_count"] += 1
                    possessions[-1]["last_position"] = position
                    continue

                possessions.append(
                    {
                        "player_id": owner.track_id,
                        "track_id": ball_track.track_id,
                        "start_frame": frame,
                        "end_frame": frame,
                        "start_position": position,
                        "last_position": position,
                        "observation_count": 1,
                    }
                )

            for possession in possessions:
                if possession["observation_count"] >= 2:
                    inferred_actions.append(
                        BasketballAction(
                            action_type='dribble',
                            start_frame=possession["start_frame"],
                            end_frame=possession["end_frame"],
                            confidence=0.35,
                            participants=[possession["player_id"]],
                            ball_track_id=possession["track_id"],
                            position=possession["start_position"],
                        )
                    )

            for index in range(1, len(possessions)):
                previous = possessions[index - 1]
                current = possessions[index]
                if previous["player_id"] == current["player_id"]:
                    continue

                travel_distance = np.sqrt(
                    (current["start_position"][0] - previous["last_position"][0]) ** 2 +
                    (current["start_position"][1] - previous["last_position"][1]) ** 2
                )
                if travel_distance < self.pass_distance_threshold * 0.5:
                    continue

                inferred_actions.append(
                    BasketballAction(
                        action_type='pass',
                        start_frame=previous["end_frame"],
                        end_frame=current["start_frame"],
                        confidence=0.4,
                        participants=[previous["player_id"], current["player_id"]],
                        ball_track_id=previous["track_id"],
                        passer_id=previous["player_id"],
                        receiver_id=current["player_id"],
                        position=previous["last_position"],
                    )
                )

            shot_candidate = possessions[-1] if possessions else None
            if shot_candidate and len(ball_positions) >= 2:
                final_position = ball_positions[-1]
                distance_to_hoop = np.sqrt(
                    (final_position[0] - self._get_nearest_hoop(final_position)[0]) ** 2 +
                    (final_position[1] - self._get_nearest_hoop(final_position)[1]) ** 2
                )
                if distance_to_hoop < self._get_sparse_shoot_distance_threshold():
                    inferred_actions.append(
                        BasketballAction(
                            action_type='shoot',
                            start_frame=shot_candidate["start_frame"],
                            end_frame=ball_frames[-1],
                            confidence=0.32,
                            participants=[shot_candidate["player_id"]],
                            ball_track_id=shot_candidate["track_id"],
                            shooter_id=shot_candidate["player_id"],
                            position=shot_candidate["last_position"],
                        )
                    )

        fragmented_observations = self._collect_fragmented_ball_observations(ball_tracks)
        if len(fragmented_observations) < 2:
            return self._infer_fragmented_dribbles(player_tracks, fragmented_observations, inferred_actions)

        possessions = []
        for observation in fragmented_observations:
            owner = self._find_nearest_player(
                player_tracks,
                observation["position"],
                observation["frame"],
                max_distance=320,
            )
            if owner is None:
                continue

            possessions.append(
                {
                    "player_id": owner.track_id,
                    "track_id": observation["track_id"],
                    "frame": observation["frame"],
                    "position": observation["position"],
                }
            )

        for index in range(1, len(possessions)):
            previous = possessions[index - 1]
            current = possessions[index]

            if current["frame"] <= previous["frame"]:
                continue

            if previous["player_id"] != current["player_id"]:
                travel_distance = np.sqrt(
                    (current["position"][0] - previous["position"][0]) ** 2 +
                    (current["position"][1] - previous["position"][1]) ** 2
                )
                if travel_distance >= self.pass_distance_threshold * 0.35:
                    inferred_actions.append(
                        BasketballAction(
                            action_type='pass',
                            start_frame=previous["frame"],
                            end_frame=current["frame"],
                            confidence=0.28,
                            participants=[previous["player_id"], current["player_id"]],
                            ball_track_id=previous["track_id"],
                            passer_id=previous["player_id"],
                            receiver_id=current["player_id"],
                            position=previous["position"],
                        )
                    )

                previous_distance_to_hoop = self._get_distance_to_nearest_hoop(previous["position"])
                current_distance_to_hoop = self._get_distance_to_nearest_hoop(current["position"])
                passer_track = self._find_track_by_id(player_tracks, previous["player_id"])
                passer_position = (
                    passer_track.get_position_at_frame(previous["frame"])
                    if passer_track is not None
                    else None
                )
                passer_distance_to_hoop = (
                    self._get_distance_to_nearest_hoop(passer_position)
                    if passer_position is not None
                    else previous_distance_to_hoop
                )
                receiver_track = self._find_track_by_id(player_tracks, current["player_id"])
                receiver_position = (
                    receiver_track.get_position_at_frame(current["frame"])
                    if receiver_track is not None
                    else None
                )
                receiver_distance_to_hoop = (
                    self._get_distance_to_nearest_hoop(receiver_position)
                    if receiver_position is not None
                    else current_distance_to_hoop
                )

                moved_toward_hoop = (
                    previous_distance_to_hoop - current_distance_to_hoop
                    >= max(self.pass_distance_threshold, self.court_height * 0.18)
                )
                receiver_has_better_shot_window = (
                    receiver_distance_to_hoop
                    <= max(current_distance_to_hoop + 100, passer_distance_to_hoop * 0.8)
                )

                if moved_toward_hoop and receiver_has_better_shot_window:
                    inferred_actions.append(
                        BasketballAction(
                            action_type='shoot',
                            start_frame=current["frame"],
                            end_frame=current["frame"],
                            confidence=0.22,
                            participants=[current["player_id"]],
                            ball_track_id=current["track_id"],
                            shooter_id=current["player_id"],
                            position=current["position"],
                        )
                    )

            distance_to_hoop = self._get_distance_to_nearest_hoop(current["position"])
            receiver_track = self._find_track_by_id(player_tracks, current["player_id"])
            receiver_position = (
                receiver_track.get_position_at_frame(current["frame"])
                if receiver_track is not None
                else None
            )
            receiver_distance_to_hoop = (
                self._get_distance_to_nearest_hoop(receiver_position)
                if receiver_position is not None
                else float("inf")
            )
            if (
                distance_to_hoop < self._get_sparse_shoot_distance_threshold()
                or receiver_distance_to_hoop < self._get_sparse_shoot_distance_threshold() * 1.1
            ):
                inferred_actions.append(
                    BasketballAction(
                        action_type='shoot',
                        start_frame=previous["frame"],
                        end_frame=current["frame"],
                        confidence=0.24,
                        participants=[previous["player_id"]],
                        ball_track_id=current["track_id"],
                        shooter_id=previous["player_id"],
                        position=previous["position"],
                    )
                )
                break

        return self._infer_fragmented_dribbles(player_tracks, fragmented_observations, inferred_actions)

    def _collect_fragmented_ball_observations(self, ball_tracks: List[Track]) -> List[Dict]:
        """将多个单点/短片段篮球轨迹整理成按时间排序的弱观测序列。"""
        observations: List[Dict] = []

        for ball_track in ball_tracks:
            for frame, position in zip(ball_track.get_frames(), ball_track.get_trajectory()):
                observations.append(
                    {
                        "track_id": ball_track.track_id,
                        "frame": frame,
                        "position": position,
                    }
                )

        observations.sort(key=lambda item: item["frame"])
        return observations

    def _infer_fragmented_dribbles(
        self,
        player_tracks: List[Track],
        fragmented_observations: List[Dict],
        inferred_actions: List[BasketballAction],
    ) -> List[BasketballAction]:
        """在碎片化球观测下，为持球推进补充保守的运球候选。"""
        existing_dribble_players = {
            action.participants[0]
            for action in inferred_actions
            if action.action_type == "dribble" and action.participants
        }

        for observation in fragmented_observations:
            owner = self._find_nearest_player(
                player_tracks,
                observation["position"],
                observation["frame"],
                max_distance=max(320, self.dribble_distance_threshold * 6),
            )
            if owner is None or owner.track_id in existing_dribble_players:
                continue

            movement_stats = self._estimate_track_movement_around_frame(
                owner,
                observation["frame"],
                window=180,
            )
            if movement_stats["sample_count"] < 2:
                continue
            if movement_stats["distance"] < max(self.dribble_distance_threshold, 30):
                continue

            inferred_actions.append(
                BasketballAction(
                    action_type='dribble',
                    start_frame=movement_stats["start_frame"],
                    end_frame=movement_stats["end_frame"],
                    confidence=0.18,
                    participants=[owner.track_id],
                    ball_track_id=observation["track_id"],
                    position=observation["position"],
                )
            )
            existing_dribble_players.add(owner.track_id)

        return inferred_actions

    def _estimate_track_movement_around_frame(
        self,
        track: Track,
        frame: int,
        window: int = 120,
    ) -> Dict[str, float]:
        """估算球员在指定时间窗内的移动情况。"""
        detections = [
            detection
            for detection in track.detections
            if abs(detection.frame_index - frame) <= window
        ]
        detections.sort(key=lambda detection: detection.frame_index)
        if len(detections) < 2:
            return {
                "distance": 0.0,
                "sample_count": len(detections),
                "start_frame": frame,
                "end_frame": frame,
            }

        total_distance = 0.0
        for index in range(1, len(detections)):
            previous = detections[index - 1].get_center()
            current = detections[index].get_center()
            total_distance += float(
                np.sqrt((current[0] - previous[0]) ** 2 + (current[1] - previous[1]) ** 2)
            )

        return {
            "distance": total_distance,
            "sample_count": len(detections),
            "start_frame": detections[0].frame_index,
            "end_frame": detections[-1].frame_index,
        }

    def _find_track_by_id(self, tracks: List[Track], track_id: int) -> Optional[Track]:
        """按轨迹 ID 查找轨迹。"""
        for track in tracks:
            if track.track_id == track_id:
                return track
        return None

    def _get_nearest_hoop(self, position: Tuple[float, float]) -> Tuple[float, float]:
        """获取距离当前位置最近的篮筐。"""
        return min(
            self.hoop_positions,
            key=lambda hoop: np.sqrt((position[0] - hoop[0]) ** 2 + (position[1] - hoop[1]) ** 2),
        )

    def _get_distance_to_nearest_hoop(self, position: Tuple[float, float]) -> float:
        """计算到最近篮筐的距离。"""
        nearest_hoop = self._get_nearest_hoop(position)
        return float(
            np.sqrt(
                (position[0] - nearest_hoop[0]) ** 2 +
                (position[1] - nearest_hoop[1]) ** 2
            )
        )

    def _get_sparse_shoot_distance_threshold(self) -> float:
        """稀疏轨迹下使用更宽松的投篮候选距离阈值。"""
        return max(self.rebound_distance_threshold * 1.35, self.court_height * 0.22)

    def _build_possession_segments(
        self,
        player_tracks: List[Track],
        ball_tracks: List[Track],
    ) -> List[Dict]:
        segments: List[Dict] = []
        max_distance = max(self.dribble_distance_threshold * 1.7, self.court_width * 0.08)

        for ball_track in ball_tracks:
            for detection in ball_track.detections:
                owner = self._find_nearest_player(
                    player_tracks,
                    detection.get_center(),
                    detection.frame_index,
                    max_distance=max_distance,
                )
                if owner is None:
                    continue

                confidence = self._estimate_handler_confidence(owner, detection)
                if confidence < 0.2:
                    continue

                if (
                    segments
                    and segments[-1]["player_id"] == owner.track_id
                    and detection.frame_index - segments[-1]["end_frame"] <= 6
                ):
                    segments[-1]["end_frame"] = detection.frame_index
                    segments[-1]["frames"].append(detection.frame_index)
                    segments[-1]["confidences"].append(confidence)
                    segments[-1]["ball_sources"].append(detection.source)
                    segments[-1]["end_position"] = detection.get_center()
                    continue

                segments.append(
                    {
                        "player_id": owner.track_id,
                        "ball_track_id": ball_track.track_id,
                        "start_frame": detection.frame_index,
                        "end_frame": detection.frame_index,
                        "start_position": detection.get_center(),
                        "end_position": detection.get_center(),
                        "frames": [detection.frame_index],
                        "confidences": [confidence],
                        "ball_sources": [detection.source],
                    }
                )

        return segments

    def _estimate_handler_confidence(self, player_track: Track, ball_detection: Detection) -> float:
        player_detection = self._get_track_detection_near_frame(player_track, ball_detection.frame_index)
        if player_detection is None:
            return 0.0

        x1, y1, x2, y2 = player_detection.bbox
        center_x = (x1 + x2) / 2
        upper_body_y = y1 + (y2 - y1) * 0.35
        ball_center = ball_detection.get_center()
        center_distance = np.linalg.norm(np.array(ball_center) - np.array((center_x, upper_body_y)))
        normalized_distance = min(1.0, center_distance / max((x2 - x1) * 0.95, 1))
        source_bonus = 0.12 if ball_detection.source == "model" else 0.0
        confidence = 0.55 - normalized_distance * 0.3 + source_bonus + min(ball_detection.confidence, 0.7) * 0.25
        return max(0.0, min(round(confidence, 4), 0.95))

    def _get_track_detection_near_frame(self, track: Track, frame_index: int) -> Optional[Detection]:
        best_detection = None
        best_gap = None
        for detection in track.detections:
            gap = abs(detection.frame_index - frame_index)
            if best_gap is None or gap < best_gap:
                best_gap = gap
                best_detection = detection
        return best_detection

    def _build_possession_summary(self, possession_segments: List[Dict]) -> Dict:
        if not possession_segments:
            return {
                "handlers": [],
                "primary_handler": {},
                "handler_changes": 0,
                "supports_passing": False,
                "supports_dribbling": False,
                "supports_shooting": False,
            }

        handlers = []
        duration_by_player: Dict[int, int] = {}
        for segment in possession_segments:
            avg_confidence = round(sum(segment["confidences"]) / max(len(segment["confidences"]), 1), 4)
            duration = segment["end_frame"] - segment["start_frame"] + 1
            duration_by_player[segment["player_id"]] = duration_by_player.get(segment["player_id"], 0) + duration
            handlers.append(
                {
                    "player_id": segment["player_id"],
                    "start_frame": segment["start_frame"],
                    "end_frame": segment["end_frame"],
                    "confidence": avg_confidence,
                    "source": "model+rule" if len(set(segment["ball_sources"])) > 1 else segment["ball_sources"][0],
                }
            )

        primary_player_id = max(duration_by_player, key=duration_by_player.get)
        primary_segment = next((item for item in handlers if item["player_id"] == primary_player_id), {})

        handler_changes = 0
        previous_player = None
        for segment in possession_segments:
            if previous_player is not None and previous_player != segment["player_id"]:
                handler_changes += 1
            previous_player = segment["player_id"]

        supports_dribbling = any(
            len(segment["frames"]) >= 2 and (segment["end_frame"] - segment["start_frame"] >= 3)
            for segment in possession_segments
        )
        supports_passing = handler_changes > 0
        supports_shooting = any(
            self._get_distance_to_nearest_hoop(segment["end_position"]) < self._get_sparse_shoot_distance_threshold()
            for segment in possession_segments
        )

        return {
            "handlers": handlers,
            "primary_handler": primary_segment,
            "handler_changes": handler_changes,
            "supports_passing": supports_passing,
            "supports_dribbling": supports_dribbling,
            "supports_shooting": supports_shooting,
        }

    def _append_possession_based_actions(self, possession_segments: List[Dict]):
        if not possession_segments:
            return

        existing_pass = any(action.action_type == 'pass' for action in self.actions)
        existing_dribble = any(action.action_type == 'dribble' for action in self.actions)

        if not existing_dribble:
            for segment in possession_segments:
                avg_confidence = sum(segment["confidences"]) / max(len(segment["confidences"]), 1)
                if len(segment["frames"]) < 2 or avg_confidence < 0.24:
                    continue
                self.actions.append(
                    BasketballAction(
                        action_type='dribble',
                        start_frame=segment["start_frame"],
                        end_frame=segment["end_frame"],
                        confidence=min(0.45, round(avg_confidence, 4)),
                        participants=[segment["player_id"]],
                        ball_track_id=segment["ball_track_id"],
                        position=segment["start_position"],
                    )
                )

        if not existing_pass:
            for index in range(1, len(possession_segments)):
                previous = possession_segments[index - 1]
                current = possession_segments[index]
                if previous["player_id"] == current["player_id"]:
                    continue

                avg_confidence = (
                    sum(previous["confidences"]) / max(len(previous["confidences"]), 1)
                    + sum(current["confidences"]) / max(len(current["confidences"]), 1)
                ) / 2
                if avg_confidence < 0.24:
                    continue

                travel_distance = np.sqrt(
                    (current["start_position"][0] - previous["end_position"][0]) ** 2
                    + (current["start_position"][1] - previous["end_position"][1]) ** 2
                )
                if travel_distance < self.pass_distance_threshold * 0.3:
                    continue

                self.actions.append(
                    BasketballAction(
                        action_type='pass',
                        start_frame=previous["end_frame"],
                        end_frame=current["start_frame"],
                        confidence=min(0.42, round(avg_confidence, 4)),
                        participants=[previous["player_id"], current["player_id"]],
                        ball_track_id=previous["ball_track_id"],
                        passer_id=previous["player_id"],
                        receiver_id=current["player_id"],
                        position=previous["end_position"],
                    )
                )
    
    def _calculate_speeds(self, positions: List[Tuple[float, float]], 
                         frames: List[int], fps: float) -> List[float]:
        """计算速度序列"""
        if len(positions) < 2:
            return []
        
        speeds = []
        for i in range(1, len(positions)):
            dx = positions[i][0] - positions[i-1][0]
            dy = positions[i][1] - positions[i-1][1]
            distance = np.sqrt(dx**2 + dy**2)
            
            dt = (frames[i] - frames[i-1]) / fps if fps > 0 else 1.0
            speed = distance / dt if dt > 0 else 0.0
            speeds.append(speed)
        
        return speeds
    
    def _find_nearest_player(self, player_tracks: List[Track], 
                            position: Tuple[float, float], frame: int,
                            max_distance: float = 200) -> Optional[Track]:
        """寻找距离指定位置最近的球员"""
        if not player_tracks:
            return None
        
        nearest_track = None
        min_distance = float('inf')
        
        for track in player_tracks:
            track_position = track.get_position_at_frame(frame)
            if track_position:
                distance = np.sqrt(
                    (track_position[0] - position[0])**2 +
                    (track_position[1] - position[1])**2
                )
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_track = track
        
        return nearest_track if min_distance < max_distance else None
    
    def _find_nearest_frame_index(self, frames: List[int], target_frame: int) -> Optional[int]:
        """寻找最接近目标帧的索引"""
        if not frames:
            return None
        
        # 二分查找
        left, right = 0, len(frames) - 1
        while left <= right:
            mid = (left + right) // 2
            if frames[mid] == target_frame:
                return mid
            elif frames[mid] < target_frame:
                left = mid + 1
            else:
                right = mid - 1
        
        # 返回最接近的帧
        if left >= len(frames):
            return len(frames) - 1
        elif right < 0:
            return 0
        else:
            # 比较左右两个候选
            left_diff = abs(frames[left] - target_frame)
            right_diff = abs(frames[right] - target_frame)
            return left if left_diff < right_diff else right
    
    def get_action_statistics(self) -> Dict:
        """获取动作统计信息"""
        action_counts = {}
        for action in self.actions:
            action_type = action.action_type
            action_counts[action_type] = action_counts.get(action_type, 0) + 1
        
        return {
            'total_actions': len(self.actions),
            'action_counts': action_counts,
            'pass_count': action_counts.get('pass', 0),
            'shoot_count': action_counts.get('shoot', 0),
            'dribble_count': action_counts.get('dribble', 0),
            'rebound_count': action_counts.get('rebound', 0)
        }
    
    def get_actions_by_type(self, action_type: str) -> List[BasketballAction]:
        """按类型获取动作"""
        return [action for action in self.actions if action.action_type == action_type]
    
    def get_actions_in_range(self, start_frame: int, end_frame: int) -> List[BasketballAction]:
        """获取指定帧范围内的动作"""
        return [action for action in self.actions 
                if action.start_frame <= end_frame and action.end_frame >= start_frame]
    
    def clear_actions(self):
        """清空动作列表"""
        self.actions.clear()


    def get_possession_summary(self) -> Dict:
        """返回轻量持球摘要。"""
        return self.possession_summary or {
            "handlers": [],
            "primary_handler": {},
            "handler_changes": 0,
            "supports_passing": False,
            "supports_dribbling": False,
            "supports_shooting": False,
        }

if __name__ == "__main__":
    # 测试代码
    import logging
    
    # 设置日志
    logging.basicConfig(level=logging.INFO)
    
    print("=== 测试行为识别器 ===")
    
    # 创建测试轨迹
    from .tracker import Track, ByteTrackTracker
    from .detector import Detector
