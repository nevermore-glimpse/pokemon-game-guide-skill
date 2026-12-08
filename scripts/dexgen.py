# -*- coding: utf-8 -*-
"""图鉴：species.dat + species_metrics.dat → dex.json（含形态、进化、图片）。"""
import os
import shutil

from common import (ASSET_ITEMS, ASSET_POKEMON, as_int, data_path, get, hget,
                    hpairs, ivars, out_data, out_dir,
                    sym, syms, write_json)
from sources import (EGG_GROUP_ZH, EVO_ZH, GENDER_ZH, GROWTH_ZH, STAT_ORDER_BOOK,
                     STAT_ORDER_GAME, STAT_ZH, _enum)

# 图片目录
SPRITE_DIRS = [
    ("Pokemon/Front", "front"),
    ("Pokemon/Front shiny", "front_shiny"),
    ("Pokemon/Icons", "icon"),
    ("Pokemon/Back", "back"),
]
# v16–v18 把对战图放在 Graphics/Battlers/
LEGACY_SPRITE_DIRS = ["Battlers", "Icons"]


def _stats(obj, order):
    raw = {}
    for k, v in hpairs(get(obj, "@base_stats")):
        raw[sym(k).upper()] = as_int(v)
    return [raw.get(k, 0) for k in order]


def _evs(obj):
    out = []
    for k, v in hpairs(get(obj, "@evs")):
        n = as_int(v)
        if n:
            out.append([STAT_ZH.get(sym(k).upper(), sym(k)), n])
    return out


_DIR_CACHE = {}


def _names(dir_path):
    """目录文件名集合（缓存），避免上千次 isfile 系统调用。"""
    key = os.path.normcase(dir_path)
    if key not in _DIR_CACHE:
        try:
            _DIR_CACHE[key] = set(os.listdir(dir_path))
        except OSError:
            _DIR_CACHE[key] = set()
    return _DIR_CACHE[key]


def _sprite(game, sid, kind="front", form=0, num=0):
    """找精灵图；返回相对路径（相对 Graphics/ 目录）或空串。"""
    gfx = os.path.join(game.root, "Graphics")
    mapping = dict(SPRITE_DIRS)
    sub = mapping.get(kind, "Pokemon/Front")
    base = os.path.join(gfx, sub)
    if not os.path.isdir(base):
        base = None
    cands = [sid + ".png", sid + "_female.png"]
    if form == 0:
        cands.append(sid.split("_")[0] + ".png")
    if kind in ("front", "icon"):
        cands += [sid + "f.png", sid + "s.png"]
    if base:
        names = _names(base)
        for c in cands:
            if c in names:
                return "%s/%s" % (sub, c)
    if kind in ("front", "icon"):
        for legacy in LEGACY_SPRITE_DIRS:
            lbase = os.path.join(gfx, legacy)
            extra = ["%03d.png" % num] if num else []
            names = _names(lbase)
            for c in ([sid + ".png", sid + "f.png", sid.split("_")[0] + ".png"]
                      + extra):
                if c in names:
                    return "%s/%s" % (legacy, c)
    return ""


def _drop_legacy_assets(game):
    """早期版本用 assets/pokemon、assets/items，改成中文目录后迁移/清掉。"""
    root = out_dir(game)
    for old, new in (("pokemon", ASSET_POKEMON), ("items", ASSET_ITEMS)):
        old_dir = os.path.join(root, "assets", old)
        new_dir = os.path.join(root, new)
        if not os.path.isdir(old_dir):
            continue
        if not os.path.isdir(new_dir):
            try:
                os.rename(old_dir, new_dir)
                continue
            except OSError:
                pass
        try:
            names = os.listdir(old_dir)
        except OSError:
            continue
        if all(n.lower().endswith(".png") for n in names):
            for n in names:
                try:
                    os.remove(os.path.join(old_dir, n))
                except OSError:
                    pass
            try:
                os.rmdir(old_dir)
            except OSError:
                pass


def _drop_legacy_assets(game):
    """早期版本用 assets/pokemon、assets/items，改成中文目录后迁移/清掉。"""
    root = out_dir(game)
    for old, new in (("pokemon", ASSET_POKEMON), ("items", ASSET_ITEMS)):
        old_dir = os.path.join(root, "assets", old)
        new_dir = os.path.join(root, new)
        if not os.path.isdir(old_dir):
            continue
        if not os.path.isdir(new_dir):
            try:
                os.rename(old_dir, new_dir)
                continue
            except OSError:
                pass
        try:
            names = os.listdir(old_dir)
        except OSError:
            continue
        if all(n.lower().endswith(".png") for n in names):
            for n in names:
                try:
                    os.remove(os.path.join(old_dir, n))
                except OSError:
                    pass
            try:
                os.rmdir(old_dir)
            except OSError:
                pass


def _copy_sprites(game, species):
    """把用到的精灵图复制到 攻略/assets/pokemon/（只复制一次）。"""
    dst_dir = os.path.join(out_dir(game), ASSET_POKEMON)
    os.makedirs(dst_dir, exist_ok=True)
    copied = 0
    for sp in species:
        sp.setdefault("sprite", "")
        sp.setdefault("icon", "")
        for key in ("sprite_src", "icon_src"):
            src = sp.pop(key, "")
            if not src:
                continue
            src_abs = os.path.join(game.root, "Graphics", src)
            name = os.path.basename(src)
            dst = os.path.join(dst_dir, name)
            if not os.path.isfile(dst):
                try:
                    shutil.copyfile(src_abs, dst)
                    copied += 1
                except OSError:
                    continue
            sp["sprite" if key == "sprite_src" else "icon"] = \
                ASSET_POKEMON + "/" + name
    return copied


def _evo_text(method, param, game):
    method = sym(method)
    tmpl = EVO_ZH.get(method)
    if method in ("Item", "ItemMale", "ItemFemale", "ItemDay", "ItemNight",
                  "TradeItem", "HappinessMove", "HasInParty", "Level"):
        val = ""
        if param is not None:
            val = game.item_name(param) if method.startswith("Item") or \
                method == "TradeItem" else (game.species_name(param)
                                            if method == "HasInParty"
                                            else str(param))
        if tmpl:
            return tmpl.format(v=val) if "{v}" in tmpl else tmpl
        return "%s %s" % (method, val)
    if tmpl:
        if "{v}" in tmpl:
            val = str(param) if param is not None else ""
            return tmpl.format(v=val)
        return tmpl
    return "%s %s" % (method, param if param is not None else "")


def build_dex(game, emit=None, with_images=True):
    _DIR_CACHE.clear()
    def say(msg):
        if emit:
            emit(msg)

    species = []
    forms_by_base = {}
    dex_no = 0
    for k, obj in hpairs(game.species_raw):
        sid = sym(k)
        base = sid.split("_")[0]
        form = as_int(get(obj, "@form"))
        forms_by_base.setdefault(base, []).append(sid)
        if form == 0:
            dex_no += 1

        name = str(get(obj, "@real_name") or game.intl.get(base, base))
        form_name = str(get(obj, "@real_form_name") or "")
        stats = _stats(obj, STAT_ORDER_GAME)
        types = syms(get(obj, "@types"))
        moves = []
        for pair in (get(obj, "@moves") or []):
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                lv, mid = pair[0], pair[1]
            else:
                continue
            moves.append({"lv": as_int(lv), "id": sym(mid),
                          "name": game.move_name(mid)})
        moves.sort(key=lambda m: (m["lv"], m["name"]))

        evos, prevos, mega = [], [], []
        for ev in (get(obj, "@evolutions") or []):
            if not isinstance(ev, (list, tuple)) or len(ev) < 3:
                continue
            target, method, param = ev[0], ev[1], ev[2]
            pre = bool(ev[3]) if len(ev) > 3 else False
            item = {
                "to": sym(target),
                "to_name": game.species_name(target),
                "method": sym(method),
                "param": sym(param) if isinstance(param, str) else param,
                "how": _evo_text(method, param, game),
            }
            (prevos if pre else evos).append(item)

        stone = sym(get(obj, "@mega_stone"))
        if stone:
            mega.append({"stone": game.item_name(stone), "stone_id": stone,
                         "form": form, "form_name": form_name})

        entry = {
            "id": sid,
            "base": base,
            "name": name,
            "form": form,
            "form_name": form_name,
            "display": form_name or name,
            "dex": dex_no,
            "types": [game.type_name(t) for t in types],
            "types_raw": types,
            "stats": dict(zip(STAT_ORDER_BOOK, [stats[STAT_ORDER_GAME.index(s)]
                                                for s in STAT_ORDER_BOOK])),
            "stats_game_order": stats,
            "total": sum(stats),
            "gender": GENDER_ZH.get(sym(get(obj, "@gender_ratio")),
                                    sym(get(obj, "@gender_ratio")) or ""),
            "growth": GROWTH_ZH.get(sym(get(obj, "@growth_rate")),
                                    sym(get(obj, "@growth_rate")) or ""),
            "base_exp": as_int(get(obj, "@base_exp")),
            "evs": _evs(obj),
            "catch_rate": as_int(get(obj, "@catch_rate")),
            "happiness": as_int(get(obj, "@happiness")),
            "abilities": [game.ability_name(a) for a in syms(get(obj, "@abilities"))],
            "hidden_abilities": [game.ability_name(a)
                                 for a in syms(get(obj, "@hidden_abilities"))],
            "moves": moves,
            "tutor": [{"id": m, "name": game.move_name(m)}
                      for m in syms(get(obj, "@tutor_moves"))],
            "egg_moves": [{"id": m, "name": game.move_name(m)}
                          for m in syms(get(obj, "@egg_moves"))],
            "egg_groups": [EGG_GROUP_ZH.get(sym(g), sym(g))
                           for g in syms(get(obj, "@egg_groups"))],
            "hatch_steps": as_int(get(obj, "@hatch_steps")),
            "height": round(as_int(get(obj, "@height")) / 10.0, 1),
            "weight": round(as_int(get(obj, "@weight")) / 10.0, 1),
            "category": game.translate(str(get(obj, "@real_category") or ""))
            or str(get(obj, "@real_category") or ""),
            "pokedex": str(get(obj, "@real_pokedex_entry") or ""),
            "generation": as_int(get(obj, "@generation")),
            "evolutions": evos,
            "prevos": prevos,
            "mega": mega,
            "sprite_src": _sprite(game, sid, "front", form,
                                 as_int(get(obj, "@id_number")) or dex_no),
            "icon_src": _sprite(game, sid, "icon", form,
                               as_int(get(obj, "@id_number")) or dex_no),
        }
        entry["pokedex"] = game.translate(entry["pokedex"]) or entry["pokedex"]
        species.append(entry)

    species.sort(key=lambda s: (s["dex"], s["form"]))

    # 补：每个 base 的形态列表 + 进化链 + 超进化（形态上的超级石挂回基础种）
    by_base = {}
    for sp in species:
        by_base.setdefault(sp["base"], []).append(sp)
    for sp in species:
        if sp["form"] == 0 and not sp["mega"]:
            sp["mega"] = [
                {"stone": m["stone"], "stone_id": m["stone_id"],
                 "form": f["form"], "form_name": m["form_name"]}
                for f in by_base.get(sp["base"], []) for m in f["mega"]]
    for sp in species:
        sp["forms"] = [
            {"id": f["id"], "name": f["display"], "form": f["form"]}
            for f in by_base.get(sp["base"], []) if f["form"] != sp["form"]
        ]
        sp["line"] = _evo_line(sp, by_base)

    copied = _copy_sprites(game, species) if with_images else 0
    if with_images:
        _drop_legacy_assets(game)
    if with_images:
        _drop_legacy_assets(game)
    if emit:
        say("  图鉴 %d 条（含 %d 个形态），复制图片 %d 张"
            % (len(species), sum(1 for s in species if s["form"]), copied))

    data = {"species": species, "count": len(species)}
    write_json(data_path(game, "dex"), data)
    return data


def _evo_line(sp, by_base):
    """往前往后各走一步，拼出「初始 → 中间 → 最终」的名字链。"""
    seen = [sp["display"]]
    cur = sp
    for _ in range(2):
        prev = cur.get("prevos") or []
        if not prev:
            break
        pid = prev[0]["to"]
        if pid == cur["id"]:
            break
        cand = by_base.get(pid.split("_")[0], [])
        cur = next((c for c in cand if c["id"] == pid), None) or (cand[0] if cand else None)
        if cur is None:
            break
        seen.insert(0, cur["display"])
    cur = sp
    for _ in range(3):
        nxt = cur.get("evolutions") or []
        if not nxt:
            break
        nid = nxt[0]["to"]
        cand = by_base.get(nid.split("_")[0], [])
        cur = next((c for c in cand if c["id"] == nid), None) or (cand[0] if cand else None)
        if cur is None or cur["display"] in seen:
            break
        seen.append(cur["display"])
    return " → ".join(seen)


def build_moves(game):
    rows = []
    for k, obj in hpairs(game.moves_raw):
        mid = sym(k)
        rows.append({
            "id": mid,
            "name": game.move_name(mid),
            "type": game.type_name(get(obj, "@type")),
            "category": sym(get(obj, "@category")) or "",
            "power": as_int(get(obj, "@power")),
            "accuracy": as_int(get(obj, "@accuracy")),
            "pp": as_int(get(obj, "@total_pp")),
            "desc": game.translate(str(get(obj, "@real_description") or "")) or
                    str(get(obj, "@real_description") or ""),
        })
    rows.sort(key=lambda r: r["name"])
    write_json(data_path(game, "moves"),
               {"moves": rows, "count": len(rows)})
    return rows


def build_items(game):
    from sources import POCKET_ZH
    rows = []
    for k, obj in hpairs(game.items_raw):
        iid = sym(k)
        rows.append({
            "id": iid,
            "name": game.item_name(iid),
            "pocket": POCKET_ZH.get(sym(get(obj, "@pocket")),
                                    sym(get(obj, "@pocket")) or ""),
            "price": as_int(get(obj, "@price")),
            "desc": game.translate(str(get(obj, "@real_description") or "")) or
                    str(get(obj, "@real_description") or ""),
            "sprite": ("%s/%s.png" % (ASSET_ITEMS, iid))
            if os.path.isfile(os.path.join(game.root, "Graphics", "Items", iid + ".png"))
            else "",
        })
    rows.sort(key=lambda r: (r["pocket"], r["name"]))
    write_json(data_path(game, "items"),
               {"items": rows, "count": len(rows)})
    return rows


def copy_item_sprites(game, ids):
    src_dir = os.path.join(game.root, "Graphics", "Items")
    dst_dir = os.path.join(out_dir(game), ASSET_ITEMS)
    os.makedirs(dst_dir, exist_ok=True)
    n = 0
    for iid in set(ids):
        src = os.path.join(src_dir, (iid or "") + ".png")
        if iid and os.path.isfile(src):
            dst = os.path.join(dst_dir, iid + ".png")
            if not os.path.isfile(dst):
                try:
                    shutil.copyfile(src, dst)
                    n += 1
                except OSError:
                    pass
    _drop_legacy_assets(game)
    _drop_legacy_assets(game)
    return n
