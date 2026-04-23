# Basketball Club Management System

## 项目简介

这是一个面向篮球俱乐部日常运营场景的管理系统，包含会员管理、教练管理、课程与场地管理、赛事与球队管理，以及视频分析等功能模块。

项目采用前后端分离架构：

- 后端基于 Django + Django REST Framework 提供业务接口
- 前端基于 Vue 3 + Element Plus 实现多角色管理界面
- 当前视频分析模块已完成上传、任务触发、结果展示等业务链路，真实分析能力仍在持续开发中，现阶段保留了“真实分析失败时回退到模拟结果”的机制

这个仓库目前用于毕业设计持续开发，同时也作为后续面试展示和工程化整理的基础版本。

## 功能模块

- 会员端
  - 注册登录
  - 课程报名
  - 场地预约
  - 赛事查看
  - 球队信息与排名查看
- 管理端
  - 会员管理
  - 教练管理
  - 课程管理
  - 场地管理
  - 赛事管理
  - 球队与球员管理
- 教练端
  - 仪表盘
  - 课程管理
  - 球队与球员管理
  - 数据统计查看
  - 视频分析页面

## 技术栈

### 后端

- Python
- Django
- Django REST Framework
- Simple JWT
- SQLite（当前开发环境）
- OpenCV / Ultralytics YOLO / NumPy / SciPy（视频分析相关依赖）

### 前端

- Vue 3
- Vue Router 4
- Element Plus
- Axios
- Vue CLI

### 当前工程现状

- Python 依赖通过 `requirements.txt` 管理
- 前端依赖通过 `frontend/package.json` 管理
- 仓库已初始化 Git，正在逐步补齐工程化规范
- 当前仓库以本地开发和展示为主，尚未拆分完整的生产环境配置

## 项目结构

```text
basketball-club-system/
├─ backend/                  Django 项目配置
├─ core/                     核心业务模块
│  ├─ models.py              数据模型
│  ├─ views.py               接口视图
│  ├─ serializers.py         序列化层
│  ├─ tasks.py               视频分析任务入口
│  └─ video_analysis/        视频分析相关实现
├─ frontend/                 Vue 前端项目
│  ├─ src/
│  │  ├─ api/                前端接口封装
│  │  ├─ router/             路由配置
│  │  ├─ views/              页面视图
│  │  └─ utils/              前端工具模块
│  └─ public/                前端静态资源
├─ docs/                     项目文档
├─ media/                    本地媒体文件目录（已加入忽略）
├─ compressed/               压缩输出目录（已加入忽略）
├─ test_files_backup/        本地备份目录（已加入忽略）
├─ requirements.txt          Python 依赖
├─ manage.py                 Django 管理入口
└─ start_d_project.bat       本地启动脚本
```

## 本地运行

### 1. 后端启动

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8001
```

说明：

- 当前前端开发代理默认转发到 `http://127.0.0.1:8001`
- 如果你改为其他端口，需要同步调整 `frontend/vue.config.js`

### 2. 前端启动

```bash
cd frontend
npm install
npm run serve
```

启动后默认访问：

- 前端：http://localhost:8080
- 后端 API：http://localhost:8001
- Django Admin：http://localhost:8001/admin

### 3. Windows 一键启动

仓库根目录提供了本地启动脚本：

```bash
start_d_project.bat
```

该脚本会默认启动：

- Django 后端：`8001`
- Vue 前端：`8080`

## 开发说明

### 当前开发原则

- 优先保证现有业务功能可运行
- 工程化整理以“小步、可回退、不破坏业务代码”为原则
- 真实视频分析功能将在当前结构基础上继续迭代，而不是一次性重构

### 依赖与配置说明

- 当前后端配置集中在 `backend/settings.py`
- 当前数据库使用本地 `SQLite`
- `db.sqlite3`、`media/`、`compressed/`、`test_files_backup/` 已视为本地运行产物或本地备份，不纳入版本管理

### 文档入口

详细文档见 [docs/README.md](D:/projects/basketball-club-system/docs/README.md)。

补充开发规范：

- [Git 开发规范](D:/projects/basketball-club-system/docs/development/git-workflow.md)
- [视频分析模块开发与演示说明](D:/projects/basketball-club-system/docs/development/video-analysis-guide.md)
- [视频分析最小闭环阶段总结](D:/projects/basketball-club-system/docs/development/video-analysis-minimum-closure.md)
- [项目阶段性迭代记录](D:/projects/basketball-club-system/docs/development/iteration-log.md)
- [项目答辩与展示说明](D:/projects/basketball-club-system/docs/development/presentation-notes.md)
- [视频分析结果字段协议](D:/projects/basketball-club-system/docs/design/video_analysis/result_schema.md)
- [视频分析模块职责边界](D:/projects/basketball-club-system/docs/design/video_analysis/module_boundaries.md)
- [最小真实视频分析闭环设计](D:/projects/basketball-club-system/docs/design/video_analysis/minimum_pipeline_plan.md)
- [视频分析结果适配层设计](D:/projects/basketball-club-system/docs/design/video_analysis/result_adapter_design.md)
- [视频分析实现任务拆分](D:/projects/basketball-club-system/docs/design/video_analysis/implementation_todo.md)
- [视频分析模块当前接入现状](D:/projects/basketball-club-system/docs/design/video_analysis/current_integration_status.md)

## 视频分析模块说明

当前视频分析链路已具备：

- 视频上传
- 分析任务触发
- 状态查询
- 结果展示
- 大文件分片上传

当前阶段的实现特征：

- 主流程已经接入后端任务与分析模块
- 当前保留“真实分析失败时回退模拟结果”的机制，便于保证页面链路稳定
- 后续将继续在 `core/video_analysis/` 下扩展真实视频分析能力

## 后续规划

- 完善真实视频分析能力，逐步替换当前回退模拟逻辑
- 补齐更清晰的开发文档和接口说明
- 增加更规范的 Git 分支策略与提交规范
- 逐步整理测试脚本、环境配置和部署流程
- 在保证现有功能稳定的前提下，继续推进工程化改造

## 说明

这是一个持续迭代中的毕业设计项目仓库。当前仓库重点是：

- 保留已有业务成果
- 逐步完善工程化规范
- 为后续视频分析模块深入开发打基础
