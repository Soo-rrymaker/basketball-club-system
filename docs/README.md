# 文档中心

## 为什么要整理文档

当前项目已经具备一定业务规模，后续还会继续开发视频分析能力。为了让项目更适合持续维护、毕业设计答辩和面试展示，文档目录需要承担两个作用：

- 帮助快速理解系统结构和功能边界
- 为后续开发、部署和工程化整理预留统一入口

## 当前文档结构

### `architecture/`

用于存放系统架构与技术实现说明，例如：

- 系统整体架构
- 技术栈说明
- 部署方案

### `requirements/`

用于存放需求相关文档，例如：

- 业务需求
- 功能需求
- 非功能需求

### `design/video_analysis/`

用于存放视频分析模块设计资料，例如：

- 模块设计说明
- 当前实现情况报告

## 已有文档

- [系统架构概览](D:/projects/basketball-club-system/docs/architecture/overview.md)
- [技术栈说明](D:/projects/basketball-club-system/docs/architecture/tech-stack.md)
- [部署说明](D:/projects/basketball-club-system/docs/architecture/deployment.md)
- [视频分析设计文档](D:/projects/basketball-club-system/docs/design/video_analysis/design.md)
- [视频分析实现报告](D:/projects/basketball-club-system/docs/design/video_analysis/implementation_report.md)
- [视频分析结果字段协议](D:/projects/basketball-club-system/docs/design/video_analysis/result_schema.md)
- [视频分析模块职责边界](D:/projects/basketball-club-system/docs/design/video_analysis/module_boundaries.md)
- [最小真实视频分析闭环设计](D:/projects/basketball-club-system/docs/design/video_analysis/minimum_pipeline_plan.md)
- [视频分析结果适配层设计](D:/projects/basketball-club-system/docs/design/video_analysis/result_adapter_design.md)
- [视频分析实现任务拆分](D:/projects/basketball-club-system/docs/design/video_analysis/implementation_todo.md)
- [视频分析模块当前接入现状](D:/projects/basketball-club-system/docs/design/video_analysis/current_integration_status.md)
- [业务需求文档](D:/projects/basketball-club-system/docs/requirements/business_requirements.md)
- [功能需求文档](D:/projects/basketball-club-system/docs/requirements/functional_requirements.md)
- [非功能需求文档](D:/projects/basketball-club-system/docs/requirements/non_functional_requirements.md)

## 建议后续补充的文档

为了让仓库更接近企业项目，建议后续逐步补齐以下内容：

- 开发环境搭建说明
- Git 分支与提交流程说明
- 接口说明文档
- 数据库设计说明
- 视频分析模块接入方案
- 部署与演示说明

当前已新增：

- [Git 开发规范](D:/projects/basketball-club-system/docs/development/git-workflow.md)
- [视频分析模块开发与演示说明](D:/projects/basketball-club-system/docs/development/video-analysis-guide.md)
- [视频分析最小闭环阶段总结](D:/projects/basketball-club-system/docs/development/video-analysis-minimum-closure.md)
- [项目阶段性迭代记录](D:/projects/basketball-club-system/docs/development/iteration-log.md)
- [项目答辩与展示说明](D:/projects/basketball-club-system/docs/development/presentation-notes.md)

## 文档维护建议

- 设计类文档优先写在 `docs/design/`
- 架构与部署类文档优先写在 `docs/architecture/`
- 需求类文档统一放在 `docs/requirements/`
- 工程化流程类文档建议后续新增到 `docs/development/`

## 说明

当前文档目录会继续保留并逐步整理，不会影响现有业务代码运行。
