#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple \
  || python3 -m pip install -r requirements.txt
echo "完成：python3 pkmn_guide.py --game \"<游戏目录>\" doctor"
