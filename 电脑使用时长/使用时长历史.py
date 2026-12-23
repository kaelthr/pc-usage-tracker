# -*- coding: utf-8 -*-
"""使用时长历史查看器。"""
import csv
import ctypes
import datetime
import glob
import json
import math
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
import calendar as calmod
from collections import defaultdict

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageTk

DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from usage_common import label, fmt

THEME_FILE = os.path.join(DIR, "theme.json")
THEMES = {
    "清新青绿": {
        "bg": "#F3F5F9", "card": "#FFFFFF", "text": "#1F2937", "sub": "#6B7280",
        "muted": "#9CA3AF", "border": "#E5E9F0", "row_bg": "#F8FAFC",
        "accent": "#2A9D8F", "accent_hover": "#23887C", "front": "#2A9D8F",
        "back": "#7C8BA1", "sel": "#E7F5F1",
        "palette": ["#B7E4DC", "#7CCABC", "#3DAA9A", "#16786E", "#0B4F48"],
    },
    "蓝紫科技": {
        "bg": "#F4F6FC", "card": "#FFFFFF", "text": "#1E2433", "sub": "#667085",
        "muted": "#98A2B3", "border": "#E3E8F5", "row_bg": "#F8FAFF",
        "accent": "#5B6EE1", "accent_hover": "#4A5CD0", "front": "#5B6EE1",
        "back": "#8B93B5", "sel": "#EEF1FF",
        "palette": ["#CBD5FA", "#93A8F5", "#6277E8", "#3D4FB5", "#252E73"],
    },
    "暖橙日落": {
        "bg": "#FBF6F0", "card": "#FFFDFA", "text": "#2D2018", "sub": "#7A6A5D",
        "muted": "#A99A8D", "border": "#EEDFD0", "row_bg": "#FDF7F1",
        "accent": "#E98A43", "accent_hover": "#D77730", "front": "#E98A43",
        "back": "#B58B6A", "sel": "#FFF3E6",
        "palette": ["#FDDBB8", "#F6B477", "#E98A43", "#B9591F", "#7A3412"],
    },
    "极简灰黑": {
        "bg": "#F6F7F8", "card": "#FFFFFF", "text": "#1F2328", "sub": "#6B7280",
        "muted": "#9CA3AF", "border": "#E5E7EB", "row_bg": "#F8F9FA",
        "accent": "#4B5563", "accent_hover": "#374151", "front": "#4B5563",
        "back": "#7C8BA1", "sel": "#ECEEF1",
        "palette": ["#B8BCC4", "#8A9099", "#5D636C", "#383D44", "#15181C"],
    },
}


def _load_theme_name():
    try:
        with open(THEME_FILE, encoding="utf-8") as f:
            name = json.load(f).get("theme")
        if name in THEMES:
            return name
    except Exception:
        pass
    return "清新青绿"


def _save_theme_name(name):
    try:
        with open(THEME_FILE, "w", encoding="utf-8") as f:
            json.dump({"theme": name}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


_current_theme = _load_theme_name()
ACCENT = ACCENT_HOVER = BG = CARD = TEXT = SUB = MUTED = BORDER = ROW_BG = FRONT_COLOR = BACK_COLOR = ""
SEL_BG = ""
CAL_PALETTE = []


def apply_theme(name):
    global _current_theme, ACCENT, ACCENT_HOVER, BG, CARD, TEXT, SUB, MUTED, BORDER, ROW_BG, SEL_BG, FRONT_COLOR, BACK_COLOR, CAL_PALETTE
    if name not in THEMES:
        name = "清新青绿"
    t = THEMES[name]
    _current_theme = name
    BG = t["bg"]
    CARD = t["card"]
    TEXT = t["text"]
    SUB = t["sub"]
    MUTED = t["muted"]
    BORDER = t["border"]
    ROW_BG = t["row_bg"]
    ACCENT = t["accent"]
    ACCENT_HOVER = t["accent_hover"]
    FRONT_COLOR = t["front"]
    BACK_COLOR = t["back"]
    SEL_BG = t["sel"]
    CAL_PALETTE = t["palette"]


apply_theme(_current_theme)

FONT = "Noto Sans SC"
WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def load_data():
    """每天的前台/后台时长（秒）：历史取 每日汇总.csv，未汇总的当天取 记录_*.csv。"""
    days = {}

    digest = os.path.join(DIR, "每日汇总.csv")
    if os.path.exists(digest):
        try:
            with open(digest, encoding="utf-8-sig", newline="") as fh:
                for row in csv.DictReader(fh):
                    day = (row.get("日期") or "").strip()
                    if len(day) < 10:
                        continue
                    proc = (row.get("程序") or "").strip()
                    try:
                        sec = int(float(row.get("秒") or 0))
                    except Exception:
                        continue
                    if not proc or sec <= 0:
                        continue
                    d = days.setdefault(day, {"front": defaultdict(int), "back": defaultdict(int)})
                    cat = (row.get("类别") or "").strip()
                    d["front" if cat == "前台" else "back"][label(proc)] += sec
        except Exception:
            pass

    summary_days = set(days)
    for f in sorted(glob.glob(os.path.join(DIR, "记录_*.csv"))):
        try:
            with open(f, encoding="utf-8-sig", newline="") as fh:
                for row in csv.DictReader(fh):
                    t = (row.get("时间") or "").strip()
                    if len(t) < 10:
                        continue
                    day = t[:10]
                    if day in summary_days:
                        continue
                    d = days.setdefault(day, {"front": defaultdict(int), "back": defaultdict(int)})
                    fg = (row.get("前台") or "").strip()
                    if fg:
                        d["front"][label(fg)] += 60
                    for b in (row.get("后台") or "").split(";"):
                        b = b.strip()
                        if b:
                            d["back"][label(b)] += 60
        except Exception:
            continue
    return days


def weekday_of(day):
    try:
        return WEEKDAYS[datetime.date.fromisoformat(day).weekday()]
    except Exception:
        return ""


def fmt_compact(sec):
    sec = int(sec)
    h = sec // 3600
    m = sec % 3600 // 60
    if h and m:
        return f"{h}h{m}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def _mix_color(color_a, color_b, ratio):
    a = color_a.lstrip("#")
    b = color_b.lstrip("#")
    ar, ag, ab = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
    br, bg_, bb = int(b[0:2], 16), int(b[2:4], 16), int(b[4:6], 16)
    return "#%02x%02x%02x" % (
        round(ar + (br - ar) * ratio),
        round(ag + (bg_ - ag) * ratio),
        round(ab + (bb - ab) * ratio),
    )


class App:
    def __init__(self, root):
        self.root = root
        self.days = {}
        self.selected = None
        self.day_buttons = {}
        self._pages = {}
        self._empty_day_page = None
        self._cal_buttons = {}
        self._cal_signature = None
        self.view_mode = "list"
        now = datetime.date.today()
        self.cal_year = now.year
        self.cal_month = now.month

        ctk.set_appearance_mode("light")
        root.title("电脑使用时长")
        root.geometry("1080x760")
        root.minsize(920, 640)
        root.configure(fg_color=BG)

        self._build_ui()
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.refresh()
        self.root.after(60000, self._auto_refresh)

    # ---------- UI ----------
    def _build_ui(self):
        root = self.root
        header = ctk.CTkFrame(root, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(20, 8))

        logo = ctk.CTkLabel(header, text="◷", width=46, height=46, corner_radius=14,
                            fg_color=ACCENT, text_color="#FFFFFF",
                            font=(FONT, 24, "bold"))
        logo.pack(side="left")

        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", padx=(14, 0), fill="x", expand=True)
        ctk.CTkLabel(titles, text="电脑使用时长", font=(FONT, 22, "bold"),
                     text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(titles, text="按天查看前台与后台应用的使用记录",
                     font=(FONT, 11), text_color=SUB).pack(anchor="w")

        self.overall = ctk.CTkLabel(header, text="", font=(FONT, 11),
                                    text_color=SUB)
        self.overall.pack(side="right", padx=(0, 12))
        ctk.CTkButton(header, text="↻ 刷新", width=76, height=34, corner_radius=10,
                      fg_color=CARD, hover_color="#EEF2F6", text_color=SUB,
                      border_width=1, border_color=BORDER,
                      font=(FONT, 11),
                      command=self.refresh).pack(side="right")
        self.view_btn = ctk.CTkButton(header, text="日历", width=72, height=34, corner_radius=10,
                                       fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#FFFFFF",
                                       border_width=0, font=(FONT, 11, "bold"),
                                       command=self.toggle_view)
        self.view_btn.pack(side="right", padx=(0, 8))
        self.view_btn.configure(text="列表" if self.view_mode == "calendar" else "日历")
        self._theme_canvas = tk.Canvas(header, width=4 * 104 + 8, height=56, bg=BG,
                                       highlightthickness=0, bd=0, cursor="hand2")
        self._theme_canvas.pack(side="right", padx=(0, 8))
        self._theme_canvas.bind("<Button-1>", self._on_theme_click)
        self._theme_font = tkfont.Font(family=FONT, size=10)
        self._theme_font_bold = tkfont.Font(family=FONT, size=10, weight="bold")
        self._theme_anim_id = None
        self._theme_pill_x = None
        self._draw_theme_control(_current_theme)

        # 顶部统计卡片
        stats = ctk.CTkFrame(root, fg_color="transparent")
        stats.pack(fill="x", padx=28, pady=(4, 14))
        for col in range(4):
            stats.grid_columnconfigure(col, weight=1)

        self.stat_days = self._stat_card(stats, 0, "记录天数", "0 天")
        self.stat_total = self._stat_card(stats, 1, "累计前台", "0 分")
        self.stat_avg = self._stat_card(stats, 2, "日均前台", "0 分")
        self.stat_latest = self._stat_card(stats, 3, "最近记录", "-")

        # 主体
        body = ctk.CTkFrame(root, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=28, pady=(0, 22))

        sidebar = ctk.CTkFrame(body, fg_color=CARD, corner_radius=16,
                               border_width=1, border_color=BORDER, width=270)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ctk.CTkLabel(sidebar, text="日期", font=(FONT, 12, "bold"),
                     text_color=TEXT, anchor="w").pack(fill="x", padx=16, pady=(16, 2))
        ctk.CTkLabel(sidebar, text="最新记录在前", font=(FONT, 10),
                     text_color=MUTED, anchor="w").pack(fill="x", padx=16, pady=(0, 8))

        self.datelist = ctk.CTkScrollableFrame(sidebar, fg_color="transparent",
                                               scrollbar_fg_color=CARD,
                                               scrollbar_button_color="#DDE3EA",
                                               scrollbar_button_hover_color="#C4CED9")
        self.datelist.pack(fill="both", expand=True, padx=6, pady=(0, 10))

        right = ctk.CTkFrame(body, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True, padx=(16, 0))

        # 当天标题卡
        day_card = ctk.CTkFrame(right, fg_color=CARD, corner_radius=16,
                                border_width=1, border_color=BORDER)
        day_card.pack(fill="x")
        left_box = ctk.CTkFrame(day_card, fg_color="transparent")
        left_box.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        self.day_title = ctk.CTkLabel(left_box, text="", font=(FONT, 15, "bold"),
                                      text_color=TEXT, anchor="w")
        self.day_title.pack(anchor="w")
        self.day_sub = ctk.CTkLabel(left_box, text="", font=(FONT, 10),
                                    text_color=SUB, anchor="w")
        self.day_sub.pack(anchor="w", pady=(2, 0))
        self.day_big = ctk.CTkLabel(day_card, text="", font=(FONT, 24, "bold"),
                                    text_color=ACCENT)
        self.day_big.pack(side="right", padx=20)

        self.detail = ctk.CTkScrollableFrame(right, fg_color=CARD, corner_radius=16,
                                             border_width=1, border_color=BORDER,
                                             scrollbar_fg_color=CARD,
                                             scrollbar_button_color="#DDE3EA",
                                             scrollbar_button_hover_color="#C4CED9")
        self.detail.pack(fill="both", expand=True, pady=(12, 0))
        self.list_body = body
        self._build_calendar_view(root)

    def _build_calendar_view(self, root):
        self.calendar_body = ctk.CTkFrame(root, fg_color="transparent")
        self.calendar_body.grid_columnconfigure(0, weight=1, uniform="calcols", minsize=420)
        self.calendar_body.grid_columnconfigure(1, weight=1, uniform="calcols", minsize=420)
        self.calendar_body.grid_rowconfigure(0, weight=1)
        card = ctk.CTkFrame(self.calendar_body, fg_color=CARD, corner_radius=16,
                            border_width=1, border_color=BORDER)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 16), pady=(6, 0))

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 6))
        ctk.CTkButton(top, text="‹", width=34, height=28, corner_radius=8,
                      fg_color="transparent", hover_color="#EEF2F6", text_color=TEXT,
                      font=(FONT, 16, "bold"), command=lambda: self._change_month(-1)).pack(side="left")
        self.calendar_month_label = ctk.CTkLabel(top, text="", font=(FONT, 14, "bold"),
                                                 text_color=TEXT)
        self.calendar_month_label.pack(side="left", padx=8)
        ctk.CTkButton(top, text="›", width=34, height=28, corner_radius=8,
                      fg_color="transparent", hover_color="#EEF2F6", text_color=TEXT,
                      font=(FONT, 16, "bold"), command=lambda: self._change_month(1)).pack(side="left")
        ctk.CTkButton(top, text="今天", width=50, height=28, corner_radius=8,
                      fg_color="#E9F5F3", hover_color="#D6ECE8", text_color=ACCENT,
                      font=(FONT, 9, "bold"), command=self._goto_today).pack(side="right")

        # 图例
        legend = ctk.CTkFrame(top, fg_color="transparent")
        legend.pack(side="right", padx=12)
        ctk.CTkLabel(legend, text="少", font=(FONT, 9), text_color=MUTED).pack(side="left")
        for color in CAL_PALETTE:
            box = ctk.CTkFrame(legend, width=12, height=12, fg_color=color, corner_radius=3)
            box.pack(side="left", padx=2)
        ctk.CTkLabel(legend, text="多", font=(FONT, 9), text_color=MUTED).pack(side="left")

        self.calendar_grid = ctk.CTkFrame(card, fg_color="transparent")
        self.calendar_grid.pack(fill="x", expand=False, padx=10, pady=(0, 8))
        for col in range(7):
            self.calendar_grid.grid_columnconfigure(col, weight=1, uniform="cal")

        right = ctk.CTkFrame(self.calendar_body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", pady=(6, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        day_card = ctk.CTkFrame(right, fg_color=CARD, corner_radius=16,
                                border_width=1, border_color=BORDER)
        day_card.grid(row=0, column=0, sticky="ew")
        left_box = ctk.CTkFrame(day_card, fg_color="transparent")
        left_box.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        self.cal_day_title = ctk.CTkLabel(left_box, text="选择日期", font=(FONT, 15, "bold"),
                                          text_color=TEXT, anchor="w")
        self.cal_day_title.pack(anchor="w")
        self.cal_day_sub = ctk.CTkLabel(left_box, text="点日历里的数字查看当天具体使用时间",
                                        font=(FONT, 10), text_color=SUB, anchor="w")
        self.cal_day_sub.pack(anchor="w", pady=(2, 0))
        self.cal_day_big = ctk.CTkLabel(day_card, text="", font=(FONT, 24, "bold"),
                                        text_color=ACCENT)
        self.cal_day_big.pack(side="right", padx=20)
        self.cal_detail = ctk.CTkScrollableFrame(right, fg_color=CARD, corner_radius=16,
                                                 border_width=1, border_color=BORDER,
                                                 scrollbar_fg_color=CARD,
                                                 scrollbar_button_color="#DDE3EA",
                                                 scrollbar_button_hover_color="#C4CED9")
        self.cal_detail.grid(row=1, column=0, sticky="nsew", pady=(12, 0))

    def _apply_view(self):
        if self.view_mode == "calendar":
            self.list_body.pack_forget()
            self.calendar_body.pack(fill="both", expand=True, padx=28, pady=(0, 22))
            if not self._cal_buttons or self._cal_signature != self._calendar_signature():
                self._render_calendar()
            else:
                self._update_calendar_highlight()
            self._show_cal_detail(self.selected)
        else:
            self.calendar_body.pack_forget()
            self.list_body.pack(fill="both", expand=True, padx=28, pady=(0, 22))

    def _recolor_widgets(self, old_theme, new_theme):
        mapping = {}
        for key in ("bg", "card", "text", "sub", "muted", "border", "row_bg",
                    "accent", "accent_hover", "front", "back", "sel"):
            old = str(old_theme[key]).lower()
            new = new_theme[key]
            if old != new.lower():
                mapping[old] = new
        for old_color, new_color in zip(old_theme["palette"], new_theme["palette"]):
            if old_color.lower() != new_color.lower():
                mapping[old_color.lower()] = new_color
        options = (
            "fg_color", "text_color", "border_color", "hover_color", "button_color",
            "dropdown_fg_color", "dropdown_text_color", "scrollbar_fg_color",
            "scrollbar_button_color", "scrollbar_button_hover_color", "selectcolor",
            "bg", "fg",
        )

        def walk(widget):
            for opt in options:
                try:
                    value = widget.cget(opt)
                except Exception:
                    continue
                if isinstance(value, str):
                    replacement = mapping.get(value.lower())
                    if replacement:
                        try:
                            widget.configure(**{opt: replacement})
                        except Exception:
                            pass
            for child in widget.winfo_children():
                walk(child)

        walk(self.root)

    def _round_rect(self, canvas, x1, y1, x2, y2, r, **kwargs):
        corners = [
            (x2 - r, y1 + r, -90),
            (x2 - r, y2 - r, 0),
            (x1 + r, y2 - r, 90),
            (x1 + r, y1 + r, 180),
        ]
        points = []
        for cx, cy, start in corners:
            for i in range(7):
                angle = math.radians(start + i * 90 / 6)
                points.extend((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        return canvas.create_polygon(points, smooth=True, splinesteps=12, **kwargs)

    def _glass_pill_image(self, accent, seg_w, height, scale=3):
        width = seg_w + 8
        w, h = width * scale, height * scale
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        px1, py1 = 8, 6
        px2, py2 = 8 + (seg_w - 8), height - 10
        radius = (py2 - py1) / 2

        # 柔和的底部投影
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.rounded_rectangle([px1 * scale, (py1 + 2) * scale, px2 * scale, (py2 + 2) * scale],
                             radius=radius * scale, fill=(15, 23, 42, 80))
        shadow = shadow.filter(ImageFilter.GaussianBlur(2 * scale))
        img.alpha_composite(shadow)

        # 半透明玻璃本体：上亮下柔，底部带一点主题色
        a = accent.lstrip("#")
        ar, ag, ab = int(a[0:2], 16), int(a[2:4], 16), int(a[4:6], 16)
        top = (255, 255, 255, 240)
        bottom = (
            int(255 * 0.82 + ar * 0.18),
            int(255 * 0.82 + ag * 0.18),
            int(255 * 0.82 + ab * 0.18),
            155,
        )
        grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        y0, y1 = int(py1 * scale), int(py2 * scale)
        for y in range(y0, y1 + 1):
            t = (y - y0) / max(1, y1 - y0)
            gd.line([(px1 * scale, y), (px2 * scale, y)],
                    fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4)))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [px1 * scale, py1 * scale, px2 * scale, py2 * scale],
            radius=radius * scale, fill=255,
        )
        img.alpha_composite(Image.composite(grad, Image.new("RGBA", (w, h), (0, 0, 0, 0)), mask))

        # 玻璃边缘和顶部高光
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([px1 * scale, py1 * scale, px2 * scale, py2 * scale],
                            radius=radius * scale, outline=(255, 255, 255, 255), width=2 * scale)
        d.line([((px1 + 12) * scale, (py1 + 5) * scale),
                ((px2 - 12) * scale, (py1 + 5) * scale)],
               fill=(255, 255, 255, 175), width=2 * scale)
        img = img.resize((width, height), Image.Resampling.LANCZOS)
        return ImageTk.PhotoImage(img)

    def _draw_theme_control(self, selected_name, pill_x=None):
        canvas = self._theme_canvas
        canvas.delete("all")
        try:
            canvas.configure(bg=BG)
        except Exception:
            pass
        width = int(canvas.cget("width"))
        height = int(canvas.cget("height"))
        seg_w = 104
        pad = 4
        base_fill = _mix_color(CARD, BG, 0.82)
        self._round_rect(canvas, 1, 3, width - 1, height - 3, 25,
                         fill=base_fill, outline=BORDER, width=1)
        names = list(THEMES.keys())
        if pill_x is None:
            idx = names.index(selected_name) if selected_name in names else 0
            pill_x = pad + idx * seg_w + 4
        self._theme_pill_image = self._glass_pill_image(
            THEMES[selected_name]["accent"], seg_w, height
        )
        canvas.create_image(pill_x - 8, 0, anchor="nw", image=self._theme_pill_image,
                            tags=("theme_pill",))
        self._theme_pill_x = pill_x
        for i, name in enumerate(names):
            theme = THEMES[name]
            selected = name == selected_name
            font = self._theme_font_bold if selected else self._theme_font
            text_w = font.measure(name)
            dot_w = 8
            gap = 5
            group_w = dot_w + gap + text_w
            seg_x = pad + i * seg_w
            sx = seg_x + (seg_w - group_w) / 2
            cy = height / 2
            canvas.create_oval(sx, cy - 4, sx + dot_w, cy + 4,
                               fill=theme["accent"], outline="")
            canvas.create_text(sx + dot_w + gap, cy, text=name, anchor="w",
                               font=font, fill=theme["accent"] if selected else SUB)

    def _on_theme_click(self, event):
        names = list(THEMES.keys())
        idx = int((event.x - 4) // 104)
        if 0 <= idx < len(names):
            self.change_theme(names[idx])

    def _cancel_theme_animation(self):
        anim_id = getattr(self, "_theme_anim_id", None)
        if anim_id is not None:
            try:
                self.root.after_cancel(anim_id)
            except Exception:
                pass
            self._theme_anim_id = None

    def _animate_theme_pill(self, start_x, target_x):
        self._cancel_theme_animation()
        frames = 20
        lo, hi = 8.0, 8.0 + 3 * 104

        def step(i=0):
            t = min(1.0, i / frames)
            c1 = 1.9
            c3 = c1 + 1
            eased = 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
            x = start_x + (target_x - start_x) * eased
            x = max(lo, min(hi, x))
            dx = x - self._theme_pill_x
            if dx:
                self._theme_canvas.move("theme_pill", dx, 0)
            self._theme_pill_x = x
            if t < 1.0:
                self._theme_anim_id = self.root.after(16, step, i + 1)
            else:
                self._theme_anim_id = None

        step(0)

    def change_theme(self, name):
        if name not in THEMES or name == _current_theme:
            return
        names = list(THEMES.keys())
        new_index = names.index(name)
        old_theme = THEMES[_current_theme]
        new_theme = THEMES[name]
        start_x = getattr(self, "_theme_pill_x", None)
        if start_x is None:
            start_x = 4 + names.index(_current_theme) * 104 + 4
        self._cancel_theme_animation()
        apply_theme(name)
        _save_theme_name(name)
        self._recolor_widgets(old_theme, new_theme)
        self._draw_theme_control(name, pill_x=start_x)
        self._animate_theme_pill(start_x, 4 + new_index * 104 + 4)
        try:
            self.root.configure(fg_color=BG)
        except Exception:
            pass

    def toggle_view(self):
        selected_before = self.selected
        if self.view_mode == "list":
            if self.selected:
                try:
                    y, m, _ = self.selected.split("-")
                    self.cal_year, self.cal_month = int(y), int(m)
                except Exception:
                    pass
            self.view_mode = "calendar"
            self.view_btn.configure(text="列表")
        else:
            self.view_mode = "list"
            self.view_btn.configure(text="日历")
        self._apply_view()
        if self.view_mode == "list":
            self.selected = selected_before
            self._update_day_highlight()
            self._show_day()
            self.root.after_idle(self._scroll_selected_date_into_view)

    def _change_month(self, delta):
        m = self.cal_month + delta
        y = self.cal_year
        if m < 1:
            m = 12
            y -= 1
        elif m > 12:
            m = 1
            y += 1
        self.cal_year, self.cal_month = y, m
        self._render_calendar()

    def _goto_today(self):
        now = datetime.date.today()
        self.cal_year, self.cal_month = now.year, now.month
        self.selected = now.isoformat()
        self._render_calendar()
        self._show_cal_detail(self.selected)

    def _render_calendar(self):
        grid = self.calendar_grid
        for w in grid.winfo_children():
            w.destroy()
        for col in range(7):
            grid.grid_columnconfigure(col, weight=1, uniform="cal")
        for col, wd in enumerate(WEEKDAYS):
            ctk.CTkLabel(grid, text=wd, font=(FONT, 10), text_color=SUB).grid(
                row=0, column=col, sticky="ew", pady=(0, 4), padx=2)
        self.calendar_month_label.configure(text=f"{self.cal_year} 年 {self.cal_month} 月")
        weeks = calmod.Calendar(firstweekday=0).monthdayscalendar(self.cal_year, self.cal_month)
        while len(weeks) < 6:
            weeks.append([0] * 7)
        max_sec = max((sum(d["front"].values()) for d in self.days.values()), default=0)
        scale = max(1, max_sec)
        text_palette = CAL_PALETTE
        self._cal_buttons = {}
        for r, week in enumerate(weeks[:6], start=1):
            for c, day in enumerate(week):
                if day == 0:
                    ctk.CTkLabel(grid, text="", width=44, height=50).grid(row=r, column=c, sticky="ew", padx=2, pady=2)
                    continue
                date_str = f"{self.cal_year:04d}-{self.cal_month:02d}-{day:02d}"
                sec = sum(self.days.get(date_str, {}).get("front", {}).values())
                selected = date_str == self.selected
                if sec > 0:
                    idx = min(len(text_palette) - 1, int(sec / scale * (len(text_palette) - 1)))
                    color = text_palette[idx]
                    font = (FONT, 14, "bold")
                else:
                    color = "#C4CDD5"
                    font = (FONT, 13)
                btn = ctk.CTkButton(
                    grid, text=str(day), width=44, height=50, corner_radius=8,
                    fg_color=SEL_BG if selected else "transparent",
                    hover_color="#EEF2F6", text_color=color,
                    border_width=0, font=font,
                    command=lambda d=date_str: self._select_from_calendar(d),
                )
                btn.grid(row=r, column=c, sticky="ew", padx=2, pady=2)
                self._cal_buttons[date_str] = btn
        self._cal_signature = self._calendar_signature()

    def _calendar_signature(self):
        return (self.cal_year, self.cal_month,
                tuple((day, sum(d["front"].values())) for day, d in sorted(self.days.items())))

    def _update_calendar_highlight(self):
        for day, btn in getattr(self, "_cal_buttons", {}).items():
            try:
                btn.configure(fg_color=SEL_BG if day == self.selected else "transparent")
            except Exception:
                pass

    def _select_from_calendar(self, day):
        self.selected = day
        self._update_calendar_highlight()
        self._show_cal_detail(day)

    def _show_cal_detail(self, day):
        for w in self.cal_detail.winfo_children():
            w.destroy()
        if not day:
            self.cal_day_title.configure(text="选择日期")
            self.cal_day_sub.configure(text="点日历里的数字查看当天具体使用时间")
            self.cal_day_big.configure(text="")
            return
        if day not in self.days:
            self.cal_day_title.configure(text=f"{day} {weekday_of(day)}")
            self.cal_day_sub.configure(text="这一天没有使用记录")
            self.cal_day_big.configure(text="0 分")
            tk.Label(self.cal_detail, text="这一天没有使用记录", font=(FONT, 12),
                     bg=CARD, fg=MUTED).pack(pady=40)
            return
        d = self.days[day]
        total = sum(d["front"].values())
        self.cal_day_title.configure(text=f"{day} {weekday_of(day)}")
        self.cal_day_sub.configure(text="按前台窗口统计 · 后台只统计开着的时间")
        self.cal_day_big.configure(text=fmt(total))
        page = tk.Frame(self.cal_detail, bg=CARD)
        page.pack(fill="both", expand=True)
        self._section(page, "前台应用", "前台窗口占用", d["front"], FRONT_COLOR, total)
        self._section(page, "后台应用", "开着窗口/托盘常驻", d["back"], BACK_COLOR,
                      max(1, sum(d["back"].values())), top=10)

    def _stat_card(self, parent, col, title, value):
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=14,
                            border_width=1, border_color=BORDER)
        card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 10, 0))
        ctk.CTkLabel(card, text=title, font=(FONT, 10),
                     text_color=SUB, anchor="w").pack(anchor="w", padx=16, pady=(12, 0))
        val = ctk.CTkLabel(card, text=value, font=(FONT, 17, "bold"),
                           text_color=TEXT, anchor="w")
        val.pack(anchor="w", padx=16, pady=(0, 12))
        return val

    # ---------- 滚轮 ----------
    def _on_mousewheel(self, event):
        delta = getattr(event, "delta", 0) or 0
        if not delta:
            return
        step = int(delta / 6 * 3)
        if step == 0:
            step = 1 if delta > 0 else -1
        for frame in (self.datelist, self.detail, self.cal_detail):
            try:
                if frame._check_if_valid_scroll(event.widget):
                    canvas = frame._parent_canvas
                    if canvas.yview() != (0.0, 1.0):
                        canvas.yview_scroll(-step, "units")
                    return "break"
            except Exception:
                continue

    # ---------- 刷新 ----------
    def _auto_refresh(self):
        try:
            self.refresh()
        except Exception:
            pass
        self.root.after(60000, self._auto_refresh)

    def refresh(self):
        old_days = self.days
        self.days = load_data()
        data_changed = self.days != old_days
        days_sorted = sorted(self.days)
        total_days = len(days_sorted)
        total_sec = sum(sum(d["front"].values()) for d in self.days.values())
        avg = total_sec // max(1, total_days)
        latest = days_sorted[-1] if days_sorted else None

        self.stat_days.configure(text=f"{total_days} 天")
        self.stat_total.configure(text=fmt(total_sec))
        self.stat_avg.configure(text=fmt(avg))
        self.stat_latest.configure(text=latest or "-")
        self.overall.configure(text=f"共 {total_days} 天 · 累计 {fmt(total_sec)}")

        if not self.selected:
            self.selected = latest
        if data_changed or not self.day_buttons:
            for w in self.detail.winfo_children():
                w.destroy()
            self._pages = {}
            self._empty_day_page = None
            self._build_date_list()
        self._show_day()
        if self.view_mode == "calendar":
            if not self._cal_buttons or self._cal_signature != self._calendar_signature():
                self._render_calendar()
            else:
                self._update_calendar_highlight()
            self._show_cal_detail(self.selected)

    def _build_date_list(self):
        for w in self.datelist.winfo_children():
            w.destroy()
        self.day_buttons = {}
        days = sorted(self.days, reverse=True)
        if not days:
            ctk.CTkLabel(self.datelist, text="还没有记录", text_color=MUTED,
                         font=(FONT, 11)).pack(pady=30)
            return
        for day in days:
            total = sum(self.days[day]["front"].values())
            active = day == self.selected
            btn = ctk.CTkButton(
                self.datelist,
                text=f"{day[5:]} {weekday_of(day)}\n{fmt(total).strip()}",
                height=52, corner_radius=10, anchor="w",
                fg_color=ACCENT if active else "transparent",
                hover_color="#DDF1ED" if not active else ACCENT_HOVER,
                text_color="#FFFFFF" if active else TEXT,
                border_width=0, font=(FONT, 11),
                command=lambda d=day: self.select_day(d),
            )
            try:
                btn._text_label.configure(justify="left", anchor="w")
            except Exception:
                pass
            btn.pack(fill="x", padx=4, pady=4)
            self.day_buttons[day] = btn
        # 给列表底部留出滚动余量，切换视图时可以把最后一天也滚到完整可见的位置
        ctk.CTkFrame(self.datelist, fg_color="transparent", height=60).pack(fill="x")

    def _update_day_highlight(self):
        for day, btn in self.day_buttons.items():
            active = day == self.selected
            try:
                btn.configure(
                    fg_color=ACCENT if active else "transparent",
                    hover_color=ACCENT_HOVER if active else "#DDF1ED",
                    text_color="#FFFFFF" if active else TEXT,
                )
            except Exception:
                pass

    def _scroll_detail_top(self):
        try:
            self.detail._parent_canvas.yview_moveto(0.0)
        except Exception:
            pass

    def _scroll_selected_date_into_view(self):
        btn = self.day_buttons.get(self.selected)
        if btn is None:
            return
        try:
            self.root.update_idletasks()
            canvas = self.datelist._parent_canvas
            bbox = canvas.bbox("all")
            if not bbox:
                return
            content_h = max(1, bbox[3] - bbox[1])
            view_h = max(1, canvas.winfo_height())
            y = btn.winfo_y()
            max_scroll = max(0, content_h - view_h)
            ys = [b.winfo_y() for b in self.day_buttons.values()]
            row_h = (ys[1] - ys[0]) if len(ys) > 1 else max(1, btn.winfo_height() + 8)
            first = ys[0] if ys else 6
            needed = max(0, y + btn.winfo_height() - view_h + 6)
            target = min(max(0, y), max_scroll)
            if target >= first:
                target = first + int((target - first) // row_h) * row_h
            if target < needed:
                target = first + math.ceil((needed - first) / row_h) * row_h
            target = min(target, max_scroll)
            canvas.yview_moveto(target / content_h)
        except Exception:
            pass

    def select_day(self, day):
        if day == self.selected:
            return
        self.selected = day
        self._update_day_highlight()
        self._show_day()
        self.root.after_idle(self._scroll_detail_top)

    def _show_day(self):
        if not self.selected:
            self.day_title.configure(text="")
            self.day_sub.configure(text="")
            self.day_big.configure(text="")
            return
        day = self.selected
        if day not in self.days:
            self.day_title.configure(text=f"{day} {weekday_of(day)}")
            self.day_sub.configure(text="这一天没有使用记录")
            self.day_big.configure(text="0 分")
            for p in self._pages.values():
                try:
                    p.pack_forget()
                except Exception:
                    pass
            if self._empty_day_page is None or not self._empty_day_page.winfo_exists():
                self._empty_day_page = tk.Frame(self.detail, bg=CARD)
                tk.Label(self._empty_day_page, text="这一天没有使用记录", font=(FONT, 12),
                         bg=CARD, fg=MUTED).pack(pady=40)
            self._empty_day_page.pack(fill="both", expand=True)
            return
        if self._empty_day_page is not None:
            try:
                self._empty_day_page.pack_forget()
            except Exception:
                pass
        d = self.days[day]
        day_total = sum(d["front"].values())
        self.day_title.configure(text=f"{day} {weekday_of(day)}")
        self.day_sub.configure(text="按前台窗口统计 · 后台只统计开着的时间")
        self.day_big.configure(text=fmt(day_total))

        page = self._pages.get(day)
        for p in self._pages.values():
            if p is not page:
                p.pack_forget()
        if page is None:
            page = tk.Frame(self.detail, bg=CARD)
            self._pages[day] = page
            self._section(page, "前台应用", "前台窗口占用", d["front"], FRONT_COLOR, day_total)
            self._section(page, "后台应用", "开着窗口/托盘常驻", d["back"], BACK_COLOR,
                          max(1, sum(d["back"].values())), top=10)
        page.pack(fill="both", expand=True)

    def _section(self, parent, title, subtitle, data, color, total, top=12):
        head = tk.Frame(parent, bg=CARD)
        head.pack(fill="x", padx=18, pady=(16, 4))
        tk.Label(head, text=title, font=(FONT, 13, "bold"),
                 bg=CARD, fg=TEXT, anchor="w").pack(side="left")
        tk.Label(head, text=subtitle, font=(FONT, 10),
                 bg=CARD, fg=MUTED, anchor="w").pack(side="left", padx=(10, 0))

        items = sorted(data.items(), key=lambda x: -x[1])
        if not items:
            tk.Label(parent, text="没有记录", font=(FONT, 11),
                     bg=CARD, fg=MUTED).pack(anchor="w", padx=18, pady=(0, 10))
            return
        rest = items[top:]
        if rest:
            items = items[:top]
            items.append(("其他", sum(v for _, v in rest)))
        maxsec = items[0][1] or 1
        for name, sec in items:
            row = tk.Frame(parent, bg=ROW_BG, height=40)
            row.pack(fill="x", padx=12, pady=4)
            row.pack_propagate(False)
            tk.Label(row, text=name, width=18, anchor="w",
                     font=(FONT, 11), bg=ROW_BG, fg=TEXT).pack(side="left", padx=(10, 4))
            bar = tk.Frame(row, bg="#E8EDF3", height=8)
            bar.pack(side="left", fill="x", expand=True, padx=(6, 10), pady=16)
            bar.pack_propagate(False)
            fill = tk.Frame(bar, bg=color)
            fill.place(relx=0, rely=0, relheight=1, relwidth=min(1.0, sec / maxsec))
            tk.Label(row, text=fmt(sec), width=10, anchor="e",
                     font=(FONT, 10), bg=ROW_BG, fg=SUB).pack(side="left")
            pct = (sec / total * 100) if total else 0
            tk.Label(row, text=f"{pct:.0f}%", width=5, anchor="e",
                     font=(FONT, 10), bg=ROW_BG, fg=MUTED).pack(side="left", padx=(0, 10))


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    root = ctk.CTk()
    try:
        ico = os.path.join(DIR, "app_icon.ico")
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
