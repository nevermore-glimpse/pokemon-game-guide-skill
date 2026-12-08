# 数据结构与字段对照

## 一、数据从哪读

| 游戏文件 | 内容 | 本技能模块 |
|---|---|---|
| `Data/species.dat` | 宝可梦全字段（含形态） | `sources.Game` → `dexgen` |
| `Data/species_metrics.dat` | 精灵图坐标、性别差异 | `dexgen._sprite` |
| `Data/moves.dat` | 招式名 / 属性 / 威力 / 命中 / PP / 说明 | `dexgen.build_moves` |
| `Data/items.dat` | 道具名 / 口袋 / 价格 / 说明 | `dexgen.build_items` |
| `Data/abilities.dat` | 特性名 / 说明 | `Game.ability_name` |
| `Data/types.dat` | 属性名 / 克制关系 | `Game.type_name` |
| `Data/encounters.dat` | 野生遭遇（地图 × 版本 × 方式 × 概率） | `mapdata.build_encounters` |
| `Data/trainers.dat` | 训练家队伍（含招式/道具/个体值） | `Game.trainer_team` |
| `Data/map_metadata.dat` | 地图名、室外标记、遇敌 BGM | `Game.map_name` |
| `Data/map_connections.dat` | 地图连接（方向 + 偏移） | `storygen._exits` |
| `Data/MapXXX.rxdata` | 地图事件（页面 / 条件 / 指令） | `mapdata.parse_map` |
| `Data/MapInfos.rxdata` | 地图编号 → 名字 / 顺序 | `mapdata.load_map_infos` |
| `Data/System.rxdata` | 起始地图、初始队伍 | `storygen._start_map` |
| `Data/PluginScripts.rxdata` | 插件容器（zlib + Marshal） | `plugins.extract_plugins` |
| `Data/messages_chinese_*.dat` | 中文语言包（外文 → 中文） | `sources.build_intl` |
| `Data/intl.dat` / `chinese.dat` | 旧版汉化对照 | `sources.build_intl` |

**PBS 不是必需的。** 编译后的 `.dat` 才是游戏真正加载的数据；
PBS 可能被改过、过期、或根本不是这一版。只有在 `species.dat` 缺失
（v16–v18 的老结构）时才需要 PBS，见本文第五节。

## 二、`.dat` 的 Marshal 读法

`.dat` / `.rxdata` 都是 Ruby Marshal 序列化：

- 顶层通常是 `Hash` 或 `Array`；`Hash` 用 `rmarshal.RHash.pairs` 取，**不是** `dict`
- 对象是 `rmarshal.RObject`，字段在 `.ivars`，键名带 `@`（`@real_name`）
- 符号是 `RSymbol`，`str()` 得到 `:PIDGEY`，用 `common.sym()` 去冒号
- 字符串是 `rmarshal.RStr`（`str` 子类），二进制字节用
  `s.encode("utf-8", "surrogateescape")` 还原（解压插件容器要用）

## 三、JSON 字段

### `图鉴数据.json`

```
species[] →
  id            内部 ID（CHARIZARD_1 = 喷火龙形态 1）
  base          所属基础种（CHARIZARD）
  name          中文名
  form          形态序号
  form_name     形态名（超级喷火龙Ｘ）；基础形态为空
  display       显示名（有形态名用形态名）
  dex           图鉴编号
  types         中文属性数组
  stats         按图鉴习惯：HP / 攻击 / 防御 / 特攻 / 特防 / 速度
  stats_game_order  按游戏数据顺序：HP / 攻击 / 防御 / **速度** / 特攻 / 特防
  total         种族值合计
  gender        性别比例（中文）
  growth        升级曲线（中文）
  base_exp      基础经验值
  evs           [[「特攻」, 3]] 击败后努力值
  catch_rate    捕获率
  happiness     初始亲密度
  abilities / hidden_abilities
  moves[]       {lv, id, name}
  tutor[]       {id, name}
  egg_moves[]   {id, name}
  egg_groups    蛋组（中文）
  hatch_steps   孵化步数
  height/weight 米 / 千克（数据里是分米/百克，已换算）
  category      分类（「种子」）
  pokedex       图鉴说明（中文）
  evolutions[]  {to, to_name, method, param, how}  进化去向
  prevos[]      同上，进化来源
  mega[]        {stone, stone_id, form, form_name} 超进化
  line          「小火龙 → 火恐龙 → 喷火龙」
  sprite/icon   相对 攻略/ 的图片路径
```

### `野生遭遇.json`

```
maps[] →
  map / map_name / version
  step_chance   {Land: 21}  每步判定（百分比），不是遇敌概率
  methods[] → {id, zh, entries[] → {chance, species, name, min, max}}
```

同一 `methods[].entries` 内 `chance` 合计 100。

### `地图事件.json`

```
maps[] →
  id / name / width / height / outdoor
  events[] →
    id / name / x / y
    pages[] →
      index / trigger / trigger_zh
      cond      {switches:[12], variables:[[1,3]], self:"A"}
      graphic
      steps[] →
        {t:"text", zh, untranslated?}
        {t:"choice", options:[...], cancel}
        {t:"if", what:"switch|var|self|script", id, value, code}
        {t:"item", item, name, qty, via:"ground|npc|key"}
        {t:"gift", species, name, level}
        {t:"wild", species, name, level}
        {t:"trainer", type, name, type_zh, team[]}
        {t:"quest", action:"开启|完成|失败", id}
        {t:"transfer", map, x, y}
        {t:"switch"|"var"|"selfswitch"}
        {t:"mart"|"prize"|"tutor"|"trade"}
        {t:"script", code}
```

### `任务数据.json`

```
quests[] → {num, id, name, giver, desc, reward, stages[]→{n,text,place,label},
            events[]→{map,map_name,action,x,y}}
```

`reward` 是任务日志文字，**可能与事件实际发放不同**，以 `地图道具.json` 为准。

## 四、事件指令码

| 码 | 含义 | 本工具的处理 |
|---:|---|---|
| 101 / 401 | 显示文本 / 续行 | 拼接后查对照表，输出中文 |
| 102 / 402 / 404 | 显示选项 / 分支 / 结束 | `choice` |
| 103 | 输入数字 | `input` |
| 111 / 411 / 412 | 条件分支 / 否则 / 结束 | `if` |
| 121 / 122 / 123 | 开关 / 变量 / 独立开关 | `switch` / `var` / `selfswitch` |
| 201 | 场所移动 | `transfer` |
| 355 / 655 | 脚本 / 续行 | 解析 pb* 调用后出语义步骤 |
| 117 | 公共事件 | `common` |

脚本调用 → 语义：

| 调用 | 语义 |
|---|---|
| `pbItemBall(:X)` | 地上道具 |
| `pbReceiveItem(:X)` | NPC 赠送 |
| `pbGetKeyItem(:X)` | 重要物品 |
| `pbAddPokemon(:X, lv)` | 赠送宝可梦 |
| `WildBattle.start(:X, lv)` | 定点战斗 |
| `TrainerBattle.start(:TYPE, "名字")` | 训练家战（带队伍） |
| `activateQuest` / `completeQuest` / `failQuest` | 任务状态 |
| `pbPokemonMart([...])` | 商店 |
| `pbMoveTutorChoose(:X)` | 教学招式 |

不同世代写法的别名（`pbWildBattle`、`pbTrainerBattle`、
`Kernel.pbItemBall`）已在正则里兼容。

## 五、v16–v18 等老结构

老版本没有 `species.dat` / `encounters.dat` 这一套，数据在
`Data/pokemon.dat`、`trainers.dat`（数组结构）里，`MapXXX.rxdata` 的事件结构相同。

处理办法（按顺序试）：

1. 用汉化技能导出 PBS：`python "<汉化技能>/pkmn.py" --game "<游戏>" pbs`
2. PBS 目录里会得到 `pokemon.txt` / `pokemon_forms.txt` / `encounters.txt` /
   `map_metadata.txt` / `trainers.txt`，字段与新版基本一致
3. 本技能的 `doctor` 会显示 `Species ✘`，此时图鉴与遭遇章需要人工对照 PBS 写，
   地图事件、道具、定点战、任务仍可自动导出（它们只依赖 `MapXXX.rxdata`）

## 六、可以复用的现成模块

放在 `E:\pkmn_translator\`（母项目）与
`E:\pkmn_translator\skills\pokemon-game-localize\lib\` 里的实现，遇到本技能没覆盖的格式可以借用：

| 需求 | 模块 |
|---|---|
| Marshal 读写（含字节安全） | `lib/rmarshal.py`（本技能已内置） |
| `.dat` → `PBS/*.txt` 导出 | `pbs_edit.py`、`pbs_legacy.py`、`essentials_base.py` |
| 语言包抽取 / 编译 | `intl_text.py`、`script_intl.py` |
| 插件容器解包 / 重编译 | `plugin_tools.py` |
| 加密资源 `.rgssad` 解包 | `scripts/rgssad.py`（汉化技能） |
| 引擎版本指纹 | `lib/scripts/essentials_base/v*.json` |

调用方式：把对应目录加进 `sys.path` 再 import；这些模块只依赖
`rubymarshal` 与标准库，不会污染本技能。
