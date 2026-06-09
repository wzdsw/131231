"""登录窗口 — 支持浏览器授权和 Token 两种方式"""
import threading
import webbrowser
import tkinter as tk
from tkinter import messagebox, simpledialog

from core.github_api import start_device_flow, poll_for_token, get_user_info, GitHubAPIError
from core.auth import save_token


class AuthWindow:
    """GitHub 登录窗口"""

    def __init__(self, on_success):
        self.on_success = on_success
        self.polling = False
        self.window = None

    def show(self):
        self.window = tk.Tk()
        self.window.title("GitHub 登录")
        self.window.geometry("500x560")
        self.window.resizable(False, False)

        tk.Label(self.window, text="GitHub Uploader", font=("Arial", 16, "bold")).pack(pady=(15, 5))
        tk.Label(self.window, text="选择一种方式登录（推荐方式一）", font=("Arial", 10)).pack(pady=(0, 10))

        # ═══════ 方式一：浏览器扫码登录 ═══════
        oauth_frame = tk.LabelFrame(self.window, text="方式一：浏览器扫码登录（推荐）", padx=10, pady=8)
        oauth_frame.pack(fill="x", padx=15, pady=5)

        tk.Label(
            oauth_frame,
            text="点击按钮 → 按提示在浏览器操作 → 完成登录",
            font=("Arial", 9), fg="#333", justify="left"
        ).pack(anchor="w")
        tk.Label(
            oauth_frame,
            text="⚠ GitHub 要求首次使用必须注册 OAuth App，只需做一次，之后直接登录",
            font=("Arial", 8), fg="#e36209"
        ).pack(anchor="w")

        self.code_label = tk.Label(
            oauth_frame, text="", font=("Consolas", 18, "bold"), fg="#0366d6"
        )
        self.code_label.pack(pady=5)

        self.status_label = tk.Label(oauth_frame, text="", font=("Arial", 9), fg="gray")
        self.status_label.pack()

        self.oauth_btn = tk.Button(
            oauth_frame, text="使用浏览器登录",
            command=self._start_oauth, width=18, height=1,
            font=("Arial", 10),
        )
        self.oauth_btn.pack(pady=8)

        # Client ID 提示
        tk.Label(
            oauth_frame,
            text="（首次用此方式需要配置 Client ID，软件会弹窗引导）",
            font=("Arial", 8), fg="#999"
        ).pack()

        # 分隔线
        sep = tk.Frame(self.window)
        sep.pack(fill="x", padx=30, pady=10)
        tk.Label(sep, text="——————  或者  ——————", fg="gray", font=("Arial", 9)).pack()

        # ═══════ 方式二：Token ═══════
        token_frame = tk.LabelFrame(self.window, text="方式二：使用 Personal Access Token", padx=10, pady=8)
        token_frame.pack(fill="x", padx=15, pady=5)

        tk.Label(
            token_frame,
            text="如果你已经有了 Token，直接粘贴即可。没有的话点按钮去创建：",
            font=("Arial", 9), fg="#333", justify="left"
        ).pack(anchor="w")

        create_btn = tk.Button(
            token_frame,
            text="📋 去 GitHub 创建 Token →",
            command=lambda: webbrowser.open("https://github.com/settings/tokens/new"),
            font=("Arial", 9),
        )
        create_btn.pack(pady=5)

        tk.Label(token_frame, text="创建时勾选 repo，到期选 No expiration", font=("Arial", 8), fg="#999").pack()

        tk.Label(token_frame, text="把 Token 粘贴到这里 ↓", font=("Arial", 10, "bold")).pack(anchor="w", pady=(8, 0))
        self.token_var = tk.StringVar()
        self.token_entry = tk.Entry(
            token_frame, textvariable=self.token_var, width=30,
            font=("Consolas", 11),
            relief="solid", borderwidth=1,
        )
        self.token_entry.pack(fill="x", ipady=3, pady=(5, 5))

        self.token_btn = tk.Button(
            token_frame, text="使用 Token 登录",
            command=self._start_token_login, width=18, height=1,
            font=("Arial", 10),
        )
        self.token_btn.pack(pady=(0, 3))

        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self.window.bind("<Return>", lambda e: self._start_token_login())
        self.window.mainloop()

    # ─── OAuth 浏览器授权 ─────────────────────────────────────────────

    def _start_oauth(self):
        import config
        if not config.GITHUB_CLIENT_ID:
            result = messagebox.askyesno(
                "首次配置 — 只做这一次",
                "GitHub 要求应用必须先注册身份（OAuth App）。\n"
                "只做一次，30 秒，之后直接登录。\n\n"
                "马上打开的页面里照着做：\n\n"
                "  ① 点 「New OAuth App」\n"
                "  ② Application name → 随便写，比如 git-uploader\n"
                "  ③ Homepage URL → 填 https://example.com\n"
                "  ④ 其余全留空，点 Register application\n"
                "  ⑤ 复制页面上显示的 Client ID\n\n"
                "准备好了就点「是」↓",
            )
            if not result:
                return
            webbrowser.open("https://github.com/settings/developers")

            cid = simpledialog.askstring(
                "就差一步", "把刚复制的 Client ID 粘贴到这里 ↓\n（之后就不用再填了）",
                parent=self.window
            )
            if not cid or not cid.strip():
                return
            cid = cid.strip()
            import os
            app_dir = os.path.join(os.environ.get("APPDATA", "."), "github-uploader")
            os.makedirs(app_dir, exist_ok=True)
            with open(os.path.join(app_dir, "client_id.txt"), "w") as f:
                f.write(cid)
            config.GITHUB_CLIENT_ID = cid

        self.oauth_btn.config(state="disabled", text="登录中...")
        self.token_btn.config(state="disabled")
        self.status_label.config(text="正在连接 GitHub...")

        def do_auth():
            try:
                flow_data = start_device_flow()
                user_code = flow_data["user_code"]
                verify_uri = flow_data["verification_uri"]
                device_code = flow_data["device_code"]
                interval = flow_data.get("interval", 5)

                self.window.after(0, lambda: self._show_code(user_code, verify_uri))
                webbrowser.open(verify_uri)

                self.polling = True
                token_data = poll_for_token(
                    device_code, interval, on_poll=lambda: self.polling
                )
                self.window.after(0, lambda: self._handle_oauth_token(token_data))
            except GitHubAPIError as e:
                self.window.after(0, lambda: self._login_error(str(e)))

        threading.Thread(target=do_auth, daemon=True).start()

    def _show_code(self, user_code: str, verify_uri: str):
        self.code_label.config(text=user_code)
        self.status_label.config(text=f"浏览器已打开，输入上面的验证码即可")

    # ─── Token 方式 ───────────────────────────────────────────────────

    def _start_token_login(self):
        token = self.token_var.get().strip()
        if not token:
            messagebox.showwarning("输入错误", "请先粘贴你的 Token")
            return

        self.token_btn.config(state="disabled", text="验证中...")
        self.oauth_btn.config(state="disabled")

        def verify():
            import requests
            import config
            try:
                resp = requests.get(
                    f"{config.apply_mirror(config.GITHUB_API_BASE)}/user",
                    headers={
                        "Authorization": f"token {token}",
                        "Accept": "application/vnd.github+json",
                        "X-GitHub-Api-Version": "2022-11-28",
                    },
                    timeout=30,
                )
                if resp.status_code == 200:
                    user = resp.json()
                    save_token({"access_token": token, "token_type": "bearer", "scope": "repo"})
                    self.window.after(0, lambda: self._login_success(user.get("login", "未知用户")))
                else:
                    msg = resp.json().get("message", "未知错误")
                    self.window.after(0, lambda: self._login_error(f"Token 无效：{msg}"))
            except Exception as e:
                self.window.after(0, lambda: self._login_error(f"网络错误：{str(e)}"))

        threading.Thread(target=verify, daemon=True).start()

    # ─── 通用 ─────────────────────────────────────────────────────────

    def _handle_oauth_token(self, token_data: dict):
        try:
            user = get_user_info()
            self._login_success(user.get("login", "未知用户"))
        except GitHubAPIError as e:
            self._login_error(str(e))

    def _login_success(self, username: str):
        self.polling = False
        self.window.destroy()
        self.on_success(username)

    def _login_error(self, message: str):
        self.polling = False
        self.oauth_btn.config(state="normal", text="使用浏览器登录")
        self.token_btn.config(state="normal", text="使用 Token 登录")
        self.code_label.config(text="")
        self.status_label.config(text="")
        messagebox.showerror("登录失败", message)

    def _on_close(self):
        self.polling = False
        self.window.destroy()
