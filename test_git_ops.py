"""测试 Git 操作"""
import os
import sys

# 设置路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from config import APP_DATA_DIR, AUTH_FILE, DEFAULT_GITIGNORE, apply_mirror, get_remote_url
from core.auth import get_access_token
from core.github_api import create_repo, _headers
from core.git_ops import GitOperator, get_git_executable

print("=" * 50)
print("测试开始")
print("=" * 50)

# 1. 检查 Token
token = get_access_token()
print(f"1. Token: {'已存在' if token else '未找到'}")

# 2. 检查 Git 路径
git_exe = get_git_executable()
print(f"2. Git 路径: {git_exe}")

# 3. 测试 Git 操作
test_folder = r"D:\claude_projject\git_tool"
print(f"3. 测试文件夹: {test_folder}")

try:
    def on_progress(step, detail):
        print(f"   [{step}] {detail}")

    git_op = GitOperator(test_folder, on_progress=on_progress)
    print("4. GitOperator 初始化成功")

    # 测试 init_repo
    print("5. 测试 init_repo...")
    git_op.init_repo()
    print(f"   repo 对象: {git_op.repo}")

    # 测试 untracked_files
    print("6. 测试 untracked_files...")
    untracked = git_op.repo.untracked_files
    print(f"   未跟踪文件数量: {len(untracked)}")
    if untracked:
        print(f"   前5个文件: {untracked[:5]}")

    # 测试 add_all
    print("7. 测试 add_all...")
    git_op.add_all()

    print("=" * 50)
    print("测试完成，无错误")
    print("=" * 50)

except Exception as e:
    import traceback
    print("=" * 50)
    print("错误发生!")
    print(f"错误类型: {type(e).__name__}")
    print(f"错误信息: {str(e)}")
    print("详细堆栈:")
    print(traceback.format_exc())
    print("=" * 50)