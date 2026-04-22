# 最小真实视频分析闭环设计

## 为什么先做“最小闭环”

当前项目的视频分析业务链路已经完整：

- 上传视频
- 创建分析记录
- 触发任务
- 轮询状态
- 查看结果

但真实视频分析能力还没有以“稳定可展示”的方式完全接入当前页面。

在这种情况下，最合理的策略不是一开始就追求完整战术分析，而是先实现一个最小真实分析闭环：

- 能读取视频
- 能跑基础检测
- 能生成可落库结果
- 能适配到当前前端结果协议
- 失败时仍能回退到模拟结果

这样可以在不破坏现有链路的前提下，尽快建立第一版真实分析能力，为后续增强留出空间。

## 当前可复用的基础能力

从现有代码看，已经具备以下可复用基础：

### 视频处理

- [core/video_analysis/video_processor.py](D:/projects/basketball-club-system/core/video_analysis/video_processor.py)

已具备：

- 打开视频
- 获取帧
- 获取视频信息
- 抽帧与基础预处理

### 目标检测

- [core/video_analysis/detector.py](D:/projects/basketball-club-system/core/video_analysis/detector.py)

已具备：

- YOLO 模型加载
- 单帧检测
- 批量检测
- 基础过滤

### 目标跟踪

- [core/video_analysis/tracker.py](D:/projects/basketball-club-system/core/video_analysis/tracker.py)

已具备：

- 人和球的轨迹跟踪
- 轨迹信息结构化输出

### 行为识别

- [core/video_analysis/behavior_recognizer.py](D:/projects/basketball-club-system/core/video_analysis/behavior_recognizer.py)

已具备：

- 传球
- 投篮
- 运球
- 篮板等规则识别雏形

### 主分析器

- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:23)

已具备：

- 分析主流程
- 统计信息生成
- 结果导出
- 进度信息

## 第三阶段的目标范围

本阶段的目标是“设计最小真实分析闭环”，而不是一次性完成完整算法。

### 本阶段建议做到

1. 真实读取视频并完成基础检测
2. 生成基础统计结果
3. 输出与当前前端兼容的核心字段
4. 保持现有任务流不变
5. 保留失败回退机制

### 本阶段暂时不做

1. 不追求完整战术分析
2. 不先重写前端页面
3. 不先引入复杂 worker/队列体系
4. 不先改成分布式分析主链路
5. 不先做高精度训练或模型优化

## 推荐的最小闭环定义

### 输入

- 一条已上传的视频文件路径
- 一条 `VideoAnalysis` 记录

### 处理步骤

1. 打开视频，读取基础信息
2. 对视频逐帧或按批处理
3. 执行基础目标检测
4. 执行基础目标跟踪
5. 生成最小统计结果
6. 交给结果适配层转换为当前页面可用结构

### 输出

最小输出建议覆盖以下字段：

```json
{
  "player_count": 0,
  "action_count": 0,
  "accuracy": 0.0,
  "max_points": 0,
  "max_assists": 0,
  "max_rebounds": 0,
  "team_field_goal_percentage": 0.0,
  "three_point_percentage": 0.0,
  "turnovers": 0,
  "player_stats": [],
  "team_stats": {
    "team_a": {},
    "team_b": {}
  },
  "actions_recognized": {},
  "analysis_summary": {
    "key_insights": [],
    "recommendations": []
  }
}
```

说明：

- 这份结构不是要求第一版全部做到“高质量”
- 而是要求第一版全部做到“结构稳定、可展示、可兼容”

## 推荐实现顺序

### 步骤 1：先跑通视频读取与检测

目标：

- 确认 `BasketballAnalyzer` 能稳定打开视频
- 确认 YOLO 检测可以返回结构化检测结果

本步骤成功标志：

- 能得到基础 `tracks` 或 `detections`

### 步骤 2：先生成最小统计结果

目标：

- 不先追求复杂动作和战术
- 先从现有 `tracks` / `statistics` 中提取最小可用信息

建议第一版优先可落地的值：

- `player_count`
- `action_count`
- `player_stats`
- `team_stats`
- `analysis_summary`

### 步骤 3：通过适配层补齐前端协议

目标：

- 把真实分析结果转换为当前前端稳定需要的字段集合

原则：

- 缺失值给默认值
- 先保证结构完整
- 再逐步提高字段真实性

### 步骤 4：任务链路接入

目标：

- 保持 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:13) 为主入口
- 成功时写真实结果
- 失败时写模拟回退结果

### 步骤 5：以页面展示为验收

目标：

- 最终不是只看算法函数能跑
- 而是要确认当前视频分析页面能正常展示结果

## 建议的第一版能力边界

为了控制风险，第一版真实分析建议做到下面这些即可：

### P0 必做

- 视频可读取
- 基础检测可执行
- 结果可落库
- 页面可展示
- 失败可回退

### P1 可做

- 轨迹统计
- 基础动作识别
- 简单摘要生成

### P2 后续再做

- 更可靠的命中率估算
- 更完整的球员技术统计
- 稳定战术识别
- 报告导出增强

## 当前最适合使用的主实现

建议继续围绕：

- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:23)

原因：

- 它已经串联了视频处理、检测、跟踪、行为识别、战术识别、统计和导出
- 比起切换到其他平行实现，沿现有主链路增强更稳妥

## 当前不建议优先推进的内容

以下内容目前不适合作为第三阶段重点：

- 直接切换到 `distributed_analysis.py`
- 重写全部结果结构
- 大规模前端重构
- 上 Celery + Redis 完整异步架构
- 高精度模型调优

这些都适合放到最小闭环跑通之后再推进。

## 第三阶段验收标准

本阶段完成的标志不是“功能已实现”，而是“最小闭环已经定义清楚”：

- 已明确第一版真实分析应该做到什么
- 已明确第一版暂时不做什么
- 已明确主实现继续沿 `BasketballAnalyzer`
- 已明确最小输入、处理步骤和目标输出
- 已明确第三阶段完成后的验收方式是“页面链路可展示”

## 对下一阶段的直接输入

下一阶段建议进入：

- 结果适配层设计

因为当前最关键的技术问题已经非常明确：

- 真实分析原始输出已经有雏形
- 但还缺少一个稳定映射到当前前端协议的适配层

