# 视频分析结果适配层设计

## 为什么需要结果适配层

当前项目已经形成了两套结构不同的结果形态：

### 1. 真实分析原始输出

当前主分析器 [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:569) 返回的核心结构包括：

- `video_info`
- `statistics`
- `tracks`
- `actions`
- `tactics`
- `is_analyzed`
- `progress`

### 2. 前端当前稳定依赖的展示协议

当前前端页面 [frontend/src/views/coach/VideoAnalysisPage.vue](D:/projects/basketball-club-system/frontend/src/views/coach/VideoAnalysisPage.vue:616) 实际依赖的是：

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

这两者并不天然一致。

因此，在继续推进真实视频分析之前，必须定义一个明确的“结果适配层”，把：

- 真实分析原始输出

稳定地转换成：

- 当前前端可直接展示的 `detection_results`

## 适配层的职责

结果适配层只负责一件事：

- 将真实分析结果映射为当前系统稳定协议

它不应该负责：

- 视频处理
- 模型推理
- Django 视图逻辑
- 数据库存取
- 权限校验

## 推荐位置

### 短期建议

短期为了最小改动，可以先保持适配入口仍由 `core/tasks.py` 调用。

也就是说：

- `tasks.py` 负责调用适配层
- 但适配逻辑本身应逐步从 `tasks.py` 中抽离

### 中期建议

建议新增独立文件，例如：

- `core/video_analysis/result_formatter.py`

或：

- `core/video_analysis/adapters.py`

推荐理由：

- 让分析算法和业务展示结构解耦
- 后续字段扩展时改动更集中
- 更方便测试和调试

## 推荐接口设计

建议未来适配层提供一个明确函数：

```python
def format_analysis_result(analysis_results: dict, video_analysis=None) -> dict:
    ...
```

输入：

- `analysis_results`
  - 来自 `BasketballAnalyzer.get_analysis_results()`
- `video_analysis`
  - 可选，用于补充上下文或日志

输出：

- 当前前端兼容的 `detection_results` 结构

## 输入结构来源

当前可用输入字段主要有：

### A. `video_info`

可能包含：

- `width`
- `height`
- `fps`
- `frame_count`
- `duration`
- `resolution`

### B. `statistics`

当前 [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:430) 生成的统计信息包括：

- `detection_stats`
- `tracking_stats`
- `action_stats`
- `tactic_stats`
- `total_frames_processed`
- `total_tracks_identified`
- `total_actions_recognized`
- `total_tactics_recognized`

### C. `tracks`

当前 `tracks` 是轨迹对象字典列表，可用于：

- 估算球员数
- 生成球员列表
- 生成球员基本统计占位

### D. `actions`

当前 `actions` 是动作字典列表，可用于：

- 统计动作总数
- 汇总动作类别计数
- 生成简要洞察

### E. `tactics`

当前 `tactics` 可作为后续扩展字段使用，但第一版不建议强依赖。

## 输出结构目标

适配后的目标结构建议保持如下：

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
  },
  "total_frames": 0,
  "duration_seconds": 0,
  "players_detected": 0
}
```

## 字段映射建议

### 1. 概览统计字段

| 目标字段 | 建议来源 | 说明 |
| --- | --- | --- |
| `player_count` | `len(tracks)` 或 `statistics.total_tracks_identified` | 第一版建议优先取轨迹数 |
| `action_count` | `len(actions)` 或 `statistics.total_actions_recognized` | 第一版建议优先取动作列表长度 |
| `accuracy` | 暂用估算值或默认值 | 第一版可先给固定值或保守估算值 |

说明：

- `accuracy` 当前真实分析里没有天然精确指标
- 第一版建议不要伪造复杂准确率，只需保持字段存在并可解释

### 2. 技术分析卡片字段

| 目标字段 | 第一版建议 | 说明 |
| --- | --- | --- |
| `max_points` | 从 `player_stats` 取最大值 | 若无则为 0 |
| `max_assists` | 从 `player_stats` 取最大值 | 若无则为 0 |
| `max_rebounds` | 从 `player_stats` 取最大值 | 若无则为 0 |
| `team_field_goal_percentage` | 从 `team_stats` 聚合或默认值 | 第一版允许保守值 |
| `three_point_percentage` | 从 `team_stats` 聚合或默认值 | 第一版允许保守值 |
| `turnovers` | 从 `team_stats` 聚合或默认值 | 第一版允许保守值 |

说明：

- 这组字段主要是为了兼容当前前端卡片
- 第一版重点是“结构稳定”，不要求全部都是真实高精度值

### 3. `player_stats`

建议适配层统一补齐每个球员对象的结构：

```json
{
  "player_number": 0,
  "player_name": "",
  "team": "team_a",
  "points": 0,
  "rebounds": 0,
  "assists": 0,
  "steals": 0,
  "blocks": 0,
  "field_goal_made": 0,
  "field_goal_attempted": 0,
  "three_point_made": 0,
  "three_point_attempted": 0,
  "free_throw_made": 0,
  "free_throw_attempted": 0,
  "field_goal_percentage": 0.0
}
```

特别说明：

- 当前前端直接读取 `field_goal_percentage`
- 所以后端适配层必须统一补齐这个字段
- 即使第一版只能根据 `made / attempted` 计算，也必须返回

### 4. `team_stats`

建议保持当前结构不变：

```json
{
  "team_a": {
    "points": 0,
    "field_goal_percentage": 0.0,
    "three_point_percentage": 0.0,
    "free_throw_percentage": 0.0,
    "rebounds": 0,
    "assists": 0,
    "turnovers": 0,
    "steals": 0,
    "blocks": 0
  },
  "team_b": {
    "points": 0,
    "field_goal_percentage": 0.0,
    "three_point_percentage": 0.0,
    "free_throw_percentage": 0.0,
    "rebounds": 0,
    "assists": 0,
    "turnovers": 0,
    "steals": 0,
    "blocks": 0
  }
}
```

### 5. `actions_recognized`

建议将动作列表转换为按类型汇总的计数字典，例如：

```json
{
  "shooting": 10,
  "passing": 20,
  "dribbling": 15,
  "rebounding": 6
}
```

这是当前前端和后续报告都比较容易消费的结构。

### 6. `analysis_summary`

建议适配层统一输出：

```json
{
  "key_insights": [],
  "recommendations": []
}
```

第一版建议生成方式：

- 根据动作数量生成简单洞察
- 根据投篮、传球、篮板、失误等简单规则生成建议
- 没有可分析数据时也返回空数组，而不是缺字段

## 第一版推荐适配策略

为了降低实现风险，第一版推荐使用以下策略：

### 原则 1：优先保证字段存在

如果某个真实统计暂时无法准确推导：

- 返回默认值
- 不要省略字段

### 原则 2：优先兼容当前页面

适配层目标不是“最优雅的算法输出结构”，而是：

- 让当前 `VideoAnalysisPage.vue` 不用大改也能展示真实结果

### 原则 3：保留向后兼容字段

以下字段建议继续保留：

- `total_frames`
- `duration_seconds`
- `players_detected`

这样后续调试更方便，也不会破坏现有回退结构风格。

## 建议的实现步骤

### 步骤 1

保留当前 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:136) 调用入口不变。

### 步骤 2

将 `_generate_analysis_result(...)` 的逻辑逐步改造成“纯适配层逻辑”。

### 步骤 3

后续再把它抽离成独立文件，例如：

- `core/video_analysis/result_formatter.py`

### 步骤 4

让模拟回退也尽量与适配层输出协议保持一致。

## 建议的验收标准

结果适配层设计完成后的目标应该是：

- 真实分析输出与前端展示协议完成映射定义
- 当前页面依赖字段全部有来源或默认值
- `field_goal_percentage` 等缺失字段已被明确要求补齐
- 适配层可独立演进，不需要把逻辑继续堆在 `views.py`

## 对下一阶段的直接输入

下一阶段如果进入实现，应优先做：

1. 创建结果适配层文件或明确适配函数
2. 将真实分析输出映射为稳定协议
3. 保持任务层回退机制不变

