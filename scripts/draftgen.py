# -*- coding: utf-8 -*-
"""草稿：把导出数据直接铺成 md 骨架，正文由模型补充。

工具负责「一条不漏」的表格，模型负责「怎么走、为什么」。
"""
import os
import re

from common import (as_int, data_path, get, hpairs, one_line, out_data, out_md,
                    read_json, state_dir)
from sources import ENCOUNTER_ZH


def _w(game, name, text, force=False):
    path = os.path.join(out_md(game), name)
    if os.path.isfile(path) and not force:
        return None
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path


def _order(game):
    st = read_json(os.path.join(state_dir(game), "story_order.json"), {})
    return [r["map"] for r in (st.get("order") or [])]


def _group_by_area(maps, order):
    """按推进顺序把地图串成地区（遇到城市名变化的连续段就切一刀）。"""
    blocks, cur = [], []
    for mid in order:
        if mid not in maps:
            continue
        cur.append(mid)
    return cur


# ------------------------------------------------------------------ 遭遇
def draft_encounters(game, force=False):
    data = read_json(data_path(game, "encounters"), {})
    rows = data.get("maps") or []
    order = _order(game)
    rank = {m: i for i, m in enumerate(order)}
    rows.sort(key=lambda r: (rank.get(r["map"], 9999), r["version"]))

    out = ["# 野生遭遇", "",
           "> 表由游戏数据自动生成，概率为**同一遭遇方式内**的百分比，"
           "同一方式合计 100%。稀有项（≤5%）请重点标注。", ""]
    by_map = {}
    for r in rows:
        by_map.setdefault(r["map"], []).append(r)
    for mid, group in by_map.items():
        name = group[0]["map_name"]
        out.append("## %03d %s" % (mid, name))
        out.append("")
        for r in group:
            ver = "（遭遇版本 %d）" % r["version"] if r["version"] else ""
            if ver:
                out.append("### 版本 %d" % r["version"])
                out.append("")
            for method in r["methods"]:
                out.append("**%s**" % method["zh"])
                out.append("")
                out.append("| 宝可梦 | 等级 | 概率 |")
                out.append("|---|---|---:|")
                for e in method["entries"]:
                    lv = ("%d" % e["min"] if e["min"] == e["max"]
                          else "%d-%d" % (e["min"], e["max"]))
                    out.append("| %s | %s | %d%% |" % (e["name"], lv, e["chance"]))
                out.append("")
        out.append("")
    out.append("---")
    out.append("")
    out.append("_写正文时补：稀有项提示、秘传机要求、版本切换说明、值得刷的宝可梦汇总。_")
    return _w(game, "04-野生遭遇.md", "\n".join(out), force)


# ------------------------------------------------------------------ 道具
def draft_items(game, force=False):
    data = read_json(data_path(game, "map_items"), {})
    items = data.get("items") or []
    order = _order(game)
    rank = {m: i for i, m in enumerate(order)}
    items.sort(key=lambda r: (rank.get(r["map"], 9999), r["x"], r["y"]))
    via_zh = {"ground": "地图拾取", "npc": "NPC 赠送", "key": "剧情获得"}

    out = ["# 地图道具", "",
           "> 坐标取自地图事件。前提条件由事件的开关条件与对话推断，"
           "`—` 表示无条件。", ""]
    cur = None
    for it in items:
        if it["map"] != cur:
            cur = it["map"]
            out.append("## %03d %s" % (it["map"], it["map_name"]))
            out.append("")
            out.append("| 坐标 | 道具 | 数量 | 获取方式 | 具体获取方法 | 前提 |")
            out.append("|---|---|---:|---|---|---|")
        cond = it.get("cond") or {}
        pre = "—"
        if cond.get("switches"):
            pre = "开关 %s 对应剧情后" % "、".join(str(x) for x in cond["switches"])
        elif cond.get("self"):
            pre = "拿过之后不再刷新"
        ev = (it.get("event") or "").strip()
        if game.item(it["item"]) is None:
            it = dict(it)
            it["name"] = "（变量道具 %s）" % it["item"]
        if it["via"] == "ground":
            how = "调查 (%d,%d) 的精灵球" % (it["x"], it["y"])
        elif it["via"] == "npc":
            who = ev if ev and not re.match(r"^EV\d+$", ev) else "该地图 NPC"
            how = "与「%s」对话（%d,%d）" % (who, it["x"], it["y"])
        else:
            how = "剧情事件发放（%d,%d）" % (it["x"], it["y"])
        out.append("| (%d,%d) | %s | %d | %s | %s | %s |"
                   % (it["x"], it["y"], it["name"], it.get("qty", 1),
                      via_zh.get(it["via"], it["via"]), how, pre))
    out.append("")
    out.append("---")
    out.append("")
    out.append("_写正文时补：必拿清单（秘传机 / 进化石 / 大师球）、隐藏道具标注、"
               "NPC 名称。_")
    return _w(game, "06-地图道具.md", "\n".join(out), force)


# ------------------------------------------------------------------ 神兽
def draft_legend(game, force=False):
    data = read_json(data_path(game, "legends"), {})
    rows = [r for r in (data.get("legends") or [])]
    rows.sort(key=lambda r: (-r["bst"], r["map"]))
    gifts = read_json(data_path(game, "gifts"), {}).get("gifts") or []

    out = ["# 神兽捕捉", "",
           "> 定点战斗取自地图事件。`传说` 标记为种族值 ≥570 或在内置名单中；"
           "未标记的定点战（如变隐龙）也一并列出。", "",
           "## 定点战斗总表", "",
           "| 宝可梦 | 等级 | 地点 | 坐标 | 种族值 | 传说 |",
           "|---|---:|---|---|---:|:--:|"]
    for r in rows:
        out.append("| %s | %s | %s | (%d,%d) | %d | %s |"
                   % (r["name"], r["level"] or "—", r["map_name"], r["x"], r["y"],
                      r["bst"], "✔" if r["legendary"] else ""))
    if gifts:
        out += ["", "## 赠送", "", "| 宝可梦 | 等级 | 地点 | 坐标 |", "|---|---:|---|---|"]
        for g in gifts:
            out.append("| %s | %s | %s | (%d,%d) |"
                       % (g["name"], g.get("level") or "—", g["map_name"],
                          g["x"], g["y"]))
    out += ["", "---", "",
            "_写正文时补：每只的前提条件（徽章 / 秘传机 / 谜题）、"
            "是否剧情战不可捕捉、是否可重复刷新、队伍建议。_"]
    return _w(game, "07-神兽捕捉.md", "\n".join(out), force)


# ------------------------------------------------------------------ 支线
NPC_NOISE = re.compile(
    r"nurse|mart|shop|vending|lottery|day care|relearner|reminder|rater|"
    r"deleter|nickname|tutor|slot|move tutor|\bpc\b|storage|box", re.I)


def _context_text(ev, pg, before_step):
    """事件里「给东西」之前最近的一句台词，用来判断委托内容。"""
    lines = []
    for st in pg["steps"]:
        if st is before_step:
            break
        if st["t"] == "text":
            lines.append(str(st.get("zh") or ""))
    return one_line(lines[-1]) if lines else ""


def _giver(ev):
    name = ev["name"]
    if re.match(r"^EV\d+$", name) or name.strip() == "":
        return "（未命名 NPC）"
    return name


def _npc_commissions(maps):
    """主线外的 NPC 委托：给道具 / 给宝可梦 / 教学 / 交换。"""
    rows = []
    for mp in maps:
        for ev in mp["events"]:
            if NPC_NOISE.search(ev["name"]):
                continue
            for pg in ev["pages"]:
                cond = pg.get("cond") or {}
                for st in pg["steps"]:
                    if st["t"] == "item" and st.get("via") == "npc":
                        rows.append({
                            "kind": "赠礼", "map": mp["id"], "map_name": mp["name"],
                            "x": ev["x"], "y": ev["y"], "giver": _giver(ev),
                            "what": "%s ×%s" % (st["name"], st.get("qty", 1)),
                            "cond": cond, "hint": _context_text(ev, pg, st),
                        })
                    elif st["t"] == "gift":
                        rows.append({
                            "kind": "赠送宝可梦", "map": mp["id"],
                            "map_name": mp["name"], "x": ev["x"], "y": ev["y"],
                            "giver": _giver(ev),
                            "what": "%s Lv%s" % (st["name"], st.get("level")),
                            "cond": cond, "hint": _context_text(ev, pg, st),
                        })
                    elif st["t"] == "tutor":
                        rows.append({
                            "kind": "教学招式", "map": mp["id"],
                            "map_name": mp["name"], "x": ev["x"], "y": ev["y"],
                            "giver": _giver(ev), "what": st.get("move_name"),
                            "cond": cond, "hint": _context_text(ev, pg, st),
                        })
                    elif st["t"] == "trade":
                        rows.append({
                            "kind": "交换", "map": mp["id"], "map_name": mp["name"],
                            "x": ev["x"], "y": ev["y"], "giver": _giver(ev),
                            "what": "宝可梦交换", "cond": cond,
                            "hint": _context_text(ev, pg, st),
                        })
    return rows


def _cond_text(cond):
    bits = []
    if cond.get("switches"):
        bits.append("开关 %s 对应剧情后" % "、".join(str(x) for x in cond["switches"]))
    if cond.get("variables"):
        bits.append("变量 " + "、".join("%s=%s" % (a, b) for a, b in cond["variables"]))
    return "；".join(bits) or "直接对话"


def _is_sample_quest(q):
    """插件自带示例任务：阶段是 A/B/C、名字叫「介绍」、奖励是占位文字。"""
    stages = q.get("stages") or []
    if stages and all(len(str(st["text"]).strip()) <= 1 for st in stages):
        return True
    return q.get("name") in ("介绍", "Introduction") and len(stages) <= 3


def _quest_point(q):
    """委托点：开启任务的地图 + 坐标。"""
    for e in (q.get("events") or []):
        if e["action"] == "开启":
            return "%s (%d,%d)" % (e["map_name"], e["x"], e["y"])
    if q.get("stages"):
        p = q["stages"][0].get("place") or ""
        if p and p not in ("nil",):
            return p
    return "—"


def _quest_flow(q, game=None):
    if len(q["stages"]) <= 1:
        st = q["stages"][0] if q["stages"] else None
        return (st["text"] if st else "—")
    return " → ".join(st["text"] for st in q["stages"])


def draft_side(game, force=False):
    """支线＝主线外的 NPC 任务。每行给：任务 / 委托点 / 流程 / 条件 / 奖励。"""
    maps = (read_json(data_path(game, "maps"), {}).get("maps") or [])
    quests = (read_json(data_path(game, "quests"), {}).get("quests") or [])
    caps = (read_json(data_path(game, "level_caps"), {}).get("caps") or [])
    order = _order(game)
    rank = {m: i for i, m in enumerate(order)}
    comm = _npc_commissions(maps)
    comm.sort(key=lambda r: (rank.get(r["map"], 9999), r["map"], r["y"], r["x"]))

    out = ["# 支线剧情", "",
           "> 支线＝主线以外的 NPC 任务。每条给五件事：**任务 / 委托点 / 流程 / 条件 / 奖励**。",
           "> 奖励以事件实际发放为准；任务日志文字与实际不一致时另行标注。", ""]

    # ---- 0. 通用机制
    out += ["## 0. 先读：通用机制", ""]
    if caps:
        out.append("- **等级上限**：" + "；".join(
            "%d 徽章 %d 级" % (c["badges"], c["cap"]) for c in caps
            if c["cap"] < 100) + "（通关后解除）")
    if quests:
        out.append("- **任务日志**在菜单里，可查看任务名、委托人、阶段、地点、奖励")
    if any("passCheck" in str(x) for m in maps for ev in m["events"]
           for pg in ev["pages"] for x in [st.get("code") for st in pg["steps"]]):
        out.append("- **密码与问答要按游戏语言输入**（中文版就输中文）；"
                   "个别答案是字母或数字，照抄不要翻译")
    out.append("")

    cn = ["一", "二", "三", "四", "五"]
    sec = [0]

    def head(title):
        sec[0] += 1
        return "## %s、%s" % (cn[sec[0] - 1], title)

    # 事件里找不到开启/完成点的任务 = 插件示例或废弃条目，游戏里做不了
    real = [q for q in quests if q.get("events") and not _is_sample_quest(q)]
    samples = [q for q in quests if q not in real]
    if real:
        out += [head("任务系统里的支线"), ""]
        if samples:
            out.append("> 任务 %s 在事件里找不到开启点，是任务插件自带示例或废弃条目，"
                       "游戏里做不了，不用去找。"
                       % "、".join(q["id"] for q in samples))
            out.append("")
        out += ["| 任务 | 委托点 | 流程 | 条件 | 奖励 |",
                "|---|---|---|---|---|"]
        for q in real:
            cond = "—"
            for e in (q.get("events") or []):
                if e["action"] == "开启" and e.get("cond"):
                    cond = _cond_text(e["cond"])
                    break
            out.append("| **%s** %s | %s | %s | %s | %s |"
                       % (q["id"], q["name"], _quest_point(q),
                          _quest_flow(q) or "—", cond,
                          one_line(q["reward"]) or "—"))
        out.append("")
        multi = [q for q in real if len(q["stages"]) >= 2]
        if multi:
            out.append("### 多阶段任务的分步流程")
            out.append("")
            for q in multi:
                out.append("#### %s %s" % (q["id"], q["name"]))
                out.append("")
                out.append("| 阶段 | 内容 | 地点 |")
                out.append("|---:|---|---|")
                for st in q["stages"]:
                    place = st["place"] if st["place"] not in ("nil", "") else "—"
                    out.append("| %s | %s | %s |" % (st["label"], st["text"], place))
                out.append("")

    out += [head("NPC 委托（不进任务系统）"), ""]
    if comm:
        seen, uniq = set(), []
        for r in comm:
            key = (r["map"], r["giver"], r["what"])
            if key in seen:
                continue
            seen.add(key)
            uniq.append(r)
        tasks = [r for r in uniq if r["cond"]]
        free = [r for r in uniq if not r["cond"]]

        if tasks:
            cur = None
            for r in tasks:
                if r["map"] != cur:
                    cur = r["map"]
                    out.append("### %s（地图 %03d）" % (r["map_name"], r["map"]))
                    out.append("")
                    out.append("| 任务 | 委托点 | 流程 | 条件 | 奖励 |")
                    out.append("|---|---|---|---|---|")
                hint = (r["hint"] or "").strip()[:36]
                flow = ("与 %s 对话" % r["giver"]) + ("（%s）" % hint if hint else "")
                out.append("| %s | %s %s (%d,%d) | %s | %s | %s |"
                           % (r["kind"], r["map_name"], r["giver"], r["x"], r["y"],
                              flow, _cond_text(r["cond"]), r["what"]))
            out.append("")

        if free:
            out += [head("对话即得（附录）"), "",
                    "> 没有前置条件，对话 / 教学 / 交换即可。", "",
                    "| 任务 | 委托点 | 流程 | 条件 | 奖励 |",
                    "|---|---|---|---|---|"]
            for r in free:
                out.append("| %s | %s %s (%d,%d) | 与 %s 对话 | — | %s |"
                           % (r["kind"], r["map_name"], r["giver"], r["x"], r["y"],
                              r["giver"], r["what"]))
            out.append("")
    else:
        out.append("_这张游戏的事件里没有找到 NPC 赠礼类委托。_")
        out.append("")
    out += ["---", "",
            "_写正文时补：每条委托的真实条件（要带哪只宝可梦 / 哪个道具 / 几枚徽章）、"
            "是否一次性、错过会不会消失。_"]
    return _w(game, "02-支线剧情.md", "\n".join(out), force)


# ------------------------------------------------------------------ 图鉴导读
def draft_dex(game, force=False):
    data = read_json(data_path(game, "dex"), {})
    sp = data.get("species") or []
    forms = sum(1 for s in sp if s["form"])
    bases = len(sp) - forms
    types = {}
    for s in sp:
        for t in s["types"]:
            types[t] = types.get(t, 0) + 1
    top = sorted(types.items(), key=lambda kv: -kv[1])
    megas = [s for s in sp if s.get("mega")]
    out = ["# 宝可梦图鉴", "",
           "本作共 **%d** 条图鉴记录（基础宝可梦 **%d** 种，形态 **%d** 个）。"
           % (len(sp), bases, forms), "",
           "- 种族值顺序：HP / 攻击 / 防御 / 速度 / 特攻 / 特防",
           "- 完整资料见 `图鉴速查.html`（可按名字、编号、属性筛选）", "",
           "## 属性分布", "",
           "| 属性 | 数量 |", "|---|---:|"]
    for t, n in top:
        out.append("| %s | %d |" % (t, n))
    out += ["", "## 超进化", "",
            "| 形态 | 超级石 | 种族值合计 |", "|---|---|---:|"]
    for s in megas[:200]:
        stone = s["mega"][0]["stone"] if s.get("mega") else ""
        out.append("| %s | %s | %d |" % (s["display"], stone, s["total"]))
    out += ["", "---", "",
            "_写正文时补：本作特有改动（魔改属性 / 种族值 / 特性）、"
            "御三家与封面神详页、特殊进化条件表。_"]
    return _w(game, "05-宝可梦图鉴.md", "\n".join(out), force)


# ------------------------------------------------------------------ 谜题
import re

NOISE_NAME = re.compile(
    r"nurse|mart|shop|lottery|day care|prize|healer|\bpc\b|trade|tutor|slot|"
    r"nickname|rater|deleter|reminder|warp tile|intro|sign|mailbox|television|"
    r"\btv\b|radio|move tutor|fossil|delete|vending|judge|relearner|ribbon|"
    r"stats|checker|machine|trader|egg|gift|nurse|heal|name rater|lottery|"
    r"wonder trade|link trade|record|trainer card|options|save|quit|"
    r"door|ausgang|ausgabe|exit|eigene|tür|tor\b|gate", re.I)

HM_ZH = [("pbRockSmash", "碎岩"), ("Boulder", "推石"), ("pbStrength", "怪力"),
         ("CaveEntrance", "洞窟出入口"), ("pbSurf", "冲浪"), ("pbHeadbutt", "头锤"),
         ("pbDive", "潜水"), ("pbWaterfall", "攀瀑")]


def _puzzle_signals(ev, pg):
    sig = []
    steps = pg["steps"]
    kinds = [s["t"] for s in steps]
    if "input" in kinds:
        sig.append("数字输入")
    for s in steps:
        if s["t"] == "choice" and len(s.get("options") or []) >= 2:
            sig.append("选项判定")
            break
    sw_ifs = [s for s in steps if s["t"] == "if" and s.get("what") == "switch"]
    if len(sw_ifs) >= 2:
        sig.append("开关联动")
    for s in steps:
        if s["t"] != "if" or s.get("what") != "script":
            continue
        code = str(s.get("code") or "")
        if any(k in code for k in ("pbTextEntry", "pbEnterText", "pbEnterNPCName")):
            sig.append("文本输入")
        if "passCheck(" in code or "pbPassword" in code or "passwordCheck" in code:
            sig.append("密码校验")
        if any(k in code for k in ("pbHasItem", "pbPartyHasSpecies", "pbHasSpecies",
                                   "has_species?()", "has_item?")):
            sig.append("条件检查")
    for s in steps:
        code = str(s.get("code") or "")
        for fn, zh in HM_ZH:
            if fn in code:
                sig.append("秘传机：" + zh)
                break

    return list(dict.fromkeys(sig))


def _numeric_check(steps):
    """判定里出现具体数值（密码/编号/计数）才算谜题，纯对话选择不算。"""
    for st in steps:
        if st["t"] == "input":
            return True
        if st["t"] == "if" and st.get("what") == "var":
            if str(st.get("value")).strip().isdigit():
                return True
        if st["t"] == "if" and st.get("what") == "script":
            code = str(st.get("code") or "")
            if re.search(r"(pbGet\(\d+\)|game_variables\[\d+\])\s*==?\s*\d", code):
                return True
            if re.search(r"\d+\s*==\s*(pbGet\(\d+\)|game_variables\[\d+\])", code):
                return True
    return False


def _puzzle_events(maps):
    """挑出真正像谜题的事件：要有硬信号（数值判定 / 输入 / 机关 / 命名）。"""
    out = []
    for mp in maps:
        for ev in mp["events"]:
            blob_name = ev["name"] + " " + str(ev.get("pages") and
                                              ev["pages"][0].get("graphic") or "")
            if NOISE_NAME.search(blob_name):
                continue
            for pg in ev["pages"]:
                sig = _puzzle_signals(ev, pg)
                steps = pg["steps"]
                payload = any(s["t"] in ("switch", "var", "selfswitch", "transfer",
                                         "item", "gift", "wild", "trainer")
                              for s in steps)
                strong = False

                if set(sig) & {"数字输入", "文本输入", "密码校验"}:
                    strong = True
                if "开关联动" in sig and len([s for s in steps
                                             if s["t"] == "if"]) >= 3:
                    strong = True
                if not strong:
                    continue
                out.append({"map": mp["id"], "map_name": mp["name"],
                            "ev": ev, "pg": pg, "sig": sig})
                break
    return out


HARD_SIG = ("数字输入", "文本输入", "密码校验")


def _is_hard(sig, steps):
    if set(sig) & set(HARD_SIG):
        return True
    if "开关联动" in sig and len([s for s in steps if s["t"] == "if"]) >= 4:
        return True
    return any(x.startswith("秘传机：") for x in sig)


def draft_puzzle(game, force=False):
    """索引 + 高信号事件的原文片段；逐条答案由模型补。"""
    from storygen import event_excerpt
    data = read_json(data_path(game, "maps"), {"maps": []})
    maps = data.get("maps") or []
    order = _order(game)
    rank = {m: i for i, m in enumerate(order)}
    cands = _puzzle_events(maps)
    cands.sort(key=lambda c: (rank.get(c["map"], 9999), c["map"], c["ev"]["y"],
                              c["ev"]["x"]))

    import mapdata
    out = ["# 谜题与迷宫", "",
           "> 候选由地图事件筛出，信号含义：",
           "> `密码校验` 口令判定（passCheck） / `数字输入` 输入框 / "
           "`选项判定` 分支对话 / `开关联动` 多开关机关 / `秘传机` 通路机关。", "",
           "> 先看下面的索引圈出真谜题，再读 `<details>` 里的原始片段写答案。",
           "> `选项判定` 单独出现的大多是商店、护士、评判员，直接跳过。", ""]

    by_map = {}
    for c in cands:
        by_map.setdefault((c["map"], c["map_name"]), []).append(c)

    for (mid, name), group in by_map.items():
        hard = [c for c in group if _is_hard(c["sig"], c["pg"]["steps"])]
        if not hard:
            continue                      # 没有硬信号的地图整张跳过
        weak = [c for c in group if c not in hard][:4]
        out.append("## %03d %s" % (mid, name))
        out.append("")
        out.append("| 事件 | 坐标 | 信号 |")
        out.append("|---|---|---|")
        for c in hard + weak:
            out.append("| %s | (%d,%d) | %s |"
                       % (c["ev"]["name"], c["ev"]["x"], c["ev"]["y"],
                          "、".join(c["sig"])))
        if len(group) > len(hard) + len(weak):
            out.append("")
            out.append("_另有 %d 个弱信号事件未列（`story --map %d` 可查全）_"
                       % (len(group) - len(hard) - len(weak), mid))
        out.append("")
        for c in hard:
            if not _is_hard(c["sig"], c["pg"]["steps"]):
                continue
            ev = c["ev"]
            out.append("<details><summary>%s（%d,%d）原文片段</summary>"
                       % (ev["name"], ev["x"], ev["y"]))
            out.append("")
            for line in event_excerpt(game, ev, c["pg"])[:36]:
                out.append(line)
            out.append("")
            out.append("</details>")
            out.append("")

    # ---- 迷宫走法（按图块通行性 BFS 推算）
    cand = []
    for mp in maps:
        if mp.get("outdoor"):
            continue
        ps = mapdata.portals(game, mp)
        ps = list({(p["x"], p["y"]): p for p in ps}.values())
        if len(ps) < 2:
            continue
        cand.append((mp, ps))
    cand.sort(key=lambda x: (-len(x[1]), -(x[0]["width"] * x[0]["height"])))
    mazes = []
    for mp, ps in cand[:60]:
        routes = mapdata.maze_routes(game, mp, max_pairs=3)
        if routes:
            mazes.append((mp, ps, routes))
        if len(mazes) >= 40:
            break
    if mazes:
        try:
            import maprender
        except Exception:                                # noqa: BLE001
            maprender = None
        out += ["## 迷宫与洞窟走法", "",
                "> 红线＝路线，① ② ③＝转向顺序；绿点起点、红点终点。",
                "> 路线按图块通行性四方向最短路推算，遇门/楼梯时终点自动放行。", ""]
        pics = 0
        for mp, ps, routes in mazes[:40]:
            out.append("### %s（地图 %03d，%dx%d，%d 个出口）"
                       % (mp["name"], mp["id"], mp["width"], mp["height"], len(ps)))
            out.append("")
            for r in routes:
                out.append("- **%s (%d,%d) → %s (%d,%d)**（%d 步）：%s"
                           % (r["from"]["name"], r["from"]["x"], r["from"]["y"],
                              r["to"]["name"], r["to"]["x"], r["to"]["y"],
                              r["steps"], mapdata.segments_text(r["segments"])))
            if routes and pics < 25 and maprender is not None:
                r = routes[0]
                rel = maprender.save_route_map(
                    game, mp["id"], r["path"], name=mp["name"],
                    title="%s：%s → %s（%d 步）"
                          % (mp["name"], r["from"]["name"], r["to"]["name"],
                             r["steps"]),
                    notes=["红线＝路线，① ② ③＝转向顺序（按编号走）",
                           "绿点＝起点，红点＝终点"])
                if rel:
                    out.append("![%s 路线图](%s)" % (mp["name"], rel))
                    out.append("")
                    pics += 1
            out.append("")

    out += ["---", "",
            "_写正文时补：谜题答案（先给三行结论）、错误后果、"
            "以上路线的实测修正（自动路线不认机关门与单向通道）、"
            "需要的秘传机、能否重置。_"]
    return _w(game, "03-谜题与迷宫.md", "\n".join(out), force)


# ------------------------------------------------------------------ 通关后
POST_WORDS = ("冠军", "通关", "名人堂", "二周目", "champion", "hall of fame", "post-game")


def draft_postgame(game, force=False):
    from storygen import event_excerpt
    maps = (read_json(data_path(game, "maps"), {"maps": []}).get("maps") or [])
    trainers = (read_json(data_path(game, "trainers"), {}).get("trainers") or [])
    quests = (read_json(data_path(game, "quests"), {}).get("quests") or [])
    order = _order(game)
    rank = {m: i for i, m in enumerate(order)}

    hof = []
    badges = []
    for mp in maps:
        for ev in mp["events"]:
            for pg in ev["pages"]:
                blob = " ".join(str(s.get("code") or "") for s in pg["steps"])
                if "pbHallOfFameEntry" in blob or "hall_of_fame" in blob:
                    hof.append((mp, ev, pg))
                elif re.search(r"badges\s*[\[\.]", blob) or "badge_count" in blob:
                    badges.append((mp, ev, pg))

    hi = [t for t in trainers
          if any((m.get("level") or 0) >= 75 for m in t["team"])]
    hi.sort(key=lambda t: -max((m.get("level") or 0) for m in t["team"]))
    tail = sorted(maps, key=lambda m: rank.get(m["id"], 9999))[-12:]

    out = ["# 通关之后", "",
           "> 候选来自：名人堂事件、徽章判定事件、75 级以上的训练家、"
           "提到通关的任务、推进顺序末尾的地图。", ""]

    out += ["## 一、打完冠军会发生什么", ""]
    if hof:
        seen = set()
        uniq = []
        for item in hof:
            key = tuple(str(s.get("code") or "") for s in item[2]["steps"]
                        if s["t"] == "script")
            if key in seen:
                continue
            seen.add(key)
            uniq.append(item)
        for mp, ev, pg in uniq[:6]:
            out.append("### %03d %s → %s（%d,%d）"
                       % (mp["id"], mp["name"], ev["name"], ev["x"], ev["y"]))
            out.append("")
            for line in event_excerpt(game, ev, pg):
                out.append(line)
            out.append("")
    else:
        out.append("_数据里没找到名人堂事件（`pbHallOfFameEntry`），本作可能没做片尾流程。_")
        out.append("")

    out += ["## 二、解锁了什么（需要 8 枚徽章 / 通关后）", ""]
    if badges:
        out.append("| 地图 | 事件 | 坐标 | 判定 |")
        out.append("|---|---|---|---|")
        for mp, ev, pg in badges:
            code = next((str(s.get("code") or "") for s in pg["steps"]
                         if "badges" in str(s.get("code") or "")), "")
            out.append("| %s | %s | (%d,%d) | `%s` |"
                       % (mp["name"], ev["name"], ev["x"], ev["y"],
                          code.replace("\n", " ")[:60]))
    else:
        out.append("_没有徽章判定事件。_")
    out.append("")

    out += ["## 三、可重复刷的内容（Lv75 以上）", ""]
    out.append("| 训练家 | 类型 | 最高等级 | 队伍 |")
    out.append("|---|---|---:|---|")
    for t in hi[:40]:
        top = max(m.get("level") or 0 for m in t["team"])
        team = "、".join("%s %s" % (m["name"], m.get("level")) for m in t["team"][:6])
        out.append("| %s | %s | %d | %s |"
                   % (t["name"] or "—", t["type_zh"], top, team))
    if len(hi) > 40:
        out.append("")
        out.append("> 共 %d 人，这里列前 40。" % len(hi))
    out.append("")

    post_quests = [q for q in quests
                   if any(w in (q["name"] + q["desc"] + q["reward"]) for w in POST_WORDS)]
    if post_quests:
        out += ["## 四、通关后任务", ""]
        for q in post_quests:
            out.append("- **%s**（%s）：%s" % (q["name"], q["giver"] or "—",
                                             one_line(q["desc"])[:60]))
        out.append("")

    out += ["## 五、推进顺序末尾的地图（可能是二周目区域）", ""]
    for mp in tail:
        if mp["events"]:
            out.append("- %03d %s（%d 个事件）"
                       % (mp["id"], mp["name"], len(mp["events"])))
    out += ["", "---", "",
            "_写正文时补：片尾后具体发生了什么、锁定门/区域的开启条件、"
            "神兽刷新机制、刷钱刷经验地点。_"]
    return _w(game, "08-通关之后.md", "\n".join(out), force)


DRAFTS = {
    "puzzle": draft_puzzle,
    "postgame": draft_postgame,
    "side": draft_side,
    "quests": draft_side,
    "encounters": draft_encounters,
    "dex": draft_dex,
    "items": draft_items,
    "legend": draft_legend,
}


def write_all(game, which=None, force=False, emit=None):
    written, skipped = [], []
    for key, fn in DRAFTS.items():
        if which and key not in which:
            continue
        path = fn(game, force=force)
        (written if path else skipped).append(key)
    if emit:
        emit("  草稿已写：%s" % ("、".join(written) or "无"))
        if skipped:
            emit("  已存在跳过：%s（加 --force 覆盖）" % "、".join(skipped))
    return written
