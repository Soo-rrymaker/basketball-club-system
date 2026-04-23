# 视频分析最小闭环阶段总结

## 为什么补这份文档

当前视频分析模块已经从“只有上传、任务触发和模拟结果展示”推进到“真实分析主链可以在大视频样本上稳定跑通，并产出基础动作结果”的阶段。  
这份文档的目的，是把这一轮真正完成的工程成果收成一页，方便：

- 阶段性提交说明
- 毕业设计过程描述
- 答辩展示时解释“真实分析做到什么程度了”
- 后续继续开发时快速接上当前上下文

## 当前阶段目标

这一阶段的目标不是做完整的视频分析产品，而是先稳定“真实分析最小闭环”：

- 保留现有上传、任务、结果展示链路
- 不推翻当前前端页面结构
- 优先让真实视频分析结果可以稳定落到 `detection_results`
- 真实分析失败时仍然可以 fallback 到模拟结果
- 尽量在真实样本上产出可解释的基础动作结果

## 本阶段已经完成的核心能力

### 1. 主链路已经收敛

当前继续开发只围绕主链路进行，没有扩散到平行原型实现：

- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py)
- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py)
- [core/video_analysis/result_formatter.py](D:/projects/basketball-club-system/core/video_analysis/result_formatter.py)
- [core/video_analysis/detector.py](D:/projects/basketball-club-system/core/video_analysis/detector.py)
- [core/video_analysis/tracker.py](D:/projects/basketball-club-system/core/video_analysis/tracker.py)
- [core/video_analysis/behavior_recognizer.py](D:/projects/basketball-club-system/core/video_analysis/behavior_recognizer.py)
- [core/video_analysis/tactic_recognizer.py](D:/projects/basketball-club-system/core/video_analysis/tactic_recognizer.py)

没有继续扩展这些文件：

- `core/video_analysis/analysis.py`
- `core/video_analysis/detection.py`
- `core/video_analysis/tracking.py`
- `core/video_analysis/service.py`
- `core/video_analysis/visualization.py`

### 2. 大视频真实分析主链已可运行

任务层现在会根据视频规模自动选择采样策略，而不是对所有视频一律逐帧处理。

当前已落地能力：

- 根据视频大小和时长自动生成分析配置
- 大视频默认走保守采样
- 在粗采样基础上，针对疑似关键帧做局部加密采样
- 采样策略、采样间隔、批大小会写入结果 metadata

这意味着当前主链已经具备面向真实大视频样本的基础可运行性。

### 3. 跟踪层已适配稀疏采样

这是这一轮里非常关键的一步。

当前已完成：

- `tracker.update(...)` 已改为优先使用真实 `frame_index`
- 跟踪器不再把“第几次 update”误当作真实帧号
- `max_age` 已改成基于当前采样跨度自适应的 `current_max_gap`
- 历史轨迹片段不会再被立即清理掉
- 行为识别和结果输出可以读取包含历史片段的轨迹集合

这一点直接改善了稀疏采样下的轨迹延续问题，也是后续动作识别能开始产出结果的前提。

### 4. 行为识别已具备稀疏轨迹兜底能力

当前动作识别不再只依赖“连续而完整的篮球轨迹”。

本阶段已新增的保守识别策略包括：

- 当标准动作识别为空时，尝试用稀疏轨迹推断 `dribble / pass / shoot`
- 将多个单点或短片段篮球轨迹整理成按时间排序的弱观测序列
- 支持从碎片化篮球轨迹中推断传球关系
- 支持“传球后形成投篮窗口”的低置信度 `shoot` 候选
- 行为识别器已改为跟随真实视频尺寸，而不是固定 `640x480`
- 篮筐参考位置已支持上下双篮筐

### 5. 结果适配层已能表达真实动作结果

当前 `result_formatter.py` 已经不只是做字段补齐，而是能把真实动作结果更自然地转成前端现有结构。

已完成的适配增强包括：

- 将 `pass / shoot / dribble` 汇总为前端可直接展示的 `actions_recognized`
- 将轨迹中的 `action_counts` 透传进 `player_stats`
- 球员统计不再简单取前 10 条轨迹，而是先按重要性排序再截取
- 在“有动作但 box score 仍较稀疏”的情况下，也能生成更可读的 `analysis_summary`
- `player_highlights` 已能根据动作角色生成摘要，不再只依赖得分、助攻、篮板

## 真实样本验证结果

当前已经对仓库中的本地大视频样本做过真实 smoke。

在当前保守采样策略下，样本验证已经能够稳定得到：

- 真实分析成功完成
- 基础检测和轨迹结果可用
- `pass` 动作可识别
- `shoot` 动作可识别
- formatter 能把这两个动作转换成前端稳定结构

当前真实样本的代表性结果可以概括为：

- `actions_recognized = {"passing": 1, "shooting": 1}`
- `analysis_summary` 中会提到：
  - 某球员承担主要终结尝试
  - 某球员承担更多传球发起任务
- `player_highlights` 中也会保留动作驱动的球员角色摘要

这说明当前模块已经不是“只有检测，没有业务意义上的输出”，而是已经可以给出基础可解释结果。

## 任务层当前保证了什么

当前 [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py) 已经保证：

- 真实分析成功时写入真实结果
- 真实结果为空或无效时自动 fallback
- 真实分析异常时自动 fallback
- 结果会带统一 metadata
- 结果会带 `source / fallback_used / stage / completed_at / failure_reason`
- 采样策略和分析器运行信息会进入 metadata

也就是说，当前不仅分析器能跑，任务链路本身也已经具备企业里常见的“降级可运行”特征。

## 当前仍然保留的限制

为了保证闭环稳定，这一阶段仍然保留了几个明确限制：

- 当前动作识别仍以保守规则和弱推断为主
- `shoot` 结果目前仍然可能是低置信度候选，而不是高精度战术级判断
- 前端页面结构没有大改，仍然依赖现有展示框架
- `accuracy` 仍然是保守估算值，不是严格评测指标
- 当前还没有真正拆成异步 worker / 队列体系
- 当前结果已可展示，但还不能宣称达到完整产品级分析能力

## 当前阶段可以如何准确描述

比较稳妥的说法是：

“当前视频分析模块已经完成真实分析最小闭环。系统可以对真实视频进行采样分析，得到基础检测、轨迹和少量动作结果，并将结果稳定落入现有业务链路；在真实分析失败或结果无效时，系统会自动回退到模拟结果，以保证展示链路稳定。”

不建议夸大为：

- 已完成高精度完整战术分析
- 已完成生产级视频分析系统
- 已完成高可靠异步分布式推理体系

## 当前最适合作为阶段成果的总结

这一阶段最重要的成果不是“算法已经做完”，而是：

- 真实分析主链已经收敛
- 大视频分析已经可以保守运行
- 稀疏采样场景下的轨迹和动作识别开始可用
- 任务层、结果适配层、前端依赖结构已经打通
- 当前版本已经具备继续小步迭代真实分析能力的工程基础

一句话总结：

当前视频分析模块已经从“工程接入准备阶段”进入“真实分析最小闭环可运行阶段”。
