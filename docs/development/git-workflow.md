# Git 开发规范

## 为什么这样设计

当前项目由个人持续开发，但目标是尽量贴近企业项目的协作方式。考虑到项目已经具备较完整的业务代码、后续还要继续推进视频分析模块，因此需要同时满足两个目标：

- 保留一个稳定、可展示的主线版本
- 为后续功能迭代提供清晰、可控的开发分支

基于当前阶段，采用轻量但规范的三层分支模式最合适：

- `main`：稳定展示分支
- `dev`：日常集成开发分支
- `feature/*`：具体功能开发分支

## 分支设计

### `main`

用途：

- 保存相对稳定、可运行、适合展示或答辩的版本

规则：

- 不直接在 `main` 上进行日常功能开发
- 只有当 `dev` 中的内容达到阶段稳定状态时，才合并到 `main`

### `dev`

用途：

- 作为日常开发主分支
- 汇总多个功能分支的阶段性成果

规则：

- 日常开发优先基于 `dev`
- 功能完成后先合并回 `dev`
- 验证通过后，再从 `dev` 合并到 `main`

### `feature/*`

用途：

- 用于开发具体功能或专题任务

当前建议至少保留：

- `feature/video-analysis`

命名建议：

- `feature/video-analysis`
- `feature/coach-dashboard`
- `feature/docs-improvement`
- `feature/upload-optimization`

## 推荐工作流

### 1. 日常开发

```bash
git checkout dev
git pull
```

如果还没有远程仓库，可以先忽略 `git pull`。

### 2. 创建新功能分支

```bash
git checkout dev
git checkout -b feature/video-analysis
```

### 3. 开发过程中提交

```bash
git add .
git commit -m "feat: add video analysis result parser"
```

建议：

- 一次提交只做一类事情
- 小步提交，不要把过多改动堆到同一个 commit

### 4. 功能完成后合并回 `dev`

```bash
git checkout dev
git merge feature/video-analysis
```

### 5. 阶段稳定后合并回 `main`

```bash
git checkout main
git merge dev
```

## 什么情况下可以直接修改 `main`

仅建议在以下情况直接修改 `main`：

- 修复 README、文档中的极小问题
- 仓库初始化阶段的极小修正
- 紧急修复展示版仓库中的明显错误

除了这类小修复，尽量不要直接在 `main` 上开发业务功能。

## 提交信息规范

推荐采用 Conventional Commits 的轻量版：

- `feat`: 新功能
- `fix`: 缺陷修复
- `refactor`: 重构，不改变外部功能
- `docs`: 文档修改
- `style`: 样式或格式调整，不影响逻辑
- `chore`: 工程化、配置、脚本、依赖等杂项修改

提交格式：

```text
type: short summary
```

示例：

- `feat: add initial video analysis task flow`
- `feat: support chunked video upload`
- `fix: resolve video upload path issue`
- `fix: handle empty coach video analysis result`
- `refactor: split video analysis helpers from task flow`
- `refactor: optimize router role guard logic`
- `docs: rewrite project README for repository initialization`
- `docs: add git workflow and development guide`
- `style: normalize markdown headings in docs`
- `chore: add gitignore for local runtime artifacts`

## 当前项目的开发建议顺序

为了降低风险，视频分析模块建议按下面顺序推进：

1. 固定前后端当前使用的数据结构，避免先改乱展示层
2. 明确 `core/tasks.py` 与 `core/video_analysis/` 的职责边界
3. 在 `feature/video-analysis` 中逐步替换真实分析逻辑
4. 保留模拟回退机制，确保失败时页面仍可展示
5. 真实分析稳定后，再考虑独立 worker / async 架构

## 当前仓库状态建议

当前仓库建议遵循以下实践：

- `main` 作为稳定基线
- `dev` 作为后续默认开发分支
- 视频分析相关开发统一进入 `feature/video-analysis`
- 文档、脚本、工程化改动可优先进入 `dev`

## 后续可继续补充的规范

随着项目继续发展，后续可以继续补齐：

- 代码评审说明
- 发布说明模板
- Issue 命名规范
- PR 描述模板
- 版本号策略
