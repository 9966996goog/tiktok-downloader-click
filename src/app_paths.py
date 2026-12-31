# -*- coding: utf-8 -*-
"""程序文件放哪：第一次启动由用户自己选择文件夹。

不管 exe 放在哪里（桌面、下载文件夹、D 盘……），第一次进入
软件都先让用户选「TikTok下载器点击版」文件夹（或它的上一级；
还没有的话选一个位置，程序在里面建这个文件夹）。Volume
（设置含 TikTok Cookie、下载记录、缓存、默认下载）放在所选
文件夹里。

选择记录只写 APPDATA（%APPDATA%\\TikTok下载器点击版\\
TikTok下载器点击版-文件夹位置.txt），不在 exe 旁边生成任何
txt，exe 放桌面桌面也干净。读取时兼容 exe 旁边/上一级的旧
位置文件（只读不写），但 APPDATA 记录优先。exe 换位置后靠
APPDATA 记录仍认所选文件夹；所选文件夹被移动/不存在时重新
让用户选。取消选择就退出，不在桌面、也不在 exe 旁边自动
生成任何文件夹。

与抖音下载器完全分开：不选抖音的文件夹，也不从抖音文件夹
抄 Cookie。源码直接跑（没打包）时用仓库根目录。
"""

import os
import sys
from pathlib import Path

APP_FOLDER_NAME = "TikTok下载器点击版"
POINTER_NAME = "TikTok下载器点击版-文件夹位置.txt"

# 抖音版的文件夹不能选，免得两套设置/Cookie/记录串在一起。
_FORBIDDEN_FOLDER_NAMES = {"抖音下载器", "抖音下载器点击版"}

_cached_home: Path | None = None


class AppHomeSelectionCancelled(RuntimeError):
    """第一次启动时用户取消选择文件夹：不自动生成任何文件夹。"""


def _appdata_dir(environ: dict | None, injected: bool) -> Path | None:
    env = environ if environ is not None else (os.environ if not injected else {})
    appdata = env.get("APPDATA") if env else None
    if appdata:
        return Path(appdata)
    userprofile = env.get("USERPROFILE") if env else None
    if userprofile:
        return Path(userprofile) / "AppData" / "Roaming"
    return None


def _pointer_read_paths(
    exe_dir: Path, environ: dict | None, injected: bool
) -> list[Path]:
    """读选择记录的位置：APPDATA 优先，兼容 exe 旁边/上一级旧文件。

    旧位置文件只读不写——新版绝不在 exe 旁边生成 txt。
    """
    paths: list[Path] = []
    appdata = _appdata_dir(environ, injected)
    if appdata is not None:
        paths.append(appdata / APP_FOLDER_NAME / POINTER_NAME)
    paths.append(exe_dir / POINTER_NAME)
    paths.append(exe_dir.parent / POINTER_NAME)
    return paths


def _read_saved_home(
    exe_dir: Path, environ: dict | None, injected: bool
) -> Path | None:
    """读上次选择的文件夹；不存在/已被移动就返回 None 重新选。"""
    for pointer in _pointer_read_paths(exe_dir, environ, injected):
        try:
            raw = pointer.read_text(encoding="utf-8-sig").strip().strip('"')
        except OSError:
            continue
        if not raw:
            continue
        home = Path(raw).expanduser()
        if not home.is_absolute():
            home = exe_dir / home
        try:
            home = home.resolve()
        except OSError:
            continue
        if home.is_dir() and home.name not in _FORBIDDEN_FOLDER_NAMES:
            return home
    return None


def _save_home_pointer(
    exe_dir: Path, home: Path, environ: dict | None, injected: bool
) -> Path | None:
    """把选择只写到 APPDATA 共享记录，exe 旁边不生成任何 txt。

    这样 exe 不管放哪、之后换到哪，下次启动都靠 APPDATA 认回
    所选文件夹，桌面也不会多出位置文件。
    """
    appdata = _appdata_dir(environ, injected)
    if appdata is None:
        return None
    pointer = appdata / APP_FOLDER_NAME / POINTER_NAME
    try:
        pointer.parent.mkdir(parents=True, exist_ok=True)
        pointer.write_text(str(home) + "\n", encoding="utf-8-sig")
    except OSError:
        return None
    return pointer


def normalize_selected_home(selected: Path | str) -> Path:
    """把用户在选择框里选的文件夹，认成 TikTok 点击版的家目录。

    - 选「TikTok下载器点击版」文件夹：直接用它；
    - 选它的上一级（里面已有这个文件夹）：用里面的那个；
    - 选里面已有 Volume 的文件夹：直接用它，不另建；
    - 选到 Volume 本身：用它的上一级；
    - 选其他位置：在所选位置里面用/建「TikTok下载器点击版」。
    抖音版文件夹不能选，免得两套文件串在一起。
    """
    path = Path(selected).expanduser()
    try:
        path = path.resolve()
    except OSError:
        pass
    if path.name in _FORBIDDEN_FOLDER_NAMES:
        raise ValueError(
            "这是抖音下载器的文件夹，不能选它。"
            "请选择「TikTok下载器点击版」文件夹，或它的上一级。"
        )
    if path.name == "Volume":
        path = path.parent
        if path.name in _FORBIDDEN_FOLDER_NAMES:
            raise ValueError(
                "这是抖音下载器的文件夹，不能选它。"
                "请选择「TikTok下载器点击版」文件夹，或它的上一级。"
            )
        return path
    if path.name == APP_FOLDER_NAME:
        return path
    nested = path / APP_FOLDER_NAME
    if nested.is_dir():
        return nested
    if (path / "Volume").is_dir():
        return path
    return nested


def _prepare_home(home: Path) -> Path:
    """建好所选文件夹并确认能写；不能写就报错让用户重选。"""
    home.mkdir(parents=True, exist_ok=True)
    probe = home / ".TikTok下载器-写入测试.tmp"
    try:
        probe.write_text("ok", encoding="utf-8")
    finally:
        try:
            probe.unlink()
        except OSError:
            pass
    return home


def _default_chooser(initial_dir: Path) -> Path | None:
    """第一次启动的选择框：先说清选什么，再让用户选文件夹。"""
    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showinfo(
            "第一次启动：选择文件夹",
            "请选择「TikTok下载器点击版」文件夹，"
            "选它的上一级也可以；还没有的话，选一个位置，"
            "程序会在里面建这个文件夹。\n\n"
            "不管 exe 放在哪里，程序都不会在桌面或 exe 旁边"
            "自动生成文件夹；选好后会记住，下次直接用。",
            parent=root,
        )
        chosen = filedialog.askdirectory(
            parent=root,
            title="选择「TikTok下载器点击版」文件夹，或它的上一级",
            initialdir=str(initial_dir),
            mustexist=True,
        )
    finally:
        root.destroy()
    return Path(chosen) if chosen else None


def _show_selection_warning(message: str) -> None:
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showwarning("这个文件夹不能用", message, parent=root)
    finally:
        root.destroy()


def app_home(
    exe_dir: Path | None = None,
    desktop: Path | None = None,
    user_home: Path | None = None,
    environ: dict | None = None,
    chooser=None,
    selected_home: Path | str | None = None,
) -> Path:
    """程序生成文件的家目录：用户第一次启动时自己选的文件夹。

    不管 exe 在哪里，第一次进入软件先选文件夹；选择只记在
    APPDATA 里，exe 旁边不生成 txt。记的文件夹被移动/删除了，
    就重新让用户选。取消选择时抛 AppHomeSelectionCancelled，
    绝不在桌面或 exe 旁边自动生成。exe_dir / environ /
    chooser / selected_home 可注入（测试用）；desktop /
    user_home 保留参数兼容旧调用，本版不使用。源码直接跑时
    返回仓库根目录。
    """
    global _cached_home
    injected = (
        exe_dir is not None
        or desktop is not None
        or user_home is not None
        or environ is not None
        or chooser is not None
        or selected_home is not None
    )
    if not injected:
        if not getattr(sys, "frozen", False):
            return Path(__file__).resolve().parent.parent
        if _cached_home is not None:
            return _cached_home
    if exe_dir is None:
        exe_dir = Path(sys.executable).resolve().parent
    exe_dir = Path(exe_dir)

    if selected_home is not None:
        home = _prepare_home(normalize_selected_home(selected_home))
    else:
        home = _read_saved_home(exe_dir, environ, injected)
        if home is not None:
            try:
                home = _prepare_home(home)
            except OSError:
                home = None
        if home is None:
            interactive = chooser is None and not injected
            while True:
                if chooser is not None:
                    chosen = chooser(exe_dir)
                elif interactive:
                    chosen = _default_chooser(exe_dir)
                else:
                    chosen = None
                if not chosen:
                    raise AppHomeSelectionCancelled(
                        "没有选择文件夹，程序没有自动生成文件夹。"
                    )
                try:
                    home = _prepare_home(normalize_selected_home(chosen))
                    break
                except (ValueError, OSError) as error:
                    if not interactive:
                        raise
                    _show_selection_warning(
                        f"{error}\n\n请重新选择一个能写入的文件夹。"
                    )

    # 只写 APPDATA；写失败也不挡启动，下次再选一次即可。
    _save_home_pointer(exe_dir, home, environ, injected)
    if not injected:
        _cached_home = home
    return home
