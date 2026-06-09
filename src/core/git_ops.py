"""Git 操作封装：init、add、commit、push"""
import os
import sys
import shutil

from config import DEFAULT_GITIGNORE

# 重要：不在模块顶层导入 GitPython，因为 GitPython 在 import 时就会查找 git 可执行文件。
# 改为在 GitOperator.__init__ 中按需导入，此时已经确定了 git 路径。


def _find_git_executable() -> str:
    """
    查找 git 可执行文件，按优先级：
    1. 系统 PATH（最可靠）
    2. PyInstaller onedir 模式: exe同级/git/bin/git.exe
    3. PyInstaller onefile 模式: _MEIPASS/git/bin/git.exe
    4. 开发模式: 项目根/resources/git/bin/git.exe
    5. 常见安装路径
    找不到返回 None
    """
    candidates = []

    # 1. 系统 PATH
    sys_git = shutil.which("git")
    if sys_git and os.path.isfile(sys_git):
        candidates.append(sys_git)

    # 2. PyInstaller onedir: exe 旁边的 git 目录
    exe_dir = os.path.dirname(sys.executable)
    if exe_dir:
        candidates.append(os.path.join(exe_dir, "git", "bin", "git.exe"))
        candidates.append(os.path.join(exe_dir, "git", "cmd", "git.exe"))
        candidates.append(os.path.join(exe_dir, "git", "mingw64", "bin", "git.exe"))

    # 3. PyInstaller onefile: _MEIPASS
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "resources", "git", "bin", "git.exe"))
        candidates.append(os.path.join(meipass, "git", "bin", "git.exe"))

    # 4. 开发模式: 项目根目录
    candidates.append(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "resources", "git", "bin", "git.exe")
    )

    # 5. 常见安装路径
    candidates.append(r"C:\Program Files\Git\bin\git.exe")
    candidates.append(r"C:\Program Files (x86)\Git\bin\git.exe")
    candidates.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Git", "bin", "git.exe"))

    for c in candidates:
        p = os.path.normpath(c)
        if os.path.isfile(p):
            return p

    return None


def get_git_executable() -> str:
    """获取 git 路径，找不到则抛异常"""
    exe = _find_git_executable()
    if exe is None:
        raise RuntimeError(
            "找不到 Git！请安装 Git：\n"
            "https://git-scm.com/download/win\n\n"
            "安装后重启程序再试。"
        )
    return exe


class GitOperator:
    """封装一次完整的 Git 推送流程"""

    def __init__(self, folder_path: str, on_progress=None):
        """
        folder_path: 项目文件夹路径
        on_progress: 回调 (step: str, detail: str) -> None
        """
        self.folder = folder_path
        self.on_progress = on_progress or (lambda *_: None)
        self.git_exe = get_git_executable()
        self.repo = None  # 延迟创建

        # 在导入 GitPython 之前设置环境变量，防止它自动查找
        os.environ["GIT_PYTHON_GIT_EXECUTABLE"] = self.git_exe
        os.environ["GIT_PYTHON_REFRESH"] = "quiet"

        # 现在安全地导入 GitPython
        import git
        from git import Repo, GitCommandError, InvalidGitRepositoryError
        git.refresh(path=self.git_exe)
        # 保存为实例用到的类型
        self._Repo = Repo
        self._GitCommandError = GitCommandError
        self._InvalidGitRepositoryError = InvalidGitRepositoryError

    def _progress(self, step: str, detail: str = ""):
        self.on_progress(step, detail)

    def init_repo(self):
        """初始化 Git 仓库（如果还不是）"""
        self._progress("init", "检查 Git 仓库...")
        try:
            self.repo = self._Repo(self.folder)
            self._progress("init", "已是 Git 仓库")
        except self._InvalidGitRepositoryError:
            self.repo = self._Repo.init(self.folder, initial_branch="main")
            self._progress("init", "Git 仓库初始化完成")

    def ensure_gitignore(self):
        """确保存在 .gitignore 文件"""
        gitignore_path = os.path.join(self.folder, ".gitignore")
        if not os.path.exists(gitignore_path):
            with open(gitignore_path, "w", encoding="utf-8") as f:
                f.write(DEFAULT_GITIGNORE)
            self._progress("gitignore", "已生成默认 .gitignore")

    def add_all(self):
        """添加所有文件到暂存区"""
        self._progress("add", "添加文件...")
        try:
            self.repo.git.add(A=True)
            self._progress("add", "文件已添加")
        except Exception as e:
            self._progress("add", f"添加失败: {e}")
            raise

    def commit(self, message: str):
        """提交更改"""
        self._progress("commit", "提交更改...")
        if self.repo.head.is_valid():
            if not self.repo.is_dirty() and not self.repo.untracked_files:
                self._progress("commit", "没有新更改")
                return False
        try:
            self.repo.index.commit(message)
            self._progress("commit", f"已提交: {message}")
            return True
        except self._GitCommandError as e:
            if "nothing to commit" in str(e):
                self._progress("commit", "没有新更改")
                return False
            raise

    def set_remote(self, remote_url: str):
        """设置远程仓库地址"""
        self._progress("remote", "配置远程仓库...")
        try:
            origin = self.repo.remote("origin")
            if origin.url != remote_url:
                origin.set_url(remote_url)
                self._progress("remote", "已更新远程地址")
            else:
                self._progress("remote", "远程仓库已配置")
        except ValueError:
            self.repo.create_remote("origin", remote_url)
            self._progress("remote", "已添加远程地址")

    def push(self):
        """推送到远程"""
        self._progress("push", "正在推送...")
        try:
            if self.repo.active_branch.name != "main":
                self.repo.git.branch("-M", "main")

            origin = self.repo.remote("origin")

            # 尝试推送，如果失败则尝试使用代理设置
            try:
                origin.push(refspec="main:main", set_upstream=True)
                self._progress("push", "推送成功！")
            except self._GitCommandError as e:
                error_msg = str(e)
                # 如果是网络连接问题，尝试配置代理
                if "Connection was reset" in error_msg or "Couldn't connect" in error_msg or "Failed to connect" in error_msg:
                    self._progress("push", "直连失败，尝试使用代理...")
                    # 尝试常见的代理端口
                    for proxy_port in [7890, 1080, 8080, 10809]:
                        try:
                            self.repo.git.config("--global", "http.proxy", f"http://127.0.0.1:{proxy_port}")
                            self.repo.git.config("--global", "https.proxy", f"http://127.0.0.1:{proxy_port}")
                            origin.push(refspec="main:main", set_upstream=True)
                            self._progress("push", f"推送成功！(使用代理端口 {proxy_port})")
                            return
                        except:
                            continue
                    # 清除代理设置
                    self.repo.git.config("--global", "--unset", "http.proxy")
                    self.repo.git.config("--global", "--unset", "https.proxy")
                    raise RuntimeError(
                        "网络连接失败，无法访问 GitHub。\n\n"
                        "请尝试以下方法之一：\n"
                        "1. 开启 VPN 或代理软件\n"
                        "2. 配置系统代理后重试\n"
                        "3. 使用其他网络环境"
                    )
                raise RuntimeError(f"推送失败: {error_msg}")
        except self._GitCommandError as e:
            error_msg = str(e)
            if "rejected" in error_msg or "non-fast-forward" in error_msg:
                raise RuntimeError(
                    "推送失败：远程仓库有新内容。\n"
                    "请先在 GitHub 网页上查看仓库状态。"
                )
            raise RuntimeError(f"推送失败: {error_msg}")

    def run_full_push(self, remote_url: str, commit_message: str):
        """执行完整的推送流程"""
        try:
            self.init_repo()
            self.ensure_gitignore()
            self.add_all()
            self.commit(commit_message)
            self.set_remote(remote_url)
            self.push()
            return True
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            self._progress("error", f"错误详情: {error_detail}")
            raise
