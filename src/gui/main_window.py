"""主操作界面"""
import os
import threading
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import config
from core.github_api import create_repo
from core.git_ops import GitOperator
from core.auth import delete_token


class MainWindow:
    """GitHub Uploader 主窗口"""

    def __init__(self, username: str = ""):
        self.username = username
        self.window = None
        self.pushing = False

    def show(self):
        """显示主窗口"""
        self.window = tk.Tk()
        self.window.title("GitHub Uploader")
        self.window.geometry("520x700")
        self.window.resizable(True, True)

        self._build_ui()
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self.window.mainloop()

    def _build_ui(self):
        """构建界面"""
        # ─── 顶部标题栏 ───
        header = tk.Frame(self.window)
        header.pack(fill="x", padx=20, pady=(15, 5))

        tk.Label(header, text="GitHub Uploader", font=("Arial", 14, "bold")).pack(side="left")
        self.user_label = tk.Label(header, text=f"已登录: {self.username}", font=("Arial", 9), fg="gray")
        self.user_label.pack(side="right")

        logout_btn = tk.Button(header, text="退出登录", command=self._logout, font=("Arial", 8))
        logout_btn.pack(side="right", padx=(0, 10))

        ttk.Separator(self.window, orient="horizontal").pack(fill="x", padx=20, pady=5)

        # ─── 项目文件夹 ───
        folder_frame = tk.LabelFrame(self.window, text="项目文件夹", padx=10, pady=8)
        folder_frame.pack(fill="x", padx=20, pady=5)

        path_row = tk.Frame(folder_frame)
        path_row.pack(fill="x")

        self.folder_var = tk.StringVar()
        self.folder_entry = tk.Entry(path_row, textvariable=self.folder_var, width=45)
        self.folder_entry.pack(side="left", fill="x", expand=True)

        tk.Button(path_row, text="浏览...", command=self._browse_folder).pack(side="right", padx=(8, 0))

        # ─── 仓库选择模式 ───
        repo_frame = tk.LabelFrame(self.window, text="仓库配置", padx=10, pady=8)
        repo_frame.pack(fill="x", padx=20, pady=5)

        self.repo_mode = tk.StringVar(value="new")

        # 创建新仓库
        new_radio = tk.Radiobutton(
            repo_frame, text="创建新仓库", variable=self.repo_mode, value="new", command=self._toggle_repo_mode
        )
        new_radio.pack(anchor="w")

        new_frame = tk.Frame(repo_frame)
        new_frame.pack(fill="x", padx=20, pady=(3, 8))

        tk.Label(new_frame, text="仓库名称:").grid(row=0, column=0, sticky="w", pady=3)
        self.repo_name_var = tk.StringVar()
        self.repo_name_entry = tk.Entry(new_frame, textvariable=self.repo_name_var, width=30)
        self.repo_name_entry.grid(row=0, column=1, sticky="w", padx=(5, 0))

        tk.Label(new_frame, text="可见性:").grid(row=1, column=0, sticky="w", pady=3)
        visibility_frame = tk.Frame(new_frame)
        visibility_frame.grid(row=1, column=1, sticky="w", padx=(5, 0))

        self.repo_private_var = tk.BooleanVar(value=False)
        tk.Radiobutton(visibility_frame, text="公开", variable=self.repo_private_var, value=False).pack(side="left")
        tk.Radiobutton(visibility_frame, text="私有", variable=self.repo_private_var, value=True).pack(side="left", padx=(10, 0))

        # 推送至已有仓库
        existing_radio = tk.Radiobutton(
            repo_frame, text="推送至已有仓库", variable=self.repo_mode, value="existing", command=self._toggle_repo_mode
        )
        existing_radio.pack(anchor="w")

        existing_frame = tk.Frame(repo_frame)
        existing_frame.pack(fill="x", padx=20, pady=(3, 0))

        tk.Label(existing_frame, text="仓库全名:").grid(row=0, column=0, sticky="w")
        self.existing_repo_var = tk.StringVar()
        self.existing_repo_entry = tk.Entry(existing_frame, textvariable=self.existing_repo_var, width=30)
        self.existing_repo_entry.grid(row=0, column=1, sticky="w", padx=(5, 0))
        tk.Label(existing_frame, text="(格式: owner/repo)", font=("Arial", 8), fg="gray").grid(row=1, column=1, sticky="w", padx=(5, 0))

        self._toggle_repo_mode()

        # ─── Commit 信息 ───
        commit_frame = tk.LabelFrame(self.window, text="提交信息", padx=10, pady=8)
        commit_frame.pack(fill="x", padx=20, pady=5)

        self.commit_var = tk.StringVar(value=self._default_commit_message())
        tk.Entry(commit_frame, textvariable=self.commit_var, width=55).pack()

        # ─── 镜像加速 ───
        mirror_frame = tk.LabelFrame(self.window, text="🚀 网络加速（API 加速）", padx=10, pady=6)
        mirror_frame.pack(fill="x", padx=20, pady=5)

        self.use_mirror_var = tk.BooleanVar(value=bool(config.GITHUB_MIRROR))
        self.mirror_check = tk.Checkbutton(
            mirror_frame,
            text="启用镜像加速（用于创建仓库等 API 操作）",
            variable=self.use_mirror_var,
            command=self._toggle_mirror,
            font=("Arial", 10),
        )
        self.mirror_check.pack(anchor="w")

        self.mirror_url_var = tk.StringVar(
            value=config.GITHUB_MIRROR or "https://mirror.ghproxy.com/"
        )
        self.mirror_entry = tk.Entry(
            mirror_frame, textvariable=self.mirror_url_var, width=42,
            font=("Arial", 9), state="normal" if self.use_mirror_var.get() else "disabled"
        )
        self.mirror_entry.pack(fill="x", pady=(3, 0))

        # ─── Git 代理设置 ───
        proxy_frame = tk.LabelFrame(self.window, text="🔧 Git 代理（推送加速）", padx=10, pady=6)
        proxy_frame.pack(fill="x", padx=20, pady=5)

        # 加载已保存的代理设置
        saved_proxy = ""
        proxy_file = os.path.join(config.APP_DATA_DIR, "proxy.txt")
        if os.path.isfile(proxy_file):
            with open(proxy_file, "r") as f:
                saved_proxy = f.read().strip()

        self.use_proxy_var = tk.BooleanVar(value=bool(saved_proxy))
        self.proxy_check = tk.Checkbutton(
            proxy_frame,
            text="启用 Git 代理（如果你开了 VPN/代理软件，勾选此项）",
            variable=self.use_proxy_var,
            command=self._toggle_proxy,
            font=("Arial", 10),
        )
        self.proxy_check.pack(anchor="w")

        proxy_row = tk.Frame(proxy_frame)
        proxy_row.pack(fill="x", pady=(3, 0))

        tk.Label(proxy_row, text="代理地址:", font=("Arial", 9)).pack(side="left")
        self.proxy_url_var = tk.StringVar(value=saved_proxy or "http://127.0.0.1:7890")
        self.proxy_entry = tk.Entry(
            proxy_row, textvariable=self.proxy_url_var, width=30,
            font=("Arial", 9), state="normal" if self.use_proxy_var.get() else "disabled"
        )
        self.proxy_entry.pack(side="left", padx=(5, 0))

        # ─── 推送按钮 ───
        self.push_btn = tk.Button(
            self.window,
            text="🚀 推送到 GitHub",
            command=self._start_push,
            font=("Arial", 12, "bold"),
            bg="#2ea44f",
            fg="white",
            activebackground="#2c974b",
            activeforeground="white",
            height=2,
        )
        self.push_btn.pack(fill="x", padx=20, pady=10)

        # ─── 进度区域 ───
        progress_frame = tk.LabelFrame(self.window, text="操作进度", padx=10, pady=8)
        progress_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))

        self.progress_text = tk.Text(progress_frame, height=8, state="disabled", font=("Consolas", 9))
        self.progress_text.pack(fill="both", expand=True)

    def _default_commit_message(self) -> str:
        """生成默认 commit message"""
        now = datetime.datetime.now()
        return f"Update {now.strftime('%Y-%m-%d %H:%M')}"

    def _browse_folder(self):
        """浏览选择文件夹"""
        self.window.withdraw()  # 隐藏主窗口
        self.window.update()    # 强制更新
        folder = filedialog.askdirectory(title="选择项目文件夹", parent=self.window)
        self.window.deiconify()  # 恢复主窗口
        self.window.focus_force()  # 强制获得焦点
        self.window.lift()  # 提到最前
        print(f"[调试] 选择结果: '{folder}'")  # 控制台调试
        if folder:
            self.folder_var.set(folder)
            print(f"[调试] 已设置路径: '{self.folder_var.get()}'")  # 控制台调试

    def _toggle_repo_mode(self):
        """切换仓库模式，启用/禁用对应输入框"""
        mode = self.repo_mode.get()
        if mode == "new":
            self.repo_name_entry.config(state="normal")
            self.existing_repo_entry.config(state="disabled")
        else:
            self.repo_name_entry.config(state="disabled")
            self.existing_repo_entry.config(state="normal")

    def _toggle_mirror(self):
        """切换镜像加速"""
        enabled = self.use_mirror_var.get()
        self.mirror_entry.config(state="normal" if enabled else "disabled")
        if enabled:
            config.GITHUB_MIRROR = self.mirror_url_var.get()
        else:
            config.GITHUB_MIRROR = ""
        # 持久化
        self._save_mirror()

    def _toggle_proxy(self):
        """切换 Git 代理"""
        enabled = self.use_proxy_var.get()
        self.proxy_entry.config(state="normal" if enabled else "disabled")
        # 更新 config 中的代理设置
        if enabled:
            config.GITHUB_PROXY_URL = self.proxy_url_var.get()
        else:
            config.GITHUB_PROXY_URL = ""
        self._save_proxy()

    def _save_proxy(self):
        """保存代理设置到本地"""
        proxy_file = os.path.join(config.APP_DATA_DIR, "proxy.txt")
        os.makedirs(config.APP_DATA_DIR, exist_ok=True)
        with open(proxy_file, "w") as f:
            f.write(self.proxy_url_var.get().strip() if self.use_proxy_var.get() else "")

    def _save_mirror(self):
        """保存镜像设置到本地"""
        mirror_file = os.path.join(config.APP_DATA_DIR, "mirror.txt")
        os.makedirs(config.APP_DATA_DIR, exist_ok=True)
        with open(mirror_file, "w") as f:
            f.write(self.mirror_url_var.get().strip() if self.use_mirror_var.get() else "")

    def _logout(self):
        """退出登录"""
        if messagebox.askyesno("退出登录", "确定要退出当前账号吗？"):
            delete_token()
            self.window.destroy()
            # 重新启动登录流程（由 main.py 处理）

    def _on_close(self):
        """关闭窗口"""
        if self.pushing:
            if not messagebox.askyesno("正在推送", "推送正在进行中，确定要退出吗？"):
                return
        self.window.destroy()

    def _log(self, message: str):
        """在进度区域追加日志"""
        self.progress_text.config(state="normal")
        self.progress_text.insert("end", message + "\n")
        self.progress_text.see("end")
        self.progress_text.config(state="disabled")
        self.window.update_idletasks()

    def _clear_log(self):
        """清空进度日志"""
        self.progress_text.config(state="normal")
        self.progress_text.delete("1.0", "end")
        self.progress_text.config(state="disabled")

    def _start_push(self):
        """开始推送流程"""
        # 直接从 Entry 获取值（备用方案）
        direct_entry_value = self.repo_name_entry.get()

        # 验证输入
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning("提示", "请选择项目文件夹")
            return
        if not os.path.isdir(folder):
            messagebox.showerror("错误", "选择的文件夹不存在")
            return

        mode = self.repo_mode.get()
        commit_msg = self.commit_var.get().strip()
        if not commit_msg:
            messagebox.showwarning("提示", "请填写提交信息")
            return

        # 收集参数
        if mode == "new":
            # 直接从 Entry 获取（StringVar 有时在 Windows 上有问题）
            repo_name = self.repo_name_entry.get().strip()
            if not repo_name:
                messagebox.showwarning("提示", "请填写仓库名称")
                return
            is_private = self.repo_private_var.get()
            params = {"mode": "new", "name": repo_name, "private": is_private}
        else:
            existing_repo = self.existing_repo_entry.get().strip()
            if not existing_repo or "/" not in existing_repo:
                messagebox.showwarning("提示", "请填写仓库全名，格式: 用户名/仓库名")
                return
            params = {"mode": "existing", "full_name": existing_repo}

        # 清空日志，禁用按钮
        self._clear_log()
        self.push_btn.config(state="disabled", text="推送中...")
        self.pushing = True

        # 后台线程执行
        def do_push():
            try:
                self._execute_push(folder, commit_msg, params)
            except Exception as e:
                import traceback
                error_detail = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
                print(f"[错误详情] {error_detail}")
                self.window.after(0, lambda: self._push_error(error_detail))

        thread = threading.Thread(target=do_push, daemon=True)
        thread.start()

    def _execute_push(self, folder: str, commit_msg: str, params: dict):
        """后台执行推送流程"""
        mode = params["mode"]

        # ── 确定 remote URL ──
        if mode == "new":
            self.window.after(0, lambda: self._log("创建 GitHub 仓库..."))
            repo = create_repo(params["name"], params["private"])
            # 推送不能用镜像，必须用原始 GitHub URL
            remote_url = repo["clone_url"]
            self.window.after(0, lambda: self._log(f"仓库已创建: {repo['html_url']}"))
        else:
            parts = params["full_name"].split("/")
            owner, repo_name = parts[0], parts[1]
            # 推送不能用镜像
            remote_url = f"https://github.com/{owner}/{repo_name}.git"
            self.window.after(0, lambda: self._log(f"使用已有仓库: {params['full_name']}"))

        # ── Git 操作 ──
        def on_git_progress(step: str, detail: str):
            icon = {"init": "📂", "gitignore": "📝", "add": "📦", "commit": "✅", "remote": "🔗", "push": "🚀"}.get(step, "○")
            self.window.after(0, lambda: self._log(f"{icon} {detail}"))

        # 传递代理配置给 GitOperator
        git_op = GitOperator(folder, on_progress=on_git_progress, proxy_url=config.GITHUB_PROXY_URL)
        git_op.run_full_push(remote_url, commit_msg)

        # ── 完成 ──
        self.window.after(0, lambda: self._push_done())

    def _push_done(self):
        """推送完成"""
        self.pushing = False
        self.push_btn.config(state="normal", text="🚀 推送到 GitHub")
        self._log("─" * 36)
        self._log("✅ 全部完成！项目已成功推送到 GitHub")
        messagebox.showinfo("成功", "项目已成功上传到 GitHub！")

    def _push_error(self, message: str):
        """推送出错"""
        self.pushing = False
        self.push_btn.config(state="normal", text="🚀 推送到 GitHub")
        self._log(f"❌ 错误: {message}")
        messagebox.showerror("失败", message)
