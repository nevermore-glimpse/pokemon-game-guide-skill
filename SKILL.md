---
name: pokemon-game-guide
display_name: 宝可梦同人游戏攻略｜主线·支线·谜题·遭遇·图鉴·道具·神兽·通关后
display_name_en: Pokémon Fan Game Walkthrough Builder
description: 从 Pokémon Essentials 同人游戏本体生成中文攻略：读 Data/*.dat（species/moves/items/encounters/trainers/map_metadata）与 Data/MapXXX.rxdata 事件，先用 intl.dat / chinese.dat / messages_chinese_*.dat 建立外文→中文对照，再产出主线、支线、谜题、野生遭遇、全图鉴（含形态与超进化）、地图道具、神兽定点、通关后共八类章节，输出 HTML 站点与 md 源文件。用户说「做攻略 / 写流程 / 图鉴资料 / 这游戏怎么走 / 神兽在哪 / 道馆队伍」时使用。硬性约束：情节、坐标、开关、概率、种族值一律取自本工具导出的数据，禁止凭印象编造。
description_zh: Essentials 同人游戏攻略流水线：数据导出（图鉴/遭遇/事件/任务）+ 中英对照 + 八章写作规范 + HTML 渲染；坐标、概率、种族值全部来自游戏数据。
agent_created: true
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
version: 1.0.0
---

# 宝可梦同人游戏攻略生成

工具负责**把游戏数据翻成事实**（图鉴、概率、坐标、事件脚本、任务表），
模型负责**把事实写成能照着走的攻略**。

分工不能反过来：模型凭印象写坐标和概率必然错，工具也写不出人能读的流程。

## 八类产出（用户要什么就给什么，缺数据就明说缺）

| # | 章节 | 数据来源 | 谁写 |
|---|---|---|---|
| 1 | 主线剧情：关键步骤、去向、前提条件 | `地图事件.json` + `story_order.json` + 训练家队伍 | 模型读摘要写 |
| 2 | 支线剧情：同上 + 触发/阶段/奖励 | `任务数据.json` + 事件摘要 | 模型读摘要写 |
| 3 | 谜题：答案、迷宫走法、解谜过程 | 事件里的条件分支 / 选项 / 输入 / 开关 | 模型读摘要写 |
| 4 | 地图野生遭遇：有哪些、概率多少 | `野生遭遇.json`（或 `遭遇速查.html`） | 工具出表，模型按区域编排 |
| 5 | 全图鉴（含形态、超进化） | `图鉴数据.json`（或 `图鉴速查.html`） | 工具出全量，模型写导读 |
| 6 | 地图道具：获取方式 + 前提条件 | `地图道具.json` | 工具出表，模型补条件说明 |
| 7 | 神兽捕捉：方式 + 前提条件 | `定点战斗.json` + 事件摘要 | 模型读摘要写 |
| 8 | 通关后流程 | 通关后事件 + 任务表 + 训练家 | 模型读摘要写 |

## 六条硬规矩

1. **中文名先建对照，再动笔。** 开跑就 `intl`，把 `intl.dat` / `chinese.dat` /
   `messages_chinese_core.dat` / `messages_chinese_game.dat` 合成一张
   「外文 → 中文」表；地图名、道具名、宝可梦名全部走 `Game.translate` /
   `species_name` / `item_name`。**没有对照表就动手，写出来的全是英文名。**
2. **坐标、等级、概率只能来自导出数据。** 摘要里没有的东西不许写。
   拿不准就在正文标「待确认」，不要猜。
3. **事件文本是原文时**（`untranslated` 字段非空）：说明这条没命中对照表。
   能译就自己译成中文写进攻略，**不能编造意思**；纯开发者调试文本直接跳过。
4. **一个数据源只说一种话。** 同一只宝可梦的名字全篇一致；同一地点用
   `MapInfos` / `map_metadata` 里的中文名，`town_map` 的别名在首次出现时用括号标一次。
5. **不写“可能”“大概”“据说”。** 攻略是说给人照着做的：要么给事实，要么标注未知。
6. **图片走相对路径。** 图鉴图统一在 `攻略/assets/宝可梦图/`，道具图在
   `攻略/assets/道具图/`，正文引用 `assets/宝可梦图/XXX.png`，不要外链。

## 环境

需要 Python 3.9+ 和一个依赖：

```bash
cd "<技能目录>"
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

所有命令的入口是技能目录下的 `pkmn_guide.py`。
当前工作区不是游戏根目录时，每条命令都加 `--game "<游戏目录>"`。
游戏根目录判据：里面有 `Data/`（通常还有 `Game.exe` / `Game.ini`）。

工作区临时文件放 `<工作区>/temp/`；已存在就用 `temp1`、`temp2`……
**不覆盖、不删除**别人的 `temp`。

## 输出布局

文件名一律中文，翻目录就能看懂。

```
<游戏>/
├── .pkmn_guide/                    状态（不污染游戏）
│   ├── intl.json                   外文→中文对照
│   ├── story_order.json            推进顺序（可手改）
│   ├── digest/                     每张地图的剧情摘要（写正文时读这个）
│   └── plugins/                    解压出的插件源码（查任务/系统时用）
└── 攻略/                           交付物
    ├── 总览.html                   首页 / 章节目录
    ├── 01-主线剧情.html            章节页（同名 .md 是源文件）
    ├── 02-支线剧情.html
    ├── 03-谜题与迷宫.html
    ├── 04-野生遭遇.html
    ├── 05-宝可梦图鉴.html
    ├── 06-地图道具.html
    ├── 07-神兽捕捉.html
    ├── 08-通关之后.html
    ├── 图鉴速查.html               图鉴名字索引（条目多时自动分页）
    ├── 图鉴速查-1.html …           每页 600 条的百科卡片
    ├── 遭遇速查.html               全量遭遇表（自动生成）
    ├── index.html                  跳转到总览的壳（本地服务器用）
    ├── md/                         章节源文件
    ├── data/                       事实数据 JSON
    │   ├── 图鉴数据.json  招式数据.json  道具数据.json
    │   ├── 地图事件.json  地图道具.json  野生遭遇.json
    │   ├── 定点战斗.json  赠送宝可梦.json 设施与商店.json
    │   └── 任务数据.json  训练家队伍.json 等级上限.json
    └── assets/
        └── 路线图/                 迷宫红线图（自动生成）
        ├── 宝可梦图/
        └── 道具图/
```

---

# 这个技能不绑定任何具体游戏

本技能是**通用**的 Essentials 同人游戏攻略工具，黑暗升起 / 光与暗只是测试样本。
改代码时守住这几条：

| 层面 | 规则 |
|---|---|
| 游戏名、地名、道具名、角色名 | **不许写进代码**。全部来自数据表 |
| 数据来源 | 按文件存在性探测：`species.dat` → 否则 `PBS/pokemon.txt`；`messages_chinese_*.dat` / `intl.dat` / `chinese.dat` → 否则原文 |
| 事件 API | 用正则族匹配（`:X` / `PBItems::X` / `"X"` 三种写法都吃）。遇到新插件写法，扩 `mapdata.py` 的正则，不要在正文里手改 |
| 语言 | 以游戏自带语言包为准；没有语言包就保留原文，正文标「原文：…」 |
| 章节结构 | 八章固定，但内容多少由数据决定；没有的内容写「本作没有」而不是编 |
| 地图渲染 | 图块集名、自动图块名、图像都从 `Tilesets.rxdata` 与 `Graphics/` 读，不写死 |

**已实测的引擎代际**：v21.1（黑暗升起重制、Hero Legacy、Dregs）、v16（Azabache，
无 `species.dat`，走 PBS 兜底）。新游戏先跑 `doctor`，对照输出判断走哪条路。

适配新游戏的检查顺序：

1. `doctor` 看 `Species / Moves / Items / Encounters / Trainers / PluginScripts` 哪些 ✘
2. `intl --sample "..."` 抽查译名；0 条说明没有语言包，正文要自己译
3. `maps` 看事件道具 / 定点战数量是否为 0 —— 是 0 就说明脚本 API 没匹配上，
   去 `mapdata.py` 加正则（`pbItemBall` / `PBItems::` / `WildBattle.start` / `passCheck` …）
4. `route --map N` 看能不能出图；出不了说明 `Tilesets.rxdata` 结构不同

# 流水线

## 第 0 步：体检

```bash
python pkmn_guide.py --game "<游戏>" doctor
```

看四件事：

- `Species / Moves / Items / Encounters / Trainers / PluginScripts` 有没有 ✘；
  缺 `PluginScripts.rxdata` 只影响任务表与插件配置，其它照常。
- `中文对照` 是不是 0 条。0 条说明这游戏没做汉化，**先告诉用户**：
  攻略会以原文名 + 你的译名出现，容易和用户看到的游戏界面不一致。
- 地图数与起始地图。
- PBS 有没有都不影响，数据一律从 `.dat` 读（编译产物才是准的）。

### 引擎代际

| 代际 | 判据 | 支持度 |
|---|---|---|
| v20 / v20.1 / v21 / v21.1 | 有 `species.dat` | 全量：图鉴、遭遇、任务、队伍、图片 |
| v19.x | 无 `species.dat`，有 `PBS/pokemon.txt`（`[SPECIES]` 段头） | 图鉴 / 遭遇 / 地图名走 PBS 兜底；训练家、任务可能缺 |
| v16–v18 | `PBS/pokemon.txt` 段头是编号、字段叫 `Type1` / `Rareness` | 图鉴数值与图片可用，**道具/招式/特性名可能保持原文** |

后两种在 `doctor` 里会显示 `Species ✘` 但之后仍能出图鉴——那是 PBS 兜底在工作。
正文里遇到没译名的道具/招式，自己译成中文并标一次「原文：XXX」。

## 第 1 步：建中英对照（不可跳过）

```bash
python pkmn_guide.py --game "<游戏>" intl --sample "Route 1" "Brock" "Potion"
```

产出 `.pkmn_guide/intl.json`。抽查没过就说明对照表抓错了源：
换 `--rebuild-intl` 重扫，或者告诉用户「这个汉化版用的是别的语言包」。

这一层决定后面所有名字对不对。**做攻略前必须先做这一步。**

## 第 2 步：图鉴

```bash
python pkmn_guide.py --game "<游戏>" dex
```

产出 `攻略/data/图鉴数据.json`（默认不复制图片；要图加 `--images`），字段包括：

图片、名字、形态名、属性、**种族值（HP / 攻击 / 防御 / 速度 / 特攻 / 特防）**、
合计、性别比例、升级曲线、基础经验值、击败努力值、捕获率、初始亲密度、
普通特性、隐藏特性、升级技能表（等级 + 招式）、教学技能、蛋技能、蛋组、
孵化步数、身高体重、图鉴说明、进化信息（含条件）、超进化（石头 + 形态）。

> 种族值在游戏数据里的原始顺序是 `HP, Atk, Def, Spe, SpA, SpD`，
> 工具已按这个顺序输出到 `stats_game_order`，`stats` 里是按图鉴习惯排的。

`图鉴速查.html` 由工具按**百科条目**生成：名字索引 → 每只一张卡片
（基本信息 / 种族值条形图 / 图鉴说明 / 升级·教学·蛋技能），不放图片。
条目超过 600 条时自动拆成 `图鉴速查-1.html`、`-2.html`…，索引页负责跨页跳转。
**不要把 1498 条图鉴抄进 md**——
正文只写导读（属性分布、通关队伍推荐、形态与超进化说明、本作特有改动）。

## 第 3 步：地图事件

```bash
python pkmn_guide.py --game "<游戏>" maps --only legend
```

耗时几秒，产出：

- `地图事件.json`：每张地图、每个事件、每一页的触发方式 / 出现条件 / 指令序列
- `地图道具.json`：道具（地上拾取 / NPC 赠送 / 重要物品）
- `赠送宝可梦.json`：赠送的宝可梦
- `定点战斗.json`：定点战斗（附种族值合计 + 是否传说）
- `设施与商店.json`：商店、教学招式、交换、兑换
- `野生遭遇.json`：野生遭遇（地图 → 方式 → 概率 / 等级区间）

## 第 4 步：任务表

```bash
python pkmn_guide.py --game "<游戏>" quests
```

从插件容器里读 Modern Quest System 的任务定义：
任务名、委托人、多阶段文本与地点、描述、奖励字符串，
并把「哪张地图的哪个事件开启/完成它」交叉索引进 `events` 字段。

没装任务插件的游戏，这个文件是空的——支线改从事件摘要里找。

## 第 5 步：剧情骨架 + 地图摘要

```bash
python pkmn_guide.py --game "<游戏>" story          # 生成顺序表 + 全部摘要
python pkmn_guide.py --game "<游戏>" story --list   # 只看顺序与分值
python pkmn_guide.py --game "<游戏>" story --map 5  # 只看某张图
```

- `story_order.json`：从起始地图沿传送/地图连接 BFS 出来的顺序，带分值
  （训练家战、首领战、任务开启、定点战都加权）。**这个顺序是建议值**，
  你读完摘要发现某张图是通关后才去的，直接改 json 里的 `step` 与顺序。
- `digest/MMM-地图名.md`：每张地图的可读剧本，含
  「出口 / 野生（按方式与版本）/ 事件名与坐标 / 每页触发条件 / 台词（中文）/
  获得道具 / 训练家战与队伍 / 定点战 / 传送 / 开关变量」。
- 台词的 `untranslated` 标记 = 对照表没命中，参考原文自己译。

**写正文时只读摘要，不读 地图事件.json**——JSON 有几万行，摘要才是给人看的。

## 第 6 步：写主线（`md/01-主线剧情.md`）

读 `story_order.json` 里分值高的地图摘要，按顺序写。规范见 `assets/prompts/main.md`，要点：

- 每章开头写清：**目标 / 前提 / 从哪进 / 打完去哪**。
- 步骤编号，一步一个动作：`1. 进入３号道路，向上走，在 (45,44) 撞隐形变隐龙`。
- 训练家战给队伍表（工具已经解析出队形、等级、道具、招式）。
- 有等级上限插件的游戏，在道馆前后标注当前上限（`等级上限.json`）。
- 岔路、隐藏道具、必拿道具顺手写进正文对应位置。

## 第 7 步：写支线与谜题（`md/02-支线剧情.md`、`md/03-谜题与迷宫.md`）

支线＝**主线以外的 NPC 任务**，不是「任务插件里的条目」。没装任务插件的游戏照样写：
从事件里倒推「谁给东西 / 要什么条件 / 在哪」。

草稿按成品攻略的格式出表：**任务 / 委托点 / 流程 / 条件 / 奖励** 五列。
工具给前四列的事实，「条件」（徽章数、秘传机、必须带的宝可梦或道具、前置任务、
能否重复）要你补。任务插件自带示例（事件里找不到开启点的条目）会自动列成一行说明。

谜题：`passCheck(...)` 的口令事件（**答案就是第一个参数**）、输入框、多开关机关。

迷宫：草稿会**把地图渲染成 PNG，并在一张图里给出**
标题（起点→终点、总步数）、图上步骤表（①②③ 与地图编号一一对应）、
红线路线、环境标注（红框传送门 / 黄点道具 / 灰叉石块）、
长路线额外给一张 2× 局部放大、底部图例。
你负责校对（机关门、单向通道、秘传机不认）并补语义（把 `EV143` 换成「洞口」）。
单张地图临时算路线用 `route --map N [--from x,y --to x,y]`。
规范见 `assets/prompts/puzzle.md`：**先给答案，再给步骤**。

## 第 8 步：写遭遇、道具、神兽、通关后

四章都可以先让工具铺好表格，再补说明——**表格交给工具，判断交给你**：

```bash
python pkmn_guide.py --game "<游戏>" draft
# 只补某几章：
python pkmn_guide.py --game "<游戏>" draft --only items legend
# 已有内容想覆盖：
python pkmn_guide.py --game "<游戏>" draft --force
```

`draft` 会写 `02-支线剧情.md`、`03-谜题与迷宫.md`、`04-野生遭遇.md`、
`05-宝可梦图鉴.md`、`06-地图道具.md`、`07-神兽捕捉.md`、`08-通关之后.md`
七份草稿：表格与候选一条不漏，说明部分留了待补提示。
**已存在的文件默认跳过**，不会覆盖你写好的正文。

- `md/04-野生遭遇.md`：按区域分组，每张图一张表（方式 / 宝可梦 / 等级 / 概率）。
  概率必须与 `野生遭遇.json` 一致，**不要四舍五入成一档**。
- `md/06-地图道具.md`：按地图分组，列坐标、道具、获取方式、前提条件
  （前提从事件的开关条件与对话推）。
- `md/07-神兽捕捉.md`：一只一行：名字 / 等级 / 地点（坐标）/ 前提 / 队伍建议 / 能否重复。
- `md/08-通关之后.md`：通关解锁内容、可重复刷的对手、二周目神兽刷新机制。
- `md/03-谜题与迷宫.md`：草稿给的是**候选索引**（事件 / 坐标 / 信号）+
  高信号事件的原文片段（`<details>` 折叠）。信号含义：
  `密码校验`（`passCheck`，答案就在脚本第一个参数里） / `数字输入` /
  `选项判定` / `变量校验` / `开关联动` / `秘传机` / `命名可疑`。
  你要做的是从索引里挑出真谜题、读片段写答案，**不要照抄整张索引表**。
- `md/08-通关之后.md`：草稿列名人堂事件原文、徽章判定事件、Lv75 以上训练家、
  通关后任务、推进顺序末尾的地图。片尾具体流程照 `pbHallOfFameEntry` 那段写。

写作通则见 `assets/prompts/style.md`，各章模板见 `assets/prompts/` 同名文件。

## 第 9 步：编译 HTML

```bash
python pkmn_guide.py --game "<游戏>" build
```

把 `攻略/md/*.md` 全部编译成带侧栏与目录的 HTML，并重新生成
`图鉴速查.html`、`遭遇速查.html`、`总览.html`。文件名前缀决定顺序
（`01-`、`02-`……），标题取 `CHAPTER_TITLES`，改标题就改文件名。

只交付 md 也可以：用户要 md 就别跑 build，或两者都给。

## 第 10 步：验收

```bash
python pkmn_guide.py --game "<游戏>" status
```

对照 `assets/prompts/qa.md` 逐条过：

- 八章是否齐（用户没要的章可以省，但要在总览里说明）
- 正文里出现的每个坐标，能否在摘要里找到对应事件
- 概率表的百分比之和是否为 100（每种遭遇方式各自求和）
- 图鉴条目数与 `图鉴数据.json` 的 `count` 是否一致
- 神兽表是否漏了 `定点战斗.json` 里 `legendary=true` 的条目
- HTML 打开后侧栏可跳转、图片能显示

---

# 数据字段速查

写正文前需要确认字段含义时读 `references/data-map.md`。最常用的几条：

| 字段 | 含义 |
|---|---|
| `stats_game_order` | 游戏内顺序：HP / 攻击 / 防御 / 速度 / 特攻 / 特防 |
| `evs` | 击败后获得的努力值，形如 `[["特攻", 3]]` |
| `mega` | 该形态的超进化：`stone` 石头名、`form_name` 形态名 |
| `prevos` / `evolutions` | 进化来源 / 进化去向，`how` 是中文条件 |
| `cond.switches` | 这一页事件要满足的开关 |
| `cond.variables` | 变量条件，`[变量号, 值]` |
| `steps[].t` | 步骤类型：text / choice / item / wild / trainer / quest / transfer … |
| `legendary` | 定点战是否传说（种族值 ≥570 或在内置名单里） |

# 常见坑
- **跳过 `intl` 直接写**：全篇英文宝可梦名，返工。
- **拿 `pokemon.txt` 当准**：PBS 可能被改过或过期，`.dat` 才是游戏真正加载的数据。
- **把 1498 条图鉴抄进 md**：又长又难维护。图鉴交给 `图鉴速查.html`，正文写导读。
- **概率按印象写**：遭遇表的概率是「同一方式内」的百分比，六条加起来正好 100。
- **把开发者调试地图当剧情**（事件名 `EV###` 且台词是英文说明文）：跳过。
- **训练家战漏队伍**：`训练家队伍.json` / 摘要里都带队伍，Boss 战必须给表。
- **通关后章节凭空写**：先看 `story_order.json` 末尾那些高等级训练家与
  名人堂相关事件，没有就写「本作未提供通关后内容」。
- **md 里写绝对路径**：图片一律 `assets/...` 相对路径，否则 HTML 打开是裂图。

# 命令速查

```bash
G="--game \"<游戏根目录>\""

python pkmn_guide.py doctor                 # 体检：数据 / 中文对照 / 规模
python pkmn_guide.py intl                   # 建外文→中文对照
python pkmn_guide.py intl --sample "Route 1" "Brock"   # 抽查
python pkmn_guide.py dex [--images]        # 全图鉴 JSON（默认不复制图片）
python pkmn_guide.py trainers               # 全训练家队伍 JSON
python pkmn_guide.py maps [--only legend]   # 事件 / 道具 / 定点 / 设施 / 遭遇
python pkmn_guide.py quests                 # 任务表 + 触发点索引
python pkmn_guide.py story                  # 顺序表 + 全部地图摘要
python pkmn_guide.py story --list           # 只看顺序与分值
python pkmn_guide.py story --map 5          # 只看某张地图
python pkmn_guide.py story --print --min-score 8   # 高分地图摘要全打出来
python pkmn_guide.py route --map 386 [--from 2,30 --to 40,3]  # 红线路图
python pkmn_guide.py draft [--only items legend] [--force]   # md 表格草稿
python pkmn_guide.py build [--md 目录]      # md → HTML 站点
python pkmn_guide.py all                    # intl + dex + maps + quests + story
python pkmn_guide.py status                 # 已经生成了什么
```

# 文件地图

| 路径 | 用途 |
|---|---|
| `pkmn_guide.py` | 启动器（检查 Python 与依赖） |
| `scripts/cli.py` | 子命令分发 |
| `scripts/common.py` | 路径、Marshal、JSON、文本清洗 |
| `scripts/sources.py` | 数据总表 + 中英对照 + 译名解析 |
| `scripts/dexgen.py` | 图鉴 / 招式 / 道具导出 |
| `scripts/mapdata.py` | 地图事件解析 + 道具/定点/任务/遭遇汇总 |
| `scripts/maprender.py` | 地图贴图渲染 + 红线路线标注 |
| `scripts/plugins.py` | 插件容器解压 + 任务表 + 等级上限 |
| `scripts/storygen.py` | 推进顺序 + 地图摘要 |
| `scripts/draftgen.py` | md 表格草稿 |
| `scripts/render.py` | Markdown → HTML + 图鉴页/遭遇页 |
| `lib/rmarshal.py` | Ruby Marshal 读写（字节安全） |
| `assets/prompts/` | 八类章节 + 总则 + 验收的写作规范 |
| `references/data-map.md` | 字段对照、事件指令码、老版本处理 |
