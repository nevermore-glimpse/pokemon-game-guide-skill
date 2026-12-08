# -*- coding: utf-8 -*-
"""RMXP Table 解码：Tilesets 的 @passages / 地图的 @data 都是 Table。"""
import struct

from common import ivars


def _payload(obj):
    p = getattr(obj, "payload", None)
    if p is None:
        base = getattr(obj, "base", None)
        p = getattr(base, "payload", None)
    if p is None:
        return None
    return p.encode("utf-8", "surrogateescape") if isinstance(p, str) else bytes(p)


def decode_table(obj):
    """返回 (dim, xsize, ysize, zsize, [int16...])；失败返回 None。

    RGSS 的 Table#_dump 是裸二进制：4 个 int32 头 + int16 数据，
    不是 Marshal；少数插件会写成 Marshal 数组，两种都兼容。
    """
    import rmarshal
    raw = _payload(obj)
    if raw is None:
        return None
    if len(raw) >= 20:
        dim, xs, ys, zs, total = struct.unpack("<5i", raw[:20])
        count = xs * max(ys, 1) * max(zs, 1)
        if 0 < count <= 4_000_000 and len(raw) >= 20 + count * 2:
            body = raw[20:20 + count * 2]
            vals = list(struct.unpack("<%dh" % count, body))
            return dim, xs, ys, zs, vals
    if len(raw) >= 16:
        dim, xs, ys, zs = struct.unpack("<4i", raw[:16])
        if 0 < xs * max(ys, 1) * max(zs, 1) <= 4_000_000:
            count = xs * max(ys, 1) * max(zs, 1)
            body = raw[16:16 + count * 2]
            vals = list(struct.unpack("<%dh" % (len(body) // 2), body))
            if len(vals) >= count:
                return dim, xs, ys, zs, vals
    try:
        head = rmarshal.loads_all(raw)[0]
    except Exception:                                   # noqa: BLE001
        return None
    if not isinstance(head, list) or len(head) != 5:
        return None
    dim, xs, ys, zs, data = head
    try:
        dim, xs, ys, zs = int(dim), int(xs), int(ys), int(zs)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, str):
        return None
    buf = data.encode("utf-8", "surrogateescape")
    count = xs * ys * max(zs, 1)
    vals = struct.unpack("<%dh" % min(count, len(buf) // 2), buf[:min(count, len(buf) // 2) * 2])
    return dim, xs, ys, zs, list(vals)


def table(obj):
    """Table → (xsize, ysize, zsize, values, getter)。"""
    dec = decode_table(obj)
    if dec is None:
        return None
    dim, xs, ys, zs, vals = dec

    def get(x, y, z=0):
        if x < 0 or y < 0 or x >= xs or y >= ys:
            return 0
        i = (z * ys + y) * xs + x
        return vals[i] if 0 <= i < len(vals) else 0

    return {"xsize": xs, "ysize": ys, "zsize": zs, "get": get, "values": vals,
            "dim": dim}
