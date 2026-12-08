# -*- coding: utf-8 -*-
"""地图渲染 + 路线标注：把 MapXXX.rxdata 画成 PNG，再用红线与序号标出走法。

渲染思路与 RMXP 一致：按 z 层顺序贴图块；
自动图块（id < 384）取中心填充色，不还原边缘拼接——路线图只需要看得清地形。
"""
import os
import re

from common import as_int, data_dir, get, ivars, load_dat, out_dir, try_load
from mapdata import cn_num
import rmtable

TILE = 32
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def _font(size):
    from PIL import ImageFont
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _tileset(game, mid):
    """返回 (tileset_image, autotile_images, tileset_name)。"""
    from PIL import Image
    d = data_dir(game)
    arr = try_load(os.path.join(d, "Tilesets.rxdata"))
    m = load_dat(os.path.join(d, "Map%03d.rxdata" % as_int(mid)))
    ts_id = as_int(ivars(m).get("@tileset_id"))
    if not isinstance(arr, list) or not (0 < ts_id < len(arr)):
        return None, [], ""
    ts = arr[ts_id]
    name = str(ivars(ts).get("@tileset_name") or "")
    img = None
    p = os.path.join(game.root, "Graphics", "Tilesets", name + ".png")
    if os.path.isfile(p):
        img = Image.open(p).convert("RGBA")
    autos = []
    for an in (ivars(ts).get("@autotile_names") or []):
        an = str(an or "")
        ap = os.path.join(game.root, "Graphics", "Autotiles", an + ".png") if an else ""
        if ap and os.path.isfile(ap):
            autos.append(Image.open(ap).convert("RGBA"))
        else:
            autos.append(None)
    return img, autos, name


def _auto_color(atlas, x, y):
    """自动图块取中心 8x8 的平均色，做纯色填充。"""
    if atlas is None:
        return (0, 0, 0, 0)
    w, h = atlas.size
    cx, cy = w // 2, h // 2
    box = atlas.crop((cx - 4, cy - 4, cx + 4, cy + 4))
    px = list(box.getdata())
    if not px:
        return (0, 0, 0, 0)
    n = len(px)
    return (sum(p[0] for p in px) // n, sum(p[1] for p in px) // n,
            sum(p[2] for p in px) // n, 255)


def render_map(game, mid, tile=None):
    """把一张地图画成 PIL.Image；失败返回 None。"""
    from PIL import Image, ImageDraw
    d = data_dir(game)
    path = os.path.join(d, "Map%03d.rxdata" % as_int(mid))
    if not os.path.isfile(path):
        return None, None
    m = load_dat(path)
    table = rmtable.table(ivars(m).get("@data"))
    if table is None:
        return None, None
    w, h = table["xsize"], table["ysize"]
    if tile is None:
        # 目标：地图部分约 1100px 宽，HTML 里缩放后文字还看得清
        tile = max(12, min(32, 1100 // max(w, h)))
    scale = tile / float(TILE)

    tileset, autos, _ = _tileset(game, mid)
    if tileset is None and not autos:
        return None, None

    canvas = Image.new("RGBA", (w * tile, h * tile), (24, 24, 28, 255))
    for z in range(table["zsize"]):
        for y in range(h):
            for x in range(w):
                t = table["get"](x, y, z)
                if not t:
                    continue
                if t >= 384:
                    if tileset is None:
                        continue
                    idx = t - 384
                    sx, sy = (idx % 8) * TILE, (idx // 8) * TILE
                    if sy + TILE > tileset.size[1]:
                        continue
                    piece = tileset.crop((sx, sy, sx + TILE, sy + TILE))
                    if scale != 1:
                        piece = piece.resize((tile, tile), Image.NEAREST)
                    canvas.alpha_composite(piece, (x * tile, y * tile))
                else:
                    ai = t // 48
                    color = _auto_color(autos[ai] if ai < len(autos) else None, x, y)
                    ImageDraw.Draw(canvas).rectangle(
                        [x * tile, y * tile, x * tile + tile - 1, y * tile + tile - 1],
                        fill=color)
    return canvas, {"w": w, "h": h, "tile": tile}


MARK_STYLE = {
    "door":  ((214, 40, 40, 255), "门"),
    "item":  ((240, 190, 40, 255), "道具"),
    "block": ((120, 120, 130, 255), "障碍"),
    "battle": ((50, 110, 200, 255), "对战"),
}


def _route_points(path):
    """把逐格路径抽成拐点序列。"""
    if not path or len(path) < 2:
        return list(path or [])
    pts = [path[0]]
    for i in range(1, len(path) - 1):
        x0, y0 = path[i - 1]
        x1, y1 = path[i]
        x2, y2 = path[i + 1]
        if (x1 - x0, y1 - y0) != (x2 - x1, y2 - y1):
            pts.append(path[i])
    pts.append(path[-1])
    return pts


def _label(dr, xy, text, font, fill, bg=True):
    """默认白底；bg=False 时改用白描边，适合压在墙面上。"""
    x, y = xy
    if bg:
        try:
            w = dr.textlength(text, font=font)
            dr.rectangle([x - 3, y - 2, x + w + 3, y + font.size + 2],
                         fill=(255, 255, 255, 225))
        except AttributeError:
            pass
        dr.text((x, y), text, font=font, fill=fill)
    else:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    dr.text((x + dx, y + dy), text, font=font,
                            fill=(255, 255, 255, 235))
        dr.text((x, y), text, font=font, fill=fill)


def collect_markers(game, mid, data=None, items=None, limit=40):
    """地图上值得标出来的东西：传送门、道具、机关、对战 NPC。"""
    import mapdata
    data = data or mapdata.parse_map(game, mid)
    if data is None:
        return []
    out = []
    for ev in data["events"]:
        name = ev["name"]
        kind, label = None, ""
        for pg in ev["pages"]:
            for st in pg["steps"]:
                if st["t"] == "transfer" and st.get("map"):
                    kind = "door"
                    label = game.map_name(st["map"])[-5:]
                    break
                if st["t"] == "trainer":
                    kind, label = "battle", st.get("name") or name
                    break
                code = str(st.get("code") or "")
                if st["t"] == "script" and any(
                        k in code for k in ("Boulder", "pbPushThisBoulder",
                                            "pbStrength")):
                    kind, label = "block", "石块"
                    break
            if kind:
                break
        if kind:
            out.append({"x": ev["x"], "y": ev["y"], "kind": kind,
                        "label": (label or name)[:10]})
    for it in (items or []):
        if it.get("map") == data["id"]:
            out.append({"x": it["x"], "y": it["y"], "kind": "item",
                        "label": it.get("name", "")[:8]})
    seen, uniq = set(), []
    for mk in out:                       # 同一格只留一个标注
        key = (mk["x"], mk["y"], mk["kind"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(mk)
    return uniq[:limit]


def _near(path, pt, dist=3):
    return any(abs(pt[0] - p[0]) <= dist and abs(pt[1] - p[1]) <= dist for p in path)


def _paint(canvas, meta, path, segments, markers, fontset, offset,
           label_set=None):
    """在给定画布上画标注（主图与放大图共用）。"""
    from PIL import ImageDraw
    tile, (ox, oy) = meta["tile"], offset
    dr = ImageDraw.Draw(canvas)
    f_num, f_small, f_mark = fontset

    def px(p):
        return p[0] * tile + tile // 2 + ox, p[1] * tile + tile // 2 + oy

    for mk in (markers or []):
        x, y = px((mk["x"], mk["y"]))
        color = MARK_STYLE.get(mk["kind"], ((150, 150, 150, 255), ""))[0]
        s = max(7, tile // 3)
        if mk["kind"] == "door":
            dr.rectangle([x - s, y - s, x + s, y + s], outline=color, width=2)
        elif mk["kind"] == "block":
            dr.line([x - s, y - s, x + s, y + s], fill=color, width=3)
            dr.line([x - s, y + s, x + s, y - s], fill=color, width=3)
        else:
            rr = max(3, s // 2)
            dr.ellipse([x - rr, y - rr, x + rr, y + rr], fill=color)
        show_text = label_set is None or (mk["x"], mk["y"]) in label_set
        if mk["kind"] in ("door", "block") and mk["label"] and show_text:
            tw = dr.textlength(mk["label"], font=f_mark)
            _label(dr, (x - tw / 2, y - s - f_mark.size - 3), mk["label"],
                   f_mark, color, bg=False)

    if len(path) > 1:
        pts = [px(p) for p in path]
        dr.line(pts, fill=(255, 255, 255, 240), width=max(7, int(tile * 0.34)),
                joint="curve")
        dr.line(pts, fill=(214, 40, 40, 235), width=max(3, int(tile * 0.18)),
                joint="curve")

    r = max(9, int(tile * 0.46))
    for sg in segments:
        x, y = px(sg["end"])
        dr.ellipse([x - r, y - r, x + r, y + r], fill=(214, 40, 40, 255),
                   outline=(255, 255, 255, 255), width=2)
        glyph = cn_num(sg["i"]) if sg["i"] <= 20 else str(sg["i"])
        tw = dr.textlength(glyph, font=f_num)
        dr.text((x - tw / 2, y - f_num.size * 0.62), glyph, font=f_num,
                fill=(255, 255, 255, 255))

    if path:
        sx, sy = px(path[0])
        dr.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(24, 140, 60, 255),
                   outline=(255, 255, 255, 255), width=2)
        _label(dr, (sx + r + 4, sy - r), "起点", f_small, (16, 110, 45, 255))
        ex, ey = px(path[-1])
        _label(dr, (ex - r - 46, ey + r + 6), "终点", f_small, (170, 25, 25, 255))
    return canvas


def draw_route(img, meta, path, title="", notes=None, segments=None,
               markers=None, inset=True):
    """地图 + 红线 + 编号 + 环境标注 + 图上步骤表 + 局部放大。"""
    from PIL import Image, ImageDraw
    import mapdata

    tile = meta["tile"]
    W, H = img.size
    segments = segments if segments is not None else mapdata.segments(path)
    pad = 14
    f_title = _font(max(20, int(tile * 1.25)))
    f_step = _font(max(14, int(tile * 0.85)))
    f_num = _font(max(12, int(tile * 0.62)))
    f_small = _font(max(11, W // 150))
    f_mark = _font(max(10, int(tile * 0.34)))
    fonts = (f_num, f_small, f_mark)

    # ---- 步骤表（图上文字版，与编号一一对应）
    door_at = {}
    for mk in (markers or []):
        if mk["kind"] == "door":
            door_at[(mk["x"], mk["y"])] = mk["label"]
        elif mk["kind"] == "block":
            door_at[(mk["x"], mk["y"])] = "石块"
    step_lines = []
    for sg in segments:
        ex, ey = sg["end"]
        extra = ""
        if (ex, ey) in door_at:
            extra = "  ← " + door_at[(ex, ey)]
        step_lines.append("%s %s %s %d 格 → (%d,%d)%s"
                          % (mapdata.cn_num(sg["i"]) if sg["i"] <= 20
                             else str(sg["i"]), sg["arrow"], sg["dir"],
                             sg["len"], ex, ey, extra))

    cols = 1 if len(step_lines) <= 14 else 2
    per_col = (len(step_lines) + cols - 1) // cols
    line_h = f_step.size + 9
    text_h = 40 + per_col * line_h + 10

    # 只给「起点/终点所在的传送门」和「路线上的石块」加文字，其余只画框，避免糊成一片
    label_set = set()
    if path:
        label_set |= {(path[0][0], path[0][1]), (path[-1][0], path[-1][1])}
        for mx in (markers or []):
            if mx["kind"] == "block" and _near(path, (mx["x"], mx["y"]), 1):
                label_set.add((mx["x"], mx["y"]))

    map_canvas = Image.new("RGBA", (W + pad * 2, H + pad), (255, 255, 255, 255))
    map_canvas.alpha_composite(img, (pad, 0))
    _paint(map_canvas, meta, path, segments, markers, fonts, (pad, 0), label_set)

    inset_img = None
    if inset and path and (len(path) > 20 or max(meta["w"], meta["h"]) > 42):
        anchor = path[int(len(path) * 0.45)]
        win_w, win_h = 26, 17
        x0 = max(0, min(anchor[0] - win_w // 2, meta["w"] - win_w))
        y0 = max(0, min(anchor[1] - win_h // 2, meta["h"] - win_h))
        x1, y1 = min(meta["w"], x0 + win_w), min(meta["h"], y0 + win_h)
        box = (x0 * tile + pad, y0 * tile, x1 * tile + pad, y1 * tile)
        crop = map_canvas.crop(box)
        inset_img = crop.resize((crop.size[0] * 2, crop.size[1] * 2), Image.NEAREST)

    legend_h = 58
    body_w = max(map_canvas.size[0],
                 (inset_img.size[0] if inset_img else 0)) + pad * 2
    canvas_w = max(body_w, 560)
    canvas_h = (text_h + map_canvas.size[1] + legend_h
                + ((inset_img.size[1] + 26) if inset_img else 0))
    out = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
    dr = ImageDraw.Draw(out)

    if title:
        dr.text((pad + 2, 6), title, font=f_title, fill=(20, 20, 20, 255))
    for i, line in enumerate(step_lines):
        col, row = i // per_col, i % per_col
        dr.text((pad + 4 + col * (canvas_w // 2), 42 + row * line_h), line,
                font=f_step, fill=(45, 45, 45, 255))

    out.alpha_composite(map_canvas, (pad, text_h))
    if inset_img:
        ix = pad
        iy = text_h + map_canvas.size[1] + 20
        dr.text((ix, iy - 18), "路线区域放大 2×", font=f_small, fill=(90, 90, 90, 255))
        out.alpha_composite(inset_img, (ix, iy))
        dr.rectangle([ix - 1, iy - 1, ix + inset_img.size[0],
                      iy + inset_img.size[1]], outline=(200, 200, 200, 255))

    lx, ly = pad + 2, canvas_h - legend_h + 6
    legend = [("红线＝走法", (214, 40, 40, 255)),
              ("编号＝转向顺序", (214, 40, 40, 255)),
              ("绿点＝起点", (24, 140, 60, 255)),
              ("红框＝传送门", (214, 40, 40, 255)),
              ("黄点＝道具", (240, 190, 40, 255)),
              ("灰叉＝石块", (120, 120, 130, 255))]
    for i, (text, color) in enumerate(legend):
        x = lx + (i % 3) * 175
        y = ly + (i // 3) * 18
        dr.rectangle([x, y + 3, x + 10, y + 12], fill=color)
        dr.text((x + 15, y), text, font=f_small, fill=(70, 70, 70, 255))
    if notes:
        dr.text((lx, ly + 40), notes[0][:110], font=f_small, fill=(140, 140, 140, 255))
    return out


def save_route_map(game, mid, path, name=None, title=None, notes=None,
                   markers=None, segments=None):
    """渲染 + 标注 + 存到 攻略/assets/路线图/，返回相对路径。"""
    img, meta = render_map(game, mid)
    if img is None:
        return None
    if markers is None:
        markers = collect_markers(game, mid)
    out = draw_route(img, meta, path, title=title or "", notes=notes,
                     markers=markers, segments=segments)
    d = os.path.join(out_dir(game), "assets", "路线图")
    os.makedirs(d, exist_ok=True)
    fname = "%03d-%s.png" % (as_int(mid), re.sub(r"[\\/:*?\"<>|\s]+", "_",
                                                name or "route"))
    out.save(os.path.join(d, fname))
    return "assets/路线图/" + fname
