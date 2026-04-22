# 项目阶段性迭代记录

## 为什么补这份文档

当前项目已经从“代码可运行但仓库不够规范”的状态，逐步整理到“仓库规范化、Git 流程明确、视频分析模块具备工程接入基础”的阶段。  
为了方便后续毕业设计撰写、阶段汇报、答辩展示和自我复盘，需要把这一阶段已经完成的内容收敛成一份简洁的迭代记录。

## 当前阶段定位

当前阶段可以概括为：

- 完成项目仓库工程化初始化
- 建立基础 Git 工作流
- 完成视频分析模块的接入准备与保守落地
- 保持现有业务代码可运行
- 暂不激进改造真实视频分析能力

## 已完成事项

### 一、仓库工程化初始化

已完成内容：

- 新增项目级 `.gitignore`
- 明确忽略本地数据库、媒体文件、构建产物、IDE 文件和备份目录
- 重写根目录 `README.md`
- 整理 `docs/README.md`
- 保留并整理现有 `docs/` 文档体系

这一部分的目标是：

- 让仓库更适合持续开发
- 让项目更适合毕业设计展示
- 避免把本地运行产物纳入版本管理

### 二、Git 企业化基础流程

已完成内容：

- 处理 `frontend/.git`，将前端纳入主仓库统一管理
- 完成仓库初始化提交
- 将默认分支调整为 `main`
- 创建 `dev`
- 创建 `feature/video-analysis`
- 新增 Git 规范文档

当前建议分支模型为：

- `main`：稳定、展示用版本
- `dev`：日常开发集成分支
- `feature/video-analysis`：视频分析功能开发分支

### 三、视频分析模块前期设计整理

已完成的设计文档包括：

- [视频分析结果字段协议](D:/projects/basketball-club-system/docs/design/video_analysis/result_schema.md)
- [视频分析模块职责边界](D:/projects/basketball-club-system/docs/design/video_analysis/module_boundaries.md)
- [最小真实视频分析闭环设计](D:/projects/basketball-club-system/docs/design/video_analysis/minimum_pipeline_plan.md)
- [视频分析结果适配层设计](D:/projects/basketball-club-system/docs/design/video_analysis/result_adapter_design.md)
- [视频分析实现任务拆分](D:/projects/basketball-club-system/docs/design/video_analysis/implementation_todo.md)

这一阶段的目标是：

- 先把前端依赖字段冻结
- 先把职责边界讲清楚
- 先把开发顺序拆成可执行任务

### 四、视频分析模块保守接入

已完成内容：

- 新增结果适配层：
  - [core/video_analysis/result_formatter.py](D:/projects/basketball-club-system/core/video_analysis/result_formatter.py)
- `core/tasks.py` 已统一通过适配层处理真实分析结果
- 已补齐任务完成后的 `duration`、`resolution`、`completed_at` 落库
- 已保留真实分析失败后的模拟结果回退机制
- 已删除任务层旧的结果拼装辅助函数

当前这部分的特点是：

- 不改前端展示结构
- 不推翻现有任务主链路
- 不删除模拟结果兜底
- 用最小改动把真实分析接入能力先搭起来

### 五、基础测试补充

已完成内容：

- 在 [core/tests.py](D:/projects/basketball-club-system/core/tests.py) 中新增测试
- 覆盖结果适配层默认结构
- 覆盖真实分析结果映射
- 覆盖 `analyze_video()` 成功链路
- 覆盖 `analyze_video()` 失败回退链路

当前推荐验证命令：

```bash
python manage.py test core.tests
```

## 当前阶段形成的成果

到目前为止，项目已经形成以下成果：

- 仓库更规范，适合继续维护
- Git 分支使用方式清晰
- 文档体系比原来更完整
- 视频分析模块不再只是“前端展示模拟数据”
- 后端已具备真实分析入口、结果适配和失败回退能力
- 基础测试已经开始覆盖关键链路

## 当前仍然保留的保守策略

为了保证项目稳定性，当前仍保留以下策略：

- 不大规模重构现有业务模块
- 不先改前端页面结构
- 不先拆复杂异步 worker
- 不先删除模拟结果逻辑
- 不夸大真实视频分析能力

这些策略的目的是：

- 保证当前版本仍可运行
- 让后续开发可以小步推进
- 降低毕业设计项目后期改崩的风险

## 当前阶段之后的推荐方向

后续如果继续保守推进，建议顺序如下：

1. 持续补充文档和测试
2. 逐步增强 `BasketballAnalyzer` 的真实输出
3. 逐步减少适配层中的默认占位字段
4. 再考虑真实进度、任务队列和性能优化

## 适合在答辩中如何描述这一阶段

可以这样概括这一阶段的工作：

“我先没有直接重写业务代码，而是先把项目做了工程化整理，包括仓库规范、Git 工作流、文档体系和视频分析模块的接入准备。然后在不破坏现有系统可运行性的前提下，为视频分析模块增加了结果适配层、失败回退机制和基础测试，使它从演示型功能逐步过渡到可持续迭代的工程模块。”

## 一句话总结

这一阶段的核心成果不是“算法已经做完”，而是“项目已经具备了继续稳定开发真实视频分析能力的工程基础”。
