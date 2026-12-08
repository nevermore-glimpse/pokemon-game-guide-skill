# -*- coding: utf-8 -*-
"""数据总表：把 Data 下的 .dat 全部读进内存，并提供中英对照与译名解析。"""
import fnmatch
import os

from common import (as_int, data_dir, get, hget, hpairs, ivars, load_dat,
                    pbs_dir, sym, syms, try_load)


# ------------------------------------------------------------------ 枚举译名
GROWTH_ZH = {
    "Fast": "快", "Medium": "中等", "Slow": "慢",
    "Parabolic": "中等偏慢", "Erratic": "不稳定", "Fluctuating": "波动",
}
GENDER_ZH = {
    "Genderless": "无性别", "Female": "仅雌性", "Male": "仅雄性",
    "FemaleOneEighth": "雄性 7 : 雌性 1",
    "Female25Percent": "雄性 3 : 雌性 1",
    "Female50Percent": "雄性 1 : 雌性 1",
    "Female75Percent": "雄性 1 : 雌性 3",
    "FemaleSevenEighths": "雄性 1 : 雌性 7",
}
EGG_GROUP_ZH = {
    "Monster": "怪兽", "Water1": "水中1", "Water2": "水中2", "Water3": "水中3",
    "Bug": "虫", "Flying": "飞行", "Field": "陆上", "Fairy": "妖精",
    "Grass": "植物", "Humanlike": "人形", "Mineral": "矿物",
    "Amorphous": "不定形", "Ditto": "百变怪", "Dragon": "龙",
    "Undiscovered": "未发现",
}
STAT_ZH = {
    "HP": "HP", "ATTACK": "攻击", "DEFENSE": "防御", "SPECIAL_ATTACK": "特攻",
    "SPECIAL_DEFENSE": "特防", "SPEED": "速度",
}
# 种族值在游戏数据里的顺序是 HP, Atk, Def, Spe, SpA, SpD
STAT_ORDER_GAME = ["HP", "ATTACK", "DEFENSE", "SPEED",
                   "SPECIAL_ATTACK", "SPECIAL_DEFENSE"]
STAT_ORDER_BOOK = ["HP", "ATTACK", "DEFENSE", "SPECIAL_ATTACK",
                   "SPECIAL_DEFENSE", "SPEED"]

EVO_ZH = {
    "Level": "等级达到 {v}",
    "LevelDay": "白天升级（{v}）",
    "LevelNight": "夜晚升级（{v}）",
    "LevelMorning": "清晨升级（{v}）",
    "LevelAfternoon": "白天升级（{v}）",
    "LevelEvening": "傍晚升级（{v}）",
    "LevelNoWeather": "无天气时升级（{v}）",
    "LevelSun": "晴天时升级（{v}）",
    "LevelRain": "下雨时升级（{v}）",
    "LevelSnow": "下雪时升级（{v}）",
    "LevelSandstorm": "沙暴时升级（{v}）",
    "LevelFog": "起雾时升级（{v}）",
    "LevelDarkInParty": "队伍中有恶属性时升级（{v}）",
    "LevelDark": "夜晚升级（{v}）",
    "LevelUpsideDown": "倒置主机升级（{v}）",
    "LevelMale": "雄性升级（{v}）",
    "LevelFemale": "雌性升级（{v}）",
    "AttackGreater": "攻击 > 防御时升级（{v}）",
    "AtkDefEqual": "攻击 = 防御时升级（{v}）",
    "DefenseGreater": "防御 > 攻击时升级（{v}）",
    "Item": "使用 {v}",
    "ItemMale": "雄性使用 {v}",
    "ItemFemale": "雌性使用 {v}",
    "ItemDay": "白天使用 {v}",
    "ItemNight": "夜晚使用 {v}",
    "Trade": "通信交换",
    "TradeItem": "携带 {v} 通信交换",
    "TradeSpecies": "与 {v} 交换",
    "Happiness": "亲密度提升后升级",
    "HappinessDay": "白天亲密度提升后升级",
    "HappinessNight": "夜晚亲密度提升后升级",
    "HappinessMove": "学会 {v} 后亲密度提升升级",
    "HappinessMoveType": "学会 {v} 属性招式后亲密度提升升级",
    "HasMove": "学会 {v} 后升级",
    "HasInParty": "队伍中有 {v} 时升级",
    "HasType": "队伍中有 {v} 属性时升级",
    "Location": "在 {v} 升级",
    "Beauty": "美丽度达到 {v}",
    "Silcoon": "随机（刺尾虫）",
    "Cascoon": "随机（刺尾虫）",
    "Ninjask": "甲壳茧升级",
    "Shedinja": "队伍有空位且持有精灵球时升级",
    "Pikachu": "皮卡丘升级",
    "RemoraidInParty": "队伍中有铁炮鱼时升级",
    "Wurmple": "随机（刺尾虫）",
    "Mamoswine": "学会原始之力后升级",
    "Electivire": "电气增幅器附近升级",
    "Magmortar": "熔岩增幅器附近升级",
    "Glaceon": "冰之岩石附近升级",
    "Leafeon": "苔藓岩石附近升级",
    "Magnetic": "磁场区域升级",
    "MossRock": "苔藓岩石附近升级",
    "IceRock": "冰之岩石附近升级",
}
ENCOUNTER_ZH = {
    "Land": "草丛 / 洞穴地面",
    "LandDay": "草丛（白天）",
    "LandNight": "草丛（夜晚）",
    "LandMorning": "草丛（清晨）",
    "LandAfternoon": "草丛（白天）",
    "LandEvening": "草丛（傍晚）",
    "Cave": "洞穴",
    "CaveDay": "洞穴（白天）",
    "CaveNight": "洞穴（夜晚）",
    "Water": "冲浪",
    "WaterDay": "冲浪（白天）",
    "WaterNight": "冲浪（夜晚）",
    "OldRod": "旧钓竿",
    "GoodRod": "好钓竿",
    "SuperRod": "厉害钓竿",
    "RockSmash": "碎岩",
    "Headbutt": "头锤（树）",
    "HeadbuttLow": "头锤（低树）",
    "HeadbuttHigh": "头锤（高树）",
    "PokeRadar": "宝可梦雷达",
    "BugContest": "捕虫大赛",
    "RockSmash": "碎岩",
    "Dive": "潜水",
    "Gift": "赠送",
    "GiftEgg": "赠蛋",
    "Static": "定点",
    "Special": "特殊",
    "Roaming": "游走",
}
POCKET_ZH = {
    "Items": "道具", "Medicine": "药品", "Pokeballs": "精灵球",
    "TMs": "招式学习器", "Berries": "树果", "Mail": "邮件",
    "BattleItems": "战斗道具", "KeyItems": "重要物品",
}


def _clean_map(name, game):
    name = game.translate(name) or name
    name = name.replace("\\PN", "玩家").replace("\\pn", "玩家")
    name = name.replace("\\", "").strip()
    return name or "无名地图"


def _enum(table, key, fmt=None):
    k = sym(key)
    if k is None:
        return ""
    text = table.get(k, k)
    return text


# ------------------------------------------------------------------ 中英对照
INTL_CANDIDATES = [
    "intl.dat", "Intl.dat", "chinese.dat", "Chinese.dat",
    "messages_chinese_core.dat", "messages_chinese_game.dat",
    "messages_chinese.dat", "zh_cn.dat", "Chinese_simplified.dat",
]


def _ordered_hash_items(obj):
    """v16–v18 的 Chinese.dat 用 RMXP 的 OrderedHash：负载是 [键数组, 值数组]。"""
    base = getattr(obj, "base", None)
    payload = getattr(base, "payload", None)
    if payload is None:
        return None
    import rmarshal as _rm
    raw = (payload.encode("utf-8", "surrogateescape")
           if isinstance(payload, str) else bytes(payload))
    try:
        parsed = _rm.loads_all(raw)[0]
    except Exception:                                    # noqa: BLE001
        return None
    if isinstance(parsed, (list, tuple)) and len(parsed) == 2 \
            and isinstance(parsed[0], (list, tuple)):
        keys, vals = parsed
        return list(zip(keys, vals))
    if isinstance(parsed, (list, tuple)):
        return [(parsed[i], parsed[i + 1])
                for i in range(0, len(parsed) - 1, 2)]
    return None


def _collect_pairs(obj, out, depth=0):
    """递归挖出所有 字符串→字符串（且两串不同）的对照。"""
    if depth > 8 or obj is None:
        return
    if hasattr(obj, "base") and getattr(getattr(obj, "base", None),
                                        "payload", None) is not None:
        pairs = _ordered_hash_items(obj)
        if pairs is not None:
            for k, v in pairs:
                if isinstance(k, str) and isinstance(v, str) and k != v:
                    out.setdefault(str(k), str(v))
            return
    if isinstance(obj, dict) or hasattr(obj, "pairs"):
        for k, v in hpairs(obj):
            if isinstance(k, str) and isinstance(v, str):
                k2, v2 = str(k), str(v)
                if k2 and v2 and k2 != v2:
                    out.setdefault(k2, v2)
            else:
                _collect_pairs(v, out, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_pairs(v, out, depth + 1)
    elif hasattr(obj, "ivars"):
        for v in ivars(obj).values():
            _collect_pairs(v, out, depth + 1)


def build_intl(game, emit=None):
    """把 intl.dat / chinese.dat / messages_chinese_*.dat 合成一张对照表。"""
    d = data_dir(game)
    files = []
    for name in INTL_CANDIDATES:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            files.append(p)
    for name in sorted(os.listdir(d)):
        low = name.lower()
        if not low.endswith(".dat"):
            continue
        if "chinese" not in low and "intl" not in low and "zh" not in low:
            continue
        p = os.path.join(d, name)
        if p not in files:
            files.append(p)

    table = {}
    for p in files:
        obj = try_load(p)
        if obj is None:
            if emit:
                emit("  ⚠ 读不出 %s（可能不是 Marshal 格式）" % os.path.basename(p))
            continue
        before = len(table)
        _collect_pairs(obj, table)
        if emit:
            emit("  %-34s +%d 条" % (os.path.basename(p), len(table) - before))
    return table, [os.path.basename(p) for p in files]


# ------------------------------------------------------------------ 游戏数据
class Game(object):
    def __init__(self, root):
        self.root = root
        self.d = data_dir(root)
        self.pbs = pbs_dir(root)
        self.intl = {}
        self.intl_files = []
        self._load()

    # -- 载入 -----------------------------------------------------------
    def _file(self, name):
        return os.path.join(self.d, name)

    def _load(self):
        self.system = try_load(self._file("System.rxdata")) or {}
        self.map_infos = try_load(self._file("MapInfos.rxdata"))
        self.species_raw = try_load(self._file("species.dat")) or {}
        self.metrics = try_load(self._file("species_metrics.dat")) or {}
        self.items_raw = try_load(self._file("items.dat")) or {}
        self.moves_raw = try_load(self._file("moves.dat")) or {}
        self.abilities_raw = try_load(self._file("abilities.dat")) or {}
        self.types_raw = try_load(self._file("types.dat")) or {}
        self.trainers_raw = try_load(self._file("trainers.dat")) or {}
        self.trainer_types_raw = try_load(self._file("trainer_types.dat")) or {}
        self.map_metadata = try_load(self._file("map_metadata.dat")) or {}
        self.encounters_raw = try_load(self._file("encounters.dat")) or {}
        self.connections_raw = try_load(self._file("map_connections.dat")) or []
        self.town_map = try_load(self._file("town_map.dat")) or {}
        self.common_events = try_load(self._file("CommonEvents.rxdata")) or []
        self.phone = try_load(self._file("phone.dat")) or {}
        self.metadata = try_load(self._file("metadata.dat")) or {}
        self.pbs_fallback = []
        self._apply_pbs_fallback()

    def _apply_pbs_fallback(self):
        """v19 及更早没有 species.dat / map_metadata.dat 时，从 PBS 读。"""
        import pbssrc
        if not os.path.isdir(self.pbs):
            return
        if not hpairs(self.species_raw):
            fb = pbssrc.species_map(self)
            if fb:
                self.species_raw = fb
                self.pbs_fallback.append("species")
        if not hpairs(self.map_metadata):
            fb = pbssrc.map_names(self)
            if fb:
                self.pbs_map_names = fb
                self.pbs_fallback.append("map_names")
        if not hpairs(self.encounters_raw):
            fb = pbssrc.encounters(self)
            if fb:
                self.encounters_raw = fb
                self.pbs_fallback.append("encounters")
        if not hpairs(self.trainers_raw):
            fb = pbssrc.trainers(self)
            if fb:
                self.trainers_raw = fb
                self.pbs_fallback.append("trainers")

    # -- 索引 -----------------------------------------------------------
    def _index(self):
        if getattr(self, "_idx", None):
            return self._idx
        self._idx = {
            "species": {sym(k): v for k, v in hpairs(self.species_raw)},
            "items": {sym(k): v for k, v in hpairs(self.items_raw)},
            "moves": {sym(k): v for k, v in hpairs(self.moves_raw)},
            "abilities": {sym(k): v for k, v in hpairs(self.abilities_raw)},
            "types": {sym(k): v for k, v in hpairs(self.types_raw)},
            "trainers": {},
            "trainer_types": {sym(k): v for k, v in hpairs(self.trainer_types_raw)},
            "maps": {},
        }
        for k, v in hpairs(self.trainers_raw):
            if isinstance(k, (list, tuple)) and len(k) >= 2:
                key = (sym(k[0]), str(k[1]), as_int(k[2]) if len(k) > 2 else 0)
            else:
                key = (sym(k), "", 0)
            self._idx["trainers"][key] = v
        for k, v in hpairs(self.map_metadata):
            self._idx["maps"][as_int(k)] = v
        return self._idx

    def S(self, sid):
        return self._index()["species"].get(sym(sid))

    def item(self, iid):
        return self._index()["items"].get(sym(iid))

    def move(self, mid):
        return self._index()["moves"].get(sym(mid))

    def ability(self, aid):
        return self._index()["abilities"].get(sym(aid))

    def type(self, tid):
        return self._index()["types"].get(sym(tid))

    # -- 译名 -----------------------------------------------------------
    def species_name(self, sid):
        data = self.S(sid)
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        return sym(sid)

    def species_form_name(self, sid):
        data = self.S(sid)
        name = get(data, "@real_form_name") if data is not None else None
        return str(name) if name else ""

    def item_name(self, iid):
        data = self.item(iid)
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        raw = sym(iid)
        return self.intl.get(raw, raw)

    def item_desc(self, iid):
        data = self.item(iid)
        return str(get(data, "@real_description") or "") if data is not None else ""

    def move_name(self, mid):
        data = self.move(mid)
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        raw = sym(mid)
        return self.intl.get(raw, raw)

    def ability_name(self, aid):
        data = self.ability(aid)
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        raw = sym(aid)
        return self.intl.get(raw, raw)

    def type_name(self, tid):
        data = self.type(tid)
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        raw = sym(tid)
        return self.intl.get(raw, raw)

    def trainer_type_name(self, tid):
        data = self._index()["trainer_types"].get(sym(tid))
        if data is not None:
            name = get(data, "@real_name")
            if name:
                return str(name)
        return sym(tid) or ""

    def map_name(self, mid):
        mid = as_int(mid)
        direct = getattr(self, "pbs_map_names", {}).get(mid)
        if direct:
            return _clean_map(str(direct), self)
        meta = self._index()["maps"].get(mid)
        if meta is not None:
            name = get(meta, "@real_name")
            if name:
                return _clean_map(str(name), self)
        info = self.map_info(mid)
        if info is not None:
            name = get(info, "@name")
            if name:
                return _clean_map(str(name), self)
        return "地图 %03d" % mid

    def map_info(self, mid):
        mid = as_int(mid)
        for k, v in hpairs(self.map_infos):
            if as_int(k) == mid:
                return v
        return None

    def map_meta(self, mid):
        return self._index()["maps"].get(as_int(mid))

    # -- 事件文本翻译 ---------------------------------------------------
    def translate(self, raw):
        """事件原文（含控制码）→ 中文。命中不到返回 None。"""
        if not raw:
            return None
        raw = str(raw)
        hit = self.intl.get(raw)
        if hit:
            return hit
        t = raw.strip()
        if t != raw:
            hit = self.intl.get(t)
            if hit:
                return hit
        return None

    # -- 训练家 ---------------------------------------------------------
    def trainer(self, tid, name=None):
        idx = self._index()["trainers"]
        cands = [k for k in idx if k[0] == sym(tid)]
        if not cands:
            return None
        if name:
            for k in cands:
                if k[1] == str(name):
                    return idx[k]
        # 没有名字：优先版本 0
        cands.sort(key=lambda k: k[2])
        return idx[cands[0]]

    def trainer_team(self, tid, name=None):
        data = self.trainer(tid, name)
        if data is None:
            return []
        team = []
        for mon in get(data, "@pokemon") or []:
            sp = sym(hget(mon, ":species"))
            team.append({
                "species": sp,
                "name": self.species_name(sp),
                "level": as_int(hget(mon, ":level")),
                "moves": syms(hget(mon, ":moves")),
                "item": sym(hget(mon, ":item")),
                "ability": sym(hget(mon, ":ability")),
                "ability_index": as_int(hget(mon, ":ability_index")),
                "gender": sym(hget(mon, ":gender")),
                "iv": hget(mon, ":iv"),
                "shadow": bool(hget(mon, ":shadow")),
                "shiny": bool(hget(mon, ":shiny")),
                "form": as_int(hget(mon, ":form")),
                "_raw": mon,
            })
        for mon in team:
            mon["moves_zh"] = [self.move_name(m) for m in mon["moves"]]
            mon["item_zh"] = self.item_name(mon["item"]) if mon["item"] else ""
            mon["ability_zh"] = (self.ability_name(mon["ability"])
                                 if mon["ability"] else "")
        return team
