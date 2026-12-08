# -*- coding: utf-8 -*-
"""地图渲染 + 路线标注：把 MapXXX.rxdata 画成 PNG，再用红线与序号标出走法。

渲染思路与 RMXP 一致：按 z 层顺序贴图块；
自动图块（id < 384）取中心填充色，不还原边缘拼接——路线图只需要看得清地形。
"""
import os
import re

from common import as_int, data_dir, get, ivars, load_dat, out_dir, try_load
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
        tile = 32 if max(w, h) <= 70 else 24 if max(w, h) <= 120 else 16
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


def _label(dr, xy, text, font, fill):
    """带白边的文字，避开地图底色干扰。"""
    x, y = xy
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                dr.text((x + dx, y + dy), text, font=font, fill=(255, 255, 255, 235))
    dr.text((x, y), text, font=font, fill=fill)


def draw_route(img, meta, path, title="", notes=None):
    """在图上画红线 + 红底白字序号；起点绿、终点红。"""
    from PIL import Image, ImageDraw
    tile = meta["tile"]
    W, H = img.size
    pad = 46 if tile >= 24 else 34
    out = Image.new("RGBA", (W, H + pad * 2), (255, 255, 255, 255))
    out.alpha_composite(img, (0, pad))
    dr = ImageDraw.Draw(out)

    f_title = _font(18 if tile >= 24 else 15)
    f_num = _font(max(11, int(tile * 0.52)))
    f_small = _font(max(10, int(tile * 0.42)))

    if title:
        dr.text((10, 8), title, font=f_title, fill=(20, 20, 20, 255))

    def cx(p):
        return p[0] * tile + tile // 2

    def cy(p):
        return p[1] * tile + tile // 2 + pad

    # 白色描边 + 红色主线
    if len(path) > 1:
        xs = [(cx(p), cy(p)) for p in path]
        dr.line(xs, fill=(255, 255, 255, 235), width=max(6, int(tile * 0.30)),
                joint="curve")
        dr.line(xs, fill=(214, 40, 40, 255), width=max(3, int(tile * 0.16)),
                joint="curve")

    pts = _route_points(path)
    for i, p in enumerate(pts):
        x, y = cx(p), cy(p)
        r = max(8, int(tile * 0.44))
        if i == 0:
            dr.ellipse([x - r, y - r, x + r, y + r], fill=(24, 140, 60, 255),
                       outline=(255, 255, 255, 255), width=2)
            _label(dr, (x + r + 5, y - r), "起点", f_small, (16, 110, 45, 255))
        elif i == len(pts) - 1:
            dr.ellipse([x - r, y - r, x + r, y + r], fill=(200, 30, 30, 255),
                       outline=(255, 255, 255, 255), width=2)
            _label(dr, (x + r + 5, y - r), "终点", f_small, (170, 25, 25, 255))
        else:
            dr.ellipse([x - r + 1, y - r + 1, x + r - 1, y + r - 1],
                       fill=(214, 40, 40, 255), outline=(255, 255, 255, 255), width=2)
            label = str(i)
            tw = dr.textlength(label, font=f_num)
            dr.text((x - tw / 2, y - r * 0.72), label, font=f_num,
                    fill=(255, 255, 255, 255))

    # 底部图例 / 说明
    if notes:
        y0 = H + pad + 4
        for i, line in enumerate(notes[:3]):
            dr.text((10, y0 + i * 15), line, font=f_small, fill=(90, 90, 90, 255))
    return out


def save_route_map(game, mid, path, name=None, title=None, notes=None):
    """渲染 + 标注 + 存到 攻略/assets/路线图/，返回相对路径。"""
    img, meta = render_map(game, mid)
    if img is None:
        return None
    out = draw_route(img, meta, path, title=title or "", notes=notes)
    d = os.path.join(out_dir(game), "assets", "路线图")
    os.makedirs(d, exist_ok=True)
    fname = "%03d-%s.png" % (as_int(mid), re.sub(r"[\\/:*?\"<>|\s]+", "_",
                                                name or "route"))
    out.save(os.path.join(d, fname))
    return "assets/路线图/" + fname
