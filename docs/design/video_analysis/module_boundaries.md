# 视频分析模块职责边界

## 为什么要先梳理职责边界

当前视频分析模块已经具备完整业务链路：

- 上传视频
- 创建分析记录
- 触发分析任务
- 查询状态
- 查看结果

但从代码结构看，视频分析相关职责目前分散在多个位置：

- 接口层：`core/views.py`
- 流程编排层：`core/tasks.py`
- 算法实现层：`core/video_analysis/`
- 原型/备用方案：`core/distributed_analysis.py`

在继续开发真实视频分析之前，必须先明确每一层“应该做什么”和“不应该做什么”，否则后续功能一旦增加，代码会更容易耦合、难以测试，也会增加毕业设计演示时解释系统结构的难度。

## 当前代码中的职责分布

### 1. 接口层：`core/views.py`

当前相关入口：

- [core/views.py](D:/projects/basketball-club-system/core/views.py:488) `VideoAnalysisViewSet`
- [core/views.py](D:/projects/basketball-club-system/core/views.py:651) `CoachVideoAnalysisViewSet`
- [core/views.py](D:/projects/basketball-club-system/core/views.py:670) `ChunkedUploadViewSet`

当前承担的职责：

- 参数校验
- 权限判断
- 创建分析记录
- 调用 `process_video_async(...)` 触发任务
- 返回状态与结果接口
- 分片上传初始化、上传、合并

当前特点：

- 接口层整体职责基本合理
- 但 `status()` 中的进度计算仍是“基于时间的模拟进度”
- 上传、分析、状态查询目前都集中在同一个 `views.py` 文件中，代码量较大

### 2. 流程编排层：`core/tasks.py`

当前相关入口：

- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:13) `analyze_video(video_analysis_id)`
- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:487) `process_video_async(video_analysis_id)`

当前承担的职责：

- 查询分析记录
- 更新状态为 `processing`
- 压缩视频
- 上传云存储
- 调用真实分析器 `BasketballAnalyzer`
- 将真实分析结果转换为系统结果结构
- 失败时回退到模拟结果
- 保存最终结果

当前特点：

- `tasks.py` 已经是当前视频分析主编排入口
- 但它同时承担了：
  - 流程编排
  - 真实分析调用
  - 结果适配
  - 回退模拟
- 也就是说，当前 `tasks.py` 的职责偏重，后续最适合继续拆清层次

### 3. 真实分析层：`core/video_analysis/`

当前主链路实际使用：

- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:23) `BasketballAnalyzer`

当前已具备的组件概念：

- 视频处理：`video_processor.py`
- 检测：`detector.py`
- 跟踪：`tracker.py`
- 行为识别：`behavior_recognizer.py`
- 战术识别：`tactic_recognizer.py`
- 可视化：`visualizer.py`

当前特点：

- 这一层最适合作为后续真实视频分析的核心实现目录
- 结构上已经有明显的算法分层基础
- 主流程当前实际依赖的是 `BasketballAnalyzer`

### 4. 平行实现 / 原型代码

当前还存在两条未接入主链路的实现：

- [core/video_analysis/service.py](D:/projects/basketball-club-system/core/video_analysis/service.py:20) `VideoAnalysisService`
- [core/distributed_analysis.py](D:/projects/basketball-club-system/core/distributed_analysis.py:330) `DistributedVideoAnalysis`

当前判断：

- `core/video_analysis/service.py` 更像另一套视频分析服务封装雏形
- `core/distributed_analysis.py` 更像分布式分析原型或实验代码
- 它们目前不是主上传分析链路的一部分

结论：

- 当前主链路应继续围绕 `core/tasks.py + core/video_analysis/analyzer.py` 演进
- 不建议现阶段把主流程改接到 `distributed_analysis.py`

## 第二阶段的核心结论

### 结论 1：`views.py` 应保持为接口层

`core/views.py` 后续应该只负责：

- 请求接收
- 参数校验
- 权限校验
- 调用任务入口
- 返回标准响应

`views.py` 不应该继续增加以下内容：

- 真实分析算法逻辑
- 结果格式计算细节
- 大量统计转换逻辑
- 复杂任务状态管理

### 结论 2：`tasks.py` 应作为流程编排层

`core/tasks.py` 后续最适合保留为：

- 分析任务入口
- 状态流转控制
- 调用压缩、存储、真实分析、结果适配
- 异常处理与回退

建议 `tasks.py` 的定位是：

- orchestrator（编排器）

它应该调用别的模块完成工作，而不是把所有细节都继续堆在这里。

### 结论 3：`core/video_analysis/` 应作为真实分析实现层

后续真实视频分析的主体代码应继续落在：

- `core/video_analysis/`

建议这层负责：

- 视频读取
- 抽帧/逐帧处理
- 检测、跟踪、行为识别、战术识别
- 生成原始分析结果

这层不应该负责：

- Django 模型写库
- 接口权限控制
- HTTP 响应结构

### 结论 4：需要一个明确的“结果适配层”

当前最关键的问题不是“没有分析器”，而是：

- 真实分析输出结构
- 前端已消费的 `detection_results` 结构

这两者并不完全一致。

因此建议后续增加一个明确概念：

- result formatter / result adapter

它的职责是：

- 将真实分析原始输出转换为当前前端稳定协议
- 提供默认值
- 保持兼容模拟回退结构

当前这部分逻辑还写在：

- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py:136) `_generate_analysis_result(...)`

后续可以继续保留在 `tasks.py`，但更推荐逐步抽离为独立的结果适配模块。

## 推荐职责模型

建议后续按下面这套职责边界推进：

### A. API 层

位置：

- `core/views.py`

只负责：

- 接收请求
- 校验参数
- 权限控制
- 调用任务入口
- 返回响应

### B. Task / Orchestrator 层

位置：

- `core/tasks.py`

负责：

- 更新分析状态
- 控制主流程顺序
- 调用压缩服务
- 调用存储服务
- 调用真实分析服务
- 调用结果适配层
- 异常兜底与回退

### C. Analysis / Service 层

建议位置：

- `core/video_analysis/`

负责：

- 真实视频分析
- 原始分析结果生成

建议后续可逐步形成的概念：

- `analysis_service.py` 或保留 `analyzer.py`
- `result_formatter.py`
- `exceptions.py`
- `config.py`

### D. Fallback 层

建议位置：

- 暂时保留在 `core/tasks.py`

负责：

- 真实分析失败时生成兼容结果

说明：

- 当前回退机制不是问题，反而是保证系统稳定性的必要设计

## 当前推荐的后续接入位置

### 最适合继续扩展真实分析的位置

建议继续扩展：

- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py:23)

原因：

- 当前主链路已实际调用它
- 它已具备清晰的分析组件结构
- 继续沿着现有调用链开发，风险最小

### 最适合新增“结果适配层”的位置

短期建议：

- 先继续在 `core/tasks.py` 中保持适配入口不变

中期建议：

- 抽到 `core/video_analysis/` 下独立文件，例如：
  - `result_formatter.py`
  - 或 `adapters.py`

原因：

- 这样可以把“算法输出”和“业务展示结构”隔离开

### 不建议当前接入主链路的位置

当前不建议直接把主流程切到：

- `core/distributed_analysis.py`
- `core/video_analysis/service.py`

原因：

- 这两部分当前更像平行实验实现
- 与现有主链路耦合度较低
- 贸然切换会增加联调风险

## 第二阶段验收标准

本阶段完成的标准不是改代码，而是完成职责边界确认：

- 已明确 `views.py` 只做接口层
- 已明确 `tasks.py` 作为流程编排层
- 已明确 `core/video_analysis/` 作为真实分析实现层
- 已明确后续需要独立“结果适配层”
- 已确认当前主链路应继续围绕 `BasketballAnalyzer` 扩展
- 已确认 `distributed_analysis.py` 暂不进入主链路

## 对下一阶段的直接输入

下一阶段建议进入：

- 最小真实分析闭环设计

建议目标：

- 不改前端结构
- 先实现真实分析最小输出
- 再通过结果适配层映射成当前页面协议

