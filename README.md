# 宝可梦同人游戏攻略生成器

给 **Pokémon Essentials** 同人游戏批量产出中文攻略的 WorkBuddy / Claude 技能。

数据全部从游戏本体读（`Data/*.dat` + `Data/MapXXX.rxdata`），
先建立「外文 → 中文」对照表再动笔，所以攻略里的名字和游戏里看到的一致。

产出八类章节：主线、支线、谜题与迷宫、野生遭遇、全图鉴、地图道具、神兽定点、通关之后。

## 为什么不是一个脚本

攻略里有两类东西，混在一起做必然出错：

| | 来源 | 处理方式 |
|---|---|---|
| **事实**：坐标、等级、概率、种族值、队伍、任务阶段 | 游戏数据 | 代码抽取，零误差 |
| **判断**：这条路怎么走、谜题怎么解、哪只值得练 | 模型 | 照地图摘要写 |

工具把事实做成 JSON 与逐图摘要，模型按写作规范把事实写成能照着走的攻略。

## 安装

```bash
git clone https://github.com/nevermore-glimpse/pokemon-game-guide-skill.git
cd pokemon-game-guide-skill
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

只需要 **Python 3.9+**、`rubymarshal` 与 `pillow`（后者用于画迷宫路线图）。Windows 可双击 `install_env.bat`，
Linux / macOS 用 `bash install_env.sh`。

## 快速开始

```bash
# 1. 体检：数据文件在不在、中文对照有多少条
python pkmn_guide.py --game "<游戏根目录>" doctor

# 2. 一次跑完：对照表 + 图鉴 + 事件 + 任务 + 剧情摘要
python pkmn_guide.py --game "<游戏根目录>" all

# 3. 把数据铺成 md 草稿（表格一条不漏，说明留空给模型补）
python pkmn_guide.py --game "<游戏根目录>" draft

# 4. 按 assets/prompts/ 的规范补正文，然后编译成 HTML
python pkmn_guide.py --game "<游戏根目录>" build
```

游戏根目录的判据：里面有 `Data/`（通常还有 `Game.exe` / `Game.ini`）。

## 产物

```
<游戏>/
├── .pkmn_guide/                    中间状态（不污染游戏）
│   ├── intl.json                   外文→中文对照
│   ├── story_order.json            推进顺序（可手改）
│   ├── digest/                     每张地图的剧情摘要
│   └── plugins/                    解压出的插件源码
└── 攻略/
    ├── 总览.html                   首页
    ├── 01-主线剧情.html / .md
    ├── 02-支线剧情.html / .md      任务 / 委托点 / 流程 / 条件 / 奖励
    ├── 03-谜题与迷宫.html / .md    口令 + 迷宫红线路线图
    ├── 04-野生遭遇.html / .md
    ├── 05-宝可梦图鉴.html / .md
    ├── 06-地图道具.html / .md      坐标 + 具体获取方法
    ├── 07-神兽捕捉.html / .md
    ├── 08-通关之后.html / .md
    ├── 图鉴速查.html               名字索引（>600 条自动分页）
    ├── 遭遇速查.html               地点索引 → 该图遭遇表
    ├── assets/路线图/              地图贴图 + 红线走法（自动生成）
    ├── data/                       事实数据（图鉴数据.json 等）
    └── md/                         章节 md 源文件
```

## 数据从哪来

| 游戏文件 | 内容 |
|---|---|
| `Data/species.dat` / `species_metrics.dat` | 宝可梦全字段（含形态、超进化） |
| `Data/moves.dat` / `items.dat` / `abilities.dat` / `types.dat` | 招式、道具、特性、属性 |
| `Data/encounters.dat` | 野生遭遇（地图 × 版本 × 方式 × 概率） |
| `Data/trainers.dat` | 训练家队伍（招式、道具、个体值） |
| `Data/map_metadata.dat` / `map_connections.dat` | 地图名、地图连接 |
| `Data/MapXXX.rxdata` | 地图事件（页面 / 条件 / 指令） |
| `Data/Tilesets.rxdata` | 图块通行性（迷宫路线用） |
| `Data/PluginScripts.rxdata` | 插件容器（任务表、等级上限） |
| `Data/messages_chinese_*.dat` / `intl.dat` / `chinese.dat` | 中文对照 |

**PBS 不是必需的**：编译后的 `.dat` 才是游戏真正加载的数据。
只有 v19 及更早没有 `species.dat` 时才回退到 `PBS/*.txt`。

## 命令

```bash
python pkmn_guide.py doctor                 # 体检
python pkmn_guide.py intl                   # 建外文→中文对照
python pkmn_guide.py dex [--images]         # 全图鉴 JSON（默认不复制图片）
python pkmn_guide.py trainers               # 全训练家队伍
python pkmn_guide.py maps [--only legend]   # 事件 / 道具 / 定点 / 设施 / 遭遇
python pkmn_guide.py quests                 # 任务表 + 触发点
python pkmn_guide.py story [--list|--map N] # 推进顺序 + 逐图摘要
python pkmn_guide.py route --map N [--from x,y --to x,y]   # 地图红线路线图
python pkmn_guide.py draft [--only ...] [--force]   # md 草稿
python pkmn_guide.py build                  # md → HTML 站点
python pkmn_guide.py status                 # 看已经生成了什么
```

## 写作规范

`assets/prompts/` 里十份规范：总则、主线、支线、谜题、遭遇、图鉴、道具、神兽、通关后、验收。
每条都写死了「这个字段只能取自哪个数据源」，避免编造坐标与概率。

`SKILL.md` 是完整流水线与取舍说明，`references/data-map.md` 是字段对照表。

## 不绑定具体游戏

本技能是通用的 Essentials 工具，`宝可梦黑暗升起` / `光与暗` 只是测试样本。
游戏名、地名、道具名一律来自数据；数据来源按文件存在性探测；
事件 API 用正则族匹配（`:X` / `PBItems::X` / `"X"` 三种写法都吃）。
换新游戏先 `doctor`，再按 `SKILL.md` 里「适配新游戏的检查顺序」走。

## 能力与限制

**能做**

- v20 / v20.1 / v21 / v21.1 全量支持（图鉴、遭遇、任务、队伍、事件）
- v19 及更早：`PBS/*.txt` 兜底出图鉴与地图名
- 迷宫走法：解码 RGSS 图块通行性做四方向 BFS，再把地图渲染成 PNG ——
  一张图里给标题、步骤表（①②③ 与地图编号对应）、红线路线、
  环境标注（传送门 / 道具 / 石块）、2× 局部放大、图例
- 口令谜题：`passCheck("答案", ...)` 的答案直接从事件里取
- 插件容器解压：任务表、等级上限等配置

**不能做 / 需要人工**

- 迷宫自动路线不认机关门、单向通道、需要秘传机的图块 —— 要校对
- v16–v18 的 PBS 是 CSV 行格式，道具/招式名可能保持原文
- 地图标注截图不生成
- 事件里没有的设定一律不写，攻略里会标「本攻略未覆盖」

## 目录结构

```
pkmn_guide.py              启动器
scripts/cli.py             子命令
scripts/common.py          路径 / Marshal / JSON / 文本清洗
scripts/sources.py         数据总表 + 中英对照 + 译名
scripts/dexgen.py          图鉴 / 招式 / 道具
scripts/mapdata.py         地图事件 / 道具 / 定点 / 遭遇 / 通行性 BFS
scripts/plugins.py         插件容器 + 任务表 + 等级上限
scripts/storygen.py        推进顺序 + 逐图摘要
scripts/draftgen.py        md 草稿（八章）
scripts/render.py          Markdown → HTML + 图鉴/遭遇页
scripts/rmtable.py         RGSS Table 解码
lib/rmarshal.py            Ruby Marshal 读写
assets/prompts/            八类章节写作规范
references/data-map.md     字段对照、事件指令码
```

## License

MIT
