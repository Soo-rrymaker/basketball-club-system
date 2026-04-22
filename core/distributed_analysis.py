"""
分布式视频分析平台
支持多节点并行处理、负载均衡、故障转移等功能
"""
import os
import json
import time
import logging
import threading
import queue
from datetime import datetime
from django.conf import settings
from .models import VideoAnalysis

logger = logging.getLogger(__name__)

class AnalysisNode:
    """分析节点"""
    
    def __init__(self, node_id, capacity=1, status='idle'):
        """
        初始化分析节点
        
        Args:
            node_id: 节点ID
            capacity: 处理能力（同时处理的任务数）
            status: 节点状态
        """
        self.node_id = node_id
        self.capacity = capacity
        self.status = status
        self.current_tasks = []
        self.total_tasks_processed = 0
        self.start_time = datetime.now()
        self.last_heartbeat = datetime.now()
        
    def assign_task(self, task_id):
        """分配任务到节点"""
        if len(self.current_tasks) < self.capacity:
            self.current_tasks.append(task_id)
            self.status = 'busy'
            return True
        return False
    
    def complete_task(self, task_id):
        """完成任务"""
        if task_id in self.current_tasks:
            self.current_tasks.remove(task_id)
            self.total_tasks_processed += 1
            
            if not self.current_tasks:
                self.status = 'idle'
            
            return True
        return False
    
    def get_info(self):
        """获取节点信息"""
        return {
            'node_id': self.node_id,
            'capacity': self.capacity,
            'status': self.status,
            'current_tasks': self.current_tasks,
            'total_tasks_processed': self.total_tasks_processed,
            'uptime_seconds': (datetime.now() - self.start_time).total_seconds(),
            'last_heartbeat': self.last_heartbeat.isoformat()
        }
    
    def update_heartbeat(self):
        """更新心跳"""
        self.last_heartbeat = datetime.now()


class TaskScheduler:
    """任务调度器"""
    
    def __init__(self):
        """初始化任务调度器"""
        self.nodes = {}  # 节点字典
        self.task_queue = queue.Queue()  # 任务队列
        self.task_status = {}  # 任务状态
        self.load_balancer = LoadBalancer()
        self.is_running = False
        self.scheduler_thread = None
        
    def add_node(self, node_id, capacity=1):
        """添加分析节点"""
        if node_id not in self.nodes:
            self.nodes[node_id] = AnalysisNode(node_id, capacity)
            logger.info(f"添加分析节点: {node_id} (容量: {capacity})")
            return True
        return False
    
    def remove_node(self, node_id):
        """移除分析节点"""
        if node_id in self.nodes:
            # 将节点上的任务重新分配
            node = self.nodes[node_id]
            for task_id in node.current_tasks:
                self.task_queue.put(task_id)
                self.task_status[task_id] = 'queued'
            
            del self.nodes[node_id]
            logger.info(f"移除分析节点: {node_id}")
            return True
        return False
    
    def submit_task(self, task_id, task_data):
        """提交任务"""
        self.task_queue.put(task_id)
        self.task_status[task_id] = {
            'status': 'queued',
            'submitted_at': datetime.now(),
            'data': task_data
        }
        logger.info(f"提交任务: {task_id}")
        return True
    
    def assign_tasks(self):
        """分配任务到可用节点"""
        while not self.task_queue.empty():
            task_id = self.task_queue.get()
            
            # 选择最佳节点
            node_id = self.load_balancer.select_node(self.nodes)
            
            if node_id:
                node = self.nodes[node_id]
                if node.assign_task(task_id):
                    self.task_status[task_id]['status'] = 'processing'
                    self.task_status[task_id]['assigned_to'] = node_id
                    self.task_status[task_id]['started_at'] = datetime.now()
                    logger.info(f"任务 {task_id} 分配到节点 {node_id}")
                else:
                    # 节点已满，重新放回队列
                    self.task_queue.put(task_id)
            else:
                # 没有可用节点，重新放回队列
                self.task_queue.put(task_id)
                break
    
    def complete_task(self, task_id, result):
        """完成任务"""
        if task_id in self.task_status:
            task_info = self.task_status[task_id]
            node_id = task_info.get('assigned_to')
            
            if node_id and node_id in self.nodes:
                node = self.nodes[node_id]
                node.complete_task(task_id)
            
            task_info['status'] = 'completed'
            task_info['completed_at'] = datetime.now()
            task_info['result'] = result
            
            logger.info(f"任务完成: {task_id}")
            return True
        return False
    
    def fail_task(self, task_id, error_message):
        """标记任务失败"""
        if task_id in self.task_status:
            task_info = self.task_status[task_id]
            node_id = task_info.get('assigned_to')
            
            if node_id and node_id in self.nodes:
                node = self.nodes[node_id]
                node.complete_task(task_id)
            
            task_info['status'] = 'failed'
            task_info['failed_at'] = datetime.now()
            task_info['error'] = error_message
            
            # 重新排队（最多重试3次）
            retry_count = task_info.get('retry_count', 0)
            if retry_count < 3:
                task_info['retry_count'] = retry_count + 1
                self.task_queue.put(task_id)
                task_info['status'] = 'queued'
                logger.warning(f"任务 {task_id} 失败，重试 {retry_count + 1}/3: {error_message}")
            else:
                logger.error(f"任务 {task_id} 最终失败: {error_message}")
            
            return True
        return False
    
    def get_task_status(self, task_id):
        """获取任务状态"""
        return self.task_status.get(task_id, {'status': 'not_found'})
    
    def get_system_status(self):
        """获取系统状态"""
        node_status = {}
        for node_id, node in self.nodes.items():
            node_status[node_id] = node.get_info()
        
        return {
            'total_nodes': len(self.nodes),
            'active_nodes': sum(1 for node in self.nodes.values() if node.status != 'offline'),
            'queued_tasks': self.task_queue.qsize(),
            'processing_tasks': sum(len(node.current_tasks) for node in self.nodes.values()),
            'completed_tasks': sum(node.total_tasks_processed for node in self.nodes.values()),
            'node_status': node_status,
            'task_status_summary': {
                'queued': sum(1 for task in self.task_status.values() if task.get('status') == 'queued'),
                'processing': sum(1 for task in self.task_status.values() if task.get('status') == 'processing'),
                'completed': sum(1 for task in self.task_status.values() if task.get('status') == 'completed'),
                'failed': sum(1 for task in self.task_status.values() if task.get('status') == 'failed')
            }
        }
    
    def start(self):
        """启动调度器"""
        if not self.is_running:
            self.is_running = True
            self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
            self.scheduler_thread.start()
            logger.info("任务调度器已启动")
    
    def stop(self):
        """停止调度器"""
        self.is_running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        logger.info("任务调度器已停止")
    
    def _run_scheduler(self):
        """调度器主循环"""
        while self.is_running:
            try:
                # 检查节点心跳
                self._check_node_heartbeats()
                
                # 分配任务
                self.assign_tasks()
                
                # 清理旧任务
                self._cleanup_old_tasks()
                
                time.sleep(1)  # 每秒检查一次
                
            except Exception as e:
                logger.error(f"调度器运行错误: {str(e)}")
                time.sleep(5)
    
    def _check_node_heartbeats(self):
        """检查节点心跳"""
        current_time = datetime.now()
        offline_nodes = []
        
        for node_id, node in self.nodes.items():
            time_since_heartbeat = (current_time - node.last_heartbeat).total_seconds()
            
            if time_since_heartbeat > 30:  # 30秒无心跳认为离线
                logger.warning(f"节点 {node_id} 心跳超时 ({time_since_heartbeat:.1f}秒)")
                offline_nodes.append(node_id)
            elif time_since_heartbeat > 10:  # 10秒更新一次心跳
                node.update_heartbeat()
        
        # 处理离线节点
        for node_id in offline_nodes:
            self.remove_node(node_id)
    
    def _cleanup_old_tasks(self):
        """清理旧任务"""
        current_time = datetime.now()
        tasks_to_remove = []
        
        for task_id, task_info in self.task_status.items():
            if task_info.get('status') in ['completed', 'failed']:
                completed_at = task_info.get('completed_at') or task_info.get('failed_at')
                if completed_at:
                    time_since_completion = (current_time - completed_at).total_seconds()
                    if time_since_completion > 3600:  # 1小时后清理
                        tasks_to_remove.append(task_id)
        
        for task_id in tasks_to_remove:
            del self.task_status[task_id]


class LoadBalancer:
    """负载均衡器"""
    
    def __init__(self, strategy='least_loaded'):
        """
        初始化负载均衡器
        
        Args:
            strategy: 负载均衡策略，可选值：least_loaded, round_robin, random
        """
        self.strategy = strategy
        self.last_node_index = 0
    
    def select_node(self, nodes):
        """选择最佳节点"""
        if not nodes:
            return None
        
        available_nodes = {node_id: node for node_id, node in nodes.items() 
                          if node.status != 'offline' and len(node.current_tasks) < node.capacity}
        
        if not available_nodes:
            return None
        
        if self.strategy == 'least_loaded':
            # 选择负载最轻的节点
            return min(available_nodes.keys(), 
                      key=lambda node_id: len(available_nodes[node_id].current_tasks))
        
        elif self.strategy == 'round_robin':
            # 轮询选择
            node_ids = list(available_nodes.keys())
            if self.last_node_index >= len(node_ids):
                self.last_node_index = 0
            selected_node = node_ids[self.last_node_index]
            self.last_node_index += 1
            return selected_node
        
        elif self.strategy == 'random':
            # 随机选择
            import random
            return random.choice(list(available_nodes.keys()))
        
        else:
            # 默认使用负载最轻
            return min(available_nodes.keys(), 
                      key=lambda node_id: len(available_nodes[node_id].current_tasks))


class DistributedVideoAnalysis:
    """分布式视频分析管理器"""
    
    def __init__(self):
        """初始化分布式视频分析管理器"""
        self.scheduler = TaskScheduler()
        self.video_analysis_service = VideoAnalysisService()
        
        # 添加本地节点
        self.scheduler.add_node('local_node_1', capacity=2)
        self.scheduler.add_node('local_node_2', capacity=2)
        
        # 启动调度器
        self.scheduler.start()
    
    def analyze_video(self, video_analysis_id):
        """
        分布式分析视频

        Args:
            video_analysis_id: 视频分析记录ID

        Returns:
            str: 任务ID
        """
        try:
            video_analysis = VideoAnalysis.objects.get(id=video_analysis_id)

            # 生成任务ID
            task_id = f"video_analysis_{video_analysis_id}_{int(time.time())}"

            # 准备任务数据
            task_data = {
                'video_analysis_id': video_analysis_id,
                'video_path': video_analysis.video_file.path if video_analysis.video_file else None,
                'match_id': video_analysis.match.id if video_analysis.match else None,
                'priority': 'normal'
            }

            # 提交任务
            self.scheduler.submit_task(task_id, task_data)

            # 更新视频分析记录
            video_analysis.task_id = task_id
            video_analysis.save()
            
            logger.info(f"视频分析任务已提交: {task_id}")
            return task_id
            
        except VideoAnalysis.DoesNotExist:
            logger.error(f"视频分析记录不存在: {video_analysis_id}")
            return None
        except Exception as e:
            logger.error(f"提交分析任务失败: {str(e)}")
            return None
    
    def get_analysis_status(self, task_id):
        """获取分析状态"""
        return self.scheduler.get_task_status(task_id)
    
    def get_system_status(self):
        """获取系统状态"""
        return self.scheduler.get_system_status()
    
    def add_external_node(self, node_id, capacity=1):
        """添加外部节点"""
        return self.scheduler.add_node(node_id, capacity)
    
    def remove_external_node(self, node_id):
        """移除外部节点"""
        return self.scheduler.remove_node(node_id)


class VideoAnalysisService:
    """视频分析服务（模拟）"""
    
    def process_video(self, video_path, task_data):
        """
        处理视频（模拟）
        
        Args:
            video_path: 视频文件路径
            task_data: 任务数据
            
        Returns:
            dict: 分析结果
        """
        try:
            # 模拟处理时间
            import random
            processing_time = random.uniform(5, 15)
            time.sleep(processing_time)
            
            # 生成模拟结果
            result = {
                'success': True,
                'processing_time_seconds': processing_time,
                'video_duration': 60.0,
                'players_detected': random.randint(8, 12),
                'analysis_summary': {
                    'total_actions': random.randint(100, 200),
                    'shooting_accuracy': random.uniform(0.3, 0.6),
                    'passing_accuracy': random.uniform(0.7, 0.9),
                    'key_insights': [
                        '球队在快攻方面表现突出',
                        '三分球命中率有待提高',
                        '防守篮板保护较好'
                    ]
                }
            }
            
            return result
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }


# 全局分布式分析管理器实例
distributed_analysis = DistributedVideoAnalysis()