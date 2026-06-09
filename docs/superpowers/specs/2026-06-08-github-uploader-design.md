# GitHub Uploader — Design Spec

**Date:** 2026-06-08  
**Status:** Draft  
**Summary:** 一个 Windows 桌面工具，用图形界面替代繁琐的 git 命令，一键将本地项目上传到 GitHub。

---

## 1. 目标与范围

### 用户痛点
- 不会用或不想记 git 命令（git init, add, commit, remote, push 等）
- GitHub 网页上传只能传文件不能传文件夹
- 需要一个真正一键式的 Windows 工具

### 核心功能
1. GitHub OAuth Device Flow 登录
2. 选择本地项目文件夹
3. 创建新仓库（含公开/私有选择）或选择已有仓库
4. 自动初始化 git + 提交 + 推送
5. 显示操作进度

### 不做
- 不做分支管理、合并、diff 等高级功能
- 不做多仓库同时操作
- 不做 GitHub 以外的平台（Gitee 等）

---

## 2. 技术选型

| 层 | 选择 | 原因 |
|---|---|---|
| GUI | Tkinter (Python 内置) | 零额外依赖，朴素实用，打包后体积小 |
| Git 操作 | GitPython | 成熟的 Python git 封装 |
| Git 二进制 | 内置 Portable Git | 用户无需安装 Git |
| GitHub API | requests + 手动 HTTP | Device Flow + REST API，逻辑不复杂 |
| 打包 | PyInstaller | 生成独立 exe，包含 Python 和 Git |
| 目标平台 | Windows 10/11 x64 | 用户指定平台 |

---

## 3. 架构

```
┌─────────────────────────────────┐
│            main.py              │  入口，启动窗口
├─────────────────────────────────┤
│           gui/                  │
│  ├── auth_window.py             │  OAuth 登录窗口
│  ├── main_window.py             │  主操作界面
│  └── widgets.py                 │  可复用控件（进度条等）
├─────────────────────────────────┤
│           core/                 │
│  ├── github_api.py              │  GitHub API 封装（OAuth、仓库CRUD）
│  ├── git_ops.py                 │  Git 操作封装（init、add、commit、push）
│  └── auth.py                    │  Token 存储与刷新
├─────────────────────────────────┤
│           config.py             │  配置常量（Client ID、路径等）
│           resources/            │  Portable Git
└─────────────────────────────────┘
```

### 数据流

```
用户 → GUI → core/git_ops → GitPython → 本机 git
         → core/github_api → requests → api.github.com
         
Token 存储: %APPDATA%/github-uploader/auth.json
```

---

## 4. 功能模块详述

### 4.1 OAuth 登录（Device Flow）

**流程：**
1. 启动时检查本地是否有有效 token
2. 无 token → 显示 auth_window
3. 调用 `https://github.com/login/device` 获取 device_code + user_code + verification_uri
4. 界面显示：**"请在浏览器打开 https://github.com/login/device 并输入验证码 XXXX-XXXX"**
5. 轮询 `https://github.com/login/oauth/access_token` 等待用户授权
6. 拿到 token 后保存到本地，进入主界面

**边界：**
- 轮询间隔：5 秒 / 最长等待：15 分钟
- Token 过期时自动尝试刷新，失败则提示重新登录
- 需要 GitHub OAuth App（Client ID），scope: `repo`

### 4.2 主界面

**布局（自上而下）：**

```
┌──────────────────────────────────────┐
│  GitHub Uploader          [已登录:xxx]│
├──────────────────────────────────────┤
│  项目文件夹: [___浏览选择___] [浏览] │
│                                      │
│  ○ 创建新仓库                        │
│    仓库名称: [________________]      │
│    可见性:   ○ 公开  ○ 私有          │
│                                      │
│  ○ 推送至已有仓库                    │
│    仓库全名: [__________(user/repo)] │
│                                      │
│  Commit 信息: [___________________]  │
│                                      │
│  [         🚀 推送到 GitHub         ] │
│                                      │
│  ════════ 进度 ════════              │
│  ✓ 初始化 Git 仓库                   │
│  ⏳ 添加文件...                      │
│  ○ 提交更改                          │
│  ○ 创建远程仓库                      │
│  ○ 推送到 GitHub                     │
└──────────────────────────────────────┘
```

**交互：**
- "创建新仓库"和"推送至已有仓库"用 Radio Button 互斥切换
- 浏览文件夹用 `tkinter.filedialog.askdirectory`
- Commit 信息默认值：`"Update {日期时间}"`，用户可修改
- 推送按钮点击后禁用，避免重复点击

### 4.3 Git 操作

**步骤：**
1. 检查文件夹是否已是 git 仓库 → 是则跳过 init
2. `git init`（如果不是仓库）
3. `git add .`
4. `git commit -m "<message>"`
5. 设置 remote origin（如果已有 origin 且不是目标仓库则更新）
6. `git push -u origin main`

**分支策略：** 统一使用 `main` 分支。

**错误处理：**
- 文件夹为空：提示至少需要一个文件
- 无文件变更：提示"没有新内容需要提交"
- 推送冲突（已有仓库有内容）：提示用户在网页端手动合并，不做 force push
- .gitignore 自动生成（包含常见忽略项：`__pycache__`, `.DS_Store`, `node_modules` 等）

### 4.4 GitHub API 操作

- **创建仓库：** `POST /user/repos` — 传 name, private, auto_init=false
- **获取仓库列表：** `GET /user/repos` — 用于"已有仓库"下拉选择
- **检查仓库是否存在：** `GET /repos/{owner}/{repo}`

---

## 5. 项目结构

```
git_tool/
├── src/
│   ├── main.py
│   ├── config.py
│   ├── gui/
│   │   ├── __init__.py
│   │   ├── auth_window.py
│   │   ├── main_window.py
│   │   └── widgets.py
│   └── core/
│       ├── __init__.py
│       ├── auth.py
│       ├── github_api.py
│       └── git_ops.py
├── resources/
│   └── git/                    # Portable Git (构建时下载)
├── build.py                    # PyInstaller 打包脚本
├── requirements.txt
└── docs/
    └── superpowers/
        └── specs/
            └── 2026-06-08-github-uploader-design.md
```

---

## 6. 错误场景与处理

| 场景 | 处理 |
|---|---|
| Git 初始化失败 | 提示文件夹权限问题，给出建议 |
| 网络不通 | 显示具体错误，建议检查网络/代理 |
| Token 过期 | 自动尝试刷新，失败则要求重新登录 |
| 仓库名重复 | 提示"仓库已存在"，建议换名或选择已有仓库 |
| 推送被拒（权限） | 提示检查 token scope |
| 文件夹无文件 | 提示至少需要1个文件 |
| 大文件超时 | 显示进度条，设置合理超时（连接 30s，读写 300s） |

---

## 7. 开发阶段

| 阶段 | 内容 | 预估 |
|---|---|---|
| Phase 1 | 项目骨架 + 配置 + OAuth 登录 | 先跑通认证 |
| Phase 2 | 主界面布局 + 文件夹选择 | UI 搭建 |
| Phase 3 | git_ops 模块 | Git 初始化、提交 |
| Phase 4 | github_api 模块 | 创建仓库、查询仓库 |
| Phase 5 | 整合 + 进度显示 | 串联完整流程 |
| Phase 6 | PyInstaller 打包 + Portable Git | 生成 exe |
| Phase 7 | 测试 + 修复 | 完整验证 |

---

## 8. 注意事项

- GitHub OAuth App 的 Client ID 需要用户在 GitHub Settings 里注册后填入，或我提供一个默认的（以 loopback 方式回调需要 Web，Device Flow 不需要 callback URL）
- Portable Git 用 [git-for-windows 的 portable 版](https://git-scm.com/download/win)，构建脚本自动下载
- 打包命令：`pyinstaller --onefile --windowed --add-data "resources/git;git" src/main.py`
