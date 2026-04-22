"""
视频处理模块
负责视频的读取、帧提取、预处理和基本信息获取
"""
import cv2
import numpy as np
from typing import Tuple, Optional, Generator
import logging

logger = logging.getLogger(__name__)


class VideoProcessor:
    """视频处理器类"""
    
    def __init__(self, video_path: str):
        """
        初始化视频处理器
        
        Args:
            video_path: 视频文件路径
        """
        self.video_path = video_path
        self.cap = None
        self.frame_count = 0
        self.fps = 0
        self.width = 0
        self.height = 0
        self.duration = 0.0
        
    def open(self) -> bool:
        """
        打开视频文件
        
        Returns:
            bool: 是否成功打开
        """
        try:
            self.cap = cv2.VideoCapture(self.video_path)
            if not self.cap.isOpened():
                logger.error(f"无法打开视频文件: {self.video_path}")
                return False
            
            # 获取视频基本信息
            self.frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self.fps = self.cap.get(cv2.CAP_PROP_FPS)
            self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            if self.fps > 0:
                self.duration = self.frame_count / self.fps
            else:
                self.duration = 0.0
            
            logger.info(f"视频信息: {self.width}x{self.height}, {self.fps:.2f} FPS, "
                       f"{self.frame_count}帧, {self.duration:.2f}秒")
            return True
            
        except Exception as e:
            logger.error(f"打开视频失败: {str(e)}")
            return False
    
    def close(self):
        """关闭视频文件"""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
    
    def get_frame(self, frame_index: int = None) -> Optional[np.ndarray]:
        """
        获取指定帧
        
        Args:
            frame_index: 帧索引，如果为None则获取下一帧
            
        Returns:
            Optional[np.ndarray]: 帧图像，失败返回None
        """
        if self.cap is None:
            logger.error("视频未打开")
            return None
        
        try:
            if frame_index is not None:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            
            ret, frame = self.cap.read()
            if not ret:
                return None
            
            return frame
            
        except Exception as e:
            logger.error(f"获取帧失败: {str(e)}")
            return None
    
    def get_frames(self, start_frame: int = 0, end_frame: int = None, 
                   step: int = 1) -> Generator[Tuple[int, np.ndarray], None, None]:
        """
        获取帧序列生成器
        
        Args:
            start_frame: 起始帧索引
            end_frame: 结束帧索引（不包含），如果为None则到视频结束
            step: 帧间隔
            
        Yields:
            Tuple[int, np.ndarray]: (帧索引, 帧图像)
        """
        if self.cap is None:
            logger.error("视频未打开")
            return
        
        if end_frame is None:
            end_frame = self.frame_count
        
        # 设置起始位置
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        
        current_frame = start_frame
        while current_frame < end_frame:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            yield current_frame, frame
            
            # 跳过中间帧
            if step > 1:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, current_frame + step)
            
            current_frame += step
    
    def get_video_info(self) -> dict:
        """
        获取视频信息
        
        Returns:
            dict: 视频信息字典
        """
        return {
            'path': self.video_path,
            'width': self.width,
            'height': self.height,
            'fps': self.fps,
            'frame_count': self.frame_count,
            'duration': self.duration,
            'resolution': f"{self.width}x{self.height}"
        }
    
    def resize_frame(self, frame: np.ndarray, target_size: Tuple[int, int] = None, 
                     scale_factor: float = None) -> np.ndarray:
        """
        调整帧大小
        
        Args:
            frame: 原始帧
            target_size: 目标尺寸 (width, height)
            scale_factor: 缩放因子
            
        Returns:
            np.ndarray: 调整后的帧
        """
        if target_size is not None:
            return cv2.resize(frame, target_size)
        elif scale_factor is not None:
            new_width = int(frame.shape[1] * scale_factor)
            new_height = int(frame.shape[0] * scale_factor)
            return cv2.resize(frame, (new_width, new_height))
        else:
            return frame
    
    def preprocess_frame(self, frame: np.ndarray, 
                         target_size: Tuple[int, int] = (640, 640)) -> np.ndarray:
        """
        预处理帧（用于目标检测）
        
        Args:
            frame: 原始帧
            target_size: 目标尺寸
            
        Returns:
            np.ndarray: 预处理后的帧
        """
        # 调整大小
        resized = self.resize_frame(frame, target_size=target_size)
        
        # 转换为RGB（OpenCV默认是BGR）
        rgb_frame = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        
        # 归一化到0-1范围
        normalized = rgb_frame.astype(np.float32) / 255.0
        
        return normalized
    
    def extract_frames_to_images(self, output_dir: str, 
                                 frame_interval: int = 30,
                                 prefix: str = "frame") -> list:
        """
        提取帧保存为图片
        
        Args:
            output_dir: 输出目录
            frame_interval: 帧间隔
            prefix: 文件名前缀
            
        Returns:
            list: 保存的图片路径列表
        """
        import os
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        saved_paths = []
        
        for frame_idx, frame in self.get_frames(step=frame_interval):
            filename = f"{prefix}_{frame_idx:06d}.jpg"
            filepath = os.path.join(output_dir, filename)
            
            cv2.imwrite(filepath, frame)
            saved_paths.append(filepath)
            
            if frame_idx % (frame_interval * 10) == 0:
                logger.info(f"已保存帧 {frame_idx}")
        
        logger.info(f"共保存 {len(saved_paths)} 张图片到 {output_dir}")
        return saved_paths
    
    def __enter__(self):
        """上下文管理器入口"""
        self.open()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()


if __name__ == "__main__":
    # 测试代码
    import sys
    
    # 设置日志
    logging.basicConfig(level=logging.INFO)
    
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
    else:
        # 使用示例视频（如果存在）
        video_path = "test_video.mp4"
        print(f"未指定视频路径，使用默认路径: {video_path}")
    
    # 测试VideoProcessor
    with VideoProcessor(video_path) as processor:
        if processor.cap is not None:
            # 获取视频信息
            info = processor.get_video_info()
            print("视频信息:")
            for key, value in info.items():
                print(f"  {key}: {value}")
            
            # 读取第一帧
            frame = processor.get_frame(0)
            if frame is not None:
                print(f"第一帧形状: {frame.shape}")
                
                # 预处理测试
                processed = processor.preprocess_frame(frame)
                print(f"预处理后形状: {processed.shape}")
                
                # 保存第一帧
                cv2.imwrite("test_frame.jpg", frame)
                print("第一帧已保存为 test_frame.jpg")