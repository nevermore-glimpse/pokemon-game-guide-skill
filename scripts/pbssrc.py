# -*- coding: utf-8 -*-
"""PBS 兜底：v19 及更早没有 species.dat / map_metadata.dat，改读 PBS/*.txt。

只要游戏带 PBS 目录（大多数同人游戏都带），这条路径就能用；
字段按 Essentials 通用格式解析，未知键原样忽略。
"""
import os

from common import as_int, pbs_dir, sym


class Obj(object):
    """假的 RObject：dexgen / mapdata 都只认 `.ivars` 和 `@字段`。"""

    def __init__(self, **kw):
        self.ivars = {}
        for k, v in kw.items():
            self.ivars["@" + k.lstrip("@")] = v

    def __repr__(self):
        return "<PBS %s>" % self.ivars.get("@real_name", "?")


def read_sections(path):
    """`[HEADER]` + `Key = Value` → [(header, {key: value})]，续行自动拼接。"""
    if not os.path.isfile(path):
        return []
    sections = []
    cur_header, cur = None, {}
    last_key = None
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\n").rstrip("\r")
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("[") and "]" in s:
                if cur_header is not None:
                    sections.append((cur_header, cur))
                cur_header = s[1:s.index("]")].strip()
                cur, last_key = {}, None
                continue
            if cur_header is None:
                continue
            if "=" in s:
                k, v = s.split("=", 1)
                last_key = k.strip()
                cur[last_key] = v.strip()
            elif last_key:
                cur[last_key] = (cur.get(last_key, "") + "\n" + s).strip()
    if cur_header is not None:
        sections.append((cur_header, cur))
    return sections


def _split(value, sep=","):
    return [x.strip() for x in str(value or "").split(sep) if x.strip()]


def _ints(value):
    return [as_int(x) for x in _split(value)]


STAT_KEYS = ["HP", "ATTACK", "DEFENSE", "SPEED", "SPECIAL_ATTACK",
             "SPECIAL_DEFENSE"]


def _stat_dict(value):
    nums = _ints(value)
    return {k: (nums[i] if i < len(nums) else 0) for i, k in enumerate(STAT_KEYS)}


def _ev_dict(value):
    parts = _split(value)
    out = {}
    for i in range(0, len(parts) - 1, 2):
        out[parts[i].upper()] = as_int(parts[i + 1])
    return out


def _moves(value):
    parts = _split(value)
    out = []
    for i in range(0, len(parts) - 1, 2):
        out.append([as_int(parts[i]), sym(parts[i + 1])])
    return out


def _evolutions(value):
    out = []
    for row in [x for x in str(value or "").split(",")]:
        pass
    # 每 3 个一组：目标, 方式, 参数
    parts = _split(value)
    for i in range(0, len(parts) - 1, 3):
        target = sym(parts[i])
        method = parts[i + 1]
        param = parts[i + 2] if i + 2 < len(parts) else None
        if not param or param in ("-", ""):
            param = None
        elif param.isdigit():
            param = as_int(param)
        else:
            param = sym(param)
        out.append([target, method, param, False])
    return out


def _species_obj(header, fields):
    parts = _split(header)
    # v16–v18 的段头是图鉴编号，真正的符号在 InternalName
    sid = sym(fields.get("InternalName")) if parts[0].isdigit() else sym(parts[0])
    sid = sid or sym(parts[0])
    form = as_int(parts[1]) if len(parts) > 1 else 0
    full_id = sid if form == 0 else "%s_%d" % (sid, form)
    id_number = as_int(parts[0]) if parts[0].isdigit() else 0

    # 字段别名：v16–v20 用 Type1/BaseEXP/Rareness/Compatibility 等旧名
    types = _split(fields.get("Types")) or [
        t for t in (fields.get("Type1"), fields.get("Type2")) if t]
    if "EffortPoints" in fields:
        evs = {k: as_int(v) for k, v in zip(STAT_KEYS, _ints(fields["EffortPoints"]))}
    else:
        evs = _ev_dict(fields.get("EVs"))
    hidden = fields.get("HiddenAbilities") or fields.get("HiddenAbility") or ""
    return full_id, Obj(
        id=full_id, species=sid, form=form, id_number=id_number,
        real_name=fields.get("Name") or sid,
        real_form_name=fields.get("FormName"),
        real_category=fields.get("Category") or fields.get("Kind") or "",
        real_pokedex_entry=(fields.get("Pokedex") if not str(
            fields.get("Pokedex", "")).isdigit() else "") or fields.get("DexEntry") or "",
        types=[sym(t) for t in types],
        base_stats=_stat_dict(fields.get("BaseStats")),
        evs=evs,
        base_exp=as_int(fields.get("BaseExp") or fields.get("BaseEXP")),
        growth_rate=sym(fields.get("GrowthRate", "Medium")),
        gender_ratio=sym(fields.get("GenderRatio", "Female50Percent")),
        catch_rate=as_int(fields.get("CatchRate") or fields.get("Rareness"), 45),
        happiness=as_int(fields.get("Happiness"), 50),
        moves=_moves(fields.get("Moves")),
        tutor_moves=[sym(m) for m in _split(fields.get("TutorMoves"))],
        egg_moves=[sym(m) for m in _split(fields.get("EggMoves"))],
        abilities=[sym(a) for a in _split(fields.get("Abilities"))],
        hidden_abilities=[sym(a) for a in _split(hidden)],
        egg_groups=[sym(g) for g in _split(fields.get("EggGroups")
                                           or fields.get("Compatibility"))],
        hatch_steps=as_int(fields.get("HatchSteps")
                           or fields.get("StepsToHatch"), 5120),
        height=as_int(float(fields.get("Height") or 0) * 10),
        weight=as_int(float(fields.get("Weight") or 0) * 10),
        generation=as_int(fields.get("Generation")),
        evolutions=_evolutions(fields.get("Evolutions")),
        mega_stone=sym(fields.get("MegaStone")) or None,
        mega_move=sym(fields.get("MegaMove")) or None,
        pokedex=as_int(fields.get("Pokedex")),
        flags=[],
    )


def species_map(game):
    d = pbs_dir(game)
    out = {}
    for name in ("pokemon.txt", "pokemon_forms.txt"):
        for header, fields in read_sections(os.path.join(d, name)):
            if "Name" not in fields and "FormName" not in fields:
                continue
            sid, obj = _species_obj(header, fields)
            out[sid] = obj
    return out


def map_names(game):
    d = pbs_dir(game)
    out = {}
    for header, fields in read_sections(os.path.join(d, "map_metadata.txt")):
        mid = as_int(sym(header))
        name = fields.get("Name")
        if mid and name:
            out[mid] = name
    return out


def encounters(game):
    """PBS/encounters.txt → {map_version: Obj}，结构与 encounters.dat 一致。

    文件是行结构，不能走 read_sections：
        [005] / [005,1]
        Land,21
            40,PIDGEY,11,14
    """
    path = os.path.join(pbs_dir(game), "encounters.txt")
    out = {}
    if not os.path.isfile(path):
        return out
    cur = None
    method = None
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and "]" in line:
                parts = _split(line[1:line.index("]")])
                mid = as_int(parts[0])
                version = as_int(parts[1]) if len(parts) > 1 else 0
                cur = Obj(map=mid, version=version, step_chances={}, types={})
                out["%d_%d" % (mid, version)] = cur
                method = None
                continue
            if cur is None:
                continue
            if "," not in line:
                method = line
                cur.ivars["@types"].setdefault(method, [])
                continue
            parts = _split(line)
            if parts[0].replace("-", "").isdigit() and len(parts) >= 2 \
                    and not parts[1].isdigit() and parts[1].upper() != parts[1]:
                # 概率行：40,PIDGEY,11,14
                if method is None:
                    continue
                chance = as_int(parts[0])
                species = sym(parts[1])
                lo = as_int(parts[2]) if len(parts) > 2 else 0
                hi = as_int(parts[3]) if len(parts) > 3 else lo
                cur.ivars["@types"].setdefault(method, []).append(
                    [chance, species, lo, hi])
            else:
                method = parts[0]
                if len(parts) > 1:
                    cur.ivars["@step_chances"][method] = as_int(parts[1])
                cur.ivars["@types"].setdefault(method, [])
    return out


def trainers(game):
    """PBS/trainers.txt → {(type, name, ver): Obj}（老版本兜底）。"""
    path = os.path.join(pbs_dir(game), "trainers.txt")
    out = {}
    if not os.path.isfile(path):
        return out
    key = None
    fields = None
    mons = []
    cur_mon = None

    def flush():
        if key is None:
            return
        parts = _split(key)
        ttype = sym(parts[0])
        tname = parts[1] if len(parts) > 1 else ""
        ver = as_int(parts[2]) if len(parts) > 2 else 0
        out[(ttype, tname, ver)] = Obj(
            id=ttype, trainer_type=ttype, real_name=tname, version=ver,
            items=[sym(i) for i in _split(fields.get("Items"))],
            real_lose_text=fields.get("LoseText", ""),
            pokemon=[_mon_dict(m) for m in mons])

    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            indented = raw[:1] in (" ", "\t")
            line = raw.strip()
            if line.startswith("[") and "]" in line:
                flush()
                key = line[1:line.index("]")].strip()
                fields, mons, cur_mon = {}, [], None
                continue
            if key is None:
                continue
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "Pokemon":
                parts = _split(v)
                cur_mon = {"species": sym(parts[0]),
                           "level": as_int(parts[1]) if len(parts) > 1 else 5}
                mons.append(cur_mon)
            elif indented and cur_mon is not None:
                if k == "Moves":
                    cur_mon["moves"] = [sym(x) for x in _split(v)]
                elif k == "Item":
                    cur_mon["item"] = sym(v)
                elif k == "Ability":
                    cur_mon["ability"] = sym(v)
                elif k == "Gender":
                    cur_mon["gender"] = sym(v)
            else:
                fields[k] = v
    flush()
    return out


def _mon_dict(mon):
    d = {":species": mon["species"], ":level": mon["level"]}
    if mon.get("moves"):
        d[":moves"] = mon["moves"]
    if mon.get("item"):
        d[":item"] = mon["item"]
    if mon.get("ability"):
        d[":ability"] = mon["ability"]
    if mon.get("gender"):
        d[":gender"] = mon["gender"]
    return d
