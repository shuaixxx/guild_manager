# -*- coding: utf-8 -*-
"""
诛仙世界帮会联赛分析管理系统 V5.1

重构版本 - 模块化设计
主入口文件
"""
import sys
import os
import logging
import logging.handlers

# ========== 最先启用高DPI感知（必须在tkinter导入之前）==========
# 尝试启用高DPI感知，让程序识别屏幕的真实分辨率
try:
    import ctypes
    # PROCESS_PER_MONITOR_DPI_AWARE = 2，允许每个显示器独立 DPI 缩放
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# 确保能找到项目模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def setup_logging():
    """配置日志系统"""
    # 创建日志目录
    log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    os.makedirs(log_dir, exist_ok=True)

    # 创建日志文件处理器（每天一个日志文件，保留30天）
    log_file = os.path.join(log_dir, "guild_manager.log")
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    has_file_handler = any(getattr(handler, "name", "") == "guild_manager_file" for handler in logger.handlers)
    has_console_handler = any(getattr(handler, "name", "") == "guild_manager_console" for handler in logger.handlers)

    file_handler = None
    if not has_file_handler:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=30,
            encoding='utf-8'
        )
        file_handler.set_name("guild_manager_file")

    # 创建控制台处理器
    console_handler = None
    if not has_console_handler:
        console_handler = logging.StreamHandler()
        console_handler.set_name("guild_manager_console")

    # 配置日志格式
    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    if file_handler:
        file_handler.setFormatter(formatter)
    if console_handler:
        console_handler.setFormatter(formatter)

    # 配置根日志器
    if file_handler:
        logger.addHandler(file_handler)
    if console_handler:
        logger.addHandler(console_handler)

    return logger


# 初始化日志系统
logger = setup_logging()


from ui.main_window import MainWindow


def main():
    """主函数"""
    logger.info("程序启动")
    try:
        app = MainWindow()
        app.run()
        logger.info("程序正常退出")
    except Exception as e:
        logger.exception(f"程序发生未捕获的异常: {e}")

        # 显示错误对话框
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("程序崩溃", f"程序发生严重错误：\n{str(e)}\n\n详细信息已保存到logs目录")
        except Exception as dialog_error:
            logger.error(f"无法显示错误对话框: {dialog_error}")


if __name__ == "__main__":
    main()
