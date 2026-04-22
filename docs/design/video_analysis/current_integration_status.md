# 视频分析模块当前接入现状

## 为什么补这份文档

当前视频分析模块已经从“只有模拟数据展示”推进到“任务链路、结果适配、失败回退、基础测试”都已经接上，但真实分析能力仍处于持续开发阶段。  
这份文档的目标是把当前代码里已经落地的部分说明清楚，方便后续继续开发、阶段性汇报和毕业设计答辩展示。

## 当前已经完成的内容

### 1. 任务链路已经打通

当前视频分析主链路位于：

- [core/views.py](D:/projects/basketball-club-system/core/views.py)
- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py)
- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py)
- [core/video_analysis/result_formatter.py](D:/projects/basketball-club-system/core/video_analysis/result_formatter.py)

当前链路的基本流程为：

1. 前端上传视频并创建视频分析记录
2. 后端任务进入 `processing`
3. 尝试读取视频信息、压缩视频、上传云存储
4. 调用 `BasketballAnalyzer` 执行真实分析
5. 将真实分析输出交给 `result_formatter.py`
6. 将统一后的结果写入 `detection_results` 和 `analysis_result`
7. 更新 `status`、`duration`、`resolution`、`completed_at`

### 2. 已引入结果适配层

当前新增了独立的结果适配层：

- [core/video_analysis/result_formatter.py](D:/projects/basketball-club-system/core/video_analysis/result_formatter.py)

适配层的职责是：

- 接收真实分析器输出
- 统一映射为当前前端页面可直接消费的 `detection_results` 结构
- 补齐前端当前依赖的关键字段
- 在字段缺失时提供保守默认值

当前已稳定输出的主要字段包括：

- `player_count`
- `action_count`
- `accuracy`
- `max_points`
- `max_assists`
- `max_rebounds`
- `team_field_goal_percentage`
- `three_point_percentage`
- `turnovers`
- `player_stats`
- `team_stats`
- `analysis_summary`
- `total_frames`
- `duration_seconds`
- `players_detected`

### 3. 任务层已补齐元数据落库

当前在 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py) 中，视频分析完成后会补齐以下字段：

- `status`
- `detection_results`
- `analysis_result`
- `duration`
- `resolution`
- `completed_at`

这意味着当前数据库记录已经不仅能保存分析结果，也能保存更完整的任务完成信息，便于后续展示和排查。

### 4. 已保留失败回退机制

当前仍然保留：

- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py) 中的 `_generate_simulated_result(...)`

当前策略是：

- 优先尝试真实分析
- 如果真实分析阶段抛出异常，则回退到模拟结果
- 回退后任务仍记为 `completed`
- 同时保留 `duration`、`resolution`、`completed_at`

这样做的目的不是替代真实分析，而是保证：

- 页面链路不中断
- 演示流程稳定
- 后续真实分析能力可以渐进替换，而不是一次性推翻

## 当前已经补充的测试

当前测试集中在：

- [core/tests.py](D:/projects/basketball-club-system/core/tests.py)

已覆盖的内容包括：

- `result_formatter.py` 默认输出结构
- 真实分析输出到前端结果结构的映射
- 非法输入时的默认兜底
- `analyze_video()` 成功链路的字段落库
- `analyze_video()` 失败后回退模拟结果的字段落库

当前可执行的验证命令：

```bash
python manage.py test core.tests
```

## 当前仍然是“保守接入”，不是完整真实分析

需要明确的是，当前阶段并不代表真实视频分析能力已经完整落地。

当前仍然存在的限制包括：

- `accuracy` 仍是保守占位值，不是严格评估指标
- 动作识别和战术识别能力还没有完全对齐业务展示需求
- 进度查询仍然不是基于真实任务进度
- 云存储和异步 worker 体系仍是简化接入
- 前端展示结构仍主要围绕现有统计卡片和球员表格

## 当前最适合的后续推进方向

在不破坏当前稳定性的前提下，后续建议按下面顺序继续推进：

1. 继续增强 `BasketballAnalyzer` 的真实输出质量
2. 让适配层逐步减少保守默认值
3. 补充更多围绕任务链路的测试
4. 再考虑真实进度、异步 worker 和性能优化

## 当前阶段总结

当前视频分析模块已经具备以下特征：

- 有真实分析入口
- 有结果适配层
- 有失败回退机制
- 有任务完成元数据落库
- 有基础测试保护

这意味着它已经从“演示型模拟页面”进入了“可继续企业化迭代的后端链路”阶段，但距离完整真实分析产品仍有一段开发距离。
