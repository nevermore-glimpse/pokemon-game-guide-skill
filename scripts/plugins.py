# -*- coding: utf-8 -*-
"""插件容器：解压 PluginScripts.rxdata，取任务表、等级上限等配置。"""
import os
import re
import zlib

from common import data_dir, data_path, load_dat, one_line, state_dir, write_json, out_data


def _raw(s):
    if isinstance(s, bytes):
        return s
    return str(s).encode("utf-8", "surrogateescape")


def extract_plugins(game, emit=None):
    """返回 {插件名: {文件名: 源码}}；同时把源码落到 .pkmn_guide/plugins/。"""
    path = os.path.join(data_dir(game), "PluginScripts.rxdata")
    if not os.path.isfile(path):
        return {}
    try:
        obj = load_dat(path)
    except Exception:                                   # noqa: BLE001
        return {}
    if not isinstance(obj, list):
        return {}

    out = {}
    dump_dir = os.path.join(state_dir(game), "plugins")
    os.makedirs(dump_dir, exist_ok=True)
    n = 0
    for entry in obj:
        if not isinstance(entry, list) or len(entry) < 3:
            continue
        pname = str(entry[0])
        files = {}
        for item in entry[2] or []:
            if not isinstance(item, (list, tuple)) or len(item) < 2:
                continue
            fname = str(item[0])
            try:
                text = zlib.decompress(_raw(item[1])).decode("utf-8", "replace")
            except Exception:                            # noqa: BLE001
                continue
            files[fname] = text
            safe = re.sub(r"[\\/:*?\"<>|]+", "_", pname)
            fn = re.sub(r"[\\/:*?\"<>|]+", "_", fname)
            try:
                with open(os.path.join(dump_dir, safe + "__" + fn),
                          "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
                n += 1
            except OSError:
                pass
        out[pname] = files
    if emit:
        emit("  插件 %d 个，脚本 %d 份 → %s" % (len(out), n, dump_dir))
    return out


def _find_text(plugins, *needles):
    hits = []
    for pname, files in plugins.items():
        for fname, text in files.items():
            if all(n in text for n in needles):
                hits.append((pname, fname, text))
    return hits


# ------------------------------------------------------------------ Ruby 字面量
_STR = r'"(?:[^"\\]|\\.)*"'


def _to_py(tok):
    tok = tok.strip()
    if tok.startswith('"') and tok.endswith('"'):
        s = tok[1:-1]
        return s.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
    if tok in ("true", "false"):
        return tok == "true"
    if tok in ("nil", "null"):
        return None
    try:
        return int(tok)
    except ValueError:
        pass
    try:
        return float(tok)
    except ValueError:
        pass
    return tok


def parse_quests(plugins, emit=None):
    """从 Modern Quest System 的 Quest_Data.rb 里抠出全部任务定义。"""
    quests = {}
    target = None
    for pname, files in plugins.items():
        for fname, text in files.items():
            if "Quest" in fname and "Data" in fname and "Quest" in text:
                target = text
                break
        if target:
            break
    if not target:
        for pname, fname, text in _find_text(plugins, "QuestDescription"):
            target = text
            break
    if not target:
        return []

    blocks = re.finditer(r"^\s*Quest(\d+)\s*=\s*\{", target, re.M)
    spans = []
    for m in blocks:
        start = m.end()
        end = target.find("\n  }", start)
        if end < 0:
            end = target.find("\n}", start)
        if end < 0:
            end = len(target)
        spans.append((int(m.group(1)), start, end))

    for qid, start, end in spans:
        body = target[start:end]
        fields = {}
        for fm in re.finditer(r":(\w+)\s*=>\s*(%s|-?\d+(?:\.\d+)?|true|false|nil)"
                              % _STR, body):
            fields[fm.group(1)] = _to_py(fm.group(2))
        name = str(fields.get("Name") or "").strip()
        if not name:
            continue
        stages = []
        i = 1
        while True:
            key = "Stage%d" % i
            if key not in fields:
                break
            stages.append({
                "n": i,
                "text": str(fields.get(key) or ""),
                "place": str(fields.get("Location%d" % i) or ""),
                "label": str(fields.get("StageLabel%d" % i) or i),
            })
            i += 1
        quests[str(fields.get("ID") or qid)] = {
            "num": qid,
            "id": str(fields.get("ID") or qid),
            "name": name,
            "giver": str(fields.get("QuestGiver") or ""),
            "desc": str(fields.get("QuestDescription") or ""),
            "reward": str(fields.get("RewardString") or ""),
            "stages": stages,
        }
    out = [q for _, q in sorted(quests.items(), key=lambda kv: kv[1]["num"])]
    if emit:
        emit("  任务定义 %d 条" % len(out))
    return out


def parse_level_caps(plugins):
    """Level Caps Ex 的徽章等级上限表。"""
    for pname, fname, text in _find_text(plugins, "BADGE_LEVEL_CAPS"):
        m = re.search(r"BADGE_LEVEL_CAPS\s*=\s*\{(.*?)\}", text, re.S)
        if not m:
            continue
        caps = []
        for row in m.group(1).split("\n"):
            mm = re.match(r"\s*(\d+)\s*=>\s*(\d+)", row)
            if mm:
                caps.append({"badges": int(mm.group(1)),
                             "cap": int(mm.group(2))})
        if caps:
            return caps
    return []


def _tr(game, text):
    if not text:
        return text
    return game.translate(str(text)) or str(text)


def collect(game, emit=None):
    plugins = extract_plugins(game, emit=emit)
    quests = parse_quests(plugins, emit=emit)
    for q in quests:
        q["name"] = _tr(game, q["name"])
        q["giver"] = _tr(game, q["giver"])
        q["desc"] = _tr(game, q["desc"])
        q["reward"] = _tr(game, q["reward"])
        for st in q["stages"]:
            st["text"] = _tr(game, st["text"])
            st["place"] = "" if str(st["place"]) in ("nil", "None") else _tr(game, st["place"])
    caps = parse_level_caps(plugins)
    write_json(data_path(game, "quests"),
               {"quests": quests, "count": len(quests)})
    write_json(data_path(game, "level_caps"), {"caps": caps})
    if emit and caps:
        emit("  等级上限 %d 档" % len(caps))
    return {"plugins": plugins, "quests": quests, "level_caps": caps}
