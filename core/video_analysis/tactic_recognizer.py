"""
战术识别模块
识别篮球战术：挡拆、快攻、区域防守、人盯人等
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
import logging
from dataclasses import dataclass
from .tracker import Track, ByteTrackTracker
from .behavior_recognizer import BasketballAction

logger = logging.getLogger(__name__)


@dataclass
class BasketballTactic:
    """篮球战术数据类"""
    tactic_type: str  # 'pick_and_roll', 'fast_break', 'zone_defense', 'man_to_man', 'isolation'
    start_frame: int
    end_frame: int
    confidence: float
    participants: List[int]  # 参与的球员轨迹ID
    ball_track_id: Optional[int] = None
    description: Optional[str] = None
    key_positions: Optional[List[Tuple[float, float]]] = None
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'tactic_type': self.tactic_type,
            'start_frame': self.start_frame,
            'end_frame': self.end_frame,
            'confidence': self.confidence,
            'participants': self.participants,
            'ball_track_id': self.ball_track_id,
            'description': self.description,
            'key_positions': self.key_positions,
            'duration_frames': self.end_frame - self.start_frame + 1
        }


class TacticRecognizer:
    """战术识别器类"""
    
    def __init__(self, court_width: int = 640, court_height: int = 480):
        """
        初始化战术识别器
        
        Args:
            court_width: 球场宽度（像素）
            court_height: 球场高度（像素）
        """
        self.court_width = court_width
        self.court_height = court_height
        
        # 战术识别阈值
        self.pick_distance_threshold = 80  # 像素（挡拆距离）
        self.pick_duration_threshold = 15  # 帧（挡拆持续时间）
        self.fast_break_speed_threshold = 250  # 像素/秒（快攻速度）
        self.zone_defense_spread_threshold = 300  # 像素（区域防守分散度）
        
        # 球场区域划分
        self.court_regions = self._create_court_regions()
        
        # 存储识别的战术
        self.tactics: List[BasketballTactic] = []
    
    def analyze_tracks_and_actions(self, tracker: ByteTrackTracker, 
                                   actions: List[BasketballAction],
                                   fps: float = 30.0) -> List[BasketballTactic]:
        """
        分析轨迹和动作数据，识别篮球战术
        
        Args:
            tracker: 跟踪器对象
            actions: 行为动作列表
            fps: 视频帧率
            
        Returns:
            List[BasketballTactic]: 识别的战术列表
        """
        self.tactics.clear()
        
        # 获取球员轨迹
        player_tracks = tracker.get_player_tracks()
        
        if len(player_tracks) < 4:  # 至少需要4个球员才能识别战术
            logger.warning("球员数量不足，无法识别战术")
            return []
        
        # 识别各种战术
        self._detect_pick_and_roll(player_tracks, actions, fps)
        self._detect_fast_break(player_tracks, actions, fps)
        self._detect_zone_defense(player_tracks, fps)
        self._detect_man_to_man_defense(player_tracks, fps)
        self._detect_isolation(player_tracks, actions, fps)
        
        # 按开始帧排序
        self.tactics.sort(key=lambda t: t.start_frame)
        
        logger.info(f"识别到 {len(self.tactics)} 个篮球战术")
        return self.tactics
    
    def _detect_pick_and_roll(self, player_tracks: List[Track], 
                             actions: List[BasketballAction], fps: float):
        """检测挡拆战术"""
        # 寻找传球和运球动作
        pass_actions = [a for a in actions if a.action_type == 'pass']
        dribble_actions = [a for a in actions if a.action_type == 'dribble']
        
        for dribble in dribble_actions:
            dribbler_id = dribble.participants[0] if dribble.participants else None
            if not dribbler_id:
                continue
            
            # 找到运球者轨迹
            dribbler_track = next((t for t in player_tracks if t.track_id == dribbler_id), None)
            if not dribbler_track:
                continue
            
            # 寻找可能的挡拆者（靠近运球者的球员）
            for potential_screener in player_tracks:
                if potential_screener.track_id == dribbler_id:
                    continue
                
                # 检查在运球期间是否靠近运球者
                screen_frames = []
                screen_positions = []
                
                for frame in range(dribble.start_frame, dribble.end_frame + 1):
                    dribbler_pos = dribbler_track.get_position_at_frame(frame)
                    screener_pos = potential_screener.get_position_at_frame(frame)
                    
                    if dribbler_pos and screener_pos:
                        distance = np.sqrt(
                            (dribbler_pos[0] - screener_pos[0])**2 +
                            (dribbler_pos[1] - screener_pos[1])**2
                        )
                        
                        if distance < self.pick_distance_threshold:
                            screen_frames.append(frame)
                            screen_positions.append(screener_pos)
                
                # 检查是否形成有效的挡拆
                if len(screen_frames) >= self.pick_duration_threshold:
                    # 检查挡拆后是否有传球
                    post_screen_pass = None
                    for pass_action in pass_actions:
                        if (pass_action.start_frame >= screen_frames[-1] and 
                            pass_action.passer_id == dribbler_id):
                            post_screen_pass = pass_action
                            break
                    
                    # 创建挡拆战术
                    tactic = BasketballTactic(
                        tactic_type='pick_and_roll',
                        start_frame=screen_frames[0],
                        end_frame=screen_frames[-1],
                        confidence=min(1.0, len(screen_frames) / 30),
                        participants=[dribbler_id, potential_screener.track_id],
                        description=f"挡拆: 球员{dribbler_id}和球员{potential_screener.track_id}",
                        key_positions=screen_positions[:5]  # 取前5个关键位置
                    )
                    
                    self.tactics.append(tactic)
                    logger.info(f"检测到挡拆战术: 球员{dribbler_id}和球员{potential_screener.track_id}, "
                               f"帧 {screen_frames[0]}-{screen_frames[-1]}")
    
    def _detect_fast_break(self, player_tracks: List[Track], 
                          actions: List[BasketballAction], fps: float):
        """检测快攻战术"""
        # 寻找抢断或篮板后的快速推进
        steal_or_rebound_actions = [a for a in actions if a.action_type in ['steal', 'rebound']]
        
        for action in steal_or_rebound_actions:
            if not action.participants:
                continue
            
            rebounder_id = action.participants[0]
            rebounder_track = next((t for t in player_tracks if t.track_id == rebounder_id), None)
            if not rebounder_track:
                continue
            
            # 分析抢断/篮板后的球员移动速度
            fast_break_frames = []
            fast_break_players = [rebounder_id]
            
            # 检查抢断者/篮板者是否快速向前场移动
            start_frame = action.end_frame
            end_frame = min(start_frame + 60, max(t.end_frame for t in player_tracks))  # 最多2秒
            
            rebounder_speeds = []
            for frame in range(start_frame, end_frame + 1, 5):  # 每5帧采样
                rebounder_pos = rebounder_track.get_position_at_frame(frame)
                if rebounder_pos:
                    # 检查是否向前场移动（假设前场在y轴上半部分）
                    if rebounder_pos[1] < self.court_height * 0.4:  # 进入前场
                        fast_break_frames.append(frame)
            
            # 检查其他球员是否也快速向前场移动
            for player_track in player_tracks:
                if player_track.track_id == rebounder_id:
                    continue
                
                player_speeds = []
                for frame in range(start_frame, end_frame + 1, 5):
                    player_pos = player_track.get_position_at_frame(frame)
                    if player_pos and player_pos[1] < self.court_height * 0.4:
                        # 计算速度
                        prev_pos = player_track.get_position_at_frame(max(start_frame, frame - 5))
                        if prev_pos:
                            dx = player_pos[0] - prev_pos[0]
                            dy = player_pos[1] - prev_pos[1]
                            distance = np.sqrt(dx**2 + dy**2)
                            speed = distance / (5 / fps) if fps > 0 else 0
                            
                            if speed > self.fast_break_speed_threshold:
                                player_speeds.append(speed)
                
                if player_speeds and np.mean(player_speeds) > self.fast_break_speed_threshold * 0.8:
                    fast_break_players.append(player_track.track_id)
            
            # 如果有多名球员快速向前场移动，识别为快攻
            if len(fast_break_players) >= 2 and len(fast_break_frames) >= 10:
                tactic = BasketballTactic(
                    tactic_type='fast_break',
                    start_frame=start_frame,
                    end_frame=end_frame,
                    confidence=min(1.0, len(fast_break_players) / 5),
                    participants=fast_break_players,
                    description=f"快攻: {len(fast_break_players)}名球员参与",
                    key_positions=[rebounder_track.get_position_at_frame(start_frame)] if rebounder_track.get_position_at_frame(start_frame) else None
                )
                
                self.tactics.append(tactic)
                logger.info(f"检测到快攻战术: {len(fast_break_players)}名球员参与, "
                           f"帧 {start_frame}-{end_frame}")

        if not any(tactic.tactic_type == 'fast_break' for tactic in self.tactics):
            self._infer_sparse_fast_break(actions)
    
    def _detect_zone_defense(self, player_tracks: List[Track], fps: float):
        """检测区域防守"""
        # 分析球员位置分布
        for frame in range(0, 300, 30):  # 每30帧采样，最多10秒
            player_positions = []
            for track in player_tracks:
                pos = track.get_position_at_frame(frame)
                if pos:
                    player_positions.append(pos)
            
            if len(player_positions) >= 4:  # 至少4名球员
                # 计算球员位置的中心和分散度
                center_x = np.mean([p[0] for p in player_positions])
                center_y = np.mean([p[1] for p in player_positions])
                
                # 计算球员到中心的平均距离
                avg_distance = np.mean([np.sqrt((p[0]-center_x)**2 + (p[1]-center_y)**2) 
                                       for p in player_positions])
                
                # 检查是否形成区域防守（球员分散在特定区域）
                if avg_distance < self.zone_defense_spread_threshold:
                    # 检查球员是否覆盖球场特定区域
                    region_counts = {region: 0 for region in self.court_regions.keys()}
                    
                    for pos in player_positions:
                        region = self._get_court_region(pos)
                        if region:
                            region_counts[region] += 1
                    
                    # 如果球员分布在多个区域，可能是区域防守
                    occupied_regions = sum(1 for count in region_counts.values() if count > 0)
                    
                    if occupied_regions >= 3:  # 至少覆盖3个区域
                        # 寻找区域防守的持续时间
                        zone_start = frame
                        zone_end = frame
                        
                        # 向前检查
                        for check_frame in range(frame + 30, min(frame + 180, 300), 30):
                            check_positions = []
                            for track in player_tracks:
                                pos = track.get_position_at_frame(check_frame)
                                if pos:
                                    check_positions.append(pos)
                            
                            if len(check_positions) >= 4:
                                check_center_x = np.mean([p[0] for p in check_positions])
                                check_center_y = np.mean([p[1] for p in check_positions])
                                check_avg_distance = np.mean([np.sqrt((p[0]-check_center_x)**2 + (p[1]-check_center_y)**2) 
                                                             for p in check_positions])
                                
                                if check_avg_distance < self.zone_defense_spread_threshold:
                                    zone_end = check_frame
                                else:
                                    break
                        
                        if zone_end - zone_start >= 60:  # 至少持续2秒
                            tactic = BasketballTactic(
                                tactic_type='zone_defense',
                                start_frame=zone_start,
                                end_frame=zone_end,
                                confidence=min(1.0, occupied_regions / 6),
                                participants=[t.track_id for t in player_tracks],
                                description=f"区域防守: 覆盖{occupied_regions}个区域",
                                key_positions=player_positions[:5]
                            )
                            
                            self.tactics.append(tactic)
                            logger.info(f"检测到区域防守: 覆盖{occupied_regions}个区域, "
                                       f"帧 {zone_start}-{zone_end}")
    
    def _detect_man_to_man_defense(self, player_tracks: List[Track], fps: float):
        """检测人盯人防守"""
        # 分析球员配对关系
        for frame in range(0, 300, 30):  # 每30帧采样
            offensive_players = []
            defensive_players = []
            
            # 简单假设：前场的球员是进攻方，后场的球员是防守方
            for track in player_tracks:
                pos = track.get_position_at_frame(frame)
                if pos:
                    if pos[1] < self.court_height * 0.5:  # 前场
                        offensive_players.append((track.track_id, pos))
                    else:  # 后场
                        defensive_players.append((track.track_id, pos))
            
            if len(offensive_players) >= 2 and len(defensive_players) >= 2:
                # 检查是否形成一对一配对
                pairings = []
                for off_id, off_pos in offensive_players:
                    # 寻找最近的防守球员
                    min_distance = float('inf')
                    closest_def_id = None
                    
                    for def_id, def_pos in defensive_players:
                        distance = np.sqrt((off_pos[0]-def_pos[0])**2 + (off_pos[1]-def_pos[1])**2)
                        if distance < min_distance:
                            min_distance = distance
                            closest_def_id = def_id
                    
                    if closest_def_id and min_distance < 150:  # 150像素阈值
                        pairings.append((off_id, closest_def_id, min_distance))
                
                # 如果形成多个一对一配对，可能是人盯人防守
                if len(pairings) >= 2:
                    # 检查配对的稳定性
                    stable_frames = [frame]
                    
                    for check_frame in range(frame + 30, min(frame + 90, 300), 30):
                        stable = True
                        for off_id, def_id, _ in pairings:
                            off_pos = next((p for tid, p in offensive_players if tid == off_id), None)
                            def_pos = next((p for tid, p in defensive_players if tid == def_id), None)
                            
                            if off_pos and def_pos:
                                distance = np.sqrt((off_pos[0]-def_pos[0])**2 + (off_pos[1]-def_pos[1])**2)
                                if distance > 200:  # 配对被破坏
                                    stable = False
                                    break
                        
                        if stable:
                            stable_frames.append(check_frame)
                        else:
                            break
                    
                    if len(stable_frames) >= 3:  # 至少持续3个采样点
                        tactic = BasketballTactic(
                            tactic_type='man_to_man',
                            start_frame=stable_frames[0],
                            end_frame=stable_frames[-1],
                            confidence=min(1.0, len(pairings) / 5),
                            participants=[pid for pair in pairings for pid in pair[:2]],
                            description=f"人盯人防守: {len(pairings)}对配对",
                            key_positions=[off_pos for _, off_pos in offensive_players[:3]]
                        )
                        
                        self.tactics.append(tactic)
                        logger.info(f"检测到人盯人防守: {len(pairings)}对配对, "
                                   f"帧 {stable_frames[0]}-{stable_frames[-1]}")
    
    def _detect_isolation(self, player_tracks: List[Track], 
                         actions: List[BasketballAction], fps: float):
        """检测单打战术"""
        # 寻找长时间运球且其他球员分散的情况
        dribble_actions = [a for a in actions if a.action_type == 'dribble']
        
        for dribble in dribble_actions:
            if dribble.duration_frames < 30:  # 至少1秒
                continue
            
            dribbler_id = dribble.participants[0] if dribble.participants else None
            if not dribbler_id:
                continue

            dribbler_track = next((t for t in player_tracks if t.track_id == dribbler_id), None)
            if not dribbler_track:
                continue

            candidate_frames = self._collect_track_window_frames(
                dribbler_track,
                dribble.start_frame,
                dribble.end_frame,
                step=5,
            )
            if len(candidate_frames) < 2:
                continue

            dribbler_movement = self._estimate_track_window_movement(
                dribbler_track,
                dribble.start_frame,
                dribble.end_frame,
            )
            if dribbler_movement < max(60.0, self.court_width * 0.06):
                continue
             
            # 检查其他球员是否远离运球者
            isolation_frames = []

            for frame in candidate_frames:
                dribbler_pos = dribbler_track.get_position_at_frame(frame)
                if not dribbler_pos:
                    continue

                far_teammates = 0
                checked_players = 0
                for track in player_tracks:
                    if track.track_id == dribbler_id:
                        continue
                    player_pos = track.get_position_at_frame(frame)
                    if not player_pos:
                        continue

                    checked_players += 1
                    distance = np.sqrt(
                        (dribbler_pos[0] - player_pos[0]) ** 2 +
                        (dribbler_pos[1] - player_pos[1]) ** 2
                    )
                    if distance > 180:
                        far_teammates += 1

                if checked_players >= 2 and far_teammates >= max(2, checked_players // 2):
                    isolation_frames.append(frame)

            isolation_ratio = len(isolation_frames) / max(len(candidate_frames), 1)
            if len(isolation_frames) >= 3 or (
                len(candidate_frames) <= 3 and len(isolation_frames) >= 2 and isolation_ratio >= 0.66
            ):
                tactic = BasketballTactic(
                    tactic_type='isolation',
                    start_frame=isolation_frames[0],
                    end_frame=isolation_frames[-1],
                    confidence=min(1.0, 0.45 + isolation_ratio * 0.4),
                    participants=[dribbler_id],
                    description=f"单打: 球员{dribbler_id}持球创造空间",
                    key_positions=None,
                )
                self.tactics.append(tactic)
                logger.info(
                    f"检测到单打战术: 球员{dribbler_id}, 帧 {isolation_frames[0]}-{isolation_frames[-1]}"
                )

    def _infer_sparse_fast_break(self, actions: List[BasketballAction]):
        """基于稀疏动作序列推断快攻候选。"""
        pass_actions = [action for action in actions if action.action_type == 'pass']
        shoot_actions = [action for action in actions if action.action_type == 'shoot']

        for pass_action in pass_actions:
            if pass_action.receiver_id is None:
                continue

            follow_up_shot = next(
                (
                    shot
                    for shot in shoot_actions
                    if shot.shooter_id == pass_action.receiver_id
                    and 0 <= shot.start_frame - pass_action.end_frame <= 120
                ),
                None,
            )
            if not follow_up_shot:
                continue

            participants = sorted(
                {
                    participant
                    for participant in (pass_action.participants or []) + (follow_up_shot.participants or [])
                    if participant is not None
                }
            )
            if len(participants) < 2:
                continue

            position_shift = self._estimate_action_position_shift(pass_action.position, follow_up_shot.position)
            if position_shift < max(self.court_width * 0.08, 90.0):
                continue

            tactic = BasketballTactic(
                tactic_type='fast_break',
                start_frame=pass_action.start_frame,
                end_frame=follow_up_shot.end_frame,
                confidence=min(0.72, 0.42 + position_shift / max(self.court_width, 1) * 0.2),
                participants=participants,
                description=f"快攻候选: 球员{pass_action.passer_id}推进后由球员{follow_up_shot.shooter_id}完成终结",
                key_positions=[
                    pass_action.position,
                    follow_up_shot.position,
                ] if pass_action.position and follow_up_shot.position else None,
            )
            self.tactics.append(tactic)
            logger.info(
                "检测到稀疏快攻战术: passer=%s shooter=%s frames=%s-%s",
                pass_action.passer_id,
                follow_up_shot.shooter_id,
                pass_action.start_frame,
                follow_up_shot.end_frame,
            )
            break

    def _collect_track_window_frames(
        self,
        track: Track,
        start_frame: int,
        end_frame: int,
        step: int = 5,
    ) -> List[int]:
        """优先使用真实检测帧，兼容稀疏采样轨迹。"""
        detected_frames = [
            frame
            for frame in track.get_frames()
            if start_frame <= frame <= end_frame
        ]
        if detected_frames:
            frames = set(detected_frames)
            frames.add(start_frame)
            frames.add(end_frame)
            return sorted(frames)

        return list(range(start_frame, end_frame + 1, max(step, 1)))

    def _estimate_track_window_movement(
        self,
        track: Track,
        start_frame: int,
        end_frame: int,
    ) -> float:
        """估算轨迹在时间窗内的累计位移。"""
        frames = self._collect_track_window_frames(track, start_frame, end_frame, step=5)
        if len(frames) < 2:
            return 0.0

        points = []
        for frame in frames:
            position = track.get_position_at_frame(frame)
            if position:
                points.append(position)

        if len(points) < 2:
            return 0.0

        total_distance = 0.0
        for previous, current in zip(points, points[1:]):
            total_distance += np.sqrt(
                (current[0] - previous[0]) ** 2 +
                (current[1] - previous[1]) ** 2
            )
        return float(total_distance)

    def _estimate_action_position_shift(
        self,
        start_position: Optional[Tuple[float, float]],
        end_position: Optional[Tuple[float, float]],
    ) -> float:
        """估算两个动作位置之间的位移。"""
        if not start_position or not end_position:
            return 0.0
        return float(
            np.sqrt(
                (end_position[0] - start_position[0]) ** 2 +
                (end_position[1] - start_position[1]) ** 2
            )
        )

    def _create_court_regions(self) -> Dict[str, Tuple[float, float, float, float]]:
        """创建简化球场分区，供区域覆盖判断使用。"""
        width = float(self.court_width)
        height = float(self.court_height)
        third_width = width / 3
        half_height = height / 2
        return {
            'left_backcourt': (0, 0, third_width, half_height),
            'middle_backcourt': (third_width, 0, third_width * 2, half_height),
            'right_backcourt': (third_width * 2, 0, width, half_height),
            'left_frontcourt': (0, half_height, third_width, height),
            'middle_frontcourt': (third_width, half_height, third_width * 2, height),
            'right_frontcourt': (third_width * 2, half_height, width, height),
        }

    def _get_court_region(self, position: Tuple[float, float]) -> Optional[str]:
        """根据位置返回所属球场分区。"""
        x, y = position
        for region_name, (min_x, min_y, max_x, max_y) in self.court_regions.items():
            if min_x <= x < max_x and min_y <= y < max_y:
                return region_name
        return None

    def clear_tactics(self):
        """清空已识别战术。"""
        self.tactics.clear()

    def get_tactics_in_range(self, start_frame: int, end_frame: int) -> List[BasketballTactic]:
        """获取指定帧范围内的战术。"""
        return [
            tactic
            for tactic in self.tactics
            if tactic.end_frame >= start_frame and tactic.start_frame <= end_frame
        ]
