@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 安装依赖（先清华源，失败自动回官方源）...
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 (
    echo 清华源失败，改用官方源...
    python -m pip install -r requirements.txt
)
echo.
echo 完成。用法：python pkmn_guide.py --game "游戏目录" doctor
pause
