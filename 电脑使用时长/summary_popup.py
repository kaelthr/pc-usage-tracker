# -*- coding: utf-8 -*-
"""每日小窗：读使用记录，弹一个小窗口总结今天（或上月）。"""
import csv
import glob
import os
import sys
import datetime
import zipfile
from collections import defaultdict

import tkinter as tk

DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from usage_common import NAME_MAP, NAME_MAP_LOW, label, fmt


def collect(day):
    front = defaultdict(int)
    back = defaultdict(int)
    for f in glob.glob(os.path.join(DIR, "记录_*.csv")):
        with open(f, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                if not (row.get("时间") or "").startswith(day):
                    continue
                name = row.get("前台") or ""
                if name:
                    front[name] += 60
                for b in (row.get("后台") or "").split(";"):
                    if b:
                        back[b] += 60
    return front, back


def render_day(day, front, back, until=False):
    if not front and not back:
        return None
    head = f"{day} 到现在：{fmt(sum(front.values()))}" if until else f"{day} 用了 {fmt(sum(front.values()))}"
    lines = [head, "", "前台"]
    for proc, sec in sorted(front.items(), key=lambda x: -x[1])[:5]:
        lines.append(f"  {label(proc)}  {fmt(sec)}")
    if back:
        lines += ["", "后台"]
        for proc, sec in sorted(back.items(), key=lambda x: -x[1])[:5]:
            lines.append(f"  {label(proc)}  {fmt(sec)}")
    return "\n".join(lines)


def build(day, until=None):
    front, back = collect(day)
    return render_day(day, front, back, bool(until))


DIGEST = os.path.join(DIR, "每日汇总.csv")


def write_digest(day, front, back):
    new = not os.path.exists(DIGEST)
    with open(DIGEST, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["日期", "类别", "程序", "秒"])
        for proc, sec in sorted(front.items(), key=lambda x: -x[1]):
            if sec >= 60:
                w.writerow([day, "前台", proc, sec])
        for proc, sec in sorted(back.items(), key=lambda x: -x[1]):
            if sec >= 60:
                w.writerow([day, "后台", proc, sec])


def build_month(ym):
    if not os.path.exists(DIGEST):
        return None
    front = defaultdict(int)
    back = defaultdict(int)
    days = set()
    with open(DIGEST, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not (row.get("日期") or "").startswith(ym):
                continue
            days.add(row["日期"])
            try:
                sec = int(float(row.get("秒") or 0))
            except ValueError:
                continue
            if row.get("类别") == "后台":
                back[row["程序"]] += sec
            else:
                front[row["程序"]] += sec
    if not front and not back:
        return None
    total = sum(front.values())
    y, m = ym.split("-")
    lines = [f"{y} 年 {int(m)} 月：{len(days)} 天，前台合计 {fmt(total)}",
             f"日均 {fmt(total // max(1, len(days)))}", "", "前台"]
    for proc, sec in sorted(front.items(), key=lambda x: -x[1])[:8]:
        lines.append(f"  {label(proc)}  {fmt(sec)}")
    if back:
        lines += ["", "后台"]
        for proc, sec in sorted(back.items(), key=lambda x: -x[1])[:8]:
            lines.append(f"  {label(proc)}  {fmt(sec)}")
    return "\n".join(lines)


def archive(path_name, title, text):
    path = os.path.join(DIR, path_name)
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n===== %s =====\n" % title)
        f.write(text + "\n")


def _is_fullscreen():
    import ctypes

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT),
                    ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd or not user32.IsWindowVisible(hwnd):
        return False
    r = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    mon = user32.MonitorFromWindow(hwnd, 2)
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False
    m = mi.rcMonitor
    return (r.left <= m.left and r.top <= m.top
            and r.right >= m.right and r.bottom >= m.bottom)


def wait_until_not_fullscreen(max_hours=4):
    import time

    deadline = time.time() + max_hours * 3600
    while _is_fullscreen():
        if time.time() > deadline:
            return False
        time.sleep(30)
    return True


def _stop_trackers():
    import psutil

    killed = 0
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            cl = p.info.get("cmdline") or []
        except Exception:
            continue
        if any("tracker.py" in str(x) or str(x).lower().endswith("tracker.exe") for x in cl):
            try:
                p.terminate()
                killed += 1
            except Exception:
                pass
    return killed


def _tracker_command():
    tr_exe = os.path.join(DIR, "tracker.exe")
    if os.path.exists(tr_exe):
        return [tr_exe]
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        alt = exe[: -len("python.exe")] + "pythonw.exe"
        if os.path.exists(alt):
            exe = alt
    return [exe, os.path.join(DIR, "tracker.py")]


def _start_tracker():
    import subprocess

    subprocess.Popen(_tracker_command(), cwd=DIR, creationflags=0x08000000)


def backup_data(day):
    """清理原始记录前，把当前所有数据和日志打包备份一份。"""
    try:
        backup_dir = os.path.join(DIR, "备份")
        os.makedirs(backup_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.join(backup_dir, "备份_%s_%s.zip" % (day, stamp))
        names = ["每日汇总.csv", "每日总结.log", "每月总结.log"]
        names += [os.path.basename(f) for f in glob.glob(os.path.join(DIR, "记录_*.csv"))]
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name in names:
                p = os.path.join(DIR, name)
                if os.path.exists(p):
                    z.write(p, arcname=name)
        return path
    except Exception:
        return None


def cleanup_day(day):
    """总结完把当天及更早的逐条记录删掉；清理前先自动备份。"""
    import time

    backup_data(day)
    stopped = _stop_trackers()
    if stopped:
        time.sleep(1.5)
    try:
        for f in glob.glob(os.path.join(DIR, "记录_*.csv")):
            with open(f, encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh))
            if len(rows) < 2:
                continue
            header, body = rows[0], rows[1:]
            idx = header.index("时间") if "时间" in header else 0
            keep = [r for r in body if r and r[idx][:10] > day]
            if len(keep) == len(body):
                continue
            with open(f, "w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(header)
                w.writerows(keep)
    finally:
        if stopped:
            _start_tracker()


def main():
    today = datetime.date.today()
    yesterday = today - datetime.timedelta(days=1)
    day_key = today.isoformat()

    month_text = None
    if today.day == 1:
        ym = yesterday.strftime("%Y-%m")
        month_text = build_month(ym)
        if month_text:
            archive("每月总结.log", ym, month_text)

    front, back = collect(day_key)
    text = render_day(day_key, front, back, until=True)
    title = "今天用到现在"
    if not text:
        text = build(yesterday.isoformat())
        title = "昨天用电脑总结"
    if not text:
        text = "还没有记录。"
    else:
        write_digest(day_key, front, back)
        archive("每日总结.log", day_key, text)
        cleanup_day(day_key)

    if month_text:
        text = month_text
        title = "上个月总结"

    if not wait_until_not_fullscreen():
        return

    root = tk.Tk()
    root.title(title)
    root.configure(bg="#ffffff")
    root.attributes("-topmost", True)
    root.geometry("400x440+%d+%d" % (120, 120))
    root.resizable(False, False)

    box = tk.Text(root, bg="#ffffff", fg="#333333", relief="flat",
                  font=("Microsoft YaHei UI", 10), wrap="word", height=16)
    box.pack(fill="both", expand=True, padx=18, pady=(14, 0))
    box.insert("1.0", text)
    box.configure(state="disabled")

    btn = tk.Button(root, text="知道了", command=root.destroy,
                    bg="#f2f2f2", fg="#1f1f1f", activebackground="#e4e4e4",
                    relief="flat", font=("Microsoft YaHei UI", 10), width=12)
    btn.pack(pady=12)

    root.after(5000, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()





