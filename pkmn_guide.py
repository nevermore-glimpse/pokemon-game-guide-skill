#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宝可梦同人游戏攻略生成器 —— 启动器。

只需要 Python 3.9+ 和一个依赖（rubymarshal）：
    python -m pip install -r requirements.txt
"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
RUNTIME_PY = os.path.join(ROOT, "runtime", "python", "Scripts", "python.exe")
if os.name != "nt":
    RUNTIME_PY = os.path.join(ROOT, "runtime", "python", "bin", "python")

REQUIRED = (("rubymarshal", "rubymarshal"), ("PIL", "pillow"))


def _reexec_runtime():
    if os.environ.get("PKMN_NO_REEXEC") == "1":
        return
    if not os.path.isfile(RUNTIME_PY):
        return
    if os.path.abspath(sys.executable).lower() == os.path.abspath(RUNTIME_PY).lower():
        return
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PKMN_NO_REEXEC"] = "1"
    import subprocess
    try:
        rc = subprocess.call([RUNTIME_PY, os.path.abspath(__file__)]
                             + sys.argv[1:], env=env)
    except OSError:
        return
    raise SystemExit(rc)


def _utf8():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                              # noqa: BLE001
            pass


def _check_env():
    if sys.version_info < (3, 9):
        print("✘ 需要 Python 3.9 或更高版本，当前是 %s"
              % sys.version.split()[0], file=sys.stderr)
        raise SystemExit(2)
    missing = [pkg for mod, pkg in REQUIRED
               if importlib.util.find_spec(mod) is None]
    if missing:
        print("✘ 缺少 Python 依赖：%s" % "、".join(missing), file=sys.stderr)
        print("  在技能目录执行：", file=sys.stderr)
        print('    python -m pip install -r "%s" -i '
              'https://pypi.tuna.tsinghua.edu.cn/simple' % os.path.join(
                  ROOT, "requirements.txt"), file=sys.stderr)
        raise SystemExit(2)


_reexec_runtime()
_utf8()
_check_env()

sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "lib"))

try:
    import cli
except ImportError as e:
    print("✘ 加载失败：%s" % e, file=sys.stderr)
    raise SystemExit(2)

if __name__ == "__main__":
    raise SystemExit(cli.main())
