# -*- coding: utf-8 -*-
"""剧情骨架：给地图排一个可编辑的推进顺序，并为每张地图生成可读摘要。"""
import os
import re

from common import (as_int, get, hpairs, one_line, read_json, save_state,
                    state_dir, sym, write_json, out_data)
from mapdata import load_map_infos, list_maps, parse_map
from sources import ENCOUNTER_ZH

# 训练家类型前缀 → 剧情权重
NOISE = re.compile(
    r"Followers\.|pbNoticePlayer|setTempSwitchOn|pbTrainerIntro|pbTrainerEnd"
    r"|pbSetEventTime|pbWait|pbMoveRoute|get_self\.|pbExclaim|pbToneChangeAll"
    r"|pbChangePlayer|pbSetPokemonCenter|pbRecordLastBattle|pbPlayLastBattle")

BOSS_HINTS = ("LEADER_", "ELITEFOUR", "CHAMPION", "GYM", "BOSS", "RIVAL",
              "ADMIN", "LEADER", "PROFESSOR", "TEAM")


def _start_map(game):
    mid = as_int(get(game.system, "@start_map_id"), 1)
    return mid or 1


def build_order(game, maps, emit=None):
    """从起始地图出发，沿传送与地图连接做 BFS，产出推荐顺序。"""
    by_id = {m["id"]: m for m in maps}
    infos = load_map_infos(game)
    order, seen = [], set()
    queue = [_start_map(game)]

    conns = {}
    for row in hpairs(game.connections_raw) if isinstance(game.connections_raw, list) else []:
        pass
    conns = _connections(game)

    while queue:
        mid = queue.pop(0)
        if mid in seen or mid not in by_id:
            continue
        seen.add(mid)
        order.append(mid)
        nxt = []
        for ev in by_id[mid]["events"]:
            for pg in ev["pages"]:
                for st in pg["steps"]:
                    if st["t"] == "transfer" and st.get("map"):
                        nxt.append(as_int(st["map"]))
        nxt += conns.get(mid, [])
        nxt.sort()
        for n in nxt:
            if n not in seen and n in by_id:
                queue.append(n)

    rest = [m["id"] for m in maps if m["id"] not in seen]
    rest.sort()
    order += rest

    rows = []
    for i, mid in enumerate(order, 1):
        m = by_id[mid]
        score, tags = _score(m)
        rows.append({
            "step": i,
            "map": mid,
            "name": m["name"],
            "score": score,
            "tags": tags,
            "events": len(m["events"]),
        })
    path = os.path.join(state_dir(game), "story_order.json")
    write_json(path, {"order": rows})
    if emit:
        emit("  推进顺序 %d 张地图 → %s" % (len(rows), path))
    return rows


def _connections(game):
    out = {}
    raw = game.connections_raw
    rows = raw if isinstance(raw, list) else []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        a, b = as_int(row[0]), as_int(row[3])
        if a and b:
            out.setdefault(a, []).append(b)
            out.setdefault(b, []).append(a)
    return out


def _score(m):
    score, tags = 0, []
    for ev in m["events"]:
        for pg in ev["pages"]:
            for st in pg["steps"]:
                t = st["t"]
                if t == "trainer":
                    score += 3
                    ty = str(st.get("type") or "")
                    if any(ty.startswith(h) for h in BOSS_HINTS):
                        score += 6
                        tags.append("首领战")
                elif t == "quest":
                    score += 2
                    tags.append("任务")
                elif t == "transfer":
                    score += 1
                elif t == "wild":
                    score += 4
                    tags.append("定点战")
                elif t == "gift":
                    score += 2
    tags = list(dict.fromkeys(tags))
    return score, tags


# ------------------------------------------------------------------ 摘要
VAR_OP = {0: "==", 1: ">=", 2: "<=", 3: ">", 4: "<", 5: "!="}

DIR_ZH = {"N": "北", "S": "南", "E": "东", "W": "西",
          "NE": "东北", "NW": "西北", "SE": "东南", "SW": "西南"}
DIR_CN = {"北": "N", "南": "S", "东": "E", "西": "W"}


def _exits(game, mid):
    out = []
    rows = game.connections_raw if isinstance(game.connections_raw, list) else []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        a, da, b, db = as_int(row[0]), str(row[1]), as_int(row[3]), str(row[4])
        if a == mid:
            out.append("%s → %03d %s" % (DIR_ZH.get(da, da), b, game.map_name(b)))
        elif b == mid:
            out.append("%s → %03d %s" % (DIR_ZH.get(db, db), a, game.map_name(a)))
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def _wild(game, mid):
    out = []
    for k, obj in hpairs(game.encounters_raw):
        if as_int(get(obj, "@map")) != mid:
            continue
        version = as_int(get(obj, "@version"))
        for method, lst in hpairs(get(obj, "@types")):
            names = [game.species_name(r[1]) for r in (lst or [])
                     if isinstance(r, (list, tuple)) and len(r) >= 3]
            if names:
                label = ENCOUNTER_ZH.get(sym(method), sym(method))
                if version:
                    label += " v%d" % version
                out.append("%s（%d 种）" % (label, len(set(names))))
    return out


def _mon_line(mon):
    bits = [mon["name"] or mon["species"]]
    if mon.get("level"):
        bits.append("Lv%d" % mon["level"])
    if mon.get("item_zh"):
        bits.append("@%s" % mon["item_zh"])
    if mon.get("moves_zh"):
        bits.append("[%s]" % "/".join(mon["moves_zh"]))
    return " ".join(bits)


def digest_map(game, mid, data=None, brief=False):
    data = data or parse_map(game, mid)
    if data is None:
        return "# 地图 %03d（缺失）\n" % as_int(mid)
    lines = []
    lines.append("# %03d %s" % (data["id"], data["name"]))
    meta = ["尺寸 %dx%d" % (data.get("width", 0), data.get("height", 0))]
    if data.get("outdoor"):
        meta.append("室外")
    lines.append("> " + "｜".join(meta))

    exits = _exits(game, data["id"])
    if exits:
        lines.append("> 出口： " + "；".join(exits))
    wild = _wild(game, data["id"])
    if wild:
        lines.append("> 野生： " + "；".join(wild))
    cond_of = {}

    for ev in data["events"]:
        title = "## 事件 %s（%d,%d）" % (ev["name"] or "EV", ev["x"], ev["y"])
        body = []
        for pg in ev["pages"]:
            cond = pg.get("cond") or {}
            head = []
            if cond.get("switches"):
                head.append("开关 " + ",".join(str(x) for x in cond["switches"]) + " 为真")
            if cond.get("variables"):
                head.append("变量 " + ",".join("%s=%s" % (a, b)
                                              for a, b in cond["variables"]))
            if cond.get("self"):
                head.append("独立开关 %s" % cond["self"])
            step_lines = [x for x in (_step_line(game, st, pg) for st in pg["steps"]) if x]
            if not step_lines:
                continue
            if pg["index"] > 0 or head:
                body.append("  - **第 %d 页**（%s%s）："
                            % (pg["index"] + 1, pg.get("trigger_zh", ""),
                               "；" + "，".join(head) if head else ""))
            body += [("    " if (pg["index"] > 0 or head) else "  ") + s
                     for s in step_lines]
        if body:
            lines.append(title)
            lines += body
    if len(lines) <= 2:
        lines.append("_（这张地图没有可读事件）_")
    return "\n".join(lines) + "\n"


def _step_line(game, st, pg):
    t = st["t"]
    if t == "text":
        txt = st.get("zh") or ""
        txt = one_line(txt)
        if not txt:
            return ""
        return "说：%s" % txt
    if t == "choice":
        return "选择：" + " / ".join(st.get("options") or [])
    if t == "input":
        return "输入数字（%d 位）" % st.get("digits", 1)
    if t == "if":
        what = st.get("what")
        if what == "script" and NOISE.search(str(st.get("code") or "")):
            return ""
        if what == "switch":
            return "条件：开关 %s 为 %s" % (st.get("id"),
                                        "开" if st.get("value") else "关")
        if what == "var":
            op = VAR_OP.get(as_int(st.get("op")), "?")
            return "条件：变量 %s %s %s" % (st.get("id"), op, st.get("value"))
        if what == "self":
            return "条件：独立开关 %s 为 %s" % (st.get("letter"),
                                          "开" if st.get("value") else "关")
        if what == "script":
            return "条件脚本：`%s`" % st.get("code")
        return "条件（%s）" % what
    if t == "script":
        code = one_line(st.get("code"))
        if NOISE.search(code):
            return ""
        return "脚本：`%s`" % code
    if t == "item":
        via = {"ground": "地上拾取", "npc": "NPC 赠送", "key": "获得重要物品"}
        return "**获得 %s ×%d**（%s）" % (st.get("name"), st.get("qty", 1),
                                     via.get(st.get("via"), st.get("via")))
    if t == "gift":
        return "**赠送 %s Lv%s**" % (st.get("name"), st.get("level"))
    if t == "wild":
        return "**定点战斗 %s Lv%s**" % (st.get("name"), st.get("level"))
    if t == "trainer":
        team = "、".join(_mon_line(m) for m in st.get("team") or [])
        return "**训练家战 %s（%s）**：%s" % (st.get("name"), st.get("type_zh"), team)
    if t == "quest":
        return "**任务%s：%s**" % (st.get("action"), st.get("id"))
    if t == "transfer":
        return "传送到 %03d %s" % (st.get("map"), game.map_name(st.get("map")))
    if t == "switch":
        val = st.get("to", st.get("value"))
        return "设置开关 %s = %s" % (st.get("id"), "开" if val else "关")
    if t == "var":
        return "设置变量 %s = %s" % (st.get("id"), st.get("value"))
    if t == "selfswitch":
        return "独立开关 %s = %s" % (st.get("letter"), st.get("value"))
    if t == "mart":
        return "商店：" + "、".join(i["name"] for i in st.get("items") or [])
    if t == "prize":
        return "兑换：" + "、".join(i["name"] for i in st.get("items") or [])
    if t == "tutor":
        return "教学招式：%s" % st.get("move_name")
    if t == "trade":
        return "交换宝可梦事件"
    return ""


def event_excerpt(game, ev, pg=None):
    """单个事件的摘要片段（给草稿复用，避免模型再翻整张地图）。"""
    lines = []
    pages = [pg] if pg else ev["pages"]
    for page in pages:
        head = []
        cond = page.get("cond") or {}
        if cond.get("switches"):
            head.append("开关 " + ",".join(str(x) for x in cond["switches"]) + " 为真")
        if cond.get("variables"):
            head.append("变量 " + ",".join("%s=%s" % (a, b) for a, b in cond["variables"]))
        if cond.get("self"):
            head.append("独立开关 %s" % cond["self"])
        if page["index"] > 0 or head:
            lines.append("- 第 %d 页（%s%s）" % (
                page["index"] + 1, page.get("trigger_zh", ""),
                "；" + "，".join(head) if head else ""))
        for st in page["steps"]:
            line = _step_line(game, st, page)
            if line:
                lines.append(("  " if (page["index"] > 0 or head) else "- ") + line)
    return lines


def write_digests(game, maps, order=None, emit=None):
    """把每张地图的摘要写成 md，放在 .pkmn_guide/digest/。"""
    d = os.path.join(state_dir(game), "digest")
    os.makedirs(d, exist_ok=True)
    by_id = {m["id"]: m for m in maps}
    ids = [r["map"] for r in order] if order else [m["id"] for m in maps]
    n = 0
    for mid in ids:
        data = by_id.get(mid)
        text = digest_map(game, mid, data)
        safe = re.sub(r"[\\/:*?\"<>|]+", "_", "%03d-%s" % (mid, (data or {}).get("name", "")))
        with open(os.path.join(d, safe + ".md"), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(text)
        n += 1
    if emit:
        emit("  摘要 %d 份 → %s" % (n, d))
    return d
