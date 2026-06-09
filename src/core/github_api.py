"""GitHub API 封装：OAuth Device Flow + 仓库操作"""
import time
import requests

import config
from core.auth import save_token, get_access_token


class GitHubAPIError(Exception):
    """GitHub API 调用异常"""
    def __init__(self, message: str, status_code: int = None):
        super().__init__(message)
        self.status_code = status_code


# ─── OAuth Device Flow ───────────────────────────────────────────────

def start_device_flow() -> dict:
    """
    发起 Device Flow，返回:
    {
        "device_code": "xxx",
        "user_code": "XXXX-XXXX",
        "verification_uri": "https://github.com/login/device",
        "expires_in": 900,
        "interval": 5
    }
    """
    if not config.GITHUB_CLIENT_ID:
        raise GitHubAPIError("未配置 GitHub Client ID")

    resp = requests.post(
        config.apply_mirror(config.GITHUB_DEVICE_AUTH_URL),
        data={"client_id": config.GITHUB_CLIENT_ID, "scope": "repo"},
        headers={"Accept": "application/json"},
        timeout=30,
    )
    if resp.status_code != 200:
        raise GitHubAPIError(f"Device Flow 启动失败: {resp.text}", resp.status_code)

    return resp.json()


def poll_for_token(device_code: str, interval: int = None, on_poll=None) -> dict:
    """
    轮询等待用户在浏览器中完成授权。
    on_poll: 可选回调，每次轮询时调用，用于更新 UI / 检测取消。
             返回 False 时中止轮询。
    返回 token 数据 dict。
    """
    if interval is None:
        interval = config.DEVICE_POLL_INTERVAL

    start_time = time.time()

    while True:
        elapsed = time.time() - start_time
        if elapsed > config.DEVICE_POLL_TIMEOUT:
            raise GitHubAPIError("授权超时，请重新登录")

        time.sleep(interval)

        if on_poll and on_poll() is False:
            raise GitHubAPIError("用户取消了授权")

        resp = requests.post(
            config.apply_mirror(config.GITHUB_TOKEN_URL),
            data={
                "client_id": config.GITHUB_CLIENT_ID,
                "device_code": device_code,
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            },
            headers={"Accept": "application/json"},
            timeout=30,
        )

        data = resp.json()

        if "access_token" in data:
            save_token(data)
            return data

        error = data.get("error", "")
        if error == "authorization_pending":
            continue
        elif error == "slow_down":
            interval += 5
        elif error == "expired_token":
            raise GitHubAPIError("验证码已过期，请重新登录")
        elif error == "access_denied":
            raise GitHubAPIError("用户拒绝了授权")
        else:
            raise GitHubAPIError(f"授权失败: {data}")


# ─── 仓库操作 ────────────────────────────────────────────────────────

def _headers() -> dict:
    """构建带认证的请求头"""
    token = get_access_token()
    if not token:
        raise GitHubAPIError("未登录，请先完成 GitHub 授权")
    return {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def get_user_info() -> dict:
    """获取当前登录用户信息"""
    resp = requests.get(f"{config.apply_mirror(config.GITHUB_API_BASE)}/user", headers=_headers(), timeout=30)
    if resp.status_code != 200:
        raise GitHubAPIError(f"获取用户信息失败: {resp.text}", resp.status_code)
    return resp.json()


def create_repo(name: str, private: bool = False, description: str = "") -> dict:
    """
    创建新仓库。
    返回仓库信息 dict（含 clone_url, html_url 等）。
    """
    payload = {
        "name": name,
        "private": private,
        "auto_init": False,
    }
    if description:
        payload["description"] = description

    resp = requests.post(
        f"{config.apply_mirror(config.GITHUB_API_BASE)}/user/repos",
        json=payload,
        headers=_headers(),
        timeout=30,
    )

    if resp.status_code == 201:
        return resp.json()
    elif resp.status_code == 422:
        raise GitHubAPIError(f"仓库名 '{name}' 已存在或不合法", resp.status_code)
    else:
        raise GitHubAPIError(f"创建仓库失败: {resp.text}", resp.status_code)


def list_repos(page: int = 1, per_page: int = 50) -> list[dict]:
    """获取当前用户的仓库列表"""
    resp = requests.get(
        f"{config.apply_mirror(config.GITHUB_API_BASE)}/user/repos",
        params={"page": page, "per_page": per_page, "sort": "updated"},
        headers=_headers(),
        timeout=30,
    )
    if resp.status_code != 200:
        raise GitHubAPIError(f"获取仓库列表失败: {resp.text}", resp.status_code)
    return resp.json()


def check_repo_exists(owner: str, repo: str) -> bool:
    """检查仓库是否存在"""
    resp = requests.get(
        f"{config.apply_mirror(config.GITHUB_API_BASE)}/repos/{owner}/{repo}",
        headers=_headers(),
        timeout=30,
    )
    return resp.status_code == 200
