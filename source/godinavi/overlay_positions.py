import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

import window_policy as wp
from godinavi.ui_fonts import current_font_family
from godinavi.window_attachment import attach_above, native_window_handle
from modal_window import activate_modal, bind_modal_drag, bind_modal_escape, place_modal

LABELS = {
    "KR": ("창 위치 고급 설정", "기본값", "화면 내", "자유", "전체 기본값 복원", "닫기",
           "도구 모음", "즐겨찾기 바", "미니맵", "월드맵", "시계", "스톱워치", "버프 타이머", "몬스터 목록", "파티 채팅", "파티 버프 바", "내구도 경고"),
    "JP": ("ウィンドウ位置の詳細設定", "既定", "画面内", "自由", "すべて既定に戻す", "閉じる",
           "ツールバー", "お気に入りバー", "ミニマップ", "ワールドマップ", "時計", "ストップウォッチ", "バフタイマー", "モンスター一覧", "パーティーチャット", "パーティーバフバー", "耐久度警告"),
    "ZH": ("視窗位置進階設定", "預設", "畫面內", "自由", "全部還原預設", "關閉",
           "工具列", "我的最愛列", "小地圖", "世界地圖", "時鐘", "碼錶", "增益計時器", "怪物列表", "隊伍聊天", "隊伍增益列", "耐久度警告"),
    "EN": ("Advanced window positions", "Default", "In game", "Free", "Reset all", "Close",
           "Toolbar", "Favorites bar", "Minimap", "World map", "Clock", "Stopwatch", "Buff timer", "Monster list", "Party chat", "Party buff bar", "Durability warning"),
}


MODAL_LABELS = {"KR":"\ubaa8\ub2ec \ucc3d","JP":"\u30e2\u30fc\u30c0\u30eb\u30a6\u30a3\u30f3\u30c9\u30a6","ZH":"\u6a21\u614b\u8996\u7a97","EN":"Modal windows"}


def _radio_icon(win, selected):
    size = max(15, round(win.winfo_fpixels("11p")))
    image = Image.new("RGBA", (80, 80))
    draw = ImageDraw.Draw(image)
    ink = "#ffce65" if selected else "#ac9c83"
    draw.ellipse((5, 5, 74, 74), outline=ink, width=8 if selected else 6)
    if selected:
        draw.ellipse((21, 21, 58, 58), fill=ink)
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=win)


def show(app):
    win = getattr(app, "placement_window", None)
    if win and win.winfo_exists():
        win.lift()
        activate_modal(win)
        return
    labels = LABELS[app.map_engine.ui_language]
    bg, bar, gold, text = "#2b2219", "#59482f", "#edbf59", "#f5e6c9"
    family = current_font_family()
    app.placement_window = win = tk.Toplevel(app.root, bg=bg)
    win.withdraw()
    win.overrideredirect(True)
    title = tk.Label(win, text=labels[0], bg=bar, fg=text, anchor="w", padx=12,
                     pady=8, font=(family, 11, "bold"), cursor="fleur")
    title.pack(fill="x")
    footer = tk.Frame(win, bg=bg)
    footer.pack(side="bottom", fill="x", padx=12, pady=10)
    table = tk.Frame(win, bg=bg)
    table.pack(fill="both", expand=True, padx=10, pady=(6, 0))
    table.columnconfigure(0, weight=1)
    values = {}
    modal_value = tk.StringVar(win, wp.modal.mode())
    modes = ("default", "inside", "free")
    win.radio_icons = (_radio_icon(win, False), _radio_icon(win, True))

    def apply():
        app.apply_window_policy(modes={k: v.get() for k, v in values.items()},
                                modal_inside=modal_value.get() == "inside")

    def reset():
        modal_value.set("inside")
        for value in values.values():
            value.set("default")
        apply()

    for col, label in enumerate(labels[1:4], 1):
        tk.Label(table, text=label, bg=bg, fg=gold, font=(family, 10), padx=10).grid(row=0, column=col)
    for row, policy in enumerate((*wp.policies, wp.modal), 1):
        color = "#382d21" if row % 2 else bg
        table.rowconfigure(row, weight=1)
        if policy is wp.modal:
            value = modal_value
            label = MODAL_LABELS[app.map_engine.ui_language]
        else:
            value = values[policy.name] = tk.StringVar(win, policy.mode())
            label = labels[row+5]
        tk.Label(table, text=label, anchor="w", padx=8, bg=color, fg=text,
                 font=(family, 10)).grid(row=row, column=0, sticky="nsew")
        for col, mode in enumerate(modes, 1):
            if policy is wp.modal and mode == "default":
                continue
            tk.Radiobutton(table, variable=value, value=mode, command=apply,
                           image=win.radio_icons[0], selectimage=win.radio_icons[1],
                           indicatoron=False, cursor="hand2", relief="flat", offrelief="flat",
                           bg=color, activebackground=bar, selectcolor=color,
                           bd=0, highlightthickness=1, highlightbackground=color,
                           highlightcolor=gold).grid(row=row, column=col, sticky="nsew")
    for label, action, side in ((labels[4], reset, "left"), (labels[5], win.destroy, "right")):
        tk.Button(footer, text=label, command=action, relief="flat", bg=bar, fg=text,
                  activebackground="#806846", activeforeground=text, padx=14,
                  font=(family, 10)).pack(side=side)
    _, bounds = place_modal(win, 430, 420, "overlay_positions")
    attach_above(win, native_window_handle(app.root))
    bind_modal_drag(win, (title,), lambda: bounds, "overlay_positions")
    bind_modal_escape(win, win.destroy)
    win.deiconify()
    activate_modal(win)
