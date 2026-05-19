# -*- coding: utf-8 -*-
"""
打包脚本 - 使用 PyInstaller 将程序打包成 EXE
运行命令: python build.py
"""
import os
import sys
import shutil
import subprocess

# 解决Windows控制台编码问题
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(PROJECT_ROOT, "dist")
BUILD_DIR = os.path.join(PROJECT_ROOT, "build")

# 需要包含的非Python资源文件夹
RESOURCE_FOLDERS = [
    "config",
    "screenshots",
    "saves",
    "exports",
    "logs",
    "league_data",
    "帮会管理数据",
]

# 需要包含的数据文件
DATA_FILES = [
    ("帮会总表.xlsx", "."),
    ("config.py", "."),
    ("联赛数据管理.py", "."),
]

def clean_build():
    """清理旧的构建文件"""
    print("[清理] 清理旧的构建文件...")
    
    # 删除 dist 和 build 目录
    if os.path.exists(DIST_DIR):
        shutil.rmtree(DIST_DIR)
    if os.path.exists(BUILD_DIR):
        shutil.rmtree(BUILD_DIR)
    
    # 删除 .spec 文件
    for f in os.listdir(PROJECT_ROOT):
        if f.endswith(".spec"):
            os.remove(f)
            print(f"  已删除: {f}")
    
    print("[OK] 清理完成\n")


def get_pyi_command():
    """获取 PyInstaller 命令"""
    
    # 基础参数
    args = [
        "pyinstaller",
        # 窗口模式（无控制台）
        "--windowed",
        "--noconfirm",
        # 优化
        "--clean",
        # 输出目录
        f"--distpath={DIST_DIR}",
        f"--workpath={BUILD_DIR}",
        # 主入口文件
        "main.py",
    ]
    
    # 注意：资源文件夹不再打包到EXE内部
    # 而是在打包后作为外部文件夹复制到输出目录
    # 这样用户可以方便地修改配置和数据
    
    # 添加数据文件
    for file_name, subdir in DATA_FILES:
        file_path = os.path.join(PROJECT_ROOT, file_name)
        if os.path.exists(file_path):
            args.append(f"--add-data={file_path};{subdir}")
            print(f"  [+文件] 添加数据文件: {file_name}")
    
    # 隐藏导入（可选模块，让 PyInstaller 不去分析）
    hidden_imports = [
        "pandas",
        "numpy",
        "openpyxl",
        "customtkinter",
        "tksheet",
        "PIL",
        "PIL.Image",
        "PIL.ImageTk",
        "tkinter",
        "tkinter.ttk",
        "tkinter.filedialog",
        "tkinter.messagebox",
        "tkinter.simpledialog",
        "logging",
        "logging.handlers",
        "logging.config",
        "json",
        "datetime",
        "os",
        "sys",
        "shutil",
        "pathlib",
        "collections",
        "copy",
    ]
    
    for imp in hidden_imports:
        args.append(f"--hidden-import={imp}")
    
    # 排除不需要的模块（减小体积）
    exclude_modules = [
        "matplotlib",
        # "numpy",  # 不能排除，pandas依赖numpy
        "scipy",
        "IPython",
        "jupyter",
    ]
    
    for mod in exclude_modules:
        args.append(f"--exclude-module={mod}")
    
    # 添加名称
    args.append("--name=帮会联赛管理工具")
    
    return args


def install_pyinstaller():
    """确保 PyInstaller 已安装"""
    try:
        import PyInstaller
        print(f"[OK] PyInstaller 已安装 (版本: {PyInstaller.__version__})\n")
        return True
    except ImportError:
        print("[!] PyInstaller 未安装，正在安装...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller", "-q"])
            print("[OK] PyInstaller 安装完成\n")
            return True
        except Exception as e:
            print(f"[X] PyInstaller 安装失败: {e}")
            return False


def run_pyinstaller():
    """运行 PyInstaller"""
    print("[Build] 开始打包...\n")
    
    args = get_pyi_command()
    
    # 打印命令（用于调试）
    print("=" * 60)
    print("PyInstaller 命令:")
    print(" ".join(args))
    print("=" * 60 + "\n")
    
    try:
        # 运行 PyInstaller
        result = subprocess.run(args, cwd=PROJECT_ROOT, text=True)
        
        if result.returncode == 0:
            print("\n[OK] 打包成功!")
            return True
        else:
            print(f"\n[X] 打包失败，返回码: {result.returncode}")
            print(result.stdout)
            print(result.stderr)
            return False
            
    except Exception as e:
        print(f"\n[X] 打包出错: {e}")
        return False


def create_launcher():
    """创建启动器脚本和数据文件夹"""
    dist_dir = DIST_DIR
    app_dir = os.path.join(dist_dir, "帮会联赛管理工具")
    exe_path = os.path.join(app_dir, "帮会联赛管理工具.exe")
    
    if os.path.exists(exe_path):
        # 1. 创建数据文件夹（外部独立）
        print("[创建] 正在创建数据文件夹...")
        
        # 复制资源文件夹到输出目录
        for folder in RESOURCE_FOLDERS:
            src_folder = os.path.join(PROJECT_ROOT, folder)
            dst_folder = os.path.join(app_dir, folder)
            if os.path.exists(src_folder):
                if os.path.exists(dst_folder):
                    shutil.rmtree(dst_folder)
                shutil.copytree(src_folder, dst_folder)
                print(f"  [OK] 已复制文件夹: {folder}/")
        
        # 复制数据文件到输出目录
        for file_name, subdir in DATA_FILES:
            src_file = os.path.join(PROJECT_ROOT, file_name)
            dst_dir_file = os.path.join(app_dir, file_name)
            if os.path.exists(src_file):
                shutil.copy2(src_file, dst_dir_file)
                print(f"  [OK] 已复制文件: {file_name}")
        
        # 2. 创建简单的启动批处理文件
        bat_content = """@echo off
cd /d "%~dp0帮会联赛管理工具"
start "" "帮会联赛管理工具.exe"
"""
        bat_path = os.path.join(dist_dir, "启动程序.bat")
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_content)
        
        print(f"[OK] 已创建启动器: {bat_path}")
        
        # 3. 创建说明文件
        readme_content = """# 帮会联赛管理工具

## 使用说明

1. 双击 `启动程序.bat` 启动程序
2. 或者直接双击 `帮会联赛管理工具/帮会联赛管理工具.exe`

## 文件夹说明

- `config/` - 配置文件目录
- `saves/` - 存档数据目录
- `exports/` - 导出数据目录
- `screenshots/` - 截图目录
- `logs/` - 日志文件目录
- `league_data/` - 联赛数据目录
- `帮会管理数据/` - 帮会管理数据目录

## 注意事项

- 配置文件和数据文件夹都在EXE旁边，用户可以直接修改
- 程序会自动保存数据到 saves 文件夹
- 导出文件会保存在 exports 文件夹
- 首次运行会自动创建必要的文件夹

## 目录结构

```
帮会联赛管理工具/
├── 帮会联赛管理工具.exe   # 主程序
├── config/                # 配置文件夹
├── saves/                 # 存档文件夹
├── exports/               # 导出文件夹
├── screenshots/           # 截图文件夹
├── logs/                  # 日志文件夹
├── league_data/           # 联赛数据文件夹
├──数据/           # 帮会管理 帮会管理数据文件夹
├── 帮会总表.xlsx           # 帮会数据表
├── config.py              # 配置文件
└── 联赛数据管理.py         # 联赛数据脚本
```
"""
        readme_path = os.path.join(dist_dir, "使用说明.md")
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(readme_content)
        
        print(f"[OK] 已创建说明文件: {readme_path}")


def main():
    print("=" * 60)
    print("=== 诛仙世界帮会联赛分析管理系统 - 打包工具 ===")
    print("=" * 60 + "\n")
    
    # 检查并安装 PyInstaller
    if not install_pyinstaller():
        return
    
    # 清理旧文件
    clean_build()
    
    # 运行打包
    if run_pyinstaller():
        # 创建启动器
        create_launcher()
        
        print("\n" + "=" * 60)
        print("[OK] 打包完成!")
        print(f"[文件夹] 输出目录: {DIST_DIR}")
        print("=" * 60)
    else:
        print("\n[X] 打包失败，请检查错误信息")


if __name__ == "__main__":
    main()
