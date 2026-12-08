# -*- coding: utf-8 -*-
"""渲染：Markdown → 单页 HTML，外加自动生成的图鉴页与遭遇页。"""
import html
import io
import os
import re

from common import (PAGE_DEX, PAGE_ENC, PAGE_HOME, data_path, legacy_cleanup,
                    out_dir, out_data, read_json, slug)

CSS = """
:root{--fg:#1c1f23;--bg:#fdfcfa;--muted:#6b7280;--line:#e5e2dc;--accent:#8b3a2f;--soft:#f4f1ea;}
*{box-sizing:border-box}
body{margin:0;font:16px/1.75 -apple-system,"Segoe UI","Noto Sans SC","Microsoft YaHei",sans-serif;
color:var(--fg);background:var(--bg);}
#wrap{display:flex;min-height:100vh}
nav{width:230px;flex:0 0 230px;border-right:1px solid var(--line);padding:22px 16px;
position:sticky;top:0;height:100vh;overflow:auto;background:var(--soft)}
nav .brand{font-weight:700;font-size:17px;margin-bottom:4px;color:var(--accent)}
nav .sub{font-size:12px;color:var(--muted);margin-bottom:16px}
nav a{display:block;padding:5px 8px;border-radius:6px;color:var(--fg);text-decoration:none;font-size:14px}
nav a:hover{background:#e9e4d9}
nav a.on{background:var(--accent);color:#fff}
main{flex:1;min-width:0;padding:34px 46px 90px;max-width:980px}
h1{font-size:27px;margin:0 0 18px;padding-bottom:10px;border-bottom:2px solid var(--accent)}
h2{font-size:21px;margin:32px 0 12px;padding-left:9px;border-left:4px solid var(--accent)}
h3{font-size:17px;margin:22px 0 8px}
h4{font-size:15px;margin:16px 0 6px;color:#333}
p{margin:10px 0}
table{border-collapse:collapse;width:100%;margin:14px 0;font-size:14px;display:block;overflow:auto}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:var(--soft);font-weight:600;white-space:nowrap}
tr:nth-child(even) td{background:#fbfaf7}
code{background:#f1eee7;padding:1px 5px;border-radius:4px;font-size:13px;
font-family:ui-monospace,Consolas,monospace}
pre{background:#2b2b2b;color:#eee;padding:12px 14px;border-radius:8px;overflow:auto}
pre code{background:none;color:inherit}
blockquote{margin:12px 0;padding:8px 14px;border-left:3px solid var(--accent);
background:#f7f4ee;color:#444}
.index{display:flex;flex-wrap:wrap;gap:6px;max-height:260px;overflow:auto;
border:1px solid var(--line);border-radius:8px;padding:10px;margin:12px 0;
background:#fbfaf7}
.index a{font-size:13px;padding:2px 7px;border-radius:5px;text-decoration:none;
color:var(--fg);background:#fff;border:1px solid var(--line);white-space:nowrap}
.index a:hover{background:var(--accent);color:#fff;border-color:var(--accent)}
.entry{border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:18px 0;
background:#fff}
.entry h3{margin:0 0 10px;font-size:17px;border:none;padding:0}
.entry h3 .no{color:var(--muted);font-weight:400;margin-right:6px}
.tbadge{display:inline-block;color:#fff;border-radius:4px;padding:1px 8px;
font-size:12px;margin-left:6px;vertical-align:2px}
.grid{display:flex;gap:18px;flex-wrap:wrap}
.kb{border-collapse:collapse;font-size:13px;flex:1 1 340px;width:auto;margin:0}
.kb th{background:var(--soft);text-align:left;white-space:nowrap;padding:4px 9px;
font-weight:600;width:110px}
.kb td{padding:4px 9px;border:1px solid var(--line)}
.side{flex:1 1 260px}
.stats{border-collapse:collapse;font-size:13px;width:100%;margin:0}
.stats th{width:52px;text-align:right;padding:3px 8px;font-weight:600;
background:none;border:none;color:#444}
.stats td.num{width:44px;text-align:right;padding:3px 8px;border:none}
.stats td.bar{width:auto;padding:3px 0;border:none}
.stats td.bar span{display:block;height:9px;border-radius:5px}
.dexnote{margin:10px 0 0;font-size:13px;line-height:1.7}
.mv2{display:flex;gap:16px;flex-wrap:wrap}
.mv2 table{font-size:13px;margin:6px 0}
details{margin-top:10px}
tr:target td{background:#fff3d6 !important;box-shadow:inset 0 0 0 1px #e0b34a}
details{margin:10px 0;border:1px solid var(--line);border-radius:8px;padding:6px 12px;
background:#fbfaf7}
summary{cursor:pointer;font-size:14px;color:var(--accent);font-weight:600}
details[open] summary{margin-bottom:8px}
ul,ol{padding-left:24px;margin:8px 0}
li{margin:3px 0}
hr{border:none;border-top:1px dashed var(--line);margin:26px 0}
img{max-width:100%}
.badge{display:inline-block;padding:0 6px;border-radius:4px;background:var(--soft);
border:1px solid var(--line);font-size:12px;margin-right:4px}
.search{width:100%;padding:7px 10px;border:1px solid var(--line);border-radius:8px;
font-size:13px;margin-bottom:10px;background:#fff}
@media print{nav{display:none}main{max-width:none}}
"""

TYPE_COLORS = {
    "一般": "#a8a878", "格斗": "#c03028", "飞行": "#a890f0", "毒": "#a040a0",
    "地面": "#e0c068", "岩石": "#b8a038", "虫": "#a8b820", "幽灵": "#705898",
    "钢": "#b8b8d0", "火": "#f08030", "水": "#6890f0", "草": "#78c850",
    "电": "#f8d030", "超能力": "#f85888", "冰": "#98d8d8", "龙": "#7038f8",
    "恶": "#705848", "妖精": "#ee99ac", "???": "#68a090",
}


# ------------------------------------------------------------------ Markdown
def _inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               r'<img src="\2" alt="\1" loading="lazy">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t


def _table(lines):
    rows = [l.strip().strip("|") for l in lines]
    cells = [[c.strip() for c in r.split("|")] for r in rows]
    if len(cells) < 2:
        return ""
    head = cells[0]
    body = [r for r in cells[1:]
            if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
    out = ["<table><thead><tr>"]
    out += ["<th>%s</th>" % _inline(c) for c in head]
    out.append("</tr></thead><tbody>")
    for r in body:
        out.append("<tr>" + "".join("<td>%s</td>" % _inline(c) for c in r) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def md_to_html(md):
    lines = md.replace("\r\n", "\n").split("\n")
    out, i = [], 0
    list_stack = []

    def close_lists():
        while list_stack:
            out.append("</%s>" % list_stack.pop()[0])

    while i < len(lines):
        line = lines[i]
        if re.match(r"^</?details|^<summary", line.strip()):
            close_lists()
            out.append(line.strip())
            i += 1
            continue
        if re.match(r"^```", line):
            close_lists()
            i += 1
            buf = []
            while i < len(lines) and not re.match(r"^```", lines[i]):
                buf.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>"
                       % html.escape("\n".join(buf)))
            i += 1
            continue
        if not line.strip():
            close_lists()
            i += 1
            continue
        m = re.match(r"^(#{1,5})\s+(.*)$", line)
        if m:
            close_lists()
            lv = len(m.group(1))
            txt = m.group(2).strip()
            anchor = re.sub(r"[^\w\u4e00-\u9fff]+", "-", txt).strip("-")
            out.append('<h%d id="%s">%s</h%d>' % (lv, anchor, _inline(txt), lv))
            i += 1
            continue
        if re.match(r"^\s*([-*_]){3,}\s*$", line):
            close_lists()
            out.append("<hr>")
            i += 1
            continue
        if line.lstrip().startswith(">"):
            close_lists()
            buf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(lines[i].lstrip()[1:].strip())
                i += 1
            out.append("<blockquote>%s</blockquote>"
                       % md_to_html("\n".join(buf)))
            continue
        if "|" in line and i + 1 < len(lines) and re.match(
                r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            close_lists()
            buf = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                buf.append(lines[i])
                i += 1
            out.append(_table(buf))
            continue
        m = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", line)
        if m:
            indent = len(m.group(1))
            ordered = bool(re.match(r"\d+\.", m.group(2)))
            tag = "ol" if ordered else "ul"
            while list_stack and list_stack[-1][1] > indent:
                out.append("</%s>" % list_stack.pop()[0])
            if not list_stack or list_stack[-1][1] < indent:
                list_stack.append((tag, indent))
                out.append("<%s>" % tag)
            out.append("<li>%s</li>" % _inline(m.group(3)))
            i += 1
            continue
        close_lists()
        buf = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{1,5}\s|```|>|\s*[-*+]\s|\s*\d+\.\s)", lines[i]) \
                and not ("|" in lines[i] and i + 1 < len(lines)
                         and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1])):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % _inline(" ".join(buf)))
    close_lists()
    return "\n".join(out)


def toc_of(html_text):
    items = []
    for m in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h[23]>', html_text):
        items.append({"level": int(m.group(1)), "id": m.group(2),
                      "text": re.sub(r"<[^>]+>", "", m.group(3))})
    return items


# ------------------------------------------------------------------ 页面外壳
def page(title, body, nav_html, extra_head="", extra_css=""):
    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>%s%s</style>%s</head>
<body><div id="wrap">%s<main>%s</main></div></body></html>""" % (
        html.escape(title), CSS, extra_css, extra_head, nav_html, body)


def nav_for(entries, current):
    parts = ['<nav><div class="brand">攻略手册</div>']
    for e in entries:
        cls = ' class="on"' if e["file"] == current else ""
        parts.append('<a href="%s"%s>%s</a>' % (e["file"], cls, html.escape(e["title"])))
    parts.append("</nav>")
    return "".join(parts)


def _chapter_files(md_dir):
    if not os.path.isdir(md_dir):
        return []
    out = []
    for name in sorted(os.listdir(md_dir)):
        if name.lower().endswith(".md") and not name.startswith("_"):
            out.append(os.path.join(md_dir, name))
    return out


CHAPTER_TITLES = {
    "01": "主线剧情", "02": "支线剧情", "03": "谜题与迷宫",
    "04": "野生遭遇", "05": "宝可梦图鉴", "06": "地图道具",
    "07": "神兽捕捉", "08": "通关之后", "00": "总览",
}


def build_site(game, md_dir=None, emit=None):
    """把 md/ 下的章节编译成 HTML 站点，并生成图鉴页与遭遇页。"""
    def say(msg):
        if emit:
            emit(msg)

    root = out_dir(game)
    md_dir = md_dir or os.path.join(root, "md")
    files = _chapter_files(md_dir)

    entries = [{"file": PAGE_HOME, "title": "总览"}]
    pages = []
    for p in files:
        base = os.path.splitext(os.path.basename(p))[0]
        num = base.split("-")[0]
        title = CHAPTER_TITLES.get(num, base)
        entries.append({"file": base + ".html", "title": title})
        pages.append((p, base, title))

    has_dex = os.path.isfile(data_path(game, "dex"))
    has_enc = os.path.isfile(data_path(game, "encounters"))
    if has_dex:
        entries.append({"file": PAGE_DEX, "title": "图鉴速查"})
    if has_enc:
        entries.append({"file": PAGE_ENC, "title": "遭遇速查"})

    written = []
    index_items = []
    for path, base, title in pages:
        md = io.open(path, encoding="utf-8").read()
        body = md_to_html(md)
        head = '<meta name="chapter" content="%s">' % html.escape(title)
        out = page(title, body, nav_for(entries, base + ".html"), head)
        io.open(os.path.join(root, base + ".html"), "w", encoding="utf-8",
                newline="\n").write(out)
        written.append(base + ".html")
        toc = toc_of(body)
        index_items.append({"title": title, "file": base + ".html", "toc": toc})

    # 首页
    idx = ['<h1>%s 攻略</h1>' % html.escape(_game_title(game))]
    idx.append("<p>章节按顺序阅读；左侧菜单可跳到图鉴速查与遭遇速查。</p>")
    for item in index_items:
        idx.append('<h2><a href="%s">%s</a></h2>' % (item["file"], html.escape(item["title"])))
        if item["toc"]:
            idx.append("<ul>")
            for t in item["toc"][:14]:
                if t["level"] == 2:
                    idx.append('<li><a href="%s#%s">%s</a></li>'
                               % (item["file"], t["id"], html.escape(t["text"])))
            idx.append("</ul>")
    io.open(os.path.join(root, PAGE_HOME), "w", encoding="utf-8",
            newline="\n").write(page("总览", "\n".join(idx),
                                     nav_for(entries, PAGE_HOME)))
    written.append(PAGE_HOME)

    # 浏览器/本地服务器默认找 index.html，留一个中文总览的跳转壳
    io.open(os.path.join(root, "index.html"), "w", encoding="utf-8",
            newline="\n").write(
        """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0;url=%s">
<title>攻略</title></head>
<body><p>正在打开 <a href="%s">总览</a>…</p></body></html>"""
        % (PAGE_HOME, PAGE_HOME))

    if has_dex:
        write_dex_page(game, entries)
        written.append(PAGE_DEX)
        legacy_cleanup(game, "dex.html")
    if has_enc:
        write_encounter_page(game, entries)
        written.append(PAGE_ENC)
        legacy_cleanup(game, "encounters.html")

    if emit:
        say("  输出 %d 个页面 → %s" % (len(written), root))
    return written


def _game_title(game):
    title = ""
    ini = os.path.join(game.root, "Game.ini")
    if os.path.isfile(ini):
        try:
            for line in io.open(ini, encoding="utf-8", errors="replace"):
                if line.strip().lower().startswith("title="):
                    title = line.split("=", 1)[1].strip()
                    break
        except OSError:
            pass
    return title or os.path.basename(game.root)


# ------------------------------------------------------------------ 图鉴页
def _type_badges(types):
    return "".join(
        '<span class="tbadge" style="background:%s">%s</span>'
        % (TYPE_COLORS.get(t, "#888"), html.escape(t)) for t in types)


def _stat_rows(s):
    order = ["HP", "ATTACK", "DEFENSE", "SPECIAL_ATTACK",
             "SPECIAL_DEFENSE", "SPEED"]
    names = {"HP": "HP", "ATTACK": "攻击", "DEFENSE": "防御",
             "SPECIAL_ATTACK": "特攻", "SPECIAL_DEFENSE": "特防", "SPEED": "速度"}
    rows = []
    for k in order:
        v = s["stats"].get(k, 0)
        pct = min(100, v / 150.0 * 100)
        color = "#e05a4f" if v >= 100 else "#e0a24f" if v >= 70 else "#8aa86b"
        rows.append(
            '<tr><th>%s</th><td class="num">%d</td>'
            '<td class="bar"><span style="width:%.0f%%;background:%s"></span></td></tr>'
            % (names[k], v, pct, color))
    rows.append('<tr><th>合计</th><td class="num"><b>%d</b></td><td></td></tr>'
                % s["total"])
    return "".join(rows)


def _move_table(moves, label):
    if not moves:
        return ""
    rows = "".join("<tr><td>Lv%d</td><td>%s</td></tr>" % (m["lv"], html.escape(m["name"]))
                   for m in moves)
    half = (len(moves) + 1) // 2
    left = "".join("<tr><td>Lv%d</td><td>%s</td></tr>"
                   % (m["lv"], html.escape(m["name"])) for m in moves[:half])
    right = "".join("<tr><td>Lv%d</td><td>%s</td></tr>"
                    % (m["lv"], html.escape(m["name"])) for m in moves[half:])
    return ('<details><summary>%s（%d）</summary>'
            '<div class="mv2"><table><tbody>%s</tbody></table>'
            '<table><tbody>%s</tbody></table></div></details>'
            % (label, len(moves), left, right))


DEX_PER_PAGE = 600       # 单页条数；超过就拆分成多页


def _type_badges(types):
    return "".join(
        '<span class="tbadge" style="background:%s">%s</span>'
        % (TYPE_COLORS.get(t, "#888"), html.escape(t)) for t in types)


def _stat_rows(s):
    order = ["HP", "ATTACK", "DEFENSE", "SPECIAL_ATTACK",
             "SPECIAL_DEFENSE", "SPEED"]
    names = {"HP": "HP", "ATTACK": "攻击", "DEFENSE": "防御",
             "SPECIAL_ATTACK": "特攻", "SPECIAL_DEFENSE": "特防", "SPEED": "速度"}
    rows = []
    for k in order:
        v = s["stats"].get(k, 0)
        pct = min(100, v / 150.0 * 100)
        color = "#e05a4f" if v >= 100 else "#e0a24f" if v >= 70 else "#8aa86b"
        rows.append(
            '<tr><th>%s</th><td class="num">%d</td>'
            '<td class="bar"><span style="width:%.0f%%;background:%s"></span></td></tr>'
            % (names[k], v, pct, color))
    rows.append('<tr><th>合计</th><td class="num"><b>%d</b></td><td></td></tr>'
                % s["total"])
    return "".join(rows)


def _move_table(items, label, level_key="lv"):
    if not items:
        return ""
    rows = [(m.get(level_key), m["name"]) for m in items]
    half = (len(rows) + 1) // 2
    def table(sub):
        return "<table><tbody>%s</tbody></table>" % "".join(
            "<tr><td>%s</td><td>%s</td></tr>"
            % (("Lv%s" % lv) if level_key == "lv" else "·", html.escape(name))
            for lv, name in sub)
    return ('<details><summary>%s（%d）</summary><div class="mv2">%s%s</div></details>'
            % (label, len(rows), table(rows[:half]), table(rows[half:])))


def _dex_card(s):
    anchor = "sp-" + s["id"]
    evo = s.get("line") or "—"
    evo_html = html.escape(evo)
    if s["evolutions"]:
        evo_html += "<br><small>%s</small>" % "；".join(
            "%s：%s" % (html.escape(e["to_name"]), html.escape(e["how"]))
            for e in s["evolutions"])
    if s["mega"]:
        evo_html += "<br><small>超进化：%s</small>" % "；".join(
            "%s ← %s" % (html.escape(m["form_name"]), html.escape(m["stone"]))
            for m in s["mega"])
    evs = "、".join("%s+%d" % (a, b) for a, b in s["evs"]) or "—"
    tutor = [{"name": m["name"]} for m in (s.get("tutor") or [])]
    eggs = [{"name": m["name"]} for m in (s.get("egg_moves") or [])]
    return """
<div class="entry" id="{anchor}" data-name="{key}">
  <h3><span class="no">{dex:03d}</span> {name} {types}</h3>
  <div class="grid">
    <table class="kb">
      <tr><th>分类</th><td>{cat}</td></tr>
      <tr><th>身高 / 体重</th><td>{h} m / {w} kg</td></tr>
      <tr><th>性别比例</th><td>{gender}</td></tr>
      <tr><th>特性</th><td>{ab}</td></tr>
      <tr><th>隐藏特性</th><td>{hab}</td></tr>
      <tr><th>捕获率 / 基础经验</th><td>{cr} / {exp}</td></tr>
      <tr><th>击败努力值</th><td>{evs}</td></tr>
      <tr><th>成长曲线</th><td>{growth}</td></tr>
      <tr><th>蛋组 / 孵化</th><td>{egg} / {hatch} 步</td></tr>
      <tr><th>进化</th><td>{evo}</td></tr>
    </table>
    <div class="side">
      <table class="stats"><tbody>{stats}</tbody></table>
      <blockquote class="dexnote">{note}</blockquote>
    </div>
  </div>
  {moves_html}{tutor_html}{egg_html}
</div>""".format(
        anchor=anchor,
        key=html.escape(s["id"] + " " + s["name"] + " " + " ".join(s["types"])),
        dex=s["dex"], name=html.escape(s["display"]),
        types=_type_badges(s["types"]),
        cat=html.escape(s.get("category") or "—"),
        h=s["height"], w=s["weight"], gender=html.escape(s["gender"]),
        ab=html.escape("、".join(s["abilities"])),
        hab=html.escape("、".join(s["hidden_abilities"]) or "—"),
        cr=s["catch_rate"], exp=s["base_exp"], evs=html.escape(evs),
        growth=html.escape(s["growth"]),
        egg=html.escape("、".join(s["egg_groups"])), hatch=s["hatch_steps"],
        evo=evo_html, stats=_stat_rows(s),
        note=html.escape(s.get("pokedex") or "—"),
        moves_html=_move_table(s["moves"], "升级技能"),
        tutor_html=_move_table(tutor, "教学技能", None) if tutor else "",
        egg_html=_move_table(eggs, "蛋技能", None) if eggs else "",
    )


DEX_JS = """<script>
var q=document.getElementById('q');
if(q){q.addEventListener('input',function(){var v=q.value.toLowerCase();
document.querySelectorAll('.entry').forEach(function(el){
var hit=el.dataset.name&&el.dataset.name.toLowerCase().indexOf(v)>=0;
el.style.display=(!v||hit)?'':'none';});});}
</script>"""


def write_dex_page(game, entries):
    data = read_json(data_path(game, "dex"), {"species": []})
    sp = data.get("species", [])
    total = len(sp)

    if total > DEX_PER_PAGE:
        chunks = [sp[i:i + DEX_PER_PAGE] for i in range(0, total, DEX_PER_PAGE)]
        files = []
        for n, chunk in enumerate(chunks, 1):
            fname = "图鉴速查-%d.html" % n
            files.append((fname, chunk))
            cards = "".join(_dex_card(s) for s in chunk)
            body = ['<h1>图鉴速查 %d/%d</h1>' % (n, len(chunks)),
                    '<p><a href="%s">← 返回名字索引</a></p>' % PAGE_DEX,
                    '<input class="search" id="q" placeholder="在本页搜索名字">',
                    cards]
            out = page("图鉴速查 %d" % n, "\n".join(body) + DEX_JS,
                       nav_for(entries, PAGE_DEX))
            io.open(os.path.join(out_dir(game), fname), "w", encoding="utf-8",
                    newline="\n").write(out)

        idx = ['<h1>图鉴速查</h1>',
               '<p>共 %d 条记录（含形态），分 %d 页。点名字跳到对应条目。'
               '</p>' % (total, len(chunks))]
        for n, (fname, chunk) in enumerate(files, 1):
            idx.append('<h3>第 %d 页（%03d–%03d）</h3>'
                       % (n, chunk[0]["dex"], chunk[-1]["dex"]))
            idx.append('<div class="index">%s</div>' % "".join(
                '<a href="%s#sp-%s">%03d %s</a>' % (fname, s["id"], s["dex"],
                                                    html.escape(s["display"]))
                for s in chunk))
        out = page("图鉴速查", "\n".join(idx), nav_for(entries, PAGE_DEX))
        io.open(os.path.join(out_dir(game), PAGE_DEX), "w", encoding="utf-8",
                newline="\n").write(out)
        return

    cards = "".join(_dex_card(s) for s in sp)
    idx = "".join('<a href="#sp-%s">%03d %s</a>'
                  % (s["id"], s["dex"], html.escape(s["display"])) for s in sp)
    body = ['<h1>图鉴速查</h1>',
            "<p>共 %d 条记录（含形态）。点名字跳到对应条目；种族值顺序 "
            "HP / 攻击 / 防御 / 特攻 / 特防 / 速度。</p>" % total,
            '<input class="search" id="q" placeholder="搜索：名字 / 编号 / 属性">',
            '<div class="index">%s</div>' % idx,
            cards]
    out = page("图鉴速查", "\n".join(body) + DEX_JS, nav_for(entries, PAGE_DEX))
    io.open(os.path.join(out_dir(game), PAGE_DEX), "w", encoding="utf-8",
            newline="\n").write(out)


# ------------------------------------------------------------------ 遭遇页
def write_encounter_page(game, entries):
    data = read_json(data_path(game, "encounters"), {"maps": []})
    maps = [m for m in data.get("maps", []) if m["methods"]]
    idx = "".join(
        '<a href="#map-%03d-%d">%s%s</a>'
        % (m["map"], m.get("version") or 0, html.escape(m["map_name"]),
           ("（遭遇版本 %d）" % m["version"]) if m.get("version") else "")
        for m in maps)
    blocks = ["<h1>野生遭遇速查</h1>",
              "<p>先点地点，跳到该地图的遭遇表。概率为同一种遭遇方式内的百分比，"
              "同一方式合计 100%。</p>",
              '<div class="index">%s</div>' % idx]
    for m in maps:
        blocks.append('<h2 id="map-%03d-%d">%03d %s%s</h2>'
                      % (m["map"], m.get("version") or 0, m["map"],
                         html.escape(m["map_name"]),
                         ("（遭遇版本 %d）" % m["version"]) if m.get("version") else ""))
        chance = "、".join("%s %d%%" % (html.escape(str(k)), v)
                          for k, v in (m.get("step_chance") or {}).items())
        if chance:
            blocks.append("<p>遇敌步数判定：%s</p>" % chance)
        for method in m["methods"]:
            blocks.append("<h3>%s</h3>" % html.escape(method["zh"]))
            blocks.append("<table><thead><tr><th>概率</th><th>宝可梦</th>"
                          "<th>等级</th></tr></thead><tbody>")
            for e in method["entries"]:
                lv = (str(e["min"]) if e["min"] == e["max"]
                      else "%d-%d" % (e["min"], e["max"]))
                blocks.append("<tr><td>%d%%</td><td>%s</td><td>%s</td></tr>"
                              % (e["chance"], html.escape(e["name"]), lv))
            blocks.append("</tbody></table>")
    out = page("野生遭遇速查", "\n".join(blocks), nav_for(entries, PAGE_ENC))
    io.open(os.path.join(out_dir(game), PAGE_ENC), "w", encoding="utf-8",
            newline="\n").write(out)
