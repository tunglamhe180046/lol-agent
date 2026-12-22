"""MCP server để AI agent theo dõi LoL Agent khi người dùng đang chơi.

Chỉ đọc: không bật/tắt app, không gửi gì vào game. Chỉ xem được cửa sổ game, không xem
được cả màn hình, và chỉ khi người dùng đang bật app.
"""
import io
import json

from mcp.server.fastmcp import FastMCP, Image
from mcp.server.fastmcp.exceptions import ToolError

import runlog
import screen

GAME_PROCESS = "League of Legends.exe"
server = FastMCP("lol-agent")


@server.tool()
def app_status() -> str:
    """Trạng thái hiện tại của app: bật/tắt, có thấy game không, chế độ (ARAM Hỗn Loạn/TFT),
    tướng, thời gian mỗi lần đọc, lần xếp hạng gần nhất. Gọi cái này trước tiên."""
    return json.dumps(runlog.read_state(), ensure_ascii=False, indent=2)


@server.tool()
def recent_events(limit: int = 40, kind: str | None = None) -> str:
    """Nhật ký gần nhất, cũ trước mới sau. kind lọc theo loại: power, state, champion, offer
    (đọc được bảng chọn lõi và xếp hạng), miss (thấy thẻ nhưng không đọc ra tên), advice
    (đồ nên mua, nên bán và nhận xét về đội địch), tft_plan, tft_augment (người chơi ghi vào sổ), error."""
    events = runlog.read_events(max(1, min(limit, 300)), kind)
    return "\n".join(json.dumps(e, ensure_ascii=False) for e in events) or "Chưa có sự kiện."


@server.tool()
def list_frames() -> str:
    """Tên các ảnh dải tên lõi đã lưu, mới nhất ở cuối. Ảnh '-miss' là lúc app đọc hụt."""
    return "\n".join(p.name for p in sorted(runlog.FRAMES.glob("*.jpg"))) or "Chưa có ảnh."


@server.tool()
def get_frame(name: str = "latest") -> Image:
    """Xem một ảnh đã lưu theo tên trong list_frames, hoặc 'latest'."""
    frames = {p.name: p for p in sorted(runlog.FRAMES.glob("*.jpg"))}
    if not frames:
        raise ToolError("Chưa có ảnh nào.")
    path = frames.get(name) if name != "latest" else list(frames.values())[-1]
    if path is None:
        raise ToolError(f"Không có ảnh {name}.")
    return Image(data=path.read_bytes(), format="jpeg")


@server.tool()
def view_game() -> Image:
    """Chụp cửa sổ game ngay lúc này. Chỉ dùng được khi người dùng đang bật app."""
    if runlog.read_state().get("power") != "on":
        raise ToolError("App đang tắt nên không được chụp. Nhờ người dùng bật app.")
    try:
        image, _ = screen.capture(window=GAME_PROCESS)
    except screen.ScreenError as error:
        raise ToolError(str(error))
    image.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return Image(data=buffer.getvalue(), format="jpeg")


if __name__ == "__main__":
    server.run()
