# -*- coding: utf-8 -*-
"""开机入口：先补昨天漏掉的总结，再启动采集器。全程不弹窗。"""
import os
import sys
import time
import datetime
import subprocess

DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

import summary_popup as sp


def _start_tracker():
    tr_exe = os.path.join(DIR, "tracker.exe")
    if os.path.exists(tr_exe):
        subprocess.Popen([tr_exe], cwd=DIR, creationflags=0x08000000)
        return
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        alt = exe[: -len("python.exe")] + "pythonw.exe"
        if os.path.exists(alt):
            exe = alt
    subprocess.Popen([exe, os.path.join(DIR, "tracker.py")], cwd=DIR,
                     creationflags=0x08000000)


def already_done(day):
    if not os.path.exists(sp.DIGEST):
        return False
    import csv
    with open(sp.DIGEST, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            if (row.get("日期") or "") == day:
                return True
    return False


def main():
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    if not already_done(yesterday):
        front, back = sp.collect(yesterday)
        text = sp.render_day(yesterday, front, back)
        if text:
            sp.write_digest(yesterday, front, back)
            sp.archive("每日总结.log", yesterday, text)
            sp.cleanup_day(yesterday)

    _start_tracker()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # 出错也别挡着记录：直接把采集器拉起来
        try:
            _start_tracker()
        except Exception:
            pass
