@echo off
chcp 65001 >nul
python main.py --web || py main.py --web
pause
