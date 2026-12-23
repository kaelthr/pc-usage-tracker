# -*- coding: utf-8 -*-
"""每分钟记一行：前台是哪个程序，后台还开着哪些程序。
记录_YYYY-MM.csv 列：时间, 前台, 窗口标题, 后台
"""
import ctypes
import ctypes.wintypes as wt
import csv
import os
import sys
import time
import datetime

import psutil

INTERVAL = 60
DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))

# 反作弊 / 平台守护：挂着不算你在用
ANTICHEAT = ("ace-", "ace_game", "sguard", "acegame", "vanguard", "easyanticheat",
             "battleye", "tenprotect", "xigncode", "anticheat", "wegame", "riotclient")

# 系统组件 / 驱动 / 厂商服务：不是应用
SYSTEM_NAMES = {
    "system", "registry", "memory compression", "svchost.exe", "csrss.exe",
    "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "smss.exe",
    "dwm.exe", "msmpeng.exe", "nissrv.exe", "audiodg.exe", "wmiprvse.exe",
    "searchindexer.exe", "spoolsv.exe", "taskhostw.exe", "conhost.exe",
    "runtimebroker.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "textinputhost.exe", "ctfmon.exe", "nvdisplay.container.exe", "nvcontainer.exe",
    "nvsphelper64.exe", "nvtelemetrycontainer.exe", "vivoesservice_x64.exe",
    "vivoservice.exe", "leappom.exe", "leapptray.exe", "mousocoreworker.exe",
    "usoclient.exe", "tiworker.exe", "trustedinstaller.exe", "wuauclt.exe",
    "mqttsvc.exe", "dsa_persist.exe", "igfxem.exe", "sihost.exe", "fontdrvhost.exe",
    "lockapp.exe", "dllhost.exe", "backgroundtaskhost.exe", "smartscreen.exe",
    "searchhost.exe", "applicationframehost.exe", "searchapp.exe", "shellexperiencehost.exe",
}

WELLKNOWN = {
    "weixin.exe", "wechat.exe", "wechatappex.exe", "qq.exe", "qqnt.exe",
    "cloudmusic.exe", "qqmusic.exe", "kugou.exe", "spotify.exe",
    "steam.exe", "steamwebhelper.exe", "douyin.exe", "bilibili.exe",
    "wps.exe", "wpp.exe", "et.exe", "jianyingpro.exe", "obs64.exe",
    "code.exe", "chrome.exe", "msedge.exe", "firefox.exe", "thunder.exe",
    "valorant-win64-shipping.exe", "tslgame.exe", "league of legends.exe",
}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def visible_window_pids():
    """有可见窗口的进程 = 用户真正开着的应用。"""
    pids = set()
    CALLBACK = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def _cb(hwnd, _):
        try:
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0:
                pid = wt.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value:
                    pids.add(pid.value)
        except Exception:
            pass
        return True

    user32.EnumWindows(CALLBACK(_cb), 0)
    return pids



def foreground():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return "", ""
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    name = ""
    proc = kernel32.OpenProcess(0x1000, False, pid.value)
    if proc:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(proc, 0, buf, ctypes.byref(size)):
            name = os.path.basename(buf.value)
        kernel32.CloseHandle(proc)
    length = user32.GetWindowTextLengthW(hwnd)
    title = ""
    if length > 0:
        tbuf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, tbuf, length + 1)
        title = tbuf.value
    return name, title


def classify(name, exe):
    low = (name or "").lower()
    path = (exe or "").lower()
    for k in ANTICHEAT:
        if k in low or k in path:
            return "反作弊"
    for k in ("service", "services", "svc", "daemon", "container",
              "worker", "telemetry", "updater", "tray"):
        if k in low:
            return "系统"
    if path.startswith("c:\\windows"):
        return "系统"
    if low in SYSTEM_NAMES:
        return "系统"
    return "应用"


EXCLUDE = {"nvidia overlay.exe", "nvidia share.exe", "overwolf.exe",
           "overwolfbrowser.exe", "overwolfhelper.exe", "overwolfhelper64.exe"}

ALIAS = {"wechatappex.exe": "Weixin.exe", "wechat.exe": "Weixin.exe",
         "steamwebhelper.exe": "steam.exe", "qqnt.exe": "QQ.exe"}


def running_apps():
    """只算真正开着的应用：有可见窗口的 + 常在托盘的几个。"""
    pids = visible_window_pids()
    names = set()
    for p in psutil.process_iter(["pid", "name", "exe"]):
        try:
            info = p.info
            n = info["name"]
            if not n or classify(n, info.get("exe")) != "应用":
                continue
            low = n.lower()
            if low in EXCLUDE or low.endswith(".tmp"):
                continue
            if info["pid"] in pids or low in WELLKNOWN:
                names.add(ALIAS.get(low, n))
        except (psutil.NoSuchProcess, psutil.AccessDenied, TypeError):
            continue
    names.discard("pythonw.exe")
    names.discard("python.exe")
    return sorted(names)


class Writer:
    def __init__(self):
        self.path = None
        self.f = None
        self.w = None

    def write(self, now, row):
        p = os.path.join(DIR, "记录_%04d-%02d.csv" % (now.year, now.month))
        if p != self.path:
            if self.f:
                self.f.close()
            new = not os.path.exists(p)
            self.f = open(p, "a", newline="", encoding="utf-8-sig")
            self.w = csv.writer(self.f)
            if new:
                self.w.writerow(["时间", "前台", "窗口标题", "后台"])
            self.path = p
        self.w.writerow(row)
        self.f.flush()


def main():
    out = Writer()
    while True:
        now = datetime.datetime.now()
        name, title = foreground()
        if classify(name, None) == "反作弊":
            name = "反作弊"
        name = ALIAS.get((name or "").lower(), name)
        apps = [a for a in running_apps() if a != name]
        out.write(now, [now.strftime("%Y-%m-%d %H:%M:%S"), name, title[:40], ";".join(apps)])
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

