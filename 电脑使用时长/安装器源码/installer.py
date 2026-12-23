# -*- coding: utf-8 -*-
"""电脑使用时长 安装/卸载器（单文件 exe）。"""
import os
import sys
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog

PLUGIN_NAME = "电脑使用时长"
APP_VERSION = "1.0.0"
APP_ID = "电脑使用时长"
TASK_NAME = "电脑使用时长-每日22点总结"
CREATE_NO_WINDOW = 0x08000000

TEST_MODE = os.environ.get("USAGE_INSTALLER_TEST") == "1"

if os.environ.get("USAGE_INSTALLER_META"):
    META_FILE = Path(os.environ["USAGE_INSTALLER_META"])
else:
    META_FILE = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / APP_ID / "install.json"

DEFAULT_DIR = Path(os.environ.get("USAGE_INSTALLER_DIR")
                   or r"D:\新建文件夹\程序猿\电脑使用时长\安装目录")
DESKTOP_LNK = Path(os.path.expanduser("~")) / "Desktop" / "使用时长历史.lnk"
STARTUP_DIR = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP_LNK = STARTUP_DIR / "电脑使用时长-后台记录.lnk"


def resource_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def payload_dir():
    env = os.environ.get("USAGE_INSTALLER_PAYLOAD")
    if env and Path(env).is_dir():
        return Path(env)
    return resource_dir() / "payload"


def _ps(script):
    cmd = ["powershell", "-NoProfile", "-Command", script]
    flags = CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=flags)


def _esc(text):
    return str(text).replace("'", "''")


def _shortcut(lnk, target, args, workdir, icon):
    script = f"""
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut('{_esc(lnk)}')
$s.TargetPath = '{_esc(target)}'
$s.Arguments = '{_esc(args)}'
$s.WorkingDirectory = '{_esc(workdir)}'
$s.IconLocation = '{_esc(icon)},0'
$s.Save()
"""
    r = _ps(script)
    if r.returncode != 0:
        raise RuntimeError("创建快捷方式失败: " + (r.stderr or r.stdout).strip()[:200])


def _create_task(dest):
    script = f"""
$action = New-ScheduledTaskAction -Execute '{_esc(dest / "summary_popup.exe")}' -WorkingDirectory '{_esc(dest)}'
$trigger = New-ScheduledTaskTrigger -Daily -At 22:00
Register-ScheduledTask -TaskName '{_esc(TASK_NAME)}' -Action $action -Trigger $trigger -Force | Out-Null
"""
    r = _ps(script)
    if r.returncode != 0:
        exe = str(dest / "summary_popup.exe")
        r2 = subprocess.run(["schtasks", "/Create", "/F", "/TN", TASK_NAME, "/TR", '"%s"' % exe,
                             "/SC", "DAILY", "/ST", "22:00"], capture_output=True, text=True,
                            creationflags=CREATE_NO_WINDOW)
        if r2.returncode != 0:
            raise RuntimeError("创建计划任务失败: " + ((r.stderr or r.stdout) + (r2.stderr or r2.stdout)).strip()[:200])


def _remove_task():
    script = f"Unregister-ScheduledTask -TaskName '{_esc(TASK_NAME)}' -Confirm:$false -ErrorAction SilentlyContinue"
    try:
        _ps(script)
    except Exception:
        pass
    try:
        subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True,
                       creationflags=CREATE_NO_WINDOW)
    except Exception:
        pass


def _remove_file(path):
    try:
        if Path(path).exists():
            Path(path).unlink()
    except Exception:
        pass


def _stop_tracker(dest):
    if TEST_MODE:
        return
    target = str(Path(dest) / "tracker.exe").lower()
    script = f"""
Get-CimInstance Win32_Process | Where-Object {{
  $_.Name -eq 'tracker.exe' -and (
    ($_.ExecutablePath -and $_.ExecutablePath.ToLower() -eq '{_esc(target)}') -or
    ($_.CommandLine -and $_.CommandLine.ToLower().Contains('{_esc(os.path.dirname(target))}'))
  )
}} | ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}
"""
    try:
        _ps(script)
    except Exception:
        pass


def _start_tracker(dest):
    if TEST_MODE:
        return
    try:
        subprocess.Popen([str(Path(dest) / "tracker.exe")], cwd=str(dest), creationflags=CREATE_NO_WINDOW)
    except Exception:
        pass


def _load_meta():
    try:
        if not META_FILE.exists():
            return None
        data = json.loads(META_FILE.read_text(encoding="utf-8"))
        d = Path(data.get("install_dir", ""))
        if str(d) and d.exists():
            return d
    except Exception:
        pass
    return None


def is_installed():
    d = _load_meta()
    if d is None:
        return False
    return (d / "history.exe").is_file() or (d / "tracker.exe").is_file()


def _copy_payload(dest):
    src = payload_dir()
    if not src.is_dir() or not (src / "history.exe").is_file():
        raise FileNotFoundError("安装包内缺少程序文件: " + str(src))
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.is_file():
            shutil.copy2(item, dest / item.name)
    readme = f"""电脑使用时长 使用说明
版本：{APP_VERSION}

1. 双击桌面「使用时长历史」查看每天使用情况。
2. 后台每 60 秒自动记录一次，开机自动启动。
3. 每天 22:00 自动总结并弹出小窗。
4. 数据保存在安装目录的 CSV / 日志里，卸载会删除整个安装目录。
"""
    (dest / "使用说明.txt").write_text(readme, encoding="utf-8-sig")


def install_to(dest):
    dest = Path(dest)
    _copy_payload(dest)
    if not TEST_MODE:
        _shortcut(DESKTOP_LNK, dest / "history.exe", "", dest, dest / "app_icon.ico")
        _shortcut(STARTUP_LNK, dest / "boot.exe", "", dest, dest / "app_icon.ico")
        _create_task(dest)
        _start_tracker(dest)
    META_FILE.parent.mkdir(parents=True, exist_ok=True)
    META_FILE.write_text(json.dumps({"install_dir": str(dest)}, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest


PROGRAM_FILES = [
    "history.exe", "tracker.exe", "boot.exe", "summary_popup.exe", "report.exe",
    "app_icon.ico", "app_icon.png", "使用说明.txt",
]


def _remove_program_files(dest):
    dest = Path(dest)
    for name in PROGRAM_FILES:
        _remove_file(dest / name)


def uninstall(delete_history=False):
    dest = _load_meta()
    if dest is not None and not TEST_MODE:
        _stop_tracker(dest)
        _remove_task()
        _remove_file(DESKTOP_LNK)
        _remove_file(STARTUP_LNK)
    if dest is not None and dest.exists():
        if delete_history:
            shutil.rmtree(dest, ignore_errors=False)
        else:
            _remove_program_files(dest)
    try:
        if META_FILE.exists():
            META_FILE.unlink()
    except Exception:
        pass
    return dest, delete_history


def run_selftest():
    report = []
    tmp = Path(tempfile.mkdtemp(prefix="usage_selftest_"))
    try:
        dest = tmp / "Programs" / APP_ID
        meta = tmp / "meta" / "install.json"
        os.environ["USAGE_INSTALLER_TEST"] = "1"
        global META_FILE, TEST_MODE
        old_meta, old_test = META_FILE, TEST_MODE
        META_FILE, TEST_MODE = meta, True
        report.append("payload=" + str(payload_dir()))
        report.append("installed_before=%s" % is_installed())
        install_to(dest)
        report.append("installed_after=%s" % is_installed())
        report.append("has_history_exe=%s" % (dest / "history.exe").is_file())
        (dest / "每日汇总.csv").write_text("日期,类别,程序,秒\n2026-12-22,前台,test,60\n", encoding="utf-8-sig")
        uninstall(delete_history=False)
        report.append("keep_installed=%s" % is_installed())
        report.append("keep_history_data=%s" % (dest / "每日汇总.csv").is_file())
        report.append("keep_program_gone=%s" % (not (dest / "history.exe").exists()))
        install_to(dest)
        uninstall(delete_history=True)
        report.append("delete_installed=%s" % is_installed())
        report.append("delete_dir_exists=%s" % dest.exists())
        META_FILE, TEST_MODE = old_meta, old_test
    except Exception as exc:
        report.append("selftest_error=%s" % exc)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = Path(tempfile.gettempdir()) / "usage_installer_selftest.txt"
    out.write_text("\n".join(report), encoding="utf-8")
    return "\n".join(report)


def enable_dpi_awareness():
    try:
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    except Exception:
        pass


class InstallerApp:
    BG = "#121218"
    CARD = "#1b1b24"
    FG = "#f5f5f7"
    MUTED = "#a1a1aa"
    ACCENT = "#e06255"

    def __init__(self, root):
        self.root = root
        self.installed_dir = _load_meta()
        self.installed = bool(self.installed_dir and ((self.installed_dir / "history.exe").is_file() or (self.installed_dir / "tracker.exe").is_file()))
        try:
            import ctypes
            dpi = int(ctypes.windll.user32.GetDpiForSystem())
            root.tk.call("tk", "scaling", max(1.0, dpi / 72.0))
        except Exception:
            try:
                root.tk.call("tk", "scaling", 1.333)
            except Exception:
                pass
        root.title(f"{PLUGIN_NAME} 安装器")
        root.geometry("760x600")
        root.minsize(760, 600)
        root.configure(bg=self.BG)
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        self.frame = tk.Frame(root, bg=self.BG)
        self.frame.pack(fill="both", expand=True, padx=28, pady=24)
        self.show_main()

    def clear(self):
        for w in self.frame.winfo_children():
            w.destroy()

    def label(self, text, size=12, color=None, weight="normal"):
        return tk.Label(self.frame, text=text, font=("Noto Sans SC", size, weight),
                        bg=self.BG, fg=color or self.FG, anchor="w", justify="left", wraplength=680)

    def button(self, text, command, bg=None, fg=None, parent=None):
        return tk.Button(parent or self.frame, text=text, command=command,
                         font=("Noto Sans SC", 12, "bold"), bg=bg or "#2a2a36", fg=fg or self.FG,
                         activebackground=self.ACCENT, activeforeground="#fff",
                         relief="flat", bd=0, padx=14, pady=12, cursor="hand2")

    def action_row(self, specs):
        row = tk.Frame(self.frame, bg=self.BG)
        row.pack(fill="x", pady=(16, 0))
        for i, (text, command, bg, fg) in enumerate(specs):
            row.grid_columnconfigure(i, weight=1, uniform="btn")
            b = self.button(text, command, bg=bg, fg=fg, parent=row)
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 10, 0))
        return row

    def show_main(self):
        self.clear()
        self.label(PLUGIN_NAME, 20, weight="bold").pack(anchor="w")
        self.label("使用时长记录 · 安装 / 卸载", 11, self.MUTED).pack(anchor="w", pady=(4, 18))
        if self.installed:
            self.label("已安装", 14, "#fca5a5", weight="bold").pack(anchor="w")
            self.label(f"安装位置：{self.installed_dir}", 11, self.FG).pack(anchor="w", pady=(4, 16))
            self.label("再次运行本安装器将执行卸载。\n卸载会移除程序、快捷方式和计划任务；历史记录可单独选择是否删除。", 11, self.MUTED).pack(anchor="w", pady=(0, 12))
            self.delete_history_var = tk.BooleanVar(value=True)
            tk.Checkbutton(self.frame, text="同时删除历史记录（记录 CSV、每日汇总、日志、备份）",
                           variable=self.delete_history_var, font=("Noto Sans SC", 11),
                           bg=self.BG, fg=self.FG, selectcolor=self.CARD,
                           activebackground=self.BG, activeforeground=self.FG,
                           highlightthickness=0).pack(anchor="w", pady=(0, 12))
            self.action_row([
                ("卸载 " + PLUGIN_NAME, self.show_confirm1, "#dc2626", "#fff"),
                ("退出", self.root.destroy, None, None),
            ])
            return
        self.label("选择安装位置", 11, self.MUTED).pack(anchor="w", pady=(0, 6))
        row = tk.Frame(self.frame, bg=self.BG)
        row.pack(fill="x", pady=(0, 12))
        row.grid_columnconfigure(0, weight=1)
        self.path_var = tk.StringVar(value=str(DEFAULT_DIR))
        self.path_entry = tk.Entry(row, textvariable=self.path_var, font=("Noto Sans SC", 11),
                                   bg=self.CARD, fg=self.FG, insertbackground=self.FG, relief="flat")
        self.path_entry.grid(row=0, column=0, sticky="ew", ipady=8, padx=(0, 8))
        browse = self.button("浏览…", self.browse, parent=row)
        browse.grid(row=0, column=1, sticky="ns", ipady=4)
        self.label("安装后会创建桌面快捷方式和开机启动；每天 22:00 自动总结。\n卸载时可以选择保留或删除历史记录。", 11, self.MUTED).pack(anchor="w", pady=(0, 14))
        self.action_row([
            ("安装 " + PLUGIN_NAME, self.show_confirm1, self.ACCENT, "#fff"),
            ("退出", self.root.destroy, None, None),
        ])

    def browse(self):
        d = filedialog.askdirectory(initialdir=str(Path(self.path_var.get()).parent), title="选择安装位置")
        if d:
            self.path_var.set(d)

    def show_confirm1(self):
        self.clear()
        name = "卸载" if self.installed else "安装"
        self.label(f"确认{name}（第 1 次）", 18, weight="bold").pack(anchor="w")
        self.label("请点击下方按钮确认。", 11, self.MUTED).pack(anchor="w", pady=(4, 16))
        if self.installed:
            choice = "同时删除全部历史记录" if self.delete_history_var.get() else "保留历史记录（CSV、日志、备份留在安装目录）"
            text = f"即将卸载「{PLUGIN_NAME}」。\n安装位置：{self.installed_dir}\n将移除程序、桌面/开机快捷方式和计划任务。\n历史记录处理：{choice}。"
        else:
            text = f"即将安装「{PLUGIN_NAME}」。\n安装位置：{self.path_var.get()}\n将创建快捷方式、开机启动和每日 22:00 总结任务，并立即开始后台记录。"
        self.label(text, 11).pack(anchor="w", pady=(0, 18))
        self.action_row([
            (f"确认{name}（第 1 次）", self.show_confirm2, self.ACCENT, "#fff"),
            ("取消", self.root.destroy, None, None),
        ])

    def show_confirm2(self):
        self.clear()
        name = "卸载" if self.installed else "安装"
        self.label(f"确认{name}（第 2 次）", 18, weight="bold").pack(anchor="w")
        self.label("这是最后一步确认，点击后立即执行且不能撤销。", 11, self.MUTED).pack(anchor="w", pady=(4, 16))
        if self.installed:
            if self.delete_history_var.get():
                text = f"再确认一次：确定要卸载「{PLUGIN_NAME}」并删除全部历史记录吗？"
            else:
                text = f"再确认一次：确定要卸载「{PLUGIN_NAME}」并保留历史记录吗？"
            bg = "#dc2626"
        else:
            text = f"再确认一次：现在开始安装「{PLUGIN_NAME}」吗？"
            bg = self.ACCENT
        self.label(text, 11).pack(anchor="w", pady=(0, 18))
        self.action_row([
            (f"确认{name}（第 2 次）", self.perform, bg, "#fff"),
            ("取消", self.root.destroy, None, None),
        ])

    def perform(self):
        try:
            if self.installed:
                delete_history = bool(self.delete_history_var.get())
                dest, _ = uninstall(delete_history=delete_history)
                if delete_history:
                    extra = "\n\n历史记录已删除。"
                else:
                    extra = f"\n\n历史记录已保留在：{dest}"
                self.show_result(True, f"已卸载「{PLUGIN_NAME}」。{extra}")
            else:
                dest = install_to(Path(self.path_var.get().strip()))
                self.show_result(True, f"已安装到：{dest}\n\n桌面快捷方式「使用时长历史」已创建；\n开机启动和每天 22:00 总结任务已设置；\n后台记录已开始。")
        except Exception as exc:
            self.show_result(False, f"操作失败：{exc}\n\n" + ("" if self.installed else "如果安装失败，请检查安装目录是否有写入权限。"))

    def show_result(self, ok, text):
        self.clear()
        self.label("完成" if ok else "失败", 18, "#86efac" if ok else "#f87171", weight="bold").pack(anchor="w")
        self.label(text, 11).pack(anchor="w", pady=(12, 18))
        self.action_row([("关闭", self.root.destroy, None, None)])


def main():
    if "--selftest" in sys.argv:
        run_selftest()
        return 0
    enable_dpi_awareness()
    root = tk.Tk()
    InstallerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        try:
            r = tk.Tk(); r.withdraw()
            from tkinter import messagebox
            messagebox.showerror(PLUGIN_NAME, f"程序出错：{exc}", parent=r)
        except Exception:
            pass
        sys.exit(1)
