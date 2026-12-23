# -*- coding: utf-8 -*-
"""汇总：前台用多久、后台挂了多久。"""
import csv
import glob
import os
import sys
from collections import defaultdict

if sys.platform == "win32":
    try:
        os.system("chcp 65001 >nul")
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    except Exception:
        pass

DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from usage_common import NAME_MAP, NAME_MAP_LOW, label, fmt


def read_rows(files):
    for f in files:
        with open(f, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                yield row


def main():
    pick = sys.argv[1] if len(sys.argv) > 1 else ""
    files = [f for f in sorted(glob.glob(os.path.join(DIR, "记录_*.csv")))
             if not pick or pick in os.path.basename(f)]
    if not files:
        print("还没有记录。")
        return

    front = defaultdict(int)
    back = defaultdict(int)
    by_day = defaultdict(int)
    for row in read_rows(files):
        day = (row.get("时间") or "")[:10]
        f = row.get("前台") or ""
        if f:
            front[f] += 60
            by_day[day] += 60
        for b in (row.get("后台") or "").split(";"):
            if b:
                back[b] += 60

    print("=== 前台 ===")
    for proc, sec in sorted(front.items(), key=lambda x: -x[1])[:15]:
        print(f"{label(proc):<18} {fmt(sec)}")

    print("\n=== 后台 ===")
    for proc, sec in sorted(back.items(), key=lambda x: -x[1])[:15]:
        print(f"{label(proc):<18} {fmt(sec)}")

    print("\n=== 按日期 ===")
    for day in sorted(by_day):
        print(f"{day}  {fmt(by_day[day])}")


if __name__ == "__main__":
    main()
    input("\n按回车关闭…")



