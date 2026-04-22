"""
工具模块
提供视频分析相关的工具函数和基础类
"""

import cv2
import numpy as np
from typing import List, Tuple, Dict, Any
import json
import os


class VideoInfoExtractor:
    """视频信息提取器"""
    
    def extract_info(self, video_path: str) -> Dict[str, Any]:
        """
        提取视频基本信息
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            dict: 包含视频信息的字典
        """
        try:
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                raise ValueError(f"无法打开视频文件: {video_path}")
            
            # 获取视频信息
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            # 计算视频时长
            duration = frame_count / fps if fps > 0 else 0
            
            cap.release()
            
            return {
                'fps': fps,
                'frame_count': frame_count,
                'duration': duration,
                'resolution': f"{width}x{height}",
                'width': width,
                'height': height,
                'file_size': os.path.getsize(video_path) if os.path.exists(video_path) else 0
            }
            
        except Exception as e:
            raise ValueError(f"提取视频信息失败: {str(e)}")


def get_center(bbox: List[float]) -> Tuple[float, float]:
    """
    计算边界框的中心点
    
    Args:
        bbox: [x1, y1, x2, y2]
        
    Returns:
        (center_x, center_y)
    """
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) / 2, (y1 + y2) / 2)


def euclidean_distance(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """
    计算两点之间的欧几里得距离
    
    Args:
        point1: (x1, y1)
        point2: (x2, y2)
        
    Returns:
        距离
    """
    return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)


def calculate_iou(bbox1: List[float], bbox2: List[float]) -> float:
    """
    计算两个边界框的IoU
    
    Args:
        bbox1: [x1, y1, x2, y2]
        bbox2: [x1, y1, x2, y2]
        
    Returns:
        IoU值 (0-1)
    """
    # 计算交集区域
    x1 = max(bbox1[0], bbox2[0])
    y1 = max(bbox1[1], bbox2[1])
    x2 = min(bbox1[2], bbox2[2])
    y2 = min(bbox1[3], bbox2[3])
    
    # 检查是否有交集
    if x2 < x1 or y2 < y1:
        return 0.0
    
    # 计算交集面积
    intersection = (x2 - x1) * (y2 - y1)
    
    # 计算并集面积
    area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
    area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
    union = area1 + area2 - intersection
    
    return intersection / union if union > 0 else 0.0


def filter_detections_by_confidence(detections: List[Dict], min_confidence: float = 0.5) -> List[Dict]:
    """
    根据置信度过滤检测结果
    
    Args:
        detections: 检测结果列表
        min_confidence: 最小置信度阈值
        
    Returns:
        过滤后的检测结果
    """
    return [det for det in detections if det.get('confidence', 0) >= min_confidence]


def save_results_to_json(results: Dict[str, Any], output_path: str) -> None:
    """
    将分析结果保存为JSON文件
    
    Args:
        results: 分析结果字典
        output_path: 输出文件路径
    """
    # 将numpy数组转换为Python列表
    def convert_numpy(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.float32):
            return float(obj)
        elif isinstance(obj, np.int64):
            return int(obj)
        elif isinstance(obj, dict):
            return {k: convert_numpy(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_numpy(item) for item in obj]
        else:
            return obj
    
    results_converted = convert_numpy(results)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results_converted, f, ensure_ascii=False, indent=2)


def load_results_from_json(json_path: str) -> Dict[str, Any]:
    """
    从JSON文件加载分析结果
    
    Args:
        json_path: JSON文件路径
        
    Returns:
        分析结果字典
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def create_output_directory(video_path: str, base_output_dir: str = "analysis_results") -> str:
    """
    创建输出目录
    
    Args:
        video_path: 视频文件路径
        base_output_dir: 基础输出目录
        
    Returns:
        输出目录路径
    """
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = os.path.join(base_output_dir, f"{video_name}_{timestamp}")
    
    os.makedirs(output_dir, exist_ok=True)
    
    return output_dir


# 导入datetime用于时间戳
from datetime import datetime