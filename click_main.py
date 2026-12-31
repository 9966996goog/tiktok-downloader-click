# -*- coding: utf-8 -*-
"""TikTok下载器 v1.0 点击版入口：双击打开窗口，鼠标操作。

不管 exe 放在哪里，第一次进入软件先由用户选择
「TikTok下载器点击版」文件夹（或它的上一级），选择记录只写
APPDATA，exe 旁边不生成任何 txt，桌面保持干净。
"""

import sys
from pathlib import Path


def _fix_frozen_locale() -> None:
    # PyInstaller 单文件把 locale 打包在临时目录里，而原版翻译
    # 模块按 exe 所在目录找 locale；指回打包目录，切换语言的
    # 日志翻译才能找到。Volume 在用户选的文件夹里。
    meipass = getattr(sys, "_MEIPASS", None)
    if not meipass:
        return
    locale_dir = Path(meipass) / "locale"
    if not locale_dir.is_dir():
        return
    try:
        from src.translation.translate import TranslationManager

        manager = TranslationManager()
        manager.localedir = locale_dir
        manager.current_translator = manager.setup_translation(
            manager.get_language_code()
        )
    except Exception:
        pass


def main() -> None:
    # 先让用户选文件夹，再导入引擎：引擎导入时就会认家目录，
    # 顺序反了会在桌面自动生成文件夹（旧版的毛病）。
    from src.app_paths import AppHomeSelectionCancelled, app_home

    try:
        app_home()
    except AppHomeSelectionCancelled:
        # 用户取消选择：直接退出，不生成任何文件夹，也不报崩溃。
        return
    _fix_frozen_locale()
    from src.application.main_click import run_click

    run_click()


def _report_crash(error: BaseException) -> None:
    # 窗口版没有命令窗口，出错时把原因写到 APPDATA 里
    # （不在 exe 旁边生成 txt），并弹一个提示框
    import os
    import traceback

    text = "".join(
        traceback.format_exception(type(error), error, error.__traceback__)
    )
    log_path = None
    try:
        appdata = os.environ.get("APPDATA")
        if appdata:
            base = Path(appdata) / "TikTok下载器点击版"
            base.mkdir(parents=True, exist_ok=True)
            log_path = base / "TikTok下载器-出错日志.txt"
            log_path.write_text(text, encoding="utf-8")
    except Exception:
        log_path = None
    try:
        import ctypes

        where = f"，原因写在「{log_path}」里" if log_path else ""
        ctypes.windll.user32.MessageBoxW(
            None,
            f"程序出错了{where}。",
            "TikTok下载器 v1.0 点击版",
            0x10,
        )
    except Exception:
        print(text)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:  # noqa: BLE001 - 窗口版要留出错原因
        _report_crash(error)
