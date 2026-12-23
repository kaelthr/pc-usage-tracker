# -*- coding: utf-8 -*-
"""程序显示名与时长格式化的公共模块，供 report / summary_popup / 使用时长历史 共用。"""
NAME_MAP = {
    "Code.exe": "VS Code", "chrome.exe": "Chrome", "msedge.exe": "Edge",
    "WeChat.exe": "微信", "Weixin.exe": "微信", "QQ.exe": "QQ",
    "Douyin.exe": "抖音", "cloudmusic.exe": "网易云音乐", "QQMusic.exe": "QQ音乐",
    "explorer.exe": "资源管理器", "WindowsTerminal.exe": "终端",
    "powershell.exe": "PowerShell", "pwsh.exe": "PowerShell",
    "python.exe": "Python", "pythonw.exe": "Python", "steam.exe": "Steam",
    "steamwebhelper.exe": "Steam", "VALORANT-Win64-Shipping.exe": "无畏契约",
    "TSLGame.exe": "PUBG", "javaw.exe": "Java 程序",
    "jkchess_hd.exe": "金铲铲之战", "jkchess.exe": "金铲铲之战",
    "金铲铲之战pc版（beta测试）.exe": "金铲铲之战",
    "wps.exe": "WPS", "wpp.exe": "WPS 演示", "et.exe": "WPS 表格",
    "dsh next.exe": "DSH", "wechatappex.exe": "微信小程序",
    "clouddrive_desktop_widget.exe": "阿里云盘",
    "pcsuite.exe": "手机助手", "kook.exe": "KOOK", "lxwp.exe": "WPS 轻文档",
    "doubao.exe": "豆包",
    "searchhost.exe": "系统搜索",
    "Folia.exe": "Folia",
    "JianyingPro.exe": "剪映",
    "SakuraFrp.exe": "樱花内网穿透",
}
NAME_MAP_LOW = {k.lower(): v for k, v in NAME_MAP.items()}


def label(proc):
    if not proc:
        return ""
    hit = NAME_MAP.get(proc) or NAME_MAP_LOW.get(proc.lower())
    if hit:
        return hit
    return proc[:-4] if proc.lower().endswith(".exe") else proc


def fmt(sec):
    sec = int(sec)
    h = sec // 3600
    m = sec % 3600 // 60
    if h:
        return f"{h}小时{m}分" if m else f"{h}小时"
    return f"{m}分"
