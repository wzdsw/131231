"""GitHub Uploader 配置"""
import os

# ─── 路径 ─────────────────────────────────────────────────────────────
APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", "."), "github-uploader")
AUTH_FILE = os.path.join(APP_DATA_DIR, "auth.json")
PROXY_FILE = os.path.join(APP_DATA_DIR, "proxy.txt")

# ─── GitHub OAuth App Client ID ───────────────────────────────────────
GITHUB_CLIENT_ID = ""  # 可在此硬编码默认值

def _load_client_id():
    cid = GITHUB_CLIENT_ID
    env_cid = os.environ.get("GITHUB_CLIENT_ID", "")
    if env_cid:
        cid = env_cid
    client_id_file = os.path.join(APP_DATA_DIR, "client_id.txt")
    if os.path.isfile(client_id_file):
        with open(client_id_file, "r") as f:
            cid = f.read().strip()
    return cid

def _load_proxy() -> str:
    """加载 Git 代理设置"""
    proxy_file = os.path.join(APP_DATA_DIR, "proxy.txt")
    if os.path.isfile(proxy_file):
        with open(proxy_file, "r") as f:
            return f.read().strip()
    return ""

GITHUB_PROXY_URL = _load_proxy()
GITHUB_CLIENT_ID = _load_client_id()

# ─── 镜像加速 ─────────────────────────────────────────────────────────
def _load_mirror():
    mirror = ""
    env_m = os.environ.get("GITHUB_MIRROR", "")
    if env_m:
        mirror = env_m
    mirror_file = os.path.join(APP_DATA_DIR, "mirror.txt")
    if os.path.isfile(mirror_file):
        with open(mirror_file, "r") as f:
            content = f.read().strip()
            if content:
                mirror = content
    return mirror

GITHUB_MIRROR = _load_mirror()

def apply_mirror(url: str) -> str:
    """如果配置了镜像，把 GitHub URL 转成镜像 URL"""
    if not GITHUB_MIRROR:
        return url
    mirror = GITHUB_MIRROR.rstrip("/")
    return f"{mirror}/{url}"

def get_remote_url(owner: str, repo: str) -> str:
    """获取仓库的 remote URL（自动镜像）"""
    return apply_mirror(f"https://github.com/{owner}/{repo}.git")

# ─── API 端点 ─────────────────────────────────────────────────────────
GITHUB_API_BASE = "https://api.github.com"
GITHUB_DEVICE_AUTH_URL = "https://github.com/login/device/code"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_DEVICE_VERIFY_URL = "https://github.com/login/device"

# ─── Git 路径 ─────────────────────────────────────────────────────────
BUNDLED_GIT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "resources", "git")
BUNDLED_GIT_EXE = os.path.join(BUNDLED_GIT_DIR, "bin", "git.exe")

# ─── OAuth 轮询 ──────────────────────────────────────────────────────
DEVICE_POLL_INTERVAL = 5  # 秒
DEVICE_POLL_TIMEOUT = 900  # 15 分钟

# ─── 默认 .gitignore ─────────────────────────────────────────────────
DEFAULT_GITIGNORE = """# Python
__pycache__/
*.py[cod]
*.egg-info/
dist/
build/
.eggs/
venv/
.venv/

# IDE
.idea/
.vscode/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
desktop.ini

# Node
node_modules/

# Environment
.env
.env.local
"""
