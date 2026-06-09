"""Token 存储与管理"""
import json
import os
import time

from config import APP_DATA_DIR, AUTH_FILE


def ensure_app_dir():
    """确保应用数据目录存在"""
    os.makedirs(APP_DATA_DIR, exist_ok=True)


def save_token(token_data: dict):
    """保存 token 到本地文件"""
    ensure_app_dir()
    token_data["saved_at"] = int(time.time())
    with open(AUTH_FILE, "w", encoding="utf-8") as f:
        json.dump(token_data, f, indent=2)


def load_token() -> dict | None:
    """读取本地保存的 token，不存在或损坏则返回 None"""
    if not os.path.exists(AUTH_FILE):
        return None
    try:
        with open(AUTH_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "access_token" not in data:
            return None
        return data
    except (json.JSONDecodeError, IOError):
        return None


def delete_token():
    """删除本地保存的 token"""
    if os.path.exists(AUTH_FILE):
        os.remove(AUTH_FILE)


def get_access_token() -> str | None:
    """获取可用的 access_token"""
    data = load_token()
    if data is None:
        return None
    return data.get("access_token")
