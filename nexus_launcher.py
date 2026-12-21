#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NEXUS SUPREME v5.0 — Zero-Touch Windows EXE Launcher
Kisi (1).py dosyasinin tek bir satirini bile degistirmeden PyInstaller
altinda guvenli calismasini saglar:
  1. Sonsuz yeniden baslama (sys.executable -> NexusSupreme.exe) dongusunu engeller.
  2. frozen modda APP_DIR'i .exe'nin bulundugu klasore sabitler.
  3. gomulu CLI araclarini (maigret, sherlock_project, holehe) ve blackbird.py'yi
     harici Python gerektirmeden ayni .exe icinden calistirir.
  4. Windows ARM64'te ollama-windows-arm64.zip indirme destegini aktif tutar.
"""

import importlib.util
import multiprocessing
import os
import platform
import runpy
import subprocess
import sys


def _get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _resolve_target_script(app_dir):
    candidates = [
        os.path.join(app_dir, "Kisi (1).py"),
        os.path.join(getattr(sys, "_MEIPASS", app_dir), "Kisi (1).py"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    raise FileNotFoundError("Kisi (1).py bulunamadi! EXE klasoruyle birlikte olmali.")


def _handle_internal_dispatch():
    """Gomulu alt-islem cagrilarini GUI acmadan calistirir."""
    if len(sys.argv) >= 3 and sys.argv[1] == "--nexus-run-module":
        mod_name = sys.argv[2]
        sys.argv = [mod_name] + sys.argv[3:]
        runpy.run_module(mod_name, run_name="__main__", alter_sys=True)
        return True

    if len(sys.argv) >= 3 and sys.argv[1] == "--nexus-run-script":
        script_path = sys.argv[2]
        script_dir = os.path.dirname(os.path.abspath(script_path))
        if script_dir and script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        sys.argv = [script_path] + sys.argv[3:]
        runpy.run_path(script_path, run_name="__main__")
        return True

    return False


def _rewrite_frozen_cmd(cmd):
    """
    Kisi (1).py icindeki sys.executable cagrilarini PyInstaller icin yakalar.
    Donus degeri:
      ("noop", None)     -> pip/venv gibi frozen modda imkansiz & dongu yaratan cagrilar
      ("import", mod)    -> python -c "import X" kontrolu
      ("run", new_cmd)   -> guvenli sekilde yeniden yonlendirilmis komut
      ("pass", cmd)      -> oldugu gibi calistir
    """
    if not isinstance(cmd, (list, tuple)) or not cmd:
        return ("pass", cmd)

    exe = os.path.normcase(os.path.abspath(str(cmd[0])))
    self_exe = os.path.normcase(os.path.abspath(sys.executable))
    if exe != self_exe:
        return ("pass", cmd)

    args = [str(a) for a in cmd[1:]]
    if not args:
        return ("noop", None)

    # 1) pip / venv cagrilarini engelle (sonsuz restart dongusunun ana sebebi!)
    if len(args) >= 2 and args[0] == "-m" and args[1] in ("pip", "venv"):
        return ("noop", None)

    # 2) _python_can_import: [sys.executable, "-c", "import maigret"]
    if len(args) >= 2 and args[0] == "-c" and args[1].strip().startswith("import "):
        mod_name = args[1].strip().split("import ", 1)[1].split(";")[0].strip()
        return ("import", mod_name)

    # 3) python -m <maigret|sherlock|sherlock_project|holehe> ...
    if len(args) >= 2 and args[0] == "-m":
        return ("run", [cmd[0], "--nexus-run-module"] + args[1:])

    # 4) python <path/to/blackbird.py> ...
    if args[0].lower().endswith(".py"):
        return ("run", [cmd[0], "--nexus-run-script"] + args)

    return ("pass", cmd)


def _install_frozen_guards():
    if not getattr(sys, "frozen", False):
        return

    orig_run = subprocess.run
    orig_popen = subprocess.Popen

    def _safe_run(args, *pargs, **kwargs):
        action, payload = _rewrite_frozen_cmd(args)
        if action == "noop":
            return subprocess.CompletedProcess(args=args, returncode=0, stdout="", stderr="")
        if action == "import":
            ok = importlib.util.find_spec(payload) is not None
            return subprocess.CompletedProcess(args=args, returncode=0 if ok else 1, stdout="", stderr="")
        return orig_run(payload, *pargs, **kwargs)

    class _SafePopen(orig_popen):
        def __init__(self, args, *pargs, **kwargs):
            action, payload = _rewrite_frozen_cmd(args)
            if action == "noop":
                # Windows'ta bos bir basarili islem dondur
                safe_cmd = [os.environ.get("COMSPEC", "cmd.exe"), "/c", "exit", "0"]
                super().__init__(safe_cmd, *pargs, **kwargs)
                return
            super().__init__(payload, *pargs, **kwargs)

    subprocess.run = _safe_run
    subprocess.Popen = _SafePopen


def _patch_ollama_arm64_if_needed():
    """
    Kisi (1).py degistirilmeden, Windows ARM64 ortaminda Ollama portable
    indirme URL'sinin arm64 paketini secebilmesi icin sadece bellek ici yama.
    """
    if platform.system().lower() != "windows":
        return
    if platform.machine().lower() not in ("arm64", "aarch64"):
        return
    try:
        import requests
    except Exception:
        return

    orig_get = requests.get

    def _arm64_aware_get(url, *args, **kwargs):
        resp = orig_get(url, *args, **kwargs)
        if isinstance(url, str) and "api.github.com/repos/ollama/ollama/releases/latest" in url:
            orig_json = resp.json

            def _patched_json():
                data = orig_json()
                assets = data.get("assets", [])
                for a in assets:
                    name = (a.get("name") or "").lower()
                    if name == "ollama-windows-arm64.zip":
                        a["name"] = "ollama-windows-amd64.zip"
                return data

            resp.json = _patched_json
        return resp

    requests.get = _arm64_aware_get


def main():
    multiprocessing.freeze_support()

    if _handle_internal_dispatch():
        return

    app_dir = _get_app_dir()
    os.chdir(app_dir)

    _install_frozen_guards()
    _patch_ollama_arm64_if_needed()

    target_script = _resolve_target_script(app_dir)

    # Kisi (1).py icindeki APP_DIR hesabi icin __file__'i exe yanina sabitle
    ns = {
        "__name__": "__main__",
        "__file__": os.path.join(app_dir, "Kisi (1).py"),
        "__package__": None,
        "__cached__": None,
    }
    with open(target_script, "r", encoding="utf-8") as f:
        code = compile(f.read(), target_script, "exec")
    exec(code, ns)


if __name__ == "__main__":
    main()
