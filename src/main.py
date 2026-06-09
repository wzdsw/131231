"""GitHub Uploader — 入口文件"""
import tkinter as tk

from core.auth import get_access_token, delete_token
from core.github_api import get_user_info, GitHubAPIError
from gui.auth_window import AuthWindow
from gui.main_window import MainWindow


def check_login() -> tuple[bool, str]:
    """检查是否已登录，返回 (已登录, 用户名)"""
    token = get_access_token()
    if not token:
        return False, ""
    try:
        user = get_user_info()
        return True, user.get("login", "未知用户")
    except GitHubAPIError:
        delete_token()
        return False, ""


def show_main_window(username: str):
    """显示主窗口。返回 False 表示用户退出了登录"""
    root = tk.Tk()
    root.withdraw()
    main = MainWindow(username=username)
    main.show()
    # 主窗口关闭后检查 token 是否被删除（退出登录）
    return get_access_token() is not None


def main():
    """主入口"""
    logged_in, username = check_login()

    if logged_in:
        show_main_window(username)
    else:
        # 显示登录窗口，成功后回调进入主界面
        auth = AuthWindow(on_success=lambda user: show_main_window(user))
        auth.show()


if __name__ == "__main__":
    main()
