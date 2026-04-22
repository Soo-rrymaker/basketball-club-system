"""
YOLO目标检测模块
负责使用YOLOv8检测球员和篮球
"""
import cv2
import numpy as np
from typing import List, Tuple, Dict, Optional
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """检测结果数据类"""
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2
    confidence: float
    class_id: int
    class_name: str
    frame_index: int = 0
    timestamp: float = 0.0
    
    def get_center(self) -> Tuple[float, float]:
        """获取边界框中心点"""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)
    
    def get_area(self) -> float:
        """获取边界框面积"""
        x1, y1, x2, y2 = self.bbox
        return (x2 - x1) * (y2 - y1)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'bbox': self.bbox,
            'confidence': self.confidence,
            'class_id': self.class_id,
            'class_name': self.class_name,
            'center': self.get_center(),
            'area': self.get_area(),
            'frame_index': self.frame_index,
            'timestamp': self.timestamp
        }


class YOLODetector:
    """YOLO目标检测器类"""
    
    # 篮球相关类别（COCO数据集）
    CLASS_NAMES = {
        0: 'person',      # 球员
        32: 'sports ball' # 篮球
    }
    
    # 我们只关心的类别ID
    TARGET_CLASS_IDS = [0, 32]
    
    def __init__(self, model_path: str = 'yolov8n.pt', 
                 confidence_threshold: float = 0.5,
                 device: str = 'cpu'):
        """
        初始化YOLO检测器
        
        Args:
            model_path: YOLO模型路径，可以是本地文件或预训练模型名称
            confidence_threshold: 置信度阈值
            device: 设备类型，'cpu'或'cuda'
        """
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.model = None
        
    def load_model(self):
        """加载YOLO模型"""
        try:
            from ultralytics import YOLO
            
            logger.info(f"加载YOLO模型: {self.model_path}")
            self.model = YOLO(self.model_path)
            
            # 验证模型是否支持我们需要的类别
            if hasattr(self.model, 'names'):
                available_classes = set(self.model.names.values())
                required_classes = set(self.CLASS_NAMES.values())
                
                missing_classes = required_classes - available_classes
                if missing_classes:
                    logger.warning(f"模型缺少以下类别: {missing_classes}")
            
            logger.info("YOLO模型加载成功")
            return True
            
        except ImportError:
            logger.error("未安装ultralytics库，请运行: pip install ultralytics")
            return False
        except Exception as e:
            logger.error(f"加载YOLO模型失败: {str(e)}")
            return False
    
    def detect(self, frame: np.ndarray, frame_index: int = 0, 
               timestamp: float = 0.0) -> List[Detection]:
        """
        检测单帧中的目标
        
        Args:
            frame: 输入帧图像（RGB格式）
            frame_index: 帧索引
            timestamp: 时间戳
            
        Returns:
            List[Detection]: 检测结果列表
        """
        if self.model is None:
            if not self.load_model():
                return []
        
        try:
            # 使用YOLO进行检测
            results = self.model(frame, verbose=False, device=self.device)
            
            detections = []
            
            for result in results:
                if result.boxes is not None:
                    boxes = result.boxes
                    
                    for i in range(len(boxes)):
                        box = boxes[i]
                        confidence = box.conf.item()
                        class_id = int(box.cls.item())
                        
                        # 只保留我们关心的类别
                        if class_id not in self.TARGET_CLASS_IDS:
                            continue
                        
                        # 过滤低置信度检测
                        if confidence < self.confidence_threshold:
                            continue
                        
                        # 获取边界框坐标
                        bbox = box.xyxy[0].tolist()  # [x1, y1, x2, y2]
                        
                        # 获取类别名称
                        class_name = self.CLASS_NAMES.get(class_id, f"class_{class_id}")
                        
                        # 创建Detection对象
                        detection = Detection(
                            bbox=tuple(bbox),
                            confidence=confidence,
                            class_id=class_id,
                            class_name=class_name,
                            frame_index=frame_index,
                            timestamp=timestamp
                        )
                        
                        detections.append(detection)
            
            logger.debug(f"帧 {frame_index}: 检测到 {len(detections)} 个目标")
            return detections
            
        except Exception as e:
            logger.error(f"检测失败: {str(e)}")
            return []
    
    def detect_batch(self, frames: List[np.ndarray], 
                     start_frame: int = 0, fps: float = 30.0,
                     frame_indices: Optional[List[int]] = None) -> Dict[int, List[Detection]]:
        """
        批量检测多帧
        
        Args:
            frames: 帧图像列表
            start_frame: 起始帧索引
            fps: 视频帧率
            
        Returns:
            Dict[int, List[Detection]]: 每帧的检测结果字典
        """
        if self.model is None:
            if not self.load_model():
                return {}
        
        all_detections = {}
        
        for i, frame in enumerate(frames):
            frame_index = (
                frame_indices[i]
                if isinstance(frame_indices, list) and i < len(frame_indices)
                else start_frame + i
            )
            timestamp = frame_index / fps if fps > 0 else 0.0
            
            detections = self.detect(frame, frame_index, timestamp)
            all_detections[frame_index] = detections
            
            # 每10帧打印一次进度
            if i % 10 == 0:
                logger.info(f"处理帧 {frame_index}: 检测到 {len(detections)} 个目标")
        
        return all_detections
    
    def filter_detections(self, detections: List[Detection], 
                          min_size: int = 20, 
                          max_size: int = 1000) -> List[Detection]:
        """
        过滤检测结果
        
        Args:
            detections: 原始检测结果
            min_size: 最小边界框尺寸（像素）
            max_size: 最大边界框尺寸（像素）
            
        Returns:
            List[Detection]: 过滤后的检测结果
        """
        filtered = []
        
        for detection in detections:
            # 过滤尺寸
            width = detection.bbox[2] - detection.bbox[0]
            height = detection.bbox[3] - detection.bbox[1]
            
            if width < min_size or height < min_size:
                continue
            if width > max_size or height > max_size:
                continue
            
            filtered.append(detection)
        
        logger.debug(f"过滤后: {len(filtered)}/{len(detections)} 个目标")
        return filtered
    
    def separate_players_and_balls(self, detections: List[Detection]) -> Tuple[List[Detection], List[Detection]]:
        """
        分离球员和篮球检测结果
        
        Args:
            detections: 所有检测结果
            
        Returns:
            Tuple[List[Detection], List[Detection]]: (球员检测, 篮球检测)
        """
        players = []
        balls = []
        
        for detection in detections:
            if detection.class_id == 0:  # person
                players.append(detection)
            elif detection.class_id == 32:  # sports ball
                balls.append(detection)
        
        return players, balls
    
    def draw_detections(self, frame: np.ndarray, detections: List[Detection],
                        show_labels: bool = True) -> np.ndarray:
        """
        在帧上绘制检测结果
        
        Args:
            frame: 原始帧图像（BGR格式）
            detections: 检测结果
            show_labels: 是否显示标签
            
        Returns:
            np.ndarray: 绘制后的帧图像
        """
        result_frame = frame.copy()
        
        # 定义颜色
        player_color = (0, 255, 0)  # 绿色 - 球员
        ball_color = (0, 0, 255)    # 红色 - 篮球
        
        for detection in detections:
            # 根据类别选择颜色
            if detection.class_id == 0:  # person
                color = player_color
            else:  # sports ball
                color = ball_color
            
            # 绘制边界框
            x1, y1, x2, y2 = map(int, detection.bbox)
            cv2.rectangle(result_frame, (x1, y1), (x2, y2), color, 2)
            
            # 绘制标签
            if show_labels:
                label = f"{detection.class_name} {detection.confidence:.2f}"
                
                # 计算标签背景大小
                (label_width, label_height), baseline = cv2.getTextSize(
                    label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
                )
                
                # 绘制标签背景
                cv2.rectangle(result_frame, 
                            (x1, y1 - label_height - baseline - 2),
                            (x1 + label_width, y1),
                            color, -1)
                
                # 绘制标签文本
                cv2.putText(result_frame, label,
                          (x1, y1 - baseline - 2),
                          cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        return result_frame
    
    def get_detection_statistics(self, all_detections: Dict[int, List[Detection]]) -> Dict:
        """
        获取检测统计信息
        
        Args:
            all_detections: 所有帧的检测结果
            
        Returns:
            Dict: 统计信息
        """
        total_frames = len(all_detections)
        total_detections = 0
        player_detections = 0
        ball_detections = 0
        
        for frame_detections in all_detections.values():
            total_detections += len(frame_detections)
            
            for detection in frame_detections:
                if detection.class_id == 0:
                    player_detections += 1
                elif detection.class_id == 32:
                    ball_detections += 1
        
        return {
            'total_frames': total_frames,
            'total_detections': total_detections,
            'player_detections': player_detections,
            'ball_detections': ball_detections,
            'avg_detections_per_frame': total_detections / total_frames if total_frames > 0 else 0,
            'avg_players_per_frame': player_detections / total_frames if total_frames > 0 else 0,
            'avg_balls_per_frame': ball_detections / total_frames if total_frames > 0 else 0
        }


if __name__ == "__main__":
    # 测试代码
    import sys
    import logging
    
    # 设置日志
    logging.basicConfig(level=logging.INFO)
    
    # 创建测试图像
    test_image = np.zeros((480, 640, 3), dtype=np.uint8)
    test_image[100:200, 100:200] = [255, 255, 255]  # 白色方块
    
    # 测试YOLODetector
    detector = YOLODetector(confidence_threshold=0.3)
    
    if detector.load_model():
        print("YOLO模型加载成功")
        
        # 测试检测
        detections = detector.detect(test_image)
        print(f"检测到 {len(detections)} 个目标")
        
        for i, detection in enumerate(detections):
            print(f"目标 {i+1}: {detection.class_name} ({detection.confidence:.2f})")
            print(f"  边界框: {detection.bbox}")
            print(f"  中心点: {detection.get_center()}")
        
        # 测试绘制
        result_frame = detector.draw_detections(test_image, detections)
        cv2.imwrite("test_detection.jpg", result_frame)
        print("检测结果已保存为 test_detection.jpg")
        
        # 测试分离
        players, balls = detector.separate_players_and_balls(detections)
        print(f"球员: {len(players)}, 篮球: {len(balls)}")
