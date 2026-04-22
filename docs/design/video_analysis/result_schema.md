# 视频分析结果字段协议

## 为什么先冻结字段协议

当前视频分析页面已经可以完成上传、触发分析、轮询状态和查看结果，但前端实际展示依赖的是一组固定字段。

在继续开发真实视频分析能力之前，必须先明确：

- 前端页面当前真正依赖哪些字段
- 哪些字段是必须保持稳定的
- 当前“真实分析结果”和“模拟回退结果”之间有哪些差异

只有先冻结这份结果协议，后续在 `core/video_analysis/` 中替换真实分析逻辑时，才能尽量不改动现有页面结构，降低联调风险。

## 当前结果来源

### 1. 前端消费入口

教练端页面通过以下接口读取结果：

- `GET /api/video-analysis/{id}/results/`

前端页面位置：

- [frontend/src/views/coach/VideoAnalysisPage.vue](D:/projects/basketball-club-system/frontend/src/views/coach/VideoAnalysisPage.vue)

### 2. 后端结果生成入口

当前后端有两类结果来源：

- 真实分析结果转换：
  - [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:136) `_generate_analysis_result(...)`
- 模拟回退结果：
  - [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:188) `_generate_simulated_result(...)`

## 前端当前实际依赖的字段

前端页面真正消费的不是完整分析原始数据，而是下面这组字段。

### A. 结果对象外层字段

这些字段来自接口返回的分析记录本身，而不是 `detection_results` 内部：

| 字段 | 是否必需 | 用途 |
| --- | --- | --- |
| `id` | 必需 | 标识当前分析记录 |
| `match_info.event_name` | 必需 | 结果弹窗标题 |
| `match_info.team_a` | 必需 | 比赛对阵信息 |
| `match_info.team_b` | 必需 | 比赛对阵信息 |
| `match_info.match_time` | 必需 | 比赛时间展示 |
| `duration` | 建议保留 | 比赛摘要中的视频时长 |
| `resolution` | 建议保留 | 比赛摘要中的视频分辨率 |
| `completed_at` | 建议保留 | 分析完成时间展示 |
| `detection_results` | 必需 | 页面主要展示数据入口 |

### B. `detection_results` 内层字段

#### 1. 概览统计字段

| 字段 | 是否必需 | 前端用途 |
| --- | --- | --- |
| `player_count` | 必需 | “检测到的球员”统计卡 |
| `action_count` | 必需 | “检测到的动作”统计卡 |
| `accuracy` | 必需 | “分析准确率”统计卡 |

#### 2. 技术分析卡片字段

| 字段 | 是否必需 | 前端用途 |
| --- | --- | --- |
| `max_points` | 必需 | 关键指标卡片 |
| `max_assists` | 必需 | 关键指标卡片 |
| `max_rebounds` | 必需 | 关键指标卡片 |
| `team_field_goal_percentage` | 必需 | 关键指标卡片 |
| `three_point_percentage` | 必需 | 关键指标卡片 |
| `turnovers` | 必需 | 关键指标卡片 |

#### 3. 球员统计表字段

前端当前会直接读取：

- `detection_results.player_stats`

其子项当前建议至少稳定以下字段：

| 字段 | 是否必需 | 前端用途 |
| --- | --- | --- |
| `player_name` | 必需 | 球员表格显示 |
| `team` | 必需 | 球队归属 |
| `points` | 必需 | 得分列 |
| `rebounds` | 必需 | 篮板列 |
| `assists` | 必需 | 助攻列 |
| `steals` | 必需 | 抢断列 |
| `blocks` | 必需 | 盖帽列 |
| `field_goal_percentage` | 建议补齐 | 命中率列 |

补充说明：

当前模拟回退结果中的 `player_stats` 只包含：

- `field_goal_made`
- `field_goal_attempted`
- `three_point_made`
- `three_point_attempted`
- `free_throw_made`
- `free_throw_attempted`

但前端表格列读取的是 `field_goal_percentage`。  
也就是说，当前这个字段实际上并没有被后端稳定提供，后续真实分析接入时建议统一补齐。

#### 4. 详细结果字段

| 字段 | 是否必需 | 当前用途 |
| --- | --- | --- |
| `team_stats` | 建议保留 | 结果详情与后续扩展 |
| `analysis_summary.key_insights` | 建议保留 | 后续报告/总结展示 |
| `analysis_summary.recommendations` | 建议保留 | 后续报告/总结展示 |
| `actions_recognized` | 建议保留 | 后续动作分析扩展 |

#### 5. 向后兼容字段

| 字段 | 是否必需 | 当前用途 |
| --- | --- | --- |
| `total_frames` | 可选 | 调试/向后兼容 |
| `duration_seconds` | 可选 | 调试/向后兼容 |
| `players_detected` | 可选 | 调试/向后兼容 |

## 当前结果协议的关键结论

### 结论 1：前端当前依赖的是“回退模拟结果”的字段风格

当前页面明确依赖的字段包括：

- `player_count`
- `action_count`
- `accuracy`
- `max_points`
- `max_assists`
- `max_rebounds`
- `team_field_goal_percentage`
- `three_point_percentage`
- `turnovers`

这些字段是 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:188) 的模拟回退结果明确提供的。

### 结论 2：当前真实结果转换函数尚未完全对齐页面需求

[core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:136) 的 `_generate_analysis_result(...)` 当前主要返回：

- `total_frames`
- `duration_seconds`
- `players_detected`
- `actions_recognized`
- `team_stats`
- `player_stats`
- `analysis_summary`

它没有稳定提供前端当前依赖的这些字段：

- `player_count`
- `action_count`
- `accuracy`
- `max_points`
- `max_assists`
- `max_rebounds`
- `team_field_goal_percentage`
- `three_point_percentage`
- `turnovers`

这意味着：

- 继续开发真实视频分析前，必须先把“真实结果适配层”设计清楚
- 否则一旦真实分析成功返回，前端展示会出现字段缺失或显示异常

### 结论 3：第一阶段应将前端协议定义为稳定目标

为了最小化改动，建议后续真实分析统一适配成下面这份稳定结构，而不是先改前端：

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

## 第一阶段验收标准

本阶段完成的标准不是实现真实分析，而是完成“协议冻结”：

- 已明确前端实际依赖字段
- 已区分必需字段与可扩展字段
- 已识别当前真实结果与模拟结果之间的结构差异
- 已确认后续真实分析应适配到当前前端协议，而不是直接替换页面结构

## 对下一阶段的直接输入

下一阶段建议围绕下面两个动作展开：

1. 设计结果适配层
   - 将真实分析输出映射成当前前端协议

2. 明确模块职责边界
   - `views.py` 负责接口
   - `tasks.py` 负责流程编排与回退
   - `core/video_analysis/` 负责真实分析

