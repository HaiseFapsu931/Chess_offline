#!/bin/sh
# Chạy bằng giao diện web (dùng cho Haiku OS hoặc máy không có tkinter)
cd "$(dirname "$0")"
python3 main.py --web
