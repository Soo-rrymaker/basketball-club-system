# 视频分析模块开发与演示说明

## 为什么补这份文档

当前视频分析模块已经具备基础接入能力，但仍处于持续迭代阶段。  
为了方便后续开发、自测、汇报和答辩展示，需要一份更偏“使用说明”和“开发说明”的文档，把当前阶段能做什么、如何验证、如何讲清楚说明白。

## 当前模块适合怎样描述

当前阶段，视频分析模块最准确的描述是：

- 已完成视频上传、任务触发、结果展示的业务链路
- 已接入真实分析入口
- 已增加结果适配层
- 已保留失败回退到模拟结果的机制
- 已补充基础测试

不建议对外表述为：

- 已完成完整真实视频分析系统
- 已具备稳定战术识别和高精度识别能力
- 已实现生产级异步分析平台

更稳妥的答辩或展示表达可以是：

“当前系统已经完成视频分析模块的业务接入和工程化准备，具备真实分析入口、结果适配和失败回退机制。现阶段可以稳定演示完整链路，真实分析能力仍在逐步增强。”

## 当前代码入口

后端关键位置：

- [core/views.py](D:/projects/basketball-club-system/core/views.py)
- [core/tasks.py](D:/projects/basketball-club-system/core/tasks.py)
- [core/video_analysis/analyzer.py](D:/projects/basketball-club-system/core/video_analysis/analyzer.py)
- [core/video_analysis/result_formatter.py](D:/projects/basketball-club-system/core/video_analysis/result_formatter.py)
- [core/tests.py](D:/projects/basketball-club-system/core/tests.py)

前端关键位置：

- [frontend/src/views/coach/VideoAnalysisPage.vue](D:/projects/basketball-club-system/frontend/src/views/coach/VideoAnalysisPage.vue)
- [frontend/src/api/index.js](D:/projects/basketball-club-system/frontend/src/api/index.js)

## 本地运行方式

### 1. 启动后端

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8001
```

### 2. 启动前端

```bash
cd frontend
npm install
npm run serve
```

### 3. 访问系统

- 前端页面：`http://localhost:8080`
- 后端接口：`http://localhost:8001`
- Django Admin：`http://localhost:8001/admin`

## 当前开发阶段推荐的验证方式

### 1. 先做单元测试验证

当前推荐先执行：

```bash
python manage.py test core.tests
```

这组测试目前主要覆盖：

- 结果适配层默认输出结构
- 真实分析输出到前端结果结构的映射
- `analyze_video()` 成功链路
- `analyze_video()` 失败后回退链路

### 2. 再做页面链路验证

建议使用一个体积较小、时长较短的测试视频，验证以下流程：

1. 教练端进入视频分析页面
2. 上传视频
3. 创建视频分析记录
4. 查看状态变化
5. 打开结果详情

当前重点关注是否能稳定看到：

- 分析记录生成
- 状态进入 `processing`
- 最终进入 `completed`
- 结果详情页可以打开
- 关键指标卡片正常展示
- 球员统计表格正常展示

## 如何区分“真实分析结果”和“回退结果”

当前系统的策略是：

- 优先执行真实分析
- 如果真实分析异常，则回退到模拟结果

因此在展示时，建议这样解释：

- 当前系统优先尝试真实分析链路
- 为了保证演示稳定性，保留了失败回退机制
- 这样即使真实分析阶段出现异常，页面链路仍然可展示
- 这是一种偏工程稳定性的设计，而不是简单的“假功能”

如果老师或面试官问“为什么还保留模拟结果”，可以这样回答：

“因为当前项目处于毕业设计持续开发阶段，真实分析能力还在完善中。为了保证系统整体可用性和展示稳定性，我采用了真实分析优先、失败时回退模拟结果的设计，这样既能保留现有业务演示能力，也为后续逐步替换成真实分析预留了接口和流程。”

## 当前阶段适合重点展示什么

当前最适合展示的不是“算法已经有多强”，而是下面这些工程点：

- 前后端视频分析业务链路已经打通
- 真实分析入口已经接入
- 结果格式已经统一适配到前端页面
- 失败回退机制已经加入
- 关键数据库字段已经落库
- 已有基础自动化测试保护

如果你要做毕业答辩演示，推荐把重点放在：

1. 视频上传与任务触发
2. 状态流转与结果展示
3. 结果适配层设计
4. 回退机制设计
5. 后续真实分析迭代计划

## 当前阶段不建议过度承诺的内容

展示或汇报时，建议避免过度承诺以下内容：

- 不要说识别精度已经经过严格实验评估
- 不要说当前已经是完整异步分布式分析平台
- 不要说当前结果已经完全替代人工分析

更稳妥的说法是：

- 当前重点完成了接入链路和工程化准备
- 当前真实分析能力属于逐步增强阶段
- 当前结果展示结构已经为后续算法增强做好适配

## 后续继续开发时的建议顺序

如果继续保守推进，建议顺序如下：

1. 保持 `core/tasks.py` 只负责任务编排
2. 继续把结果结构收敛到 `result_formatter.py`
3. 在 `analyzer.py` 中逐步增强真实分析输出
4. 每做一小步就补测试
5. 最后再考虑更真实的进度、worker 和性能优化

## 一句话总结

当前视频分析模块已经从“模拟展示功能”推进到“具备真实分析入口和工程保护的可迭代模块”，最适合继续以小步方式稳定增强，而不是一次性推翻重做。
