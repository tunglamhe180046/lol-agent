# LoL Agent

App Windows hỗ trợ người chơi ARAM Hỗn Loạn và TFT (Đấu Trường Chân Lý). Chạy hoàn toàn trên máy, dùng luật tự viết, không gọi AI bên ngoài và không đọc bộ nhớ game.

## Tính năng

**ARAM Hỗn Loạn**
- Chọn tướng: đọc thẻ tướng, tướng đang cầm, đội mình và hàng chờ ở phòng chọn, rồi gợi ý hai nhóm: tướng dễ cho người mới, và tướng bù phần đội đang thiếu (kể cả khó). Độ dễ chấm riêng cho ARAM (xem `aram_ease.py`), là nhận định chứ không phải tỉ lệ thắng.
- Tự nhận tướng, đọc bảng chọn lõi bằng OCR và xếp hạng độ hợp của từng lõi.
- Gợi ý đồ nên mua, nên bán theo đội địch, lấy từ Live Client Data API chính thức của game.
- Chấm từng món bạn đang mang (hợp, tạm được, nên đổi), kể cả khi mua nhầm hoặc mở lại app giữa trận.
- Mỗi lần bạn mở bảng Tab, app đọc lõi của đội địch trên bảng đó rồi tính lại đồ. Nhiều lõi dùng chung một hình: lõi nào viền vàng là còn phân vân, trỏ chuột vào nó khi mở Tab để app đọc tên, hoặc bấm vào nó trong app để chọn. Ô hiện hình kỹ năng là lõi cường hóa kỹ năng đó của tướng.
- Tướng hỗ trợ dễ bấm nhưng ít sát thương và không đỡ được đòn (`basics.HELPERS`) xếp sau tướng tự lo được, trừ khi đội đã đủ người đỡ và người đánh.
- Trước trận là trang chọn tướng. Vào trận thì mọi thứ nằm trên **một trang**: lõi, đồ đang mang, mẹo và combo, nâng chiêu, đồ nên mua, đội địch. Cỡ chữ tự chọn cho vừa cửa sổ, và chỉ phần có dữ liệu mới mới vẽ lại. Nút Toàn màn hình hoặc phím F11 để phóng to.
- Phần cách chơi, xem được ngay lúc chờ vào trận: cách chơi cơ bản và combo cho ba tình huống: cấu máu, giao tranh, bị áp sát (`basics.py`, trong trận thì bỏ qua chiêu chưa học), nội tại và các chiêu của tướng, nên nâng chiêu nào trước theo hướng đồ (trâu, AD, AP), điểm kế tiếp dành cho chiêu nào tính từ cấp chiêu đang có, và cách đi tiếp khi lỡ nâng sai. Thứ tự nâng (`skill_order.py`) do người viết app soạn. Thứ tự combo được đối chiếu với mô tả chiêu của Riot và các combo trong [awesome-league-of-legends](https://github.com/sorena-ai/awesome-league-of-legends) (Apache-2.0). Đây là cách quen dùng chứ không phải tỉ lệ thắng.

**TFT (mùa 19)**
- 5 hướng đội hình lập trước trận, độ dễ tính từ tỉ lệ cửa hàng, việc nên làm ở mốc 2-1 đến 5-1.
- Sổ lõi: bạn ghi lõi đã chọn, app nhắc cách tận dụng.
- Sau trận: đưa ảnh chụp bàn cờ vào để xem lại lối chơi.

App không đọc bàn cờ TFT trong trận và không theo dõi đối thủ trong trận, theo [quy định TFT của Riot](https://support-developer.riotgames.com/hc/en-us/articles/22698732381587-Teamfight-Tactics). Điểm số là độ hợp, không phải tỉ lệ thắng.

## Cài và chạy

Cần Windows và Python 3.13. Nhấp đúp `xem-man-hinh.bat`: lần đầu nó tự cài thư viện và tải kho dữ liệu, sau đó mở app. Hoặc chạy tay:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe build_db.py
.venv\Scripts\python.exe viewer.py
```

Chọn ARAM hoặc TFT, rồi bấm công tắc để bật. Sau mỗi bản cập nhật của game, chạy lại `build_db.py`. Sang mùa TFT mới, phải sửa thêm `tft_set.py`.

## Kiểm tra

```powershell
.venv\Scripts\python.exe test_advisor.py
.venv\Scripts\python.exe test_pick.py
.venv\Scripts\python.exe test_page.py
.venv\Scripts\python.exe test_board.py
.venv\Scripts\python.exe test_tft.py
.venv\Scripts\python.exe test_review.py
.venv\Scripts\python.exe test_vision.py text --screens 8
```

Các bài thử dùng màn hình và game giả lập. Phần chọn tướng và phần TFT chưa được thử với ảnh từ client và trận thật.

## Nguồn dữ liệu

- [Data Dragon](https://developer.riotgames.com/docs/lol) và [CommunityDragon](https://www.communitydragon.org/): tướng, trang bị, lõi, ảnh. Repo không chứa các file này.
- [NoxuTFT](https://noxutft.com/tft-shop-odds) và [Blitz](https://blitz.gg/tft/articles/tft-set-19-champions-traits-unlocks): tộc hệ và tỉ lệ cửa hàng mùa 19.

LoL Agent isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
