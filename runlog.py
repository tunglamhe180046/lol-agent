"""Nhật ký chạy của app, để người dùng và AI agent xem lại app đã làm gì trong trận.

logs/state.json          trạng thái hiện tại, ghi đè liên tục
logs/2026-12-22.jsonl    mỗi dòng một sự kiện
logs/frames/*.jpg        ảnh dải tên lõi lúc app đọc được, hoặc thấy thẻ mà không đọc ra

Tất cả chỉ nằm trên máy này. Không ghi tên người chơi.
"""
import json
import os
import threading
import time
from pathlib import Path

import cv2

LOGS = Path(__file__).resolve().parent / "logs"
STATE = LOGS / "state.json"
FRAMES = LOGS / "frames"
KEEP_FRAMES = 60
STALE_SECONDS = 15


class RunLog:
    def __init__(self, folder=LOGS):
        self.folder, self.lock = Path(folder), threading.Lock()
        (self.folder / "frames").mkdir(parents=True, exist_ok=True)
        self.current = {"pid": os.getpid(), "running": True, "power": "off"}

    def event(self, kind, **data):
        line = json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, **data},
                          ensure_ascii=False)
        with self.lock, open(self.folder / time.strftime("%Y-%m-%d.jsonl"), "a",
                             encoding="utf-8") as file:
            file.write(line + "\n")

    def state(self, **changes):
        with self.lock:
            self.current.update(changes, updated=time.time())
            temporary = self.folder / "state.new"
            temporary.write_text(json.dumps(self.current, ensure_ascii=False), encoding="utf-8")
            try:
                temporary.replace(self.folder / "state.json")
            except PermissionError:
                pass  # có tiến trình khác đang đọc đúng lúc này; lần ghi sau sẽ cập nhật

    def frame(self, image, tag):
        """Lưu ảnh BGR, trả về tên file. Chỉ giữ các ảnh mới nhất."""
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{tag}.jpg"
        cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(
            self.folder / "frames" / name)
        for old in sorted((self.folder / "frames").glob("*.jpg"))[:-KEEP_FRAMES]:
            old.unlink(missing_ok=True)
        return name


def read_state():
    """Trạng thái app; running=False nếu app đã đóng hoặc lâu không cập nhật."""
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"running": False, "power": "off", "note": "App chưa chạy lần nào."}
    age = time.time() - state.pop("updated", 0)
    state["seconds_since_update"] = round(age, 1)
    if state.get("running") and age > STALE_SECONDS:
        state.update(running=False, power="off", note="App không còn cập nhật: đã đóng hoặc bị treo.")
    return state


def read_events(limit=50, kind=None):
    events = []
    for path in sorted(LOGS.glob("*.jsonl"), reverse=True):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            try:
                event = json.loads(line)
            except ValueError:
                continue  # dòng đang ghi dở
            if kind is None or event["kind"] == kind:
                events.append(event)
                if len(events) >= limit:
                    return events[::-1]
    return events[::-1]
