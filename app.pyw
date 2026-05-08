import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser
import random
import threading
import re
from urllib.parse import unquote
import yt_dlp


def normalize_channel_url(url: str) -> str:
    """チャンネルURLに /videos を補完して動画一覧ページにする。
    プレイリストURL・すでに /videos 等がついている場合はそのまま返す。
    """
    url = unquote(url)
    # プレイリスト or 動画URLはそのまま
    if "playlist?list=" in url or "watch?" in url:
        return url
    # すでにタブが指定されていればそのまま
    if re.search(r"/(videos|shorts|streams|featured|community)$", url, re.I):
        return url
    # @handle / channel/UC... / c/name / user/name の末尾に /videos を追加
    if re.search(r"youtube\.com/(@[^/?#]+|channel/UC[\w-]+|c/[\w.-]+|user/[\w.-]+)$", url, re.I):
        return url.rstrip("/") + "/videos"
    return url


class ChannelDigApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Channel Dig")
        self.root.resizable(False, False)

        frame = ttk.Frame(root, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="YouTube チャンネル URL:").pack(anchor=tk.W)
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(frame, textvariable=self.url_var, width=60)
        self.url_entry.pack(fill=tk.X, pady=(4, 12))
        self.url_entry.bind("<Return>", lambda _: self._trigger())

        ttk.Label(frame, text="取得する動画の上限:").pack(anchor=tk.W)
        self.limit_var = tk.IntVar(value=2000)
        limit_spin = ttk.Spinbox(frame, from_=10, to=5000, increment=10,
                                 textvariable=self.limit_var, width=8)
        limit_spin.pack(anchor=tk.W, pady=(4, 16))

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X)
        self.btn = ttk.Button(btn_frame, text="ランダム動画を開く", command=self._trigger)
        self.btn.pack(side=tk.LEFT)
        self.reload_btn = ttk.Button(btn_frame, text="リスト更新", command=self._reload)
        self.reload_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.status_var = tk.StringVar()
        ttk.Label(frame, textvariable=self.status_var,
                  wraplength=400, foreground="gray").pack(pady=(12, 0))

        self._cache: list = []
        self._cache_key: tuple = ()

        self.url_entry.focus_set()

    def _cache_key_now(self) -> tuple:
        return (normalize_channel_url(self.url_var.get().strip()), self.limit_var.get())

    def _trigger(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("入力エラー", "チャンネルURLを入力してください。")
            return
        if self._cache and self._cache_key == self._cache_key_now():
            self._open_random(self._cache)
            return
        self._set_busy(True)
        self.status_var.set("動画リストを取得中…")
        threading.Thread(target=self._fetch_and_open, daemon=True).start()

    def _reload(self) -> None:
        self._cache = []
        self._cache_key = ()
        self._trigger()

    def _set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.btn.config(state=state)
        self.reload_btn.config(state=state)

    def _open_random(self, entries: list) -> None:
        video = random.choice(entries)
        video_url = f"https://www.youtube.com/watch?v={video['id']}"
        title = video.get("title") or video["id"]
        webbrowser.open(video_url)
        self.status_var.set(f"({len(entries)} 件中からランダム選択)\n{title}")

    def _fetch_and_open(self) -> None:
        url, limit = self._cache_key_now()
        try:
            ydl_opts = {
                "extract_flat": True,
                "quiet": True,
                "no_warnings": True,
                "playlistend": limit,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            entries = [e for e in (info.get("entries") or []) if e and e.get("id")
                       and e.get("_type") != "playlist"]
            if not entries:
                self.root.after(0, lambda: messagebox.showerror(
                    "エラー", "動画が見つかりませんでした。\nURLを確認してください。"))
                return

            self._cache = entries
            self._cache_key = (url, limit)
            self.root.after(0, lambda: self._open_random(entries))
        except Exception as exc:
            msg = str(exc)
            self.root.after(0, lambda: messagebox.showerror("エラー", msg))
            self.root.after(0, lambda: self.status_var.set(""))
        finally:
            self.root.after(0, lambda: self._set_busy(False))


if __name__ == "__main__":
    root = tk.Tk()
    ChannelDigApp(root)
    root.mainloop()
