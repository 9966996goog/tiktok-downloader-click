# -*- coding: utf-8 -*-
"""TikTok 点击版文件位置测试：第一次进入软件选择文件夹。

不管 exe 在哪里，第一次启动先选「TikTok下载器点击版」文件夹
（或它的上一级）；选择记录只写 APPDATA，exe 旁边不生成任何
txt，exe 放桌面桌面也干净；读取兼容 exe 旁边/上一级的旧位置
文件（只读不写）；exe 换位置靠 APPDATA 认回；所选文件夹被
移动/不存在时重新选；取消选择不生成任何东西；抖音版文件夹
不能选，也不从抖音文件夹抄 Cookie。
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.app_paths import (
    APP_FOLDER_NAME,
    POINTER_NAME,
    AppHomeSelectionCancelled,
    app_home,
)


def make_env(tmp_path):
    appdata = tmp_path / "AppData" / "Roaming"
    appdata.mkdir(parents=True)
    return {"APPDATA": str(appdata)}, appdata


def appdata_pointer(appdata: Path) -> Path:
    return appdata / APP_FOLDER_NAME / POINTER_NAME


def test_first_launch_must_choose_and_record_only_in_appdata(tmp_path):
    """exe 在桌面：第一次必选文件夹，记录只写 APPDATA，
    桌面不生成位置 txt，也不生成文件夹。"""
    desktop = tmp_path / "Desktop"
    desktop.mkdir(parents=True)
    chosen_parent = tmp_path / "D盘"
    chosen_parent.mkdir()
    env, appdata = make_env(tmp_path)
    calls = []

    def chooser(initial):
        calls.append(initial)
        return chosen_parent

    home = app_home(exe_dir=desktop, environ=env, chooser=chooser)
    assert calls == [desktop]
    assert home == (chosen_parent / APP_FOLDER_NAME).resolve()
    assert home.is_dir()
    # 记录只在 APPDATA
    pointer = appdata_pointer(appdata)
    assert pointer.read_text(encoding="utf-8-sig").strip() == str(home)
    # exe 旁边（桌面）干干净净：没有 txt、没有文件夹、没有 Volume
    assert list(desktop.iterdir()) == []


def test_choose_existing_folder_or_parent(tmp_path):
    env, appdata = make_env(tmp_path)
    existing = tmp_path / "D盘" / APP_FOLDER_NAME
    existing.mkdir(parents=True)
    exe_dir = tmp_path / "Downloads"
    exe_dir.mkdir()
    # 选上一级，用里面的那个
    home = app_home(
        exe_dir=exe_dir, environ=env, chooser=lambda _d: existing.parent
    )
    assert home == existing.resolve()
    assert list(exe_dir.iterdir()) == []
    # 选文件夹本身
    home2 = app_home(
        exe_dir=exe_dir, environ={}, chooser=lambda _d: existing
    )
    assert home2 == existing.resolve()


def test_cancel_selection_creates_nothing(tmp_path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir(parents=True)
    env, appdata = make_env(tmp_path)
    with pytest.raises(AppHomeSelectionCancelled):
        app_home(exe_dir=desktop, environ=env, chooser=lambda _d: None)
    assert list(desktop.iterdir()) == []
    assert not appdata_pointer(appdata).exists()
    assert list(appdata.iterdir()) == []


def test_exe_moved_recognised_via_appdata(tmp_path):
    """第一次在桌面选好，exe 换到别处后靠 APPDATA 认回，
    不再弹选择框，新位置旁边也不生成 txt。"""
    desktop = tmp_path / "Desktop"
    desktop.mkdir(parents=True)
    chosen = tmp_path / "D盘" / APP_FOLDER_NAME
    chosen.mkdir(parents=True)
    env, appdata = make_env(tmp_path)
    home = app_home(exe_dir=desktop, environ=env, chooser=lambda _d: chosen)
    assert home == chosen.resolve()

    moved_exe_dir = tmp_path / "E盘" / "工具"
    moved_exe_dir.mkdir(parents=True)

    def forbidden_chooser(_d):
        raise AssertionError("有 APPDATA 记录时不该再弹选择框")

    home2 = app_home(exe_dir=moved_exe_dir, environ=env, chooser=forbidden_chooser)
    assert home2 == chosen.resolve()
    assert list(moved_exe_dir.iterdir()) == []
    assert list(desktop.iterdir()) == []


def test_saved_folder_missing_asks_again(tmp_path):
    """所选文件夹被移动/不存在：重新选，记录更新到新选择。"""
    exe_dir = tmp_path / "Desktop"
    exe_dir.mkdir(parents=True)
    env, appdata = make_env(tmp_path)
    gone = tmp_path / "旧位置" / APP_FOLDER_NAME
    pointer = appdata_pointer(appdata)
    pointer.parent.mkdir(parents=True)
    pointer.write_text(str(gone) + "\n", encoding="utf-8-sig")
    new_parent = tmp_path / "新位置"
    new_parent.mkdir()
    home = app_home(exe_dir=exe_dir, environ=env, chooser=lambda _d: new_parent)
    assert home == (new_parent / APP_FOLDER_NAME).resolve()
    assert pointer.read_text(encoding="utf-8-sig").strip() == str(home)
    assert list(exe_dir.iterdir()) == []


def test_legacy_pointer_beside_exe_read_but_not_written(tmp_path):
    """兼容旧位置文件：exe 旁边有旧 txt 时能读到选择，
    但新版不改写它，记录写到 APPDATA。"""
    exe_dir = tmp_path / "Desktop"
    exe_dir.mkdir(parents=True)
    chosen = tmp_path / "D盘" / APP_FOLDER_NAME
    chosen.mkdir(parents=True)
    legacy = exe_dir / POINTER_NAME
    legacy.write_text(str(chosen) + "\n", encoding="utf-8-sig")
    env, appdata = make_env(tmp_path)

    def forbidden_chooser(_d):
        raise AssertionError("旧位置文件能认时不该弹选择框")

    home = app_home(exe_dir=exe_dir, environ=env, chooser=forbidden_chooser)
    assert home == chosen.resolve()
    # 旧文件原样不动，新记录在 APPDATA
    assert legacy.read_text(encoding="utf-8-sig").strip() == str(chosen)
    assert appdata_pointer(appdata).read_text(
        encoding="utf-8-sig"
    ).strip() == str(home)
    # 桌面上只有用户原先那个旧 txt，没有新增任何东西
    assert [p.name for p in exe_dir.iterdir()] == [POINTER_NAME]


def test_legacy_pointer_in_parent_dir_read(tmp_path):
    exe_dir = tmp_path / "工具" / "子目录"
    exe_dir.mkdir(parents=True)
    chosen = tmp_path / "D盘" / APP_FOLDER_NAME
    chosen.mkdir(parents=True)
    (exe_dir.parent / POINTER_NAME).write_text(
        str(chosen) + "\n", encoding="utf-8-sig"
    )
    env, _appdata = make_env(tmp_path)
    home = app_home(
        exe_dir=exe_dir,
        environ=env,
        chooser=lambda _d: (_ for _ in ()).throw(AssertionError("不该选")),
    )
    assert home == chosen.resolve()
    assert list(exe_dir.iterdir()) == []


def test_appdata_record_wins_over_legacy(tmp_path):
    exe_dir = tmp_path / "Desktop"
    exe_dir.mkdir(parents=True)
    env, appdata = make_env(tmp_path)
    appdata_home = tmp_path / "A" / APP_FOLDER_NAME
    legacy_home = tmp_path / "B" / APP_FOLDER_NAME
    appdata_home.mkdir(parents=True)
    legacy_home.mkdir(parents=True)
    pointer = appdata_pointer(appdata)
    pointer.parent.mkdir(parents=True)
    pointer.write_text(str(appdata_home) + "\n", encoding="utf-8-sig")
    (exe_dir / POINTER_NAME).write_text(
        str(legacy_home) + "\n", encoding="utf-8-sig"
    )
    home = app_home(exe_dir=exe_dir, environ=env, chooser=lambda _d: None)
    assert home == appdata_home.resolve()


def test_douyin_folder_rejected_and_no_cookie_copied(tmp_path):
    """抖音版文件夹不能选；选好 TikTok 文件夹后，
    不从抖音文件夹抄 Cookie。"""
    exe_dir = tmp_path / "Desktop"
    exe_dir.mkdir(parents=True)
    douyin_home = tmp_path / "抖音下载器点击版"
    (douyin_home / "Volume").mkdir(parents=True)
    (douyin_home / "Volume" / "settings.json").write_text(
        json.dumps({"cookie": "sessionid_ss=douyin-secret"}),
        encoding="utf-8",
    )
    env, _appdata = make_env(tmp_path)
    with pytest.raises(ValueError):
        app_home(exe_dir=exe_dir, environ=env, chooser=lambda _d: douyin_home)
    assert list(exe_dir.iterdir()) == []

    chosen_parent = tmp_path / "D盘"
    chosen_parent.mkdir()
    home = app_home(exe_dir=exe_dir, environ=env, chooser=lambda _d: chosen_parent)
    settings = home / "Volume" / "settings.json"
    if settings.exists():
        assert "douyin-secret" not in settings.read_text(encoding="utf-8-sig")


def test_engine_settings_read_gbk_cookie(tmp_path):
    """引擎 Settings.read 能读 GBK 编码的设置。"""
    from types import SimpleNamespace

    from src.config.settings import Settings

    volume = tmp_path / "Volume"
    volume.mkdir(parents=True)
    payload = json.dumps(
        {
            "cookie_tiktok": {"sessionid_ss": "gbk-secret"},
            "root": "D:/中文下载目录",
        },
        ensure_ascii=False,
    )
    (volume / "settings.json").write_bytes(payload.encode("gb18030"))
    console = SimpleNamespace(
        info=lambda *a, **k: None,
        error=lambda *a, **k: None,
        print=lambda *a, **k: None,
    )
    data = Settings(volume, console).read()
    assert data["cookie_tiktok"] == {"sessionid_ss": "gbk-secret"}
    assert data["root"] == "D:/中文下载目录"
    # TikTok 版默认只开 TikTok 平台
    assert Settings.default["tiktok_platform"] is True
    assert Settings.default["douyin_platform"] is False


def test_engine_settings_unreadable_backed_up_before_update(tmp_path):
    """设置读不懂时不能拿空配置直接覆盖：写入前先备份原文件。"""
    from types import SimpleNamespace

    from src.config.settings import Settings

    volume = tmp_path / "Volume"
    volume.mkdir(parents=True)
    (volume / "settings.json").write_text(
        '{"root": "D:/别丢", 坏掉的JSON', encoding="utf-8"
    )
    console = SimpleNamespace(
        info=lambda *a, **k: None,
        error=lambda *a, **k: None,
        print=lambda *a, **k: None,
    )
    settings = Settings(volume, console)
    data = settings.read()
    assert data["cookie_tiktok"] == ""
    data["cookie_tiktok"] = "sessionid_ss=new-secret"
    assert Settings.default["cookie_tiktok"] == ""
    settings.update(data)
    backups = list(volume.glob("settings.json.读不懂备份-*"))
    assert len(backups) == 1
    assert "别丢" in backups[0].read_text(encoding="utf-8")
    saved = json.loads(
        (volume / "settings.json").read_text(encoding="utf-8-sig")
    )
    assert saved["cookie_tiktok"] == "sessionid_ss=new-secret"
