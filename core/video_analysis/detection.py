"""
YOLO目标检测模块
使用预训练的YOLO模型进行球员和篮球检测
"""

import cv2
import numpy as np
from typing import List, Dict, Any, Tuple
import torch
import warnings

# 尝试导入ultralytics，如果失败则提供备用方案
try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False
    warnings.warn("未安装ultralytics库，将使用备用检测方案")


class YOLODetector:
    """YOLO目标检测器"""
    
    def __init__(self, model_path: str = None, device: str = 'cpu'):
        """
        初始化YOLO检测器
        
        Args:
            model_path: YOLO模型路径，如果为None则使用默认模型
            device: 运行设备 ('cpu' 或 'cuda')
        """
        self.device = device
        self.model = None
        self.class_names = {}
        
        # 定义我们关心的类别
        self.target_classes = {
            'person': 0,      # 球员
            'sports ball': 32 # 篮球
        }
        
        self._initialize_model(model_path)
    
    def _initialize_model(self, model_path: str = None):
        """初始化YOLO模型"""
        try:
            if ULTRALYTICS_AVAILABLE:
                if model_path is None:
                    # 使用YOLOv8n预训练模型
                    self.model = YOLO('yolov8n.pt')
                else:
                    self.model = YOLO(model_path)
                
                # 获取类别名称
                self.class_names = self.model.names
                print(f"YOLO模型加载成功，共{len(self.class_names)}个类别")
            else:
                print("警告: 未安装ultralytics，使用备用检测方案")
                self._setup_fallback_detector()
                
        except Exception as e:
            print(f"YOLO模型初始化失败: {str(e)}")
            self._setup_fallback_detector()
    
    def _setup_fallback_detector(self):
        """设置备用检测器（基于OpenCV的简单检测）"""
        self.model = None
        self.class_names = {0: 'person', 32: 'sports ball'}
        print("使用备用检测方案（基于颜色和轮廓的简单检测）")
    
    def detect_frame(self, frame: np.ndarray, confidence_threshold: float = 0.5) -> List[Dict]:
        """
        检测单帧图像中的目标
        
        Args:
            frame: 输入图像 (BGR格式)
            confidence_threshold: 置信度阈值
            
        Returns:
            检测结果列表，每个元素为:
            {
                'bbox': [x1, y1, x2, y2],
                'class': 'player' or 'ball',
                'confidence': float,
                'class_id': int
            }
        """
        if self.model is None or not ULTRALYTICS_AVAILABLE:
            # 使用备用检测方案
            return self._fallback_detection(frame, confidence_threshold)
        
        try:
            # 使用YOLO进行检测
            results = self.model(frame, conf=confidence_threshold, device=self.device, verbose=False)
            
            detections = []
            height, width = frame.shape[:2]
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        # 获取边界框坐标
                        x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                        confidence = box.conf[0].cpu().numpy()
                        class_id = int(box.cls[0].cpu().numpy())
                        
                        # 只保留我们关心的类别
                        class_name = self.class_names.get(class_id, '')
                        if class_name.lower() in ['person', 'sports ball']:
                            # 标准化边界框坐标
                            x1 = max(0, min(x1, width))
                            y1 = max(0, min(y1, height))
                            x2 = max(0, min(x2, width))
                            y2 = max(0, min(y2, height))
                            
                            # 确定类别名称
                            if class_name.lower() == 'person':
                                obj_class = 'player'
                            else:
                                obj_class = 'ball'
                            
                            detections.append({
                                'bbox': [float(x1), float(y1), float(x2), float(y2)],
                                'class': obj_class,
                                'confidence': float(confidence),
                                'class_id': class_id
                            })
            
            return detections
            
        except Exception as e:
            print(f"YOLO检测失败: {str(e)}")
            return self._fallback_detection(frame, confidence_threshold)
    
    def _fallback_detection(self, frame: np.ndarray, confidence_threshold: float) -> List[Dict]:
        """
        备用检测方案：基于颜色和轮廓的简单检测
        
        注意：这是一个非常简单的实现，仅用于演示和回退
        """
        detections = []
        height, width = frame.shape[:2]
        
        try:
            # 转换为HSV颜色空间
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            
            # 检测篮球（橙色/棕色）
            # 篮球颜色范围
            lower_ball = np.array([10, 100, 100])
            upper_ball = np.array([25, 255, 255])
            
            ball_mask = cv2.inRange(hsv, lower_ball, upper_ball)
            ball_mask = cv2.erode(ball_mask, None, iterations=2)
            ball_mask = cv2.dilate(ball_mask, None, iterations=2)
            
            # 查找篮球轮廓
            ball_contours, _ = cv2.findContours(ball_mask.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in ball_contours:
                area = cv2.contourArea(contour)
                if area > 100:  # 最小面积阈值
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # 计算置信度（基于面积和形状）
                    confidence = min(area / 1000, 0.8)  # 最大0.8
                    
                    if confidence >= confidence_threshold:
                        detections.append({
                            'bbox': [float(x), float(y), float(x + w), float(y + h)],
                            'class': 'ball',
                            'confidence': float(confidence),
                            'class_id': 32
                        })
            
            # 检测球员（基于肤色和运动区域）
            # 这是一个非常简化的实现
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # 使用自适应阈值
            thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                          cv2.THRESH_BINARY_INV, 11, 2)
            
            # 查找球员轮廓
            player_contours, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in player_contours:
                area = cv2.contourArea(contour)
                if 500 < area < 5000:  # 合理的球员大小范围
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # 计算宽高比，过滤掉不合理的形状
                    aspect_ratio = w / h
                    if 0.3 < aspect_ratio < 1.5:  # 大致的人体比例
                        confidence = min(area / 3000, 0.7)  # 最大0.7
                        
                        if confidence >= confidence_threshold:
                            detections.append({
                                'bbox': [float(x), float(y), float(x + w), float(y + h)],
                                'class': 'player',
                                'confidence': float(confidence),
                                'class_id': 0
                            })
            
        except Exception as e:
            print(f"备用检测失败: {str(e)}")
        
        return detections
    
    def filter_by_class(self, detections: List[Dict], target_class: str) -> List[Dict]:
        """
        按类别过滤检测结果
        
        Args:
            detections: 检测结果列表
            target_class: 目标类别 ('player' 或 'ball')
            
        Returns:
            过滤后的检测结果
        """
        return [det for det in detections if det['class'] == target_class]
    
    def draw_detections(self, frame: np.ndarray, detections: List[Dict]) -> np.ndarray:
        """
        在图像上绘制检测结果
        
        Args:
            frame: 原始图像
            detections: 检测结果列表
            
        Returns:
            绘制了检测结果的图像
        """
        result_frame = frame.copy()
        
        for det in detections:
            bbox = det['bbox']
            class_name = det['class']
            confidence = det['confidence']
            
            # 设置颜色
            if class_name == 'player':
                color = (0, 255, 0)  # 绿色
            else:  # ball
                color = (0, 0, 255)  # 红色
            
            # 绘制边界框
            x1, y1, x2, y2 = map(int, bbox)
            cv2.rectangle(result_frame, (x1, y1), (x2, y2), color, 2)
            
            # 绘制标签
            label = f"{class_name}: {confidence:.2f}"
            cv2.putText(result_frame, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        return result_frame