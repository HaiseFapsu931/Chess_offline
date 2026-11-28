#!/usr/bin/env python3
"""Điểm khởi chạy của Chess Offline.   Chạy:  python main.py"""
import sys


def main() -> int:
    if sys.version_info < (3, 9):
        print("Cần Python 3.9 trở lên.")
        return 1
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("Không tìm thấy tkinter (thư viện giao diện có sẵn trong Python).")
        print("  - Ubuntu/Debian:  sudo apt install python3-tk")
        print("  - Fedora:         sudo dnf install python3-tkinter")
        print("  - macOS (brew):   brew install python-tk")
        print("  - Windows: cài lại Python và tick mục 'tcl/tk and IDLE'.")
        return 1
    from chessapp.ui.app import run
    run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
