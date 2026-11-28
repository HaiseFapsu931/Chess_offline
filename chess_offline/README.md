# ♞ Chess Offline

Ứng dụng cờ vua **thuần Python**, chạy **100% offline**, không cần cài thêm thư viện nào
(chỉ dùng thư viện chuẩn: `tkinter` đi kèm Python). Toàn bộ luật cờ và engine (bot) đều tự viết.

## Chạy

Yêu cầu: **Python 3.9+**. Không cần cài thêm thư viện nào.

```bash
python main.py            # tự chọn giao diện (xem bên dưới)
python main.py --web      # ép dùng giao diện web
python main.py --tk       # ép dùng giao diện tkinter
```

App có **2 giao diện**, dùng chung 100% logic cờ vua + engine:

| Giao diện | Khi nào dùng | Cách hoạt động |
|---|---|---|
| **tkinter** (cửa sổ riêng) | Windows / macOS / Linux có tkinter | Mặc định nếu máy có tkinter |
| **Web cục bộ** | **Haiku OS** hoặc máy không có tkinter | Python chạy một server nhỏ ở `127.0.0.1` rồi mở trình duyệt (WebPositive). **Không cần internet**, chỉ dùng thư viện chuẩn `http.server`. |

`python main.py` tự phát hiện: không có tkinter thì tự chuyển sang giao diện web.

### Chạy trên Haiku OS

1. Cài Python bằng HaikuDepot (hoặc `pkgman install python3`).
2. Mở Terminal, vào thư mục đã giải nén rồi chạy:
   ```sh
   python3 main.py --web        # hoặc: sh run_web.sh
   ```
3. Trình duyệt WebPositive sẽ tự mở. Nếu không tự mở, hãy mở WebPositive và vào địa chỉ in ra trong Terminal
   (thường là `http://127.0.0.1:8765/`).
4. Tắt ứng dụng: bấm nút **Thoát** trong trang, hoặc `Ctrl+C` trong Terminal.

Nếu cổng 8765 đang bận, app tự chọn cổng khác (xem địa chỉ in ra). Có thể chỉ định cổng: `--port 9000`.
Thêm `--no-browser` nếu không muốn app tự mở trình duyệt.

### Nếu muốn dùng tkinter mà báo thiếu
- Ubuntu/Debian: `sudo apt install python3-tk`
- Fedora: `sudo dnf install python3-tkinter`
- macOS (Homebrew): `brew install python-tk`
- Windows: cài lại Python, tick mục *tcl/tk and IDLE*.

## Tính năng

- **5 cấp độ bot** (Elo ước lượng): Tân thủ ~500 · Dễ ~800 · Vừa ~1200 · Khó ~1600 · Rất khó ~2000
- **Chơi tự do**: không giới hạn thời gian, có nút **Đi lại (Undo)**
- **Chơi theo giờ**: chọn sẵn 1p, 3p, 3+2, 5p, 10p, 10+5, 15+10, 30p hoặc tự nhập phút + giây cộng thêm mỗi nước; hết giờ là thua
- Chọn quân Trắng / Đen / Ngẫu nhiên
- Kéo-thả hoặc click-click để đi quân; đánh dấu nước đi hợp lệ, nước vừa đi, quân bị chiếu
- Đầy đủ luật: nhập thành, bắt tốt qua đường, phong cấp (có hộp chọn quân), chiếu hết, hòa cờ (stalemate),
  lặp thế 3 lần, luật 50 nước, không đủ quân chiếu hết
- Gợi ý nước đi, lật bàn cờ, hiển thị quân đã ăn + chênh lệch vật chất, danh sách nước đi (SAN)
- Lưu ván ra file **PGN**
- 4 giao diện bàn cờ (Xanh lá, Gỗ nâu, Xanh dương, Tím) – đổi trong menu *Giao diện bàn cờ*
- Cửa sổ co giãn tự do, bàn cờ tự scale

Phím tắt: `Ctrl+N` ván mới · `Ctrl+Z` đi lại · `H` gợi ý · `F` lật bàn cờ · `Ctrl+S` lưu PGN

## Cấu trúc mã nguồn

```
chess_offline/
├── main.py                  # điểm khởi chạy
├── run.bat / run.sh         # chạy nhanh (tự chọn giao diện)
├── run_web.bat / run_web.sh # chạy nhanh bằng giao diện web (Haiku)
├── requirements.txt         # (trống - không cần thư viện ngoài)
├── chessapp/
│   ├── board.py             # bàn cờ, sinh nước đi, luật cờ, make/unmake, FEN, SAN, Zobrist
│   ├── evaluation.py        # hàm đánh giá (vật chất + bảng vị trí quân + cặp tượng...)
│   ├── engine.py            # AI: negamax/alpha-beta, quiescence, TT, null-move, LMR, killer/history
│   ├── book.py              # sách khai cuộc nhỏ
│   ├── constants.py         # cấp độ bot (Level), theme màu, mốc thời gian
│   ├── clock.py             # đồng hồ cờ vua
│   ├── game.py              # logic một ván cờ (độc lập giao diện)
│   ├── pgn.py               # xuất PGN
│   ├── ui/                  # giao diện tkinter
│   │   ├── app.py           # cửa sổ chính, luồng bot, đồng hồ
│   │   ├── board_view.py    # widget bàn cờ (Canvas)
│   │   └── dialogs.py       # hộp thoại ván mới, phong cấp
│   └── web/                 # giao diện web cục bộ (cho Haiku / máy không có tkinter)
│       ├── session.py       # phiên chơi phía server (ván cờ, luồng bot) -> JSON
│       ├── server.py        # http.server chỉ lắng nghe 127.0.0.1 + mở trình duyệt
│       └── static/index.html# giao diện HTML/CSS/JS (quân cờ vẽ bằng SVG, không cần font)
└── tests/                   # unittest: perft, luật cờ, engine
```

Chạy test: `python -m unittest discover -s tests -v`

## Cách bot được điều chỉnh độ mạnh

Mỗi `Level` trong `chessapp/constants.py` có các tham số: độ sâu tìm kiếm, thời gian suy nghĩ tối đa,
độ nhiễu điểm (bot hay chọn nước kém hơn), xác suất đi bừa, độ dài sách khai cuộc, có dùng
quiescence search hay không. Bạn có thể tự chỉnh/ thêm cấp độ mới trong danh sách `LEVELS`.

> Lưu ý: Elo chỉ là **ước lượng**. Python chạy chậm hơn engine C/C++ rất nhiều nên cấp "Rất khó"
> (~2000) phụ thuộc vào tốc độ CPU của máy bạn; máy mạnh hơn sẽ tìm sâu hơn trong cùng thời gian.
> Muốn bot mạnh/yếu hơn, chỉnh `depth` và `move_time` của cấp tương ứng.
