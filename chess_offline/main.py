#!/usr/bin/env python3
"""Điểm khởi chạy của Chess Offline.

    python main.py            tự chọn: có tkinter -> cửa sổ tkinter; không có (vd. Haiku OS) -> giao diện web cục bộ
    python main.py --web      ép dùng giao diện web (mở trình duyệt, chạy offline qua 127.0.0.1)
    python main.py --tk       ép dùng tkinter
    python main.py --web --port 9000 --no-browser
"""
import argparse
import sys


def _tk_available() -> bool:
    try:
        import tkinter
    except ImportError:
        return False
    try:  # có thể import được nhưng không mở được cửa sổ (không có màn hình...)
        root = tkinter.Tk()
        root.destroy()
    except Exception:
        return False
    return True


def main() -> int:
    if sys.version_info < (3, 9):
        print("Cần Python 3.9 trở lên.")
        return 1

    parser = argparse.ArgumentParser(description="Chess Offline - cờ vua thuần Python")
    parser.add_argument("--web", action="store_true", help="dùng giao diện web (trình duyệt)")
    parser.add_argument("--tk", action="store_true", help="dùng giao diện tkinter")
    parser.add_argument("--port", type=int, default=0, help="cổng cho giao diện web (mặc định: tự chọn)")
    parser.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    args = parser.parse_args()

    use_web = args.web
    if not use_web:
        if _tk_available():
            from chessapp.ui.app import run
            run()
            return 0
        if args.tk:
            print("Không dùng được tkinter trên máy này.")
            print("  - Ubuntu/Debian: sudo apt install python3-tk | macOS: brew install python-tk")
            print("  - Haiku / hệ thống không có tkinter: chạy  python3 main.py --web")
            return 1
        print("Không tìm thấy tkinter -> chuyển sang giao diện web cục bộ (vẫn 100% offline).")
        use_web = True

    from chessapp.web.server import run_web
    run_web(port=args.port, launch_browser=not args.no_browser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
