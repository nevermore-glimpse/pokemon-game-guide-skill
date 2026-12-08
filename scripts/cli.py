# -*- coding: utf-8 -*-
"""命令行入口。"""
import argparse
import io
import os
import sys
import time

import common
from common import (PAGE_DEX, PAGE_ENC, PAGE_HOME, data_path, data_dir,
                    find_game, load_dat, out_data, out_dir, read_json,
                    save_state, state_dir, write_json)
from sources import Game, build_intl


def _say(msg):
    sys.stdout.write(msg + "\n")
    sys.stdout.flush()


def load_game(args, need_intl=True):
    root = find_game(getattr(args, "game", None))
    g = Game(root)
    if need_intl:
        cached = read_json(os.path.join(state_dir(g), "intl.json"))
        if cached and not getattr(args, "rebuild_intl", False):
            g.intl = cached
        else:
            table, files = build_intl(g, emit=_say)
            g.intl = table
            g.intl_files = files
            write_json(os.path.join(state_dir(g), "intl.json"), table)
            save_state(g, "intl_meta.json", {"files": files, "count": len(table)})
    return g


# ------------------------------------------------------------------ doctor
def cmd_doctor(args):
    root = find_game(args.game)
    g = Game(root)
    _say("游戏目录：%s" % root)
    ini = os.path.join(root, "Game.ini")
    title = ""
    if os.path.isfile(ini):
        for line in io.open(ini, encoding="utf-8", errors="replace"):
            if line.strip().lower().startswith("title="):
                title = line.split("=", 1)[1].strip()
    _say("标题：%s" % (title or "（未知）"))
    _say("Python：%s" % sys.version.split()[0])

    checks = [
        ("Species", os.path.join(data_dir(g), "species.dat")),
        ("Moves", os.path.join(data_dir(g), "moves.dat")),
        ("Items", os.path.join(data_dir(g), "items.dat")),
        ("Encounters", os.path.join(data_dir(g), "encounters.dat")),
        ("MapMetadata", os.path.join(data_dir(g), "map_metadata.dat")),
        ("Trainers", os.path.join(data_dir(g), "trainers.dat")),
        ("PluginScripts", os.path.join(data_dir(g), "PluginScripts.rxdata")),
        ("Messages", os.path.join(data_dir(g), "messages_chinese_game.dat")),
    ]
    for label, path in checks:
        _say("  %-14s %s" % (label, "✔" if os.path.isfile(path) else "✘ 缺失"))

    table, files = build_intl(g, emit=None)
    _say("中文对照：%d 条（%s）" % (len(table), "、".join(files) or "无"))
    if not table:
        _say("  ⚠ 没有找到 intl.dat / chinese.dat / messages_chinese_*.dat，"
             "事件文本将保持原文。")
    g.intl = table

    _say("宝可梦：%d 条（含形态）" % len(g._index()["species"]))
    _say("招式 %d / 道具 %d / 特性 %d / 训练家 %d"
         % (len(g._index()["moves"]), len(g._index()["items"]),
            len(g._index()["abilities"]), len(g._index()["trainers"])))
    import mapdata
    _say("地图：%d 张（起始地图 %s）"
         % (len(mapdata.list_maps(g)), common.get(g.system, "@start_map_id")))
    _say("PBS 目录：%s" % ("有" if os.path.isdir(os.path.join(root, "PBS")) else "无（不影响，数据都从 .dat 读）"))
    _say("输出目录：%s" % out_dir(g))
    return 0


# ------------------------------------------------------------------ intl
def cmd_intl(args):
    g = load_game(args, need_intl=False)
    table, files = build_intl(g, emit=_say)
    write_json(os.path.join(state_dir(g), "intl.json"), table)
    save_state(g, "intl_meta.json", {"files": files, "count": len(table)})
    _say("对照表：%d 条" % len(table))
    miss = 0
    for word in (getattr(args, "sample", None) or []):
        _say("  %s → %s" % (word, table.get(word, "（未命中）")))
    return 0 if table else 1


# ------------------------------------------------------------------ dex
def cmd_dex(args):
    import dexgen
    g = load_game(args)
    t0 = time.time()
    data = dexgen.build_dex(g, emit=_say,
                            with_images=bool(getattr(args, "images", False)))
    dexgen.build_moves(g)
    items = dexgen.build_items(g)
    if getattr(args, "images", False):
        n = dexgen.copy_item_sprites(g, [i["id"] for i in items])
        if n:
            _say("  道具图标 %d 张" % n)
    _say("完成，用时 %.1fs；图鉴数据 %.1f MB"
         % (time.time() - t0,
            os.path.getsize(data_path(g, "dex")) / 1e6))
    return 0


# ------------------------------------------------------------------ tables
def cmd_trainers(args):
    g = load_game(args)
    rows = []
    for (tid, name, ver), obj in sorted(g._index()["trainers"].items()):
        team = g.trainer_team(tid, name)
        rows.append({
            "type": tid, "type_zh": g.trainer_type_name(tid),
            "name": name, "version": ver,
            "team": [{k: m[k] for k in ("species", "name", "level", "item_zh",
                                        "ability_zh", "moves_zh")}
                     for m in team],
        })
    write_json(data_path(g, "trainers"), {"trainers": rows, "count": len(rows)})
    _say("训练家 %d 人 → 训练家队伍.json" % len(rows))
    return 0


# ------------------------------------------------------------------ maps
def cmd_maps(args):
    import mapdata
    g = load_game(args)
    t0 = time.time()
    res = mapdata.collect(g, emit=_say)
    mapdata.build_encounters(g, emit=_say)
    _say("地图扫描完成，用时 %.1fs" % (time.time() - t0))
    if getattr(args, "only", None):
        want = set(args.only)
        for row in res["legends"]:
            if row["legendary"] and "legend" in want:
                _say("  %-3d %-14s %-10s Lv%-3s (%d,%d) BST %d"
                     % (row["map"], row["map_name"], row["name"], row["level"],
                        row["x"], row["y"], row["bst"]))
    return 0


# ------------------------------------------------------------------ quests
def cmd_quests(args):
    import plugins
    g = load_game(args)
    res = plugins.collect(g, emit=_say)
    maps = read_json(data_path(g, "maps"), {"maps": []})
    locs = {}
    for m in maps.get("maps", []):
        for ev in m.get("events", []):
            for pg in ev["pages"]:
                for st in pg["steps"]:
                    if st["t"] == "quest":
                        locs.setdefault(st["id"], []).append(
                            {"map": m["id"], "map_name": m["name"],
                             "action": st["action"], "x": ev["x"], "y": ev["y"]})
    for q in res["quests"]:
        key = "Quest" + q["id"] if not q["id"].startswith("Quest") else q["id"]
        q["events"] = locs.get(key, []) or locs.get(q["id"], [])
    write_json(data_path(g, "quests"),
               {"quests": res["quests"], "count": len(res["quests"])})
    for q in res["quests"]:
        _say("  %-4s %-16s 委托人 %-10s 阶段 %d"
             % (q["id"], q["name"], q["giver"] or "—", len(q["stages"])))
    return 0


# ------------------------------------------------------------------ story
def cmd_story(args):
    import mapdata
    import storygen
    g = load_game(args)
    want_map = getattr(args, "map", None)
    list_only = getattr(args, "list", False)
    reorder = getattr(args, "reorder", False)
    do_print = getattr(args, "print", False)
    min_score = getattr(args, "min_score", 0)
    order = read_json(os.path.join(state_dir(g), "story_order.json"), {}).get("order")
    maps = read_json(data_path(g, "maps"), {"maps": []})["maps"]
    if not maps:
        _say("先跑 maps 子命令。")
        return 1
    if not order or reorder:
        order = storygen.build_order(g, maps, emit=_say)
    if want_map:
        data = [m for m in maps if m["id"] == want_map]
        sys.stdout.write(storygen.digest_map(g, want_map, data[0] if data else None))
        return 0
    if list_only:
        for row in order:
            _say("%3d  %03d  %-18s 分 %-3d %s"
                 % (row["step"], row["map"], row["name"], row["score"],
                    "、".join(row["tags"])))
        return 0
    storygen.write_digests(g, maps, order, emit=_say)
    if do_print:
        for row in order:
            if row["score"] < min_score:
                continue
            data = [m for m in maps if m["id"] == row["map"]]
            if data:
                sys.stdout.write(storygen.digest_map(g, row["map"], data[0]))
                sys.stdout.write("\n---\n\n")
    return 0


# ------------------------------------------------------------------ route
def cmd_route(args):
    import mapdata
    import maprender
    g = load_game(args)
    data = mapdata.parse_map(g, args.map)
    if data is None:
        _say("没有这张地图：%s" % args.map)
        return 1
    if args.src and args.dst:
        src = tuple(int(x) for x in args.src.split(","))
        dst = tuple(int(x) for x in args.dst.split(","))
        path = mapdata.route(g, args.map, src, dst)
        if not path:
            _say("这两点之间走不通（可能被墙、机关或单向通道隔开）")
            return 1
        routes = [{"from": {"name": "起点", "x": src[0], "y": src[1]},
                   "to": {"name": "终点", "x": dst[0], "y": dst[1]},
                   "steps": len(path), "segments": mapdata.segments(path),
                   "path": path}]
    else:
        routes = mapdata.maze_routes(g, data, max_pairs=args.pairs)
    if not routes:
        _say("这张地图没有可算的路线（出口少于 2 个，或全是死路）")
        return 1
    for r in routes:
        _say("%s (%d,%d) → %s (%d,%d)：%d 步"
             % (r["from"]["name"], r["from"]["x"], r["from"]["y"],
                r["to"]["name"], r["to"]["x"], r["to"]["y"], r["steps"]))
        _say("  " + mapdata.segments_text(r["segments"]))
        rel = maprender.save_route_map(
            g, args.map, r["path"], name=data["name"],
            title="%s：%s → %s（%d 步）"
                  % (data["name"], r["from"]["name"], r["to"]["name"], r["steps"]),
            notes=["红线＝路线，① ② ③＝转向顺序（按编号走）",
                   "绿点＝起点，红点＝终点"])
        if rel:
            _say("  图：攻略/" + rel)
    return 0


# ------------------------------------------------------------------ draft
def cmd_draft(args):
    import draftgen
    g = load_game(args)
    which = getattr(args, "only", None)
    draftgen.write_all(g, which=which, force=getattr(args, "force", False),
                       emit=_say)
    return 0


# ------------------------------------------------------------------ build
def cmd_build(args):
    import render
    g = load_game(args)
    files = render.build_site(g, md_dir=args.md or None, emit=_say)
    _say("完成：%s" % "、".join(files))
    return 0


# ------------------------------------------------------------------ all
def cmd_all(args):
    for fn in (cmd_intl, cmd_dex, cmd_trainers, cmd_maps, cmd_quests):
        fn(args)
    cmd_story(args)
    return 0


def cmd_status(args):
    g = load_game(args, need_intl=False)
    st = state_dir(g)
    out = out_dir(g)
    _say("状态目录：%s" % st)
    for name in ("intl.json", "story_order.json", "plugins"):
        p = os.path.join(st, name)
        _say("  %-16s %s" % (name, "✔" if os.path.exists(p) else "✘"))
    _say("输出目录：%s" % out)
    from common import DATA_NAMES
    for key in ("dex", "maps", "encounters", "map_items", "quests"):
        p = os.path.join(out, "data", DATA_NAMES[key])
        name = "data/" + DATA_NAMES[key]
        size = ("%.1f MB" % (os.path.getsize(p) / 1e6)) if os.path.isfile(p) else ""
        _say("  %-24s %s %s" % (name, "✔" if os.path.exists(p) else "✘", size))
    for name in (PAGE_HOME, PAGE_DEX, PAGE_ENC):
        p = os.path.join(out, name)
        size = ("%.1f MB" % (os.path.getsize(p) / 1e6)) if os.path.isfile(p) else ""
        _say("  %-22s %s %s" % (name, "✔" if os.path.exists(p) else "✘", size))
    md_dir = os.path.join(out, "md")
    if os.path.isdir(md_dir):
        mds = [n for n in sorted(os.listdir(md_dir)) if n.endswith(".md")]
        _say("章节 md：%d 份 %s" % (len(mds), "、".join(mds[:10])))
    return 0


# ------------------------------------------------------------------ 参数
def build_parser():
    p = argparse.ArgumentParser(
        prog="pkmn-guide",
        description="宝可梦 Essentials 同人游戏攻略生成器")
    p.add_argument("--game", "-g", help="游戏根目录（含 Data/）")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("doctor", help="体检：数据文件 / 中文对照 / 规模")
    s.set_defaults(func=cmd_doctor)

    s = sub.add_parser("intl", help="建立中英对照表")
    s.add_argument("--sample", nargs="*", help="抽查几个词")
    s.set_defaults(func=cmd_intl)

    s = sub.add_parser("dex", help="导出全部宝可梦资料")
    s.add_argument("--images", action="store_true",
                   help="额外复制精灵图（默认不复制，图鉴页不显示图片）")
    s.set_defaults(func=cmd_dex)

    s = sub.add_parser("trainers", help="导出全部训练家队伍")
    s.set_defaults(func=cmd_trainers)

    s = sub.add_parser("maps", help="扫描地图事件，导出道具 / 定点 / 设施")
    s.add_argument("--only", nargs="*", help="附加打印：legend")
    s.set_defaults(func=cmd_maps)

    s = sub.add_parser("quests", help="解析任务表（插件容器）")
    s.set_defaults(func=cmd_quests)

    s = sub.add_parser("story", help="剧情骨架：顺序 + 地图摘要")
    s.add_argument("--map", type=int, help="只打印这一张地图的摘要")
    s.add_argument("--list", action="store_true", help="只打印顺序表")
    s.add_argument("--reorder", action="store_true", help="强制重算顺序")
    s.add_argument("--print", action="store_true", help="按顺序打印全部摘要")
    s.add_argument("--min-score", type=int, default=0)
    s.set_defaults(func=cmd_story)

    s = sub.add_parser("route", help="算迷宫走法并画成红线路图")
    s.add_argument("--map", type=int, required=True)
    s.add_argument("--from", dest="src", help="起点 x,y")
    s.add_argument("--to", dest="dst", help="终点 x,y")
    s.add_argument("--pairs", type=int, default=3, help="自动选几组出入口")
    s.set_defaults(func=cmd_route)

    s = sub.add_parser("draft", help="把导出数据铺成 md 草稿（表格齐全）")
    s.add_argument("--only", nargs="*",
                   choices=["puzzle", "postgame", "quests", "encounters",
                            "dex", "items", "legend"])
    s.add_argument("--force", action="store_true", help="覆盖已存在的 md")
    s.set_defaults(func=cmd_draft)

    s = sub.add_parser("build", help="把 md 编译成 HTML")
    s.add_argument("--md", help="md 目录（默认 攻略/md）")
    s.set_defaults(func=cmd_build)

    s = sub.add_parser("all", help="一次跑完 intl/dex/maps/quests/story")
    s.set_defaults(func=cmd_all)

    s = sub.add_parser("status", help="看已经生成了什么")
    s.set_defaults(func=cmd_status)
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                               # noqa: BLE001
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)
