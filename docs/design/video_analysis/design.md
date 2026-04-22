# 视频分析模块设计文档

## 一、后端模型设计

### 1. VideoAnalysis 模型
```python
class VideoAnalysis(models.Model):
    """视频分析记录"""
    STATUS_CHOICES = [
        ('uploaded', '已上传'),
        ('processing', '分析中'),
        ('completed', '已完成'),
        ('failed', '分析失败'),
    ]
    
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='video_analyses')
    video_file = models.FileField('视频文件', upload_to='videos/')
    original_filename = models.CharField('原始文件名', max_length=255)
    file_size = models.IntegerField('文件大小(字节)', default=0)
    duration = models.FloatField('视频时长(秒)', null=True, blank=True)
    resolution = models.CharField('分辨率', max_length=20, null=True, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='uploaded')
    detection_results = models.JSONField('检测结果', null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='video_analyses')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    completed_at = models.DateTimeField('完成时间', null=True, blank=True)
    
    class Meta:
        db_table = 'video_analysis'
        verbose_name = '视频分析'
        verbose_name_plural = '视频分析'
    
    def __str__(self):
        return f"{self.match.event.name} - {self.match.team_a} vs {self.match.team_b}"
```

### 2. DetectionFrame 模型（可选，用于存储关键帧）
```python
class DetectionFrame(models.Model):
    """检测关键帧"""
    video_analysis = models.ForeignKey(VideoAnalysis, on_delete=models.CASCADE, related_name='frames')
    frame_number = models.IntegerField('帧编号')
    timestamp = models.FloatField('时间戳(秒)')
    image_path = models.CharField('图片路径', max_length=255)
    detection_data = models.JSONField('检测数据')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        db_table = 'detection_frame'
        verbose_name = '检测关键帧'
        verbose_name_plural = '检测关键帧'
        ordering = ['frame_number']
```

## 二、API接口设计

### 1. 管理员端API
- `GET /api/video-analysis/` - 获取所有视频分析记录
- `POST /api/video-analysis/` - 上传视频并开始分析
- `GET /api/video-analysis/{id}/` - 获取单个分析记录详情
- `DELETE /api/video-analysis/{id}/` - 删除分析记录
- `GET /api/video-analysis/{id}/frames/` - 获取关键帧列表
- `POST /api/video-analysis/{id}/retry/` - 重新分析

### 2. 教练端API
- `GET /api/coach/video-analysis/` - 获取教练相关球队的视频分析记录
- `GET /api/coach/video-analysis/{id}/` - 获取单个分析记录详情（只读）

## 三、前端页面设计

### 1. 管理员端页面
- `VideoAnalysisList.vue` - 视频分析列表页
- `VideoAnalysisUpload.vue` - 视频上传页
- `VideoAnalysisDetail.vue` - 分析结果详情页

### 2. 教练端页面
- `CoachVideoAnalysisList.vue` - 教练视频分析列表页
- `CoachVideoAnalysisDetail.vue` - 教练分析结果详情页

## 四、菜单导航更新

### 1. 管理员端菜单（Layout.vue）
```vue
<el-menu-item index="/admin/video-analysis">
  <el-icon><VideoCamera /></el-icon>
  <span>视频分析</span>
</el-menu-item>
```

### 2. 教练端菜单（Layout.vue）
```vue
<el-menu-item index="/coach/video-analysis">
  <el-icon><VideoCamera /></el-icon>
  <span>视频分析</span>
</el-menu-item>
```

## 五、核心功能流程

### 1. 视频上传流程
```
前端上传视频 → 后端保存文件 → 创建VideoAnalysis记录 → 
返回分析ID → 前端轮询状态 → 分析完成显示结果
```

### 2. YOLOv8检测流程（伪代码）
```python
def analyze_video(video_path):
    # 1. 加载YOLOv8模型
    model = YOLO('yolov8n.pt')
    
    # 2. 处理视频
    results = model(video_path, stream=True)
    
    # 3. 提取检测结果
    detection_data = []
    for frame_idx, result in enumerate(results):
        boxes = result.boxes
        if boxes:
            frame_data = {
                'frame': frame_idx,
                'timestamp': frame_idx / fps,
                'detections': []
            }
            for box in boxes:
                detection = {
                    'bbox': box.xyxy[0].tolist(),
                    'confidence': box.conf[0].item(),
                    'class_id': box.cls[0].item(),
                    'class_name': model.names[int(box.cls[0])]
                }
                frame_data['detections'].append(detection)
            detection_data.append(frame_data)
    
    # 4. 保存结果
    return detection_data
```

## 六、权限控制

### 1. 管理员权限
- 查看所有视频分析记录
- 上传视频
- 删除任何记录

### 2. 教练权限
- 只能查看自己球队相关的视频分析
- 只读权限，不能上传或删除

## 七、技术栈

### 后端
- Django REST Framework
- OpenCV（视频处理）
- YOLOv8（目标检测）
- Celery（异步任务处理）

### 前端
- Vue 3 + Element Plus
- Video.js（视频播放器）
- Canvas（检测框绘制）

## 八、文件存储策略

### 临时存储
- 视频文件：上传后分析，分析完成后删除
- 检测结果：存储在JSONField中
- 关键帧图片：可选存储，可配置自动清理

### 数据库
- 只存储元数据和检测结果
- 不存储原始视频文件