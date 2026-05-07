# 篮球俱乐部管理系统

基于 Django + Vue 的篮球俱乐部管理与视频复盘项目。当前项目重点已经逐步从“整场比赛自动统计”收敛为：

- 整场视频作为素材入口
- 片段复盘作为主流程
- 面向教练复盘场景的 AI 辅助分析

## 当前定位

项目当前主要覆盖两条能力线：

- 俱乐部业务管理
  - 球员、教练、课程、报名、训练相关基础管理
- 视频素材复盘
  - 上传比赛/训练视频素材
  - 选择关键片段
  - 生成片段分析结果
  - 回看关键事件并辅助复盘

## 技术栈

- 后端：Django、Django REST Framework
- 前端：Vue
- 视频分析：OpenCV、Ultralytics YOLO、NumPy、SciPy

## 依赖说明

- `requirements.txt`
  - 保留为项目历史依赖清单
- `requirements-venv.txt`
  - 当前推荐的虚拟环境依赖清单
- 前端依赖通过 `frontend/package.json` 管理

## 项目结构

```text
basketball-club-system/
├─ backend/                  Django 项目配置
├─ core/                     核心业务模块
│  ├─ models.py              数据模型
│  ├─ views.py               接口视图
│  ├─ serializers.py         序列化层
│  ├─ tasks.py               视频分析任务入口
│  ├─ tests.py               后端测试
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
├─ test_files_backup/        本地备份目录（已加入忽略）
├─ requirements.txt          历史 Python 依赖清单
├─ requirements-venv.txt     当前推荐的虚拟环境依赖清单
├─ manage.py                 Django 管理入口
└─ start_d_project.bat       本地启动脚本（优先使用 .venv）
```

## 本地运行

### 1. 后端启动

推荐使用虚拟环境：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-venv.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8001
```

说明：

- 当前前端开发代理默认转发到 `http://127.0.0.1:8001`
- 如果改为其他端口，需要同步调整 `frontend/vue.config.js`
- 当前推荐使用 `.venv` 作为本地后端开发环境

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

该脚本会：

- 优先使用 `.venv\Scripts\python.exe` 启动 Django 后端
- 如果未找到 `.venv`，则回退使用系统级 `python`
- 同时启动 Vue 前端开发服务器

## 开发说明

### 当前开发原则

- 优先保证现有业务功能可运行
- 工程化整理以“小步、可回退、不破坏业务代码”为原则
- 视频分析功能在现有结构基础上持续迭代，不做一次性重构

### 配置与本地运行说明

- 当前后端配置集中在 `backend/settings.py`
- 当前默认数据库为本地 `SQLite`
- `db.sqlite3`、`media/`、`test_files_backup/` 等内容视为本地运行产物或本地备份，不纳入版本管理

### 视频分析模块现状

当前视频分析模块已经收敛为：

- 整场视频作为素材入口
- 片段分析作为主流程
- 面向教练复盘场景的 AI 辅助工具

当前已具备：

- 视频素材上传与管理
- 片段截取与片段分析
- 片段播放器与事件时间轴
- 回合分析、关键事件、AI 辅助建议
- 低价值片段提示
- 分析诊断信息展示

## 文档入口

详细文档见 [docs/README.md](D:/projects/basketball-club-system/docs/README.md)。

补充开发文档：

- [Git 开发规范](D:/projects/basketball-club-system/docs/development/git-workflow.md)
- [视频分析模块开发与演示说明](D:/projects/basketball-club-system/docs/development/video-analysis-guide.md)
- [视频分析最小闭环阶段总结](D:/projects/basketball-club-system/docs/development/video-analysis-minimum-closure.md)
- [项目阶段性迭代记录](D:/projects/basketball-club-system/docs/development/iteration-log.md)
