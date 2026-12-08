# -*- coding: utf-8 -*-
"""地图与事件：MapXXX.rxdata → 可读的事件脚本摘要 + 道具 / 定点 / 任务索引。"""
import os
import re

from common import (as_int, clean_text, data_dir, data_path, get, hget, hpairs,
                    ivars, load_dat, one_line, sym, syms, try_load, write_json,
                    out_data, state_dir)
from sources import ENCOUNTER_ZH

# 事件指令
C_TEXT, C_TEXT2 = 101, 401
C_CHOICE, C_CHOICE_WHEN, C_CHOICE_CANCEL, C_CHOICE_END = 102, 402, 403, 404
C_INPUT_NUM = 103
C_WAIT = 106
C_COND, C_ELSE, C_END_COND = 111, 411, 412
C_LOOP, C_BREAK, C_EXIT = 112, 113, 115
C_COMMON = 117
C_SWITCH, C_VAR, C_SELF_SWITCH = 121, 122, 123
C_TRANSFER, C_SET_EVENT_POS, C_MOVE_ROUTE = 201, 203, 205
C_SCRIPT, C_SCRIPT2 = 355, 655
C_COMMENT = 108

TRIGGER_ZH = {0: "决定键 / 接触", 1: "玩家接触", 2: "事件接触",
              3: "自动执行", 4: "并行处理"}

# 脚本里的调用
# ID 写法三代兼容：`:POTION` / `PBItems::POTION` / `"POTION"`
_ID = r"(?:PB[A-Za-z]+::)?:?\"?([A-Za-z0-9_]+)\"?"
RE_ITEMBALL = re.compile(r"pbItemBall\(\s*" + _ID + r"\s*(?:,\s*(\d+))?")
RE_RECEIVE = re.compile(r"pbReceiveItem\(\s*" + _ID + r"\s*(?:,\s*(\d+))?")
RE_KEYITEM = re.compile(r"pbGetKeyItem\(\s*" + _ID + r"\s*(?:,\s*(\d+))?")
RE_ADD_POKEMON = re.compile(r"pbAddPokemon\(\s*" + _ID + r"\s*(?:,\s*(\d+))?")
RE_ADD_EGG = re.compile(r"pbAddPokemonSilent\(\s*" + _ID)
RE_WILD = re.compile(r"(?:WildBattle\.start|pbWildBattle)\(\s*" + _ID
                     + r"\s*(?:,\s*(\d+))?")
RE_TRAINER = re.compile(r"TrainerBattle\.start\(\s*" + _ID
                        + r"\s*,\s*[\"']([^\"']*)[\"']")
RE_TRAINER2 = re.compile(r"pbTrainerBattle\(\s*" + _ID
                         + r"\s*,\s*[\"']([^\"']*)[\"']")
RE_QUEST_ON = re.compile(r"activateQuest\(\s*:([A-Za-z0-9_]+)")
RE_QUEST_OFF = re.compile(r"completeQuest\(\s*:([A-Za-z0-9_]+)")
RE_QUEST_FAIL = re.compile(r"failQuest\(\s*:([A-Za-z0-9_]+)")
RE_MART = re.compile(r"pbPokemonMart\(\[(.*?)\]", re.S)
RE_PRIZE = re.compile(r"pbBuyPrize\(\[(.*?)\]", re.S)
RE_MOVE_TUTOR = re.compile(r"pbMoveTutorChoose\(\s*" + _ID)
RE_TRADE = re.compile(r"pbStartTrade\(")
RE_SET_FLAG = re.compile(r"\$game_switches\[(\d+)\]\s*=\s*(true|false)")
RE_SET_VAR = re.compile(r"pbSet\(\s*(\d+)\s*,\s*([^\)]+)\)")
RE_SELF_SW = re.compile(r"pbSetSelfSwitch\(\s*(\d+)\s*,\s*[\"']([A-D])[\"']\s*,\s*(true|false)")

# 传说 / 幻兽（用于定点表打标，最终仍按种族值复核）
LEGEND_IDS = set("""
ARTICUNO ZAPDOS MOLTRES MEWTWO MEW RAIKOU ENTEI SUICUNE LUGIA HOOH CELEBI
REGIROCK REGICE REGISTEEL LATIAS LATIOS KYOGRE GROUDON RAYQUAZA JIRACHI
DEOXYS UXIE MESPRIT AZELF DIALGA PALKIA HEATRAN REGIGIGAS GIRATINA CRESSELIA
PHIONE MANAPHY DARKRAI SHAYMIN ARCEUS VICTINI COBALION TERRAKION VIRIZION
TORNADUS THUNDURUS RESHIRAM ZEKROM LANDORUS KYUREM KELDEO MELOETTA GENESECT
XERNEAS YVELTAL ZYGARDE DIANCIE HOOPA VOLCANION TAPUKOKO TAPULELE TAPUBULU
TAPUFINI COSMOG COSMOEM SOLGALEO LUNALA NIHILEGO BUZZWOLE PHEROMOSA XURKITREE
CELESTEELA KARTANA GUZZLORD NECROZMA MAGEARNA MARSHADOW POIPOLE NAGANADEL
STAKATAKA BLACEPHALON ZERAORA MELTAN MELMETAL ZACIAN ZAMAZENTA ETERNATUS
KUBFU URSHIFU ZARUDE REGIELEKI REGIDRAGO GLASTRIER SPECTRIER CALYREX ENAMEUS
""".split())


# ------------------------------------------------------------------ 地图表
def load_map_infos(game):
    info = {}
    for k, v in hpairs(try_load(os.path.join(data_dir(game), "MapInfos.rxdata"))):
        mid = as_int(k)
        info[mid] = {
            "id": mid,
            "name": str(get(v, "@name") or ""),
            "parent": as_int(get(v, "@parent_id")),
            "order": as_int(get(v, "@order")),
        }
    return info


def map_path(game, mid):
    p = os.path.join(data_dir(game), "Map%03d.rxdata" % as_int(mid))
    return p if os.path.isfile(p) else None


def list_maps(game):
    out = []
    for name in sorted(os.listdir(data_dir(game))):
        m = re.match(r"^Map(\d{3,4})\.rxdata$", name, re.I)
        if m:
            out.append(as_int(m.group(1)))
    return out


# ------------------------------------------------------------------ 事件解析
def _cond(page):
    c = ivars(page).get("@condition")
    out = {}
    if c is None:
        return out
    ci = ivars(c)
    if ci.get("@switch1_valid"):
        out.setdefault("switches", []).append(as_int(ci.get("@switch1_id")))
    if ci.get("@switch2_valid"):
        out.setdefault("switches", []).append(as_int(ci.get("@switch2_id")))
    if ci.get("@variable_valid"):
        out.setdefault("variables", []).append(
            [as_int(ci.get("@variable_id")), as_int(ci.get("@variable_value"))])
    if ci.get("@self_switch_valid"):
        out["self"] = str(ci.get("@self_switch_ch") or "A")
    return out


def _graphic(page):
    g = ivars(page).get("@graphic")
    if g is None:
        return ""
    name = str(ivars(g).get("@character_name") or "")
    tile = as_int(ivars(g).get("@tile_id"))
    return name or ("tile:%d" % tile if tile else "")


def _script_text(params):
    return "\n".join(str(p) for p in params or [])


def _classify_script(code, game, steps):
    """把一段脚本按调用拆成语义步骤，追加进 steps。"""
    text = code
    if not text.strip():
        return

    if "pbItemBall" in text:
        for m in RE_ITEMBALL.finditer(text):
            iid = m.group(1)
            steps.append({"t": "item", "item": iid, "name": game.item_name(iid),
                          "qty": as_int(m.group(2), 1), "via": "ground"})
    if "pbReceiveItem" in text:
        for m in RE_RECEIVE.finditer(text):
            iid = m.group(1)
            steps.append({"t": "item", "item": iid, "name": game.item_name(iid),
                          "qty": as_int(m.group(2), 1), "via": "npc"})
    if "pbGetKeyItem" in text:
        for m in RE_KEYITEM.finditer(text):
            iid = m.group(1)
            steps.append({"t": "item", "item": iid, "name": game.item_name(iid),
                          "qty": 1, "via": "key"})
    if "pbAddPokemon" in text:
        for m in RE_ADD_POKEMON.finditer(text):
            sid = m.group(1)
            steps.append({"t": "gift", "species": sid,
                          "name": game.species_name(sid),
                          "level": as_int(m.group(2), 5)})
    if "WildBattle.start" in text or "pbWildBattle" in text:
        for m in RE_WILD.finditer(text):
            sid = m.group(1)
            steps.append({"t": "wild", "species": sid,
                          "name": game.species_name(sid),
                          "level": as_int(m.group(2), 0)})
    if "TrainerBattle.start" in text or "pbTrainerBattle" in text:
        rx = RE_TRAINER if "TrainerBattle.start" in text else RE_TRAINER2
        for m in rx.finditer(text):
            ttype, tname = m.group(1), m.group(2)
            steps.append({"t": "trainer", "type": ttype, "name": tname,
                          "type_zh": game.trainer_type_name(ttype),
                          "team": game.trainer_team(ttype, tname)})
    for m in RE_QUEST_ON.finditer(text):
        steps.append({"t": "quest", "action": "开启", "id": m.group(1)})
    for m in RE_QUEST_OFF.finditer(text):
        steps.append({"t": "quest", "action": "完成", "id": m.group(1)})
    for m in RE_QUEST_FAIL.finditer(text):
        steps.append({"t": "quest", "action": "失败", "id": m.group(1)})
    for m in RE_MART.finditer(text):
        ids = [x.strip().lstrip(":") for x in m.group(1).split(",") if x.strip()]
        steps.append({"t": "mart", "items": [
            {"id": i, "name": game.item_name(i)} for i in ids]})
    for m in RE_PRIZE.finditer(text):
        ids = [x.strip().lstrip(":") for x in m.group(1).split(",") if x.strip()]
        steps.append({"t": "prize", "items": [
            {"id": i, "name": game.item_name(i)} for i in ids]})
    for m in RE_MOVE_TUTOR.finditer(text):
        steps.append({"t": "tutor", "move": m.group(1),
                      "move_name": game.move_name(m.group(1))})
    if RE_TRADE.search(text):
        steps.append({"t": "trade"})
    for m in RE_SET_FLAG.finditer(text):
        steps.append({"t": "switch", "id": as_int(m.group(1)),
                      "value": m.group(2) == "true"})
    for m in RE_SET_VAR.finditer(text):
        steps.append({"t": "var", "id": as_int(m.group(1)),
                      "value": m.group(2).strip()})
    for m in RE_SELF_SW.finditer(text):
        steps.append({"t": "selfswitch", "event": as_int(m.group(1)),
                      "letter": m.group(2), "value": m.group(3) == "true"})


def _cond_branch(params, game, steps):
    kind = as_int(params[0]) if params else -1
    if kind == 0:      # 开关
        steps.append({"t": "if", "what": "switch", "id": as_int(params[1]),
                      "value": as_int(params[2]) == 0})
    elif kind == 1:    # 变量
        steps.append({"t": "if", "what": "var", "id": as_int(params[1]),
                      "op": as_int(params[2]), "value": params[3]})
    elif kind == 2:    # 独立开关
        steps.append({"t": "if", "what": "self", "letter": str(params[1]),
                      "value": as_int(params[2]) == 0})
    elif kind == 12:   # 脚本
        code = _script_text(params[1:])
        steps.append({"t": "if", "what": "script", "code": one_line(code)})
        _classify_script(code, game, steps)
    elif kind == 13:   # 队伍里是否有某只
        steps.append({"t": "if", "what": "actor"})
    elif kind == 8:    # 是否有道具（RMXP 原生，少见）
        steps.append({"t": "if", "what": "item", "id": params[1]})
    else:
        steps.append({"t": "if", "what": "other", "kind": kind,
                      "code": one_line(str(params[1:]))})


def parse_map(game, mid, want_full=True):
    """解析一张地图，返回 {id,name,events:[...]}。"""
    mid = as_int(mid)
    path = map_path(game, mid)
    if path is None:
        return None
    try:
        m = load_dat(path)
    except Exception as e:                              # noqa: BLE001
        return {"id": mid, "name": game.map_name(mid), "error": str(e),
                "events": []}

    width = as_int(get(m, "@width"))
    height = as_int(get(m, "@height"))
    events = []
    for eid, ev in hpairs(get(m, "@events")):
        evi = ivars(ev)
        pages = []
        for pi, pg in enumerate(evi.get("@pages") or []):
            pgi = ivars(pg)
            lst = pgi.get("@list") or []
            steps = []
            i = 0
            while i < len(lst):
                guard = i
                c = lst[i]
                ci = ivars(c)
                code = as_int(ci.get("@code"))
                pr = ci.get("@parameters") or []
                if code == C_TEXT:
                    raw = str(pr[0]) if pr else ""
                    j = i + 1
                    while j < len(lst) and as_int(ivars(lst[j]).get("@code")) == C_TEXT2:
                        raw += str((ivars(lst[j]).get("@parameters") or [""])[0])
                        j += 1
                    zh = game.translate(raw)
                    step = {"t": "text", "zh": clean_text(zh or raw)}
                    if not zh:
                        step["untranslated"] = one_line(clean_text(raw))
                    steps.append(step)
                    i = j
                    continue
                if code == C_CHOICE:
                    opts = [clean_text(game.translate(str(o)) or str(o))
                            for o in (pr[0] if pr else [])]
                    cancel = as_int(pr[1]) if len(pr) > 1 else -1
                    steps.append({"t": "choice", "options": opts, "cancel": cancel})
                elif code == C_INPUT_NUM:
                    steps.append({"t": "input", "digits": as_int(pr[0], 1)})
                elif code == C_COND:
                    _cond_branch(pr, game, steps)
                elif code == C_SWITCH:
                    steps.append({"t": "switch", "id": as_int(pr[0]),
                                  "to": as_int(pr[2]) == 0})
                elif code == C_VAR:
                    steps.append({"t": "var", "id": as_int(pr[0]),
                                  "op": as_int(pr[1]), "value": pr[4] if len(pr) > 4 else ""})
                elif code == C_SELF_SWITCH:
                    steps.append({"t": "selfswitch", "letter": str(pr[0]),
                                  "value": as_int(pr[1]) == 0})
                elif code == C_TRANSFER:
                    steps.append({"t": "transfer", "map": as_int(pr[1]),
                                  "x": as_int(pr[2]) if len(pr) > 2 else 0,
                                  "y": as_int(pr[3]) if len(pr) > 3 else 0})
                elif code == C_COMMON:
                    steps.append({"t": "common", "id": as_int(pr[0])})
                elif code in (C_SCRIPT, C_SCRIPT2):
                    code_text = _script_text(pr)
                    # 655 是上一段脚本的续行
                    if code == C_SCRIPT2 and steps and steps[-1].get("t") == "script":
                        prev = steps[-1]
                        prev["code"] = prev["code"] + "\n" + code_text
                        _classify_script(code_text, game, steps)
                    else:
                        steps.append({"t": "script", "code": code_text})
                        _classify_script(code_text, game, steps)
                elif code == C_COMMENT:
                    pass
                i = guard + 1 if i <= guard else i + 1

            pages.append({
                "index": pi,
                "trigger": as_int(pgi.get("@trigger")),
                "trigger_zh": TRIGGER_ZH.get(as_int(pgi.get("@trigger")), ""),
                "cond": _cond(pg),
                "graphic": _graphic(pg),
                "steps": steps if want_full else _slim(steps),
            })
        evi_name = str(evi.get("@name") or "")
        if not want_full and not any(p["steps"] for p in pages):
            continue
        events.append({
            "id": as_int(eid),
            "name": evi_name,
            "x": as_int(evi.get("@x")),
            "y": as_int(evi.get("@y")),
            "pages": pages,
        })

    return {
        "id": mid,
        "name": game.map_name(mid),
        "width": width,
        "height": height,
        "outdoor": bool(get(game.map_meta(mid) or {}, "@outdoor_map")),
        "events": events,
    }


def _slim(steps):
    """去掉只有脚本/空的步骤，只留可读信息。"""
    keep = []
    for s in steps:
        t = s.get("t")
        if t in ("text", "choice", "input", "item", "gift", "wild", "trainer",
                 "quest", "transfer", "mart", "prize", "tutor", "trade"):
            keep.append(s)
        elif t == "if" and s.get("what") == "script":
            keep.append(s)
    return keep


# ------------------------------------------------------------------ 遭遇表
def build_encounters(game, emit=None):
    rows = []
    for k, obj in hpairs(game.encounters_raw):
        mid = as_int(get(obj, "@map"))
        version = as_int(get(obj, "@version"))
        chances = {sym(a): as_int(b)
                   for a, b in hpairs(get(obj, "@step_chances"))}
        types = {}
        for method, lst in hpairs(get(obj, "@types")):
            m = sym(method)
            entries = []
            for row in (lst or []):
                if not isinstance(row, (list, tuple)) or len(row) < 3:
                    continue
                chance, sid, lo = row[0], row[1], row[2]
                hi = row[3] if len(row) > 3 else lo
                entries.append({
                    "chance": as_int(chance),
                    "species": sym(sid),
                    "name": game.species_name(sid),
                    "min": as_int(lo),
                    "max": as_int(hi),
                })
            entries.sort(key=lambda e: -e["chance"])
            types[m] = entries
        rows.append({
            "map": mid,
            "map_name": game.map_name(mid),
            "version": version,
            "step_chance": chances,
            "methods": [{"id": m, "zh": ENCOUNTER_ZH.get(m, m), "entries": e}
                        for m, e in types.items() if e],
        })
    rows.sort(key=lambda r: (r["map"], r["version"]))
    write_json(data_path(game, "encounters"),
               {"maps": rows, "count": len(rows)})
    if emit:
        emit("  遭遇表 %d 张地图" % len(rows))
    return rows


# ------------------------------------------------------------------ 汇总
def collect(game, emit=None):
    """全地图扫一遍，产出 maps.json / map_items.json / legends.json / services.json。"""
    def say(msg):
        if emit:
            emit(msg)

    infos = load_map_infos(game)
    maps, items, legends, gifts, services = [], [], [], [], []
    for mid in list_maps(game):
        data = parse_map(game, mid, want_full=True)
        if data is None:
            continue
        data["name"] = data["name"] or infos.get(mid, {}).get("name", "")
        maps.append(data)
        for ev in data["events"]:
            for pg in ev["pages"]:
                cond = pg.get("cond") or {}
                for st in pg["steps"]:
                    if st["t"] == "item" and st.get("via") in ("ground", "npc", "key"):
                        items.append({
                            "map": mid, "map_name": data["name"],
                            "item": st["item"], "name": st["name"],
                            "qty": st.get("qty", 1), "via": st["via"],
                            "x": ev["x"], "y": ev["y"],
                            "event": ev["name"], "cond": cond,
                        })
                    elif st["t"] == "gift":
                        gifts.append({
                            "map": mid, "map_name": data["name"],
                            "species": st["species"], "name": st["name"],
                            "level": st.get("level"),
                            "x": ev["x"], "y": ev["y"],
                            "event": ev["name"], "cond": cond,
                        })
                    elif st["t"] == "wild":
                        sp = game.S(st["species"])
                        total = 0
                        if sp is not None:
                            for sk, sv in hpairs(get(sp, "@base_stats")):
                                total += as_int(sv)
                        legends.append({
                            "map": mid, "map_name": data["name"],
                            "species": st["species"], "name": st["name"],
                            "level": st["level"], "x": ev["x"], "y": ev["y"],
                            "event": ev["name"], "cond": cond,
                            "bst": total,
                            "legendary": bool(st["species"] in LEGEND_IDS or total >= 570),
                        })
                    elif st["t"] in ("mart", "tutor", "trade", "prize"):
                        services.append({
                            "map": mid, "map_name": data["name"],
                            "kind": st["t"], "x": ev["x"], "y": ev["y"],
                            "event": ev["name"], "data": st,
                        })
    write_json(data_path(game, "maps"),
               {"maps": maps, "count": len(maps)})
    write_json(data_path(game, "map_items"),
               {"items": items, "count": len(items)})
    write_json(data_path(game, "gifts"),
               {"gifts": gifts, "count": len(gifts)})
    write_json(data_path(game, "legends"),
               {"legends": legends, "count": len(legends)})
    write_json(data_path(game, "services"),
               {"services": services, "count": len(services)})
    if emit:
        say("  地图 %d 张，事件道具 %d 条，赠送 %d 条，定点战斗 %d 条，设施 %d 条"
            % (len(maps), len(items), len(gifts), len(legends), len(services)))
    return {"maps": maps, "items": items, "gifts": gifts,
            "legends": legends, "services": services}


# ------------------------------------------------------------------ 通行性与路线
WALK_CACHE = {}


def _tileset_passages(game, tileset_id):
    key = ("pass", tileset_id)
    if key in WALK_CACHE:
        return WALK_CACHE[key]
    import rmtable
    path = os.path.join(data_dir(game), "Tilesets.rxdata")
    arr = try_load(path)
    passages = None
    if isinstance(arr, list) and 0 < as_int(tileset_id) < len(arr):
        ts = arr[as_int(tileset_id)]
        passages = rmtable.decode_table(ivars(ts).get("@passages"))
    WALK_CACHE[key] = passages[4] if passages else []
    return WALK_CACHE[key]


def walkable(game, mid):
    """地图通行性网格：只认「四个方向都不挡」的图块。"""
    import rmtable
    path = map_path(game, mid)
    if path is None:
        return None
    try:
        m = load_dat(path)
    except Exception:                                   # noqa: BLE001
        return None
    data = rmtable.table(ivars(m).get("@data"))
    if data is None:
        return None
    passages = _tileset_passages(game, ivars(m).get("@tileset_id"))
    w, h = data["xsize"], data["ysize"]

    def blocked(x, y):
        if x < 0 or y < 0 or x >= w or y >= h:
            return True
        tile = data["get"](x, y, 0)
        if not tile:
            return True
        for z in range(data["zsize"]):
            t = data["get"](x, y, z)
            if not t:
                continue
            p = passages[t] if t < len(passages) else 0
            if p & 0x0F:
                return True
        return False

    return {"w": w, "h": h, "blocked": blocked}


DIRS = [(0, -1, "北"), (0, 1, "南"), (1, 0, "东"), (-1, 0, "西")]


def bfs_from(game, mid, src, limit=20000):
    """单源 BFS，返回 prev 字典（可复用来算到多个终点的路线）。"""
    grid = walkable(game, mid)
    if grid is None:
        return None, None
    allow = {tuple(src)}

    def blocked(x, y):
        return (x, y) not in allow and grid["blocked"](x, y)

    from collections import deque
    q = deque([tuple(src)])
    prev = {tuple(src): None}
    while q:
        cur = q.popleft()
        for dx, dy, _ in DIRS:
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt in prev or not (0 <= nxt[0] < grid["w"] and 0 <= nxt[1] < grid["h"]):
                continue
            if grid["blocked"](*nxt):
                continue
            prev[nxt] = cur
            q.append(nxt)
            if len(prev) > limit:
                return prev, grid
    return prev, grid


def path_of(prev, dst):
    dst = tuple(dst)
    if prev is None or dst not in prev:
        return None
    path, cur = [], dst
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    return list(reversed(path))


def route(game, mid, src, dst, limit=20000):
    """BFS 最短路，返回 [(x,y), ...]；不通返回 None。"""
    grid = walkable(game, mid)
    if grid is None:
        return None
    allow = {tuple(src), tuple(dst)}      # 门口通常是不可通行图块，起终点放行

    def blocked(x, y):
        return (x, y) not in allow and grid["blocked"](x, y)

    from collections import deque
    q = deque([src])
    prev = {src: None}
    while q:
        cur = q.popleft()
        if cur == dst:
            break
        for dx, dy, _ in DIRS:
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt in prev or blocked(*nxt):
                continue
            prev[nxt] = cur
            q.append(nxt)
            if len(prev) > limit:
                return None
    if dst not in prev:
        return None
    path = []
    cur = dst
    while cur is not None:
        path.append(cur)
        cur = prev[cur]
    return list(reversed(path))


CN_NUM = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def cn_num(i):
    return CN_NUM[i - 1] if 1 <= i <= len(CN_NUM) else "(%d)" % i


ARROW = {"北": "↑", "南": "↓", "东": "→", "西": "←"}


def segments(path):
    """[(x,y)...] → [{i, dir, arrow, len, end}]，与图上编号一一对应。"""
    out = []
    if not path or len(path) < 2:
        return out
    cur_dir, run, end_pt = None, 0, None
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        d = "东" if x1 > x0 else "西" if x1 < x0 else "南" if y1 > y0 else "北"
        if d == cur_dir:
            run += 1
            end_pt = (x1, y1)
        else:
            if cur_dir:
                out.append({"dir": cur_dir, "arrow": ARROW[cur_dir],
                            "len": run, "end": end_pt})
            cur_dir, run, end_pt = d, 1, (x1, y1)
    if cur_dir:
        out.append({"dir": cur_dir, "arrow": ARROW[cur_dir],
                    "len": run, "end": end_pt})
    for n, seg in enumerate(out, 1):
        seg["i"] = n
    return out


def segments_text(segs, sep="；"):
    return sep.join("%s %s%s %d 格 → (%d,%d)"
                    % (cn_num(x["i"]), x["arrow"], x["dir"], x["len"],
                       x["end"][0], x["end"][1]) for x in segs)


def portals(game, data):
    """地图上所有「会传送走」的事件。"""
    out = []
    for ev in data["events"]:
        for pg in ev["pages"]:
            for st in pg["steps"]:
                if st["t"] == "transfer" and st.get("map"):
                    out.append({"x": ev["x"], "y": ev["y"], "name": ev["name"],
                                "to": st["map"], "to_name": game.map_name(st["map"]),
                                "tx": st.get("x"), "ty": st.get("y")})
                    break
    return out


def maze_routes(game, data, max_pairs=3):
    """以第一个传送口为源做一次 BFS，取最远的几个出口作为「迷宫走法」。"""
    ps = portals(game, data)
    if len(ps) < 2:
        return []
    seen, uniq = set(), []
    for p in ps:
        key = (p["x"], p["y"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(p)
    if len(uniq) < 2:
        return []
    uniq.sort(key=lambda p: (p["y"], p["x"]))
    src = uniq[0]
    prev, _ = bfs_from(game, data["id"], (src["x"], src["y"]))
    if prev is None:
        return []
    scored = []
    for t in uniq[1:]:
        if t.get("to") == src.get("to"):
            continue                     # 同一出口的两把梯子，算出来没意义
        path = path_of(prev, (t["x"], t["y"]))
        if path and len(path) > 3:
            scored.append((len(path), t, path))
    scored.sort(key=lambda x: -x[0])
    out = []
    for steps, t, path in scored[:max_pairs]:
        out.append({"from": src, "to": t, "steps": steps,
                    "segments": segments(path), "path": path})
    return out
