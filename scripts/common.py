# -*- coding: utf-8 -*-
"""公共层：路径、Marshal 读取、符号/数值归一、JSON 落盘。

所有游戏数据都从 Data/*.dat（编译产物）读；PBS 只作为补充与人工比对。
"""
import io
import json
import os
import re

try:
    import rmarshal
except ImportError:                                    # pragma: no cover
    import sys
    sys.path.insert(0, os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
    import rmarshal

STATE_DIR = ".pkmn_guide"
OUT_DIR = "攻略"

# 输出文件名一律中文，方便直接翻文件夹
DATA_NAMES = {
    "dex": "图鉴数据.json",
    "moves": "招式数据.json",
    "items": "道具数据.json",
    "maps": "地图事件.json",
    "map_items": "地图道具.json",
    "gifts": "赠送宝可梦.json",
    "legends": "定点战斗.json",
    "services": "设施与商店.json",
    "encounters": "野生遭遇.json",
    "quests": "任务数据.json",
    "trainers": "训练家队伍.json",
    "level_caps": "等级上限.json",
}
PAGE_HOME = "总览.html"
PAGE_DEX = "图鉴速查.html"
PAGE_ENC = "遭遇速查.html"
ASSET_POKEMON = "assets/宝可梦图"
ASSET_ITEMS = "assets/道具图"


# ------------------------------------------------------------------ 路径
def find_game(arg=None):
    """定位游戏根目录（含 Data 目录）。"""
    cands = []
    if arg:
        cands.append(arg)
    for key in ("PKMN_GAME", "PKMN_GAME_DIR"):
        if os.environ.get(key):
            cands.append(os.environ[key])
    cands.append(os.getcwd())
    cands.append(os.path.dirname(os.getcwd()))
    for c in cands:
        if not c:
            continue
        c = os.path.abspath(c)
        if os.path.isdir(os.path.join(c, "Data")):
            return c
    raise SystemExit("✘ 找不到游戏目录（需要包含 Data/）。用法：--game \"<游戏根目录>\"")


def _p(x):
    """接受 路径 或 Game 对象。"""
    return x.root if hasattr(x, "root") else x


def data_dir(game):
    return os.path.join(_p(game), "Data")


def pbs_dir(game):
    return os.path.join(_p(game), "PBS")


def gfx_dir(game):
    return os.path.join(_p(game), "Graphics")


def data_path(game, key):
    """攻略/data 下的中文文件名；顺手清掉同名的旧英文文件。"""
    d = out_data(game)
    name = DATA_NAMES.get(key, key + ".json")
    path = os.path.join(d, name)
    legacy = os.path.join(d, key + ".json")
    if legacy != path and os.path.isfile(legacy):
        try:
            os.remove(legacy)
        except OSError:
            pass
    return path


def legacy_cleanup(game, name):
    """删掉早期版本生成的英文文件名（只在写出新文件之后调用）。"""
    path = os.path.join(out_dir(game), name)
    if os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass


def state_dir(game):
    d = os.path.join(_p(game), STATE_DIR)
    os.makedirs(d, exist_ok=True)
    return d


def out_dir(game):
    d = os.path.join(_p(game), OUT_DIR)
    os.makedirs(d, exist_ok=True)
    return d


def out_data(game):
    d = os.path.join(out_dir(game), "data")
    os.makedirs(d, exist_ok=True)
    return d


def out_md(game):
    d = os.path.join(out_dir(game), "md")
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------------ Marshal
def load_dat(path):
    """读一个 RXData/`.dat`，返回第一个对象。"""
    with open(path, "rb") as f:
        objs = rmarshal.loads_all(f.read())
    return objs[0] if objs else None


def try_load(path):
    try:
        return load_dat(path)
    except Exception:                                   # noqa: BLE001
        return None


def hpairs(obj):
    """RHash / dict / list-of-pairs → [(k, v), ...]。"""
    if obj is None:
        return []
    if isinstance(obj, rmarshal.RHash):
        return list(obj.pairs)
    if isinstance(obj, dict):
        return list(obj.items())
    if isinstance(obj, list):
        out = []
        for x in obj:
            if isinstance(x, (list, tuple)) and len(x) == 2:
                out.append((x[0], x[1]))
        return out
    return []


def ivars(obj, default=None):
    if obj is None:
        return default if default is not None else {}
    if isinstance(obj, rmarshal.RObject):
        return obj.ivars
    if hasattr(obj, "ivars"):
        return obj.ivars
    if isinstance(obj, dict):
        return obj
    return default if default is not None else {}


def get(obj, key, default=None):
    return ivars(obj).get(key, default)


def hget(obj, key, default=None):
    """RHash / dict 取键；`:species` 与 `species` 等价。"""
    if obj is None:
        return default
    k = key if str(key).startswith(":") else ":" + str(key)
    for kk, vv in hpairs(obj):
        if str(kk) in (k, str(key)):
            return vv
    return default


def sym(x):
    """`:PIDGEY` / `RStr('PIDGEY')` → `'PIDGEY'`。"""
    if x is None:
        return None
    s = str(x)
    if s.startswith(":"):
        s = s[1:]
    return s


def syms(seq):
    return [sym(x) for x in (seq or [])]


def as_int(x, default=0):
    try:
        return int(x)
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ JSON
def _json_default(o):
    s = str(o)
    return s[1:] if s.startswith(":") else s


def write_json(path, obj, indent=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent,
                  sort_keys=False, default=_json_default)
    os.replace(tmp, path)
    return path


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def state_json(game, name, default=None):
    return read_json(os.path.join(state_dir(game), name), default)


def save_state(game, name, obj):
    return write_json(os.path.join(state_dir(game), name), obj)


# ------------------------------------------------------------------ 文本
# 事件文本里的控制码：显示时要摘掉，但 \PN / \v[] 这类要换成可读文本
_CTRL_DROP = re.compile(
    r"\\(?:c\[\d+\]|C\[\d+\]|b|B|wtnp\[\d+\]|wt\[\d+\]|\.|!|\||>|<|\^"
    r"|me\[[^\]]*\]|se\[[^\]]*\]|sfx\[[^\]]*\]|bgm\[[^\]]*\]|bgs\[[^\]]*\]"
    r"|tsfx\[[^\]]*\]|sign\[[^\]]*\]|fn\[[^\]]*\]|ff\[[^\]]*\]|f\[[^\]]*\]"
    r"|s\[\d+\]|g\[\d+\]|ac\[\d+\]|autolinebreak)")

_REPLACE = {
    "\\PN": "玩家",
    "\\pm": "玩家",
    "\\n": "\n",
    "\\i": "",
}


def clean_text(s, player="玩家"):
    """把事件文本清成可读中文（去控制码，保留换行）。"""
    if not s:
        return ""
    t = str(s)
    t = t.replace("\\PN", player).replace("\\pm", player)
    t = _CTRL_DROP.sub("", t)
    t = t.replace("\\n", "\n").replace("\\t", "  ")
    t = t.replace("\\", "")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def one_line(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def slug(text):
    t = re.sub(r"[\\/:*?\"<>|\s]+", "-", str(text)).strip("-")
    return t or "untitled"
