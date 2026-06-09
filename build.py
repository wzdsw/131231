"""PyInstaller 打包脚本

用法:
    python build.py

会自动检测系统 git，如果 resources/git 目录不存在 Portable Git，
则使用系统 Git 路径打包。
"""
import os
import sys
import shutil
import subprocess
import zipfile
import urllib.request

# 路径
ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")
RESOURCES = os.path.join(ROOT, "resources")
GIT_DIR = os.path.join(RESOURCES, "git")
GIT_PORTABLE_URL = "https://github.com/git-for-windows/git/releases/download/v2.44.0.windows.1/PortableGit-2.44.0-64-bit.7z.exe"

# Spec 文件
SPEC_CONTENT = """# -*- mode: python ; coding: utf-8 -*-
import sys
import os
import shutil

# 查找 Git 可执行文件的数据目录
src_dir = r"{src_dir}"
git_dir = r"{git_dir}"

added_files = []
if os.path.isdir(git_dir):
    added_files.append((git_dir, "resources/git"))
    print(f"Adding Portable Git: {{git_dir}}")
else:
    # 尝试找系统 git
    system_git = shutil.which("git")
    if system_git:
        # 找到 git 目录（向上两级：.../bin/git.exe → .../）
        git_bin_dir = os.path.dirname(system_git)
        git_root = os.path.dirname(git_bin_dir)
        git_cmd = os.path.join(git_bin_dir, "git.exe")
        # 只包含 git.exe 和相关的 DLL
        added_files.append((git_cmd, "resources/git/bin/git.exe"))
        print(f"Adding system Git: {{system_git}}")
    else:
        print("WARNING: No Git found. The app will require Git installed on target machine.")

added_files.append((os.path.join(src_dir, "config.py"), "config.py"))

a = Analysis(
    [os.path.join(src_dir, "main.py")],
    pathex=[],
    binaries=[],
    datas=added_files,
    hiddenimports=["tkinter", "git", "gitdb", "requests", "urllib3", "certifi", "charset_normalizer", "idna"],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=["matplotlib", "pandas", "numpy", "scipy", "PIL", "cv2", "pytest", "setuptools"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="GitHub-Uploader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
""".format(src_dir=SRC, git_dir=GIT_DIR)


def download_portable_git():
    """下载 Portable Git（太大，建议手动下载）"""
    print(f"Portable Git 需要手动下载（约 50MB）")
    print(f"下载地址: https://github.com/git-for-windows/git/releases")
    print(f"下载 PortableGit-xxx-64-bit.7z.exe")
    print(f"用 7-Zip 解压到: {GIT_DIR}")
    print(f"确保结构为: {GIT_DIR}/bin/git.exe")
    return False


def build():
    """执行打包"""
    print("=" * 60)
    print("GitHub Uploader — PyInstaller 打包")
    print("=" * 60)
    print()

    # 确保 resources 目录
    os.makedirs(RESOURCES, exist_ok=True)

    # 检查 Git
    git_found = os.path.isfile(os.path.join(GIT_DIR, "bin", "git.exe"))
    if not git_found:
        system_git = shutil.which("git")
        if system_git:
            print(f"使用系统 Git: {system_git}")
            print("打出的 exe 需要在安装有 Git 的电脑上运行")
        else:
            print("未找到 Git，执行以下操作之一：")
            print("  1. 安装 Git for Windows: https://git-scm.com/download/win")
            print("  2. 将 Portable Git 放到 resources/git/ 目录")
            print()
            download_portable_git()
            print()
            # 继续打包（exe 会复用系统 git 的逻辑）
    else:
        print(f"已找到 Portable Git: {GIT_DIR}")

    # 生成 spec 文件
    spec_path = os.path.join(ROOT, "github_uploader.spec")
    with open(spec_path, "w", encoding="utf-8") as f:
        f.write(SPEC_CONTENT)
    print(f"Spec 文件已生成: {spec_path}")
    print()

    # 安装 pyinstaller
    print("确保 PyInstaller 已安装...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "pyinstaller"],
            check=True,
            capture_output=True,
        )
    except subprocess.CalledProcessError:
        print("PyInstaller 安装失败，请手动执行:")
        print(f"  {sys.executable} -m pip install pyinstaller")
        return

    # 安装依赖
    print("安装项目依赖...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", os.path.join(ROOT, "requirements.txt")],
        check=False,
    )

    # 打包
    print()
    print("开始打包...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        spec_path,
    ]
    subprocess.run(cmd, check=True)

    print()
    print("=" * 60)
    print("打包完成！")
    print(f"输出目录: {os.path.join(ROOT, 'dist')}")
    print(f"可执行文件: {os.path.join(ROOT, 'dist', 'GitHub-Uploader.exe')}")
    print("=" * 60)


if __name__ == "__main__":
    build()
