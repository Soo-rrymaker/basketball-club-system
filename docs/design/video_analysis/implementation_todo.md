# 视频分析实现任务拆分

## 为什么要先做实现任务拆分

前面几个阶段已经完成了以下工作：

- 冻结结果字段协议
- 冻结模块职责边界
- 明确最小真实分析闭环
- 明确结果适配层设计

现在进入真正编码前，最重要的不是立刻大改代码，而是把后续实现拆成：

- 可独立开发的小任务
- 可独立提交的小步骤
- 可独立验收的小里程碑

这样后续开发会更稳，也更适合毕业设计过程记录和面试展示。

## 总体开发目标

在不破坏当前业务链路的前提下，逐步把真实视频分析接入现有系统，并保证：

- 前端页面结构基本不变
- 失败时仍可回退模拟结果
- 现有上传与查看流程继续可用

## 推荐实施顺序

### 任务 1：补齐结果适配层骨架

目标：

- 为真实分析输出增加统一适配入口

建议动作：

- 在 `core/video_analysis/` 下新增结果适配文件
- 先只定义函数结构与输出模板
- 不急着一次性算准所有统计字段

建议文件：

- `core/video_analysis/result_formatter.py`

建议函数：

- `format_analysis_result(analysis_results, video_analysis=None)`
- `build_default_result()`
- `format_player_stats(...)`
- `format_team_stats(...)`
- `format_action_summary(...)`
- `format_analysis_summary(...)`

建议提交：

- `feat: add video analysis result formatter skeleton`

### 任务 2：接通真实分析输出与适配层

目标：

- 让 `BasketballAnalyzer.get_analysis_results()` 的结果能稳定进入适配层

建议动作：

- 保持 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:136) 为入口
- 将当前 `_generate_analysis_result(...)` 逐步改为调用适配层
- 不改变 `process_video_async(...)` 对外入口

建议修改文件：

- `core/tasks.py`
- `core/video_analysis/result_formatter.py`

建议提交：

- `refactor: route analyzer output through result formatter`

### 任务 3：先做最小可用字段映射

目标：

- 优先保证页面必需字段全部存在

第一批必须补齐的字段：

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

建议策略：

- 有真实值就用真实值
- 没有可靠值就给默认值
- 先保证结构稳定，再逐步提高精度

建议修改文件：

- `core/video_analysis/result_formatter.py`

建议提交：

- `feat: map minimum analyzer fields to frontend result schema`

### 任务 4：补齐 `player_stats` 的兼容字段

目标：

- 解决当前前端表格依赖 `field_goal_percentage`，但后端未稳定提供的问题

建议动作：

- 对每个球员对象统一补齐：
  - `field_goal_percentage`
  - `points`
  - `rebounds`
  - `assists`
  - `steals`
  - `blocks`
- 允许第一版先通过基础公式或默认值生成

建议修改文件：

- `core/video_analysis/result_formatter.py`

建议提交：

- `fix: add compatible player stat fields for analysis result table`

### 任务 5：补齐任务层状态与结果写入

目标：

- 让真实结果写库路径清晰稳定

建议动作：

- 保持 `tasks.py` 中的状态流不变
- 成功时写入真实适配结果
- 失败时继续写入模拟回退结果
- 补充更清晰的日志

建议修改文件：

- `core/tasks.py`

建议提交：

- `refactor: stabilize task flow for real and fallback analysis results`

### 任务 6：校正结果记录中的视频基础信息

目标：

- 让结果页中的 `duration`、`resolution`、`completed_at` 更可信

建议动作：

- 将真实分析得到的 `video_info` 回填到 `VideoAnalysis` 模型相关字段
- 至少保证：
  - `duration`
  - `resolution`
  - `completed_at`

建议修改文件：

- `core/tasks.py`

建议提交：

- `feat: persist analyzed video metadata to video analysis record`

### 任务 7：验证前端展示闭环

目标：

- 不改前端页面结构的前提下，确认真实结果能正常展示

建议验证点：

- 结果弹窗能打开
- 三个统计卡不报错
- 技术指标卡不报错
- 球员统计表能正常渲染
- 缺失值时页面显示 `--` 或 `0`

建议文件：

- 先不改前端逻辑，优先验证现有页面
- 如确实需要，再最小修补：
  - `frontend/src/views/coach/VideoAnalysisPage.vue`

建议提交：

- `fix: align analysis result rendering with formatter output`

### 任务 8：增强日志与调试能力

目标：

- 提高联调效率

建议动作：

- 区分日志阶段：
  - 视频压缩
  - 上传云存储
  - 真实分析
  - 结果适配
  - 回退模拟
- 记录失败原因
- 明确标记结果来源：`real` 或 `fallback`

建议修改文件：

- `core/tasks.py`
- `core/video_analysis/result_formatter.py`

建议提交：

- `refactor: improve logging for video analysis pipeline`

## 推荐文件级实施路线

### 第一批文件

优先改动：

- `core/video_analysis/result_formatter.py`
- `core/tasks.py`

原因：

- 这两处最直接影响真实结果接入
- 不需要先动前端
- 不需要先重构分析器

### 第二批文件

按需要补动：

- `core/video_analysis/analyzer.py`

原因：

- 如果现有 `get_analysis_results()` 输出不足，再补字段
- 不建议一开始大改分析器整体结构

### 第三批文件

仅在必要时小改：

- `frontend/src/views/coach/VideoAnalysisPage.vue`

原因：

- 当前策略是后端优先兼容前端
- 前端应尽量少动

## 推荐里程碑

### 里程碑 A：适配层落地

完成标志：

- 已新增适配文件
- 已有统一格式化入口

### 里程碑 B：真实结果可写库

完成标志：

- 成功分析时可写入兼容结构
- 页面可读取 `detection_results`

### 里程碑 C：前端稳定展示

完成标志：

- 结果弹窗可正常展示
- 表格和统计卡可正常渲染

### 里程碑 D：回退和日志稳定

完成标志：

- 失败时稳定回退
- 日志清晰可调试

## 推荐提交顺序

建议按下面顺序提交：

1. `feat: add video analysis result formatter skeleton`
2. `refactor: route analyzer output through result formatter`
3. `feat: map minimum analyzer fields to frontend result schema`
4. `fix: add compatible player stat fields for analysis result table`
5. `refactor: stabilize task flow for real and fallback analysis results`
6. `feat: persist analyzed video metadata to video analysis record`
7. `fix: align analysis result rendering with formatter output`
8. `refactor: improve logging for video analysis pipeline`

## 当前最推荐的实际编码起点

如果下一步开始写代码，最推荐从这里开始：

1. 新建 `core/video_analysis/result_formatter.py`
2. 在里面先写“默认输出模板”
3. 再把 `core/tasks.py` 的 `_generate_analysis_result(...)` 接到这个模板上

这样可以最小改动打通第一步。

