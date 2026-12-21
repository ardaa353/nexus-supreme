#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NEXUS SUPREME v5.0 — Ultimate Cross-Platform Final Edition
---------------------------------------------
- 8 Arama Motoru Kaskadı: Google Direct + Startpage (Google Proxy) + Brave + DDGS
  + DDG HTML + DDG Lite + Bing + Yahoo (TR + Global öncelikli)
- Derin Sosyal Medya & Dershane/Okul/PDF Dorkları: Instagram (/p, /reel, genel),
  Facebook, X/Twitter, LinkedIn, TikTok, YouTube, Ekşi Sözlük, DonanımHaber, Şikayetvar, GitHub, Reddit
- 8 Açık API: GitHub (arama + profil detayı), Gravatar, Keybase, Wikipedia (TR/EN),
  Hacker News, Reddit, ORCID, Crossref
- Dayanıklı Maigret (çoklu bayrak fallback + cwd rapor arama + detaylı hata günlüğü)
- Blackbird (stdout/stderr + results/ JSON/CSV/TXT) & PhoneInfoga (E.164 + Yerel TR + Web Varyantları)
- Holehe + Sherlock + Wayback CDX + Domain/WHOIS + CRT.sh + 3+ Dalgalı Pivot
- Otomatik Kurulum (.nexus_venv, PEP 668 uyumlu) & Otomatik Ollama Entegrasyonu
- 7 Başlıklı Tam Yapılandırılmış & Zincirleme Süreç Raporu (Ekran + JSON + HTML)
"""

import csv
import glob
import hashlib
import html as html_lib
import json
import math
import os
import platform
import queue
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import threading
import time
import urllib.parse
import warnings
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext

warnings.filterwarnings("ignore", message=".*renamed to `ddgs`.*", category=RuntimeWarning)

# ------------------------------------------------------------------
# DİZİN VE PLATFORM SABİTLERİ
# ------------------------------------------------------------------
APP_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
LOCAL_BIN_DIR = os.path.join(APP_DIR, "bin")
REPORTS_DIR = os.path.join(APP_DIR, "reports")
BLACKBIRD_DIR = os.path.join(APP_DIR, "blackbird")
NEXUS_VENV_DIR = os.path.join(APP_DIR, ".nexus_venv")
OLLAMA_APP_DIR = os.path.join(APP_DIR, "ollama")
OLLAMA_MODELS_DIR = os.path.join(APP_DIR, "ollama_models")

DEFAULT_OLLAMA_MODELS = [
    "qwen3.5:2b-q4_K_M",
    "qwen2.5:3b",
    "qwen2.5:1.5b",
    "llama3.2:3b",
    "llama3.2:1b",
    "gemma3:4b",
    "gemma3:1b",
    "phi4-mini",
    "deepseek-r1:1.5b",
    "mistral:7b",
]

os.makedirs(LOCAL_BIN_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(OLLAMA_APP_DIR, exist_ok=True)
os.makedirs(OLLAMA_MODELS_DIR, exist_ok=True)

IS_WINDOWS = platform.system().lower() == "windows"
IS_MAC = platform.system().lower() == "darwin"

ANSI_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def strip_ansi(text):
    return ANSI_RE.sub("", text or "")


def _pick_fonts():
    if IS_MAC:
        return ("Helvetica Neue", "Menlo")
    if IS_WINDOWS:
        return ("Segoe UI", "Consolas")
    return ("DejaVu Sans", "DejaVu Sans Mono")


UI_FONT, MONO_FONT = _pick_fonts()


# ------------------------------------------------------------------
# TEMEL BAĞIMLILIKLARIN OTOMATİK KURULUMU (PEP 668 UYUMLU)
# ------------------------------------------------------------------
def _pip_install_single(python_exe, package, log_cb=None):
    base_cmd = [python_exe, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", package]
    attempts = [
        base_cmd,
        base_cmd + ["--user"],
        base_cmd + ["--break-system-packages"],
        base_cmd + ["--user", "--break-system-packages"],
    ]
    last_err = ""
    for cmd in attempts:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=300,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode == 0:
                if log_cb:
                    log_cb(f"[OK] {package} kuruldu.")
                return True, proc.stdout
            last_err = proc.stdout[-500:] if proc.stdout else f"Çıkış kodu: {proc.returncode}"
            if "externally-managed-environment" not in last_err.lower() and "permission" not in last_err.lower():
                if "--user" in cmd or "--break-system-packages" in cmd:
                    continue
        except Exception as exc:
            last_err = str(exc)
    if log_cb:
        log_cb(f"[UYARI] {package} kurulamadı: {last_err[:260]}")
    return False, last_err


def ensure_bootstrap_packages():
    required = {
        "requests": "requests",
        "bs4": "beautifulsoup4",
        "rapidfuzz": "rapidfuzz",
        "whois": "python-whois",
        "ollama": "ollama",
    }
    for mod, pkg in required.items():
        try:
            __import__(mod)
        except ImportError:
            _pip_install_single(sys.executable, pkg)

    try:
        __import__("ddgs")
    except ImportError:
        ok, _ = _pip_install_single(sys.executable, "ddgs")
        if not ok:
            try:
                __import__("duckduckgo_search")
            except ImportError:
                _pip_install_single(sys.executable, "duckduckgo-search")


ensure_bootstrap_packages()

import requests
from bs4 import BeautifulSoup
from rapidfuzz import fuzz

try:
    import whois
except Exception:
    whois = None

try:
    import ollama
except Exception:
    ollama = None

DDGS_CLASS = None
DDGS_BACKEND_NAME = "Yok"
try:
    from ddgs import DDGS as _NewDDGS
    DDGS_CLASS = _NewDDGS
    DDGS_BACKEND_NAME = "ddgs"
except Exception:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from duckduckgo_search import DDGS as _LegacyDDGS
        DDGS_CLASS = _LegacyDDGS
        DDGS_BACKEND_NAME = "duckduckgo_search"
    except Exception:
        DDGS_CLASS = None


# ------------------------------------------------------------------
# TELEFON NORMALİZASYONU VE YEREL TR OPERATÖR ANALİZİ
# ------------------------------------------------------------------
def normalize_tr_phone(raw_phone):
    if not raw_phone:
        return None
    digits = re.sub(r"[^\d+]", "", str(raw_phone))
    if not digits:
        return None
    only_d = re.sub(r"[^\d]", "", digits)
    if digits.startswith("+"):
        return f"+{only_d}"
    if only_d.startswith("00") and len(only_d) > 8:
        return f"+{only_d[2:]}"
    if only_d.startswith("90") and len(only_d) == 12:
        return f"+{only_d}"
    if only_d.startswith("0") and len(only_d) == 11:
        return f"+90{only_d[1:]}"
    if only_d.startswith("5") and len(only_d) == 10:
        return f"+90{only_d}"
    return f"+{only_d}" if len(only_d) >= 10 else only_d


def analyze_phone_locally(e164_phone):
    if not e164_phone:
        return "", []
    digits = re.sub(r"[^\d]", "", e164_phone)
    variants = [e164_phone, digits]
    info_parts = [f"E.164: {e164_phone}"]

    if digits.startswith("90") and len(digits) == 12:
        local = digits[2:]
        p3 = local[:3]
        info_parts.append("Ülke: Türkiye (+90)")
        if local.startswith("5"):
            info_parts.append("Hat Tipi: GSM / Mobil")
            op_map = {
                "530": "Turkcell", "531": "Turkcell", "532": "Turkcell", "533": "Turkcell",
                "534": "Turkcell", "535": "Turkcell", "536": "Turkcell", "537": "Turkcell",
                "538": "Turkcell", "539": "Turkcell", "561": "Turkcell",
                "540": "Vodafone", "541": "Vodafone", "542": "Vodafone", "543": "Vodafone",
                "544": "Vodafone", "545": "Vodafone", "546": "Vodafone", "547": "Vodafone",
                "548": "Vodafone", "549": "Vodafone",
                "501": "Türk Telekom", "505": "Türk Telekom", "506": "Türk Telekom", "507": "Türk Telekom",
                "551": "Türk Telekom", "552": "Türk Telekom", "553": "Türk Telekom",
                "554": "Türk Telekom", "555": "Türk Telekom", "559": "Türk Telekom",
            }
            if p3 in op_map:
                info_parts.append(f"İlk Tahsis Operatör: {op_map[p3]}")
        else:
            info_parts.append("Hat Tipi: Sabit / Özel Hat")

        variants.extend([
            f"0{local}",
            f"0{local[:3]} {local[3:6]} {local[6:8]} {local[8:]}",
            f"+90 {local[:3]} {local[3:6]} {local[6:8]} {local[8:]}",
            f"{local[:3]} {local[3:6]} {local[6:8]} {local[8:]}",
            f"{local[:3]}-{local[3:6]}-{local[6:8]}-{local[8:]}",
        ])

    return " | ".join(info_parts), list(dict.fromkeys(variants))


# ------------------------------------------------------------------
# ARAÇ BULUCU & OTOMATİK KURULUM YÖNETİCİSİ
# ------------------------------------------------------------------
class ToolManager:
    def __init__(self, log_cb=None):
        self.log = log_cb or (lambda msg: None)

    def _venv_python(self):
        return os.path.join(NEXUS_VENV_DIR, "Scripts", "python.exe") if IS_WINDOWS else os.path.join(NEXUS_VENV_DIR, "bin", "python")

    def _venv_bin_dir(self):
        return os.path.join(NEXUS_VENV_DIR, "Scripts" if IS_WINDOWS else "bin")

    def ensure_nexus_venv(self):
        vp = self._venv_python()
        if os.path.exists(vp):
            return vp
        self.log("[KURULUM] Çakışmasız kurulum için yerel .nexus_venv ortamı oluşturuluyor...")
        try:
            subprocess.run([sys.executable, "-m", "venv", NEXUS_VENV_DIR], check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
            subprocess.run([vp, "-m", "pip", "install", "--upgrade", "pip", "wheel"], check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
            return vp if os.path.exists(vp) else sys.executable
        except Exception as e:
            self.log(f"[KURULUM] Venv oluşturulamadı, sistem Python kullanılacak: {e}")
            return sys.executable

    def _candidate_bin_dirs(self):
        dirs = [LOCAL_BIN_DIR, self._venv_bin_dir(), os.path.dirname(sys.executable)]
        try:
            s_path = sysconfig.get_path("scripts")
            if s_path:
                dirs.append(s_path)
        except Exception:
            pass
        home = os.path.expanduser("~")
        dirs.extend([os.path.join(home, ".local", "bin"), os.path.join(home, "go", "bin")])
        if IS_MAC:
            dirs.extend(["/opt/homebrew/bin", "/usr/local/bin"])
            lib_py = os.path.join(home, "Library", "Python")
            if os.path.isdir(lib_py):
                for entry in os.listdir(lib_py):
                    dirs.append(os.path.join(lib_py, entry, "bin"))
        elif IS_WINDOWS:
            appdata, localappdata = os.environ.get("APPDATA", ""), os.environ.get("LOCALAPPDATA", "")
            if appdata and os.path.isdir(os.path.join(appdata, "Python")):
                for entry in os.listdir(os.path.join(appdata, "Python")):
                    dirs.append(os.path.join(appdata, "Python", entry, "Scripts"))
            if localappdata:
                dirs.append(os.path.join(localappdata, "Programs", "Ollama"))
        else:
            dirs.extend(["/usr/local/bin", "/usr/bin"])

        seen, out = set(), []
        for d in dirs:
            if d and d not in seen and os.path.isdir(d):
                seen.add(d)
                out.append(d)
        return out

    def find_executable(self, name):
        found = shutil.which(name)
        if found:
            return found
        exts = [".exe", ".cmd", ".bat", ""] if IS_WINDOWS else [""]
        for d in self._candidate_bin_dirs():
            for ext in exts:
                p = os.path.join(d, f"{name}{ext}")
                if os.path.isfile(p):
                    return p
        return None

    def _python_can_import(self, python_exe, module_name):
        if not python_exe or not os.path.exists(python_exe):
            return False
        try:
            r = subprocess.run([python_exe, "-c", f"import {module_name}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            return r.returncode == 0
        except Exception:
            return False

    def get_python_tool_cmd(self, cli_name, module_candidates):
        exe = self.find_executable(cli_name)
        if exe:
            return [exe], exe
        for py in [self._venv_python(), sys.executable]:
            if py and os.path.exists(py):
                for mod in module_candidates:
                    if self._python_can_import(py, mod):
                        return [py, "-m", mod], f"{py} -m {mod}"
        return None, None

    def get_blackbird_cmd(self):
        bb_py = os.path.join(BLACKBIRD_DIR, "blackbird.py")
        if not os.path.exists(bb_py):
            return None, None
        py = self._venv_python() if os.path.exists(self._venv_python()) else sys.executable
        return [py, bb_py], bb_py

    def get_phoneinfoga_cmd(self):
        exe = self.find_executable("phoneinfoga")
        return ([exe], exe) if exe else (None, None)

    def get_ollama_exe(self):
        target_name = "ollama.exe" if IS_WINDOWS else "ollama"
        for root_d, _, files in os.walk(OLLAMA_APP_DIR):
            if target_name in files:
                cand = os.path.join(root_d, target_name)
                if os.path.isfile(cand):
                    return cand
        exe = self.find_executable("ollama")
        if exe:
            return exe
        if IS_MAC and os.path.isfile("/Applications/Ollama.app/Contents/MacOS/Ollama"):
            return "/Applications/Ollama.app/Contents/MacOS/Ollama"
        return None

    def install_ollama_portable(self):
        """Sistemde Ollama yoksa resmi Ollama sürümünü doğrudan uygulama klasörüne (ollama/) indirir."""
        existing = self.get_ollama_exe()
        if existing:
            self.log(f"[OLLAMA] Zaten mevcut: {existing}")
            return True
        self.log("[OLLAMA] Resmi taşınabilir Ollama sürümü uygulama içine indiriliyor...")
        sys_os, arch = platform.system().lower(), platform.machine().lower()
        if "windows" in sys_os:
            candidates = ["ollama-windows-amd64.zip"]
        elif "darwin" in sys_os:
            candidates = ["ollama-darwin"]
        else:
            candidates = ["ollama-linux-arm64.tgz" if arch in ("arm64", "aarch64") else "ollama-linux-amd64.tgz"]
        try:
            headers = {"User-Agent": "NexusSupreme-OSINT/5.0"}
            r = requests.get("https://api.github.com/repos/ollama/ollama/releases/latest", headers=headers, timeout=20)
            r.raise_for_status()
            assets = r.json().get("assets", [])
            dl_url, asset_name = None, ""
            for a in assets:
                name = a.get("name", "")
                if name.lower() in [c.lower() for c in candidates]:
                    dl_url, asset_name = a.get("browser_download_url"), name
                    break
            if not dl_url:
                self.log(f"[OLLAMA] Uygun taşınabilir paket bulunamadı ({sys_os}/{arch}).")
                return False
            self.log(f"[OLLAMA] İndiriliyor: {asset_name} (bu işlem birkaç dakika sürebilir)...")
            with requests.get(dl_url, headers=headers, stream=True, timeout=600) as dl:
                dl.raise_for_status()
                with tempfile.TemporaryDirectory() as tmp:
                    ap = os.path.join(tmp, asset_name)
                    with open(ap, "wb") as f:
                        for chunk in dl.iter_content(chunk_size=1024 * 256):
                            if chunk:
                                f.write(chunk)
                    if asset_name.endswith(".zip"):
                        with zipfile.ZipFile(ap, "r") as zf:
                            zf.extractall(OLLAMA_APP_DIR)
                    elif asset_name.endswith((".tgz", ".tar.gz")):
                        with tarfile.open(ap, "r:gz") as tf:
                            tf.extractall(OLLAMA_APP_DIR)
                    else:
                        dest = os.path.join(OLLAMA_APP_DIR, "ollama")
                        shutil.copy2(ap, dest)
                        if not IS_WINDOWS:
                            os.chmod(dest, os.stat(dest).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            exe = self.get_ollama_exe()
            if exe:
                self.log(f"[OK] Ollama uygulama içine kuruldu! -> {exe}")
                return True
            return False
        except Exception as e:
            self.log(f"[OLLAMA HATA] Taşınabilir kurulum başarısız: {e}")
            return False

    def get_all_statuses(self):
        m_cmd, m_path = self.get_python_tool_cmd("maigret", ["maigret"])
        s_cmd, s_path = self.get_python_tool_cmd("sherlock", ["sherlock_project", "sherlock"])
        b_cmd, b_path = self.get_blackbird_cmd()
        h_cmd, h_path = self.get_python_tool_cmd("holehe", ["holehe"])
        p_cmd, p_path = self.get_phoneinfoga_cmd()
        o_online, o_models = self.check_ollama_status()
        o_exe = self.get_ollama_exe()
        return {
            "Dork + API": {"ok": True, "path": f"Google + Startpage + Brave + {DDGS_BACKEND_NAME} + DDG HTML/Lite + Bing + Yahoo + 8 API"},
            "Maigret": {"ok": bool(m_cmd), "path": m_path or "Eksik"},
            "Sherlock": {"ok": bool(s_cmd), "path": s_path or "Eksik"},
            "Blackbird": {"ok": bool(b_cmd), "path": b_path or "Eksik"},
            "Holehe": {"ok": bool(h_cmd), "path": h_path or "Eksik"},
            "PhoneInfoga": {"ok": bool(p_cmd), "path": p_path or "Eksik"},
            "Wayback CDX": {"ok": True, "path": "web.archive.org CDX API"},
            "Domain/WHOIS": {"ok": True, "path": "WHOIS + CRT.sh API"},
            "Ollama AI": {
                "ok": o_online,
                "path": f"Aktif ({len(o_models)} model)" if o_online else (f"Kurulu/Kapalı ({o_exe})" if o_exe else "Kurulu Değil"),
            },
        }

    # --- OLLAMA OTOMATİK BAŞLATMA ---
    def check_ollama_status(self, timeout=2):
        try:
            r = requests.get("http://127.0.0.1:11434/api/tags", timeout=timeout)
            if r.status_code == 200:
                return True, [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
        except Exception:
            pass
        return False, []

    def ensure_ollama_running(self, wait_seconds=22):
        online, models = self.check_ollama_status(timeout=2)
        if online:
            return True, models, "Ollama zaten aktif."
        self.log("[OLLAMA] Servis kapalı tespit edildi, otomatik başlatılıyor...")
        started = False
        if IS_MAC and os.path.isdir("/Applications/Ollama.app"):
            try:
                subprocess.Popen(["open", "-a", "Ollama"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                started = True
            except Exception as e:
                self.log(f"[OLLAMA] Ollama.app açılamadı: {e}")
        if not started:
            exe = self.get_ollama_exe()
            if exe:
                try:
                    env = dict(os.environ)
                    env["OLLAMA_MODELS"] = OLLAMA_MODELS_DIR
                    kwargs = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL, "env": env}
                    if IS_WINDOWS:
                        kwargs["creationflags"] = 0x00000008 | 0x00000200
                    else:
                        kwargs["start_new_session"] = True
                    subprocess.Popen([exe, "serve"], **kwargs)
                    started = True
                except Exception as e:
                    self.log(f"[OLLAMA] 'ollama serve' başlatılamadı: {e}")
            else:
                return False, [], "Ollama kurulu değil. Üstteki 'Ollama Başlat' veya 'Tüm Araçları Kur' butonuyla uygulama içine indirebilirsiniz."
        if started:
            deadline = time.time() + wait_seconds
            while time.time() < deadline:
                online, models = self.check_ollama_status(timeout=2)
                if online:
                    self.log(f"[OLLAMA] Başarıyla başlatıldı! ({len(models)} model hazır)")
                    return True, models, "Ollama otomatik başlatıldı."
                time.sleep(1.0)
        return False, [], "Ollama başlatıldı ancak yanıt vermedi. Yerel kapsamlı rapor üretildi."

    def pull_ollama_model(self, model_name):
        if not model_name:
            return False
        self.log(f"[OLLAMA] '{model_name}' modeli indiriliyor...")
        try:
            with requests.post("http://127.0.0.1:11434/api/pull", json={"name": model_name, "stream": True}, stream=True, timeout=900) as r:
                if r.status_code != 200:
                    self.log(f"[OLLAMA HATA] Model indirilemedi: HTTP {r.status_code}")
                    return False
                last_status = ""
                for line in r.iter_lines(decode_unicode=True):
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        st = data.get("status", "")
                        if st and st != last_status:
                            if data.get("total") and data.get("completed"):
                                self.log(f"[OLLAMA] {st} (%{int((data['completed'] / data['total']) * 100)})")
                            else:
                                self.log(f"[OLLAMA] {st}")
                            last_status = st
                        if data.get("error"):
                            self.log(f"[OLLAMA HATA] {data['error']}")
                            return False
                    except Exception:
                        continue
            self.log(f"[OLLAMA] '{model_name}' modeli hazır!")
            return True
        except Exception as e:
            self.log(f"[OLLAMA HATA] İndirme hatası: {e}")
            return False

    # --- KURULUM ---
    def _stream_cmd(self, cmd, cwd=None, timeout=360):
        try:
            proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            lines, start = [], time.time()
            for line in proc.stdout:
                txt = strip_ansi(line).strip()
                if txt:
                    lines.append(txt)
                    if any(k in txt.lower() for k in ("successfully", "requirement already", "collecting", "downloading", "installing", "error", "warning", "cloning", "building")):
                        self.log(f"  > {txt[:180]}")
                if time.time() - start > timeout:
                    proc.kill()
                    return False, "\n".join(lines[-20:])
            proc.wait()
            return proc.returncode == 0, "\n".join(lines[-20:])
        except Exception as e:
            return False, str(e)

    def install_python_tool(self, tool_label, pip_pkg, cli_name, module_candidates):
        cmd, path = self.get_python_tool_cmd(cli_name, module_candidates)
        if cmd:
            self.log(f"[KURULUM] {tool_label} zaten kurulu ({path}).")
            return True
        self.log(f"[KURULUM] {tool_label} ({pip_pkg}) kuruluyor...")
        py = self.ensure_nexus_venv()
        ok, err = self._stream_cmd([py, "-m", "pip", "install", "--upgrade", "--disable-pip-version-check", pip_pkg], timeout=360)
        if not ok:
            ok, err = _pip_install_single(sys.executable, pip_pkg, self.log)
        cmd, path = self.get_python_tool_cmd(cli_name, module_candidates)
        if cmd:
            self.log(f"[OK] {tool_label} hazır! -> {path}")
            return True
        self.log(f"[HATA] {tool_label} kurulamadı: {err[:220]}")
        return False

    def install_blackbird(self):
        cmd, path = self.get_blackbird_cmd()
        if cmd:
            self.log(f"[KURULUM] Blackbird zaten kurulu ({path}).")
            return True
        self.log("[KURULUM] Blackbird indiriliyor...")
        git_exe = shutil.which("git")
        if git_exe:
            ok, _ = self._stream_cmd([git_exe, "clone", "--depth", "1", "https://github.com/p1ngul1n0/blackbird.git", BLACKBIRD_DIR], timeout=180)
            if not ok and not os.path.exists(os.path.join(BLACKBIRD_DIR, "blackbird.py")):
                self._download_blackbird_zip()
        else:
            self._download_blackbird_zip()
        req_file = os.path.join(BLACKBIRD_DIR, "requirements.txt")
        if os.path.exists(req_file):
            self._stream_cmd([self.ensure_nexus_venv(), "-m", "pip", "install", "-r", req_file], timeout=240)
        cmd, path = self.get_blackbird_cmd()
        if cmd:
            self.log(f"[OK] Blackbird hazır! -> {path}")
            return True
        self.log("[HATA] Blackbird kurulamadı.")
        return False

    def _download_blackbird_zip(self):
        try:
            r = requests.get("https://github.com/p1ngul1n0/blackbird/archive/refs/heads/main.zip", timeout=60)
            if r.status_code != 200:
                return False
            with tempfile.TemporaryDirectory() as tmp:
                zp = os.path.join(tmp, "bb.zip")
                with open(zp, "wb") as f:
                    f.write(r.content)
                with zipfile.ZipFile(zp, "r") as zf:
                    zf.extractall(tmp)
                extracted = os.path.join(tmp, "blackbird-main")
                if os.path.isdir(extracted):
                    if os.path.isdir(BLACKBIRD_DIR):
                        shutil.rmtree(BLACKBIRD_DIR, ignore_errors=True)
                    shutil.move(extracted, BLACKBIRD_DIR)
            return True
        except Exception:
            return False

    def install_phoneinfoga(self):
        cmd, path = self.get_phoneinfoga_cmd()
        if cmd:
            self.log(f"[KURULUM] PhoneInfoga zaten kurulu ({path}).")
            return True
        self.log("[KURULUM] PhoneInfoga resmi GitHub sürümü indiriliyor...")
        sys_os, arch = platform.system().lower(), platform.machine().lower()
        os_token = "Darwin" if "darwin" in sys_os else ("Windows" if "windows" in sys_os else "Linux")
        arch_tokens = ["arm64", "aarch64"] if arch in ("arm64", "aarch64") else (["x86_64", "amd64"] if arch in ("x86_64", "amd64") else ["i386", "x86"])
        try:
            headers = {"User-Agent": "NexusSupreme-OSINT/4.0"}
            r = requests.get("https://api.github.com/repos/sundowndev/phoneinfoga/releases/latest", headers=headers, timeout=20)
            r.raise_for_status()
            download_url, asset_name = None, ""
            for a in r.json().get("assets", []):
                nl = a.get("name", "").lower()
                if os_token.lower() in nl and any(at in nl for at in arch_tokens) and (nl.endswith(".tar.gz") or nl.endswith(".zip")):
                    download_url, asset_name = a.get("browser_download_url"), a.get("name", "")
                    break
            if not download_url:
                return False
            dl = requests.get(download_url, headers=headers, timeout=120)
            dl.raise_for_status()
            with tempfile.TemporaryDirectory() as tmp:
                ap = os.path.join(tmp, asset_name)
                with open(ap, "wb") as f:
                    f.write(dl.content)
                if asset_name.endswith(".tar.gz"):
                    with tarfile.open(ap, "r:gz") as tf:
                        tf.extractall(tmp)
                else:
                    with zipfile.ZipFile(ap, "r") as zf:
                        zf.extractall(tmp)
                target_name = "phoneinfoga.exe" if IS_WINDOWS else "phoneinfoga"
                found_bin = next((os.path.join(rd, target_name) for rd, _, fs in os.walk(tmp) if target_name in fs), None)
                if not found_bin:
                    return False
                dest = os.path.join(LOCAL_BIN_DIR, target_name)
                shutil.copy2(found_bin, dest)
                if not IS_WINDOWS:
                    os.chmod(dest, os.stat(dest).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            self.log(f"[OK] PhoneInfoga hazır! -> {os.path.join(LOCAL_BIN_DIR, target_name)}")
            return True
        except Exception as e:
            self.log(f"[HATA] PhoneInfoga kurulamadı: {e}")
            return False

    def install_all(self, target_model="qwen3.5:2b-q4_K_M"):
        self.log("=== TÜM OSINT ARAÇLARININ OTOMATİK KURULUMU BAŞLADI ===")
        _pip_install_single(sys.executable, "ddgs", self.log)
        results = {
            "Maigret": self.install_python_tool("Maigret", "maigret", "maigret", ["maigret"]),
            "Sherlock": self.install_python_tool("Sherlock", "sherlock-project", "sherlock", ["sherlock_project", "sherlock"]),
            "Holehe": self.install_python_tool("Holehe", "holehe", "holehe", ["holehe"]),
            "Blackbird": self.install_blackbird(),
            "PhoneInfoga": self.install_phoneinfoga(),
        }
        online, models, msg = self.ensure_ollama_running(wait_seconds=18)
        self.log(f"[OLLAMA] {msg}")
        if online and target_model and target_model not in models:
            self.log(f"[OLLAMA] Not: '{target_model}' modeli henüz indirilmemiş.")
        self.log(f"=== KURULUM TAMAMLANDI: {sum(1 for v in results.values() if v)}/{len(results)} CLI araç hazır! ===")
        return results


# ------------------------------------------------------------------
# ÇEKİRDEK OSINT MOTORU (NEXUS SUPREME ENGINE v4.0)
# ------------------------------------------------------------------
class NexusSupremeEngine:
    def __init__(self, params, log_cb, status_cb, tool_manager=None):
        self.name = params.get("name", "").strip() or None
        self.username = params.get("username", "").strip().lstrip("@") or None
        self.phone = normalize_tr_phone(params.get("phone", ""))
        self.email = params.get("email", "").strip().lower() or None
        self.domain = params.get("domain", "").strip().lower() or None
        self.keywords = [k.strip() for k in params.get("keywords", "").split(",") if k.strip()]
        self.model = params.get("model", "qwen3.5:2b-q4_K_M").strip()
        self.max_waves = int(params.get("max_waves", 3))
        self.deep_scrape = bool(params.get("deep_scrape", True))
        self.region_mode = params.get("region_mode", "TR + Global")
        self.windows_hw_mode = bool(params.get("windows_hw_mode", IS_WINDOWS))

        self.log = log_cb
        self.set_tool_status = status_cb
        self.tm = tool_manager or ToolManager(log_cb)

        self.findings = []
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.scraped_urls = set()

        self.graph_nodes = {}
        self.graph_edges = set()

        self.entity_sources = {"emails": {}, "phones": {}, "names": {}, "usernames": {}, "domains": {}, "urls": {}}
        self.pivot_chain = []
        self._pivot_seen = set()

        self.all_names = set([self.name]) if self.name else set()
        self.all_emails = set([self.email]) if self.email else set()
        self.all_usernames = set(self._generate_permutations())
        self.all_domains = set([self.domain]) if self.domain else set()
        self.all_phones = set([self.phone]) if self.phone else set()

        self.processed_emails = set()
        self.processed_usernames = set()
        self.processed_domains = set()
        self.processed_phones = set()
        self.processed_gravatar = set()
        self.processed_github = set()

        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        self._init_root_graph()

    def _init_root_graph(self):
        root_label = self.name or self.username or self.phone or self.email or self.domain or "HEDEF"
        self._add_node("ROOT", root_label, "target")
        if self.name:
            self._add_node(f"name:{self.name}", self.name, "name")
            self._add_edge("ROOT", f"name:{self.name}", "Başlangıç İsim")
            self._record_entity("names", self.name, "Başlangıç", "Kullanıcı Girişi", "", "Aranan hedef isim")
        for u in sorted(self.all_usernames):
            self._add_node(f"user:{u}", f"@{u}", "username")
            is_direct = self.username and u == self.username.lower()
            self._add_edge("ROOT", f"user:{u}", "Kullanıcı Adı" if is_direct else "Türetilen Nick")
            self._record_entity("usernames", u, "Başlangıç", "Kullanıcı Girişi" if is_direct else "İsim Permütasyonu", "", "Doğrudan girildi" if is_direct else f"'{self.name}' isminden türetildi")
        if self.phone:
            self._add_node(f"phone:{self.phone}", self.phone, "phone")
            self._add_edge("ROOT", f"phone:{self.phone}", "Telefon")
            self._record_entity("phones", self.phone, "Başlangıç", "Kullanıcı Girişi", "", "Aranan hedef telefon")
        if self.email:
            self._add_node(f"email:{self.email}", self.email, "email")
            self._add_edge("ROOT", f"email:{self.email}", "E-posta")
            self._record_entity("emails", self.email, "Başlangıç", "Kullanıcı Girişi", "", "Aranan hedef e-posta")
        if self.domain:
            self._add_node(f"dom:{self.domain}", self.domain, "domain")
            self._add_edge("ROOT", f"dom:{self.domain}", "Domain")
            self._record_entity("domains", self.domain, "Başlangıç", "Kullanıcı Girişi", f"https://{self.domain}", "Aranan hedef domain")

    def _record_entity(self, category, value, wave, tool, url="", context=""):
        val = (value or "").strip()
        if not val:
            return
        with self.lock:
            entries = self.entity_sources.setdefault(category, {}).setdefault(val, [])
            sig = (tool, url)
            if not any((e["tool"], e["url"]) == sig for e in entries) and len(entries) < 8:
                entries.append({"wave": wave, "tool": tool, "url": url, "context": (context or "")[:200]})

    def _record_pivot(self, wave, source_tool, source_entity, discovered_type, discovered_value, source_url="", reason=""):
        key = (discovered_type, str(discovered_value).lower(), source_entity.lower())
        with self.lock:
            if key in self._pivot_seen:
                return
            self._pivot_seen.add(key)
            self.pivot_chain.append({
                "step": len(self.pivot_chain) + 1,
                "wave": wave,
                "source_tool": source_tool,
                "source_entity": source_entity,
                "discovered_type": discovered_type,
                "discovered_value": discovered_value,
                "source_url": source_url,
                "reason": reason,
            })

    def _add_node(self, node_id, label, n_type):
        with self.lock:
            if node_id not in self.graph_nodes:
                self.graph_nodes[node_id] = {"label": (label or node_id)[:30], "type": n_type}

    def _add_edge(self, src, dst, rel):
        with self.lock:
            if src != dst:
                self.graph_edges.add((src, dst, rel))

    def _normalize_tr(self, text):
        if not text:
            return ""
        return str(text).translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower().replace("\u0307", "")

    def _generate_permutations(self):
        ordered = []
        if self.username:
            ordered.append(self.username.lower())
        if self.name:
            clean = re.sub(r"[^\w\s-]", "", self._normalize_tr(self.name))
            parts = [p for p in clean.split() if len(p) > 1]
            if len(parts) >= 2:
                f, l = parts[0], parts[-1]
                for c in [f"{f}{l}", f"{f}.{l}", f"{f}_{l}", f"{f[0]}{l}", f"{f}{l[0]}", f"{f}-{l}"]:
                    if c not in ordered:
                        ordered.append(c)
            elif len(parts) == 1:
                ordered.append(parts[0])
        return ordered[:6]

    def _add_finding(self, engine, wave, title, url, snippet, scraped_text="", parent_node="ROOT"):
        if self.stop_event.is_set():
            return
        u_clean = (url or "").strip()
        with self.lock:
            self.findings.append({
                "engine": engine,
                "wave": wave,
                "title": (title or "Başlıksız Bulgu").strip(),
                "url": u_clean,
                "snippet": (snippet or "").strip(),
                "scraped_text": scraped_text[:1600] if scraped_text else "",
                "parent_node": parent_node,
            })
        if u_clean.startswith("http"):
            self._record_entity("urls", u_clean, wave, engine, u_clean, title)

    # ------------------------------------------------------------------
    # SAYFA İÇİ DERİN KAZIMA
    # ------------------------------------------------------------------
    def _extract_jsonld_person_hints(self, soup):
        """Sayfadaki açık JSON-LD (schema.org Person/ProfilePage/Org) alanlarını çıkarır."""
        hints = []
        keep_keys = ("name", "alternateName", "jobTitle", "worksFor", "alumniOf", "email", "telephone", "sameAs", "url", "description", "address")

        def _walk(obj):
            if isinstance(obj, list):
                for el in obj[:15]:
                    _walk(el)
            elif isinstance(obj, dict):
                if "@graph" in obj:
                    _walk(obj["@graph"])
                for k in keep_keys:
                    val = obj.get(k)
                    if not val:
                        continue
                    if isinstance(val, str):
                        s = val.strip()
                        if 2 <= len(s) <= 220:
                            hints.append(f"{k}:{s}")
                    elif isinstance(val, list):
                        flat = [str(v).strip() for v in val[:8] if isinstance(v, str) and v.strip()]
                        if flat:
                            hints.append(f"{k}:{', '.join(flat)}")
                    elif isinstance(val, dict):
                        nm = val.get("name") or val.get("addressLocality") or val.get("url")
                        if isinstance(nm, str) and nm.strip():
                            hints.append(f"{k}:{nm.strip()}")

        for sc in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)}):
            raw = (sc.string or sc.get_text() or "").strip()
            if not raw:
                continue
            try:
                _walk(json.loads(raw))
            except Exception:
                continue
        return list(dict.fromkeys(hints))[:18]

    def _scrape_page_content(self, url):
        """Açık HTML başlık/meta/JSON-LD/header-footer/mailto-tel/rel=me verilerini kişi odaklı çıkarır."""
        if not self.deep_scrape or not url or not url.startswith("http"):
            return ""
        skip_ext = (".pdf", ".xlsx", ".docx", ".zip", ".jpg", ".jpeg", ".png", ".gif", ".mp4", ".mp3", ".svg", ".webp")
        if url.lower().split("?")[0].endswith(skip_ext):
            return ""
        with self.lock:
            if url in self.scraped_urls:
                return ""
            self.scraped_urls.add(url)
        try:
            resp = requests.get(url, headers=self.headers, timeout=7, allow_redirects=True)
            ctype = resp.headers.get("Content-Type", "").lower()
            if resp.status_code != 200 or "text/html" not in ctype:
                return ""
            # Türkçe karakter bozulmalarını önlemek için encoding düzeltmesi
            if resp.encoding and resp.encoding.lower() in ("iso-8859-1", "latin-1") and resp.apparent_encoding:
                resp.encoding = resp.apparent_encoding
            soup = BeautifulSoup(resp.text, "html.parser")

            sections = []

            # 1) HTTP response header ipuçları (yalnızca açık teknik/kimlik başlıkları)
            hdr_parts = []
            for hk in ("Last-Modified", "Link"):
                hv = resp.headers.get(hk)
                if hv:
                    hdr_parts.append(f"{hk}: {hv.strip()[:160]}")
            if hdr_parts:
                sections.append("[HTTP] " + " | ".join(hdr_parts))

            # 2) Rich <meta> etiketleri (OpenGraph, Twitter, author, profile, description)
            meta_attrs_list = (
                {"name": "description"},
                {"name": "author"},
                {"name": "keywords"},
                {"property": "og:title"},
                {"property": "og:description"},
                {"property": "og:site_name"},
                {"property": "article:author"},
                {"property": "profile:username"},
                {"property": "profile:first_name"},
                {"property": "profile:last_name"},
                {"name": "twitter:title"},
                {"name": "twitter:description"},
                {"name": "twitter:creator"},
            )
            meta_parts = []
            for attrs in meta_attrs_list:
                m = soup.find("meta", attrs=attrs)
                if m and m.get("content"):
                    val = m["content"].strip()
                    if val and val not in meta_parts:
                        meta_parts.append(val[:220])
            if meta_parts:
                sections.append("[META] " + " | ".join(meta_parts[:8]))

            # 3) JSON-LD (schema.org Person/ProfilePage/Organization)
            jsonld_hints = self._extract_jsonld_person_hints(soup)
            if jsonld_hints:
                sections.append("[JSON-LD] " + " | ".join(jsonld_hints))

            # 4) Açık rel="me"/rel="author" profil linkleri ve mailto:/tel: iletişim linkleri
            contact_links = []
            rel_links = []
            for a in soup.find_all("a", href=True):
                href = (a.get("href") or "").strip()
                low_h = href.lower()
                if low_h.startswith("mailto:") or low_h.startswith("tel:"):
                    cval = href.split("?", 1)[0]
                    if cval not in contact_links:
                        contact_links.append(cval)
                rel_attr = a.get("rel") or []
                rel_set = {r.lower() for r in rel_attr} if isinstance(rel_attr, list) else {str(rel_attr).lower()}
                if ("me" in rel_set or "author" in rel_set) and href.startswith("http"):
                    if href not in rel_links:
                        rel_links.append(href)
            if contact_links:
                sections.append("[İLETİŞİM] " + " | ".join(contact_links[:6]))
            if rel_links:
                sections.append("[BAĞLI PROFİL] " + " | ".join(rel_links[:6]))

            # 5) <header> ve <footer> içindeki kısa kimlik/iletişim metinleri
            hf_texts = []
            for tag in soup.find_all(["header", "footer"]):
                t_txt = " ".join(tag.get_text(separator=" ").split())
                if t_txt:
                    hf_texts.append(t_txt[:220])
            if hf_texts:
                sections.append("[HEADER/FOOTER] " + " | ".join(hf_texts[:2]))

            # 6) Ana gövde metni
            for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
                tag.decompose()
            body_text = " ".join(soup.get_text(separator=" ").split())
            if body_text:
                sections.append(body_text)

            return " | ".join(sections)[:2400]
        except Exception:
            return ""

    # ------------------------------------------------------------------
    # 8 ARAMA MOTORLU KASKAD (GOOGLE + STARTPAGE + BRAVE + DDGS + DDG HTML/LITE + BING + YAHOO)
    # ------------------------------------------------------------------
    def _search_via_google_direct(self, query, max_results=10):
        try:
            params = {
                "q": query,
                "num": str(max_results),
                "hl": "tr" if "TR" in self.region_mode else "en",
                "gl": "TR" if "TR" in self.region_mode else "US",
            }
            resp = requests.get("https://www.google.com/search", params=params, headers=self.headers, timeout=10)
            if resp.status_code != 200 or "unusual traffic" in resp.text.lower():
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for div in soup.select("div.g, div.MjjYud"):
                a_tag = div.select_one("a[href]")
                h3 = div.select_one("h3")
                if not a_tag or not h3:
                    continue
                href = a_tag.get("href", "")
                if href.startswith("/url?"):
                    parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                    href = parsed.get("q", [""])[0]
                if not href.startswith("http") or "google.com" in href:
                    continue
                snip_el = div.select_one("div.VwiC3b, span.aCOpRe, div.IsZvec")
                snip = snip_el.get_text(" ", strip=True) if snip_el else ""
                out.append({"title": h3.get_text(strip=True), "url": href, "body": snip})
                if len(out) >= max_results:
                    break
            return out
        except Exception:
            return []

    def _search_via_startpage(self, query, max_results=10):
        """Startpage Google sonuçlarını proxy olarak sunar (Instagram / TR gönderilerinde çok etkilidir)."""
        try:
            resp = requests.post(
                "https://www.startpage.com/sp/search",
                data={"query": query, "lui": "turkish" if "TR" in self.region_mode else "english", "language": "turkce" if "TR" in self.region_mode else "english"},
                headers=self.headers,
                timeout=11,
            )
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for item in soup.select("div.result, div.w-gl__result")[:max_results]:
                a_tag = item.select_one("a.result-title, a.w-gl__result-title, a.result-link")
                p_tag = item.select_one("p.description, p.w-gl__description")
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                if href.startswith("http") and "startpage.com" not in href:
                    out.append({"title": a_tag.get_text(strip=True), "url": href, "body": p_tag.get_text(" ", strip=True) if p_tag else ""})
            return out
        except Exception:
            return []

    def _search_via_brave(self, query, max_results=10):
        try:
            params = {"q": query, "source": "web"}
            if "TR" in self.region_mode:
                params["country"] = "tr"
            resp = requests.get("https://search.brave.com/search", params=params, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for card in soup.select("div.snippet, div[data-type='web']")[:max_results]:
                a_tag = card.select_one("a[href^='http']")
                title_el = card.select_one("div.title, span.title, .snippet-title")
                desc_el = card.select_one("div.snippet-description, p.snippet-description")
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                if href.startswith("http") and "brave.com" not in href:
                    title = title_el.get_text(strip=True) if title_el else a_tag.get_text(strip=True)
                    out.append({"title": title, "url": href, "body": desc_el.get_text(" ", strip=True) if desc_el else ""})
            return out
        except Exception:
            return []

    def _search_via_ddgs(self, query, max_results=8, region="tr-tr"):
        if DDGS_CLASS is None:
            return []
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with DDGS_CLASS() as ddgs:
                    raw = list(ddgs.text(query, region=region, max_results=max_results))
            return [
                {"title": r.get("title", ""), "url": r.get("href") or r.get("url") or "", "body": r.get("body", "") or r.get("snippet", "")}
                for r in raw if (r.get("href") or r.get("url") or "").startswith("http")
            ]
        except Exception:
            return []

    def _search_via_ddg_html(self, query, max_results=8):
        try:
            resp = requests.post("https://html.duckduckgo.com/html/", data={"q": query, "kl": "tr-tr" if "TR" in self.region_mode else "wt-wt"}, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for res in soup.select(".result")[:max_results]:
                a_tag, snip = res.select_one("a.result__a"), res.select_one(".result__snippet")
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                if "uddg=" in href:
                    href = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("uddg", [href])[0]
                if href.startswith("http"):
                    out.append({"title": a_tag.get_text(strip=True), "url": href, "body": snip.get_text(strip=True) if snip else ""})
            return out
        except Exception:
            return []

    def _search_via_ddg_lite(self, query, max_results=8):
        try:
            resp = requests.post("https://lite.duckduckgo.com/lite/", data={"q": query, "kl": "tr-tr" if "TR" in self.region_mode else "wt-wt"}, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for a_tag in soup.select("a.result-link")[:max_results]:
                href = a_tag.get("href", "")
                if "uddg=" in href:
                    href = urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("uddg", [href])[0]
                if href.startswith("http"):
                    out.append({"title": a_tag.get_text(strip=True), "url": href, "body": ""})
            return out
        except Exception:
            return []

    def _search_via_bing_html(self, query, max_results=8):
        try:
            params = {"q": query, "setlang": "tr-TR", "cc": "TR" if "TR" in self.region_mode else ""}
            resp = requests.get("https://www.bing.com/search", params=params, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for li in soup.select("li.b_algo")[:max_results]:
                a_tag, p_tag = li.select_one("h2 a"), (li.select_one(".b_caption p") or li.select_one("p"))
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                if href.startswith("http"):
                    out.append({"title": a_tag.get_text(strip=True), "url": href, "body": p_tag.get_text(strip=True) if p_tag else ""})
            return out
        except Exception:
            return []

    def _search_via_yahoo_html(self, query, max_results=8):
        try:
            resp = requests.get("https://search.yahoo.com/search", params={"p": query}, headers=self.headers, timeout=10)
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            out = []
            for div in soup.select("div.dd.algo")[:max_results]:
                a_tag, p_tag = div.select_one("h3.title a"), div.select_one("div.compText p")
                if not a_tag:
                    continue
                href = a_tag.get("href", "")
                if "RU=" in href:
                    m = re.search(r"/RU=([^/]+)/", href)
                    if m:
                        href = urllib.parse.unquote(m.group(1))
                if href.startswith("http") and "yahoo.com" not in href:
                    out.append({"title": a_tag.get_text(strip=True), "url": href, "body": p_tag.get_text(strip=True) if p_tag else ""})
            return out
        except Exception:
            return []

    def _run_web_query(self, query, max_results=10):
        results, seen = [], set()
        region = "tr-tr" if "TR" in self.region_mode else "wt-wt"

        def _merge(src_name, items):
            for it in items:
                uk = it["url"].rstrip("/").lower()
                if uk and uk not in seen:
                    seen.add(uk)
                    results.append((src_name, it))

        # 1. Google Direct & Startpage (Google Proxy) — Instagram/Dershane paylaşımlarını en iyi bunlar yakalar
        _merge("Google", self._search_via_google_direct(query, max_results=max_results))
        if len(results) < 5:
            _merge("Startpage", self._search_via_startpage(query, max_results=max_results))

        # 2. Brave Search
        if len(results) < 6:
            _merge("Brave", self._search_via_brave(query, max_results=max_results))

        # 3. DDGS
        if len(results) < 7:
            d_res = self._search_via_ddgs(query, max_results=max_results, region=region)
            if not d_res and region == "tr-tr":
                d_res = self._search_via_ddgs(query, max_results=max_results, region="wt-wt")
            _merge("DDGS", d_res)

        # 4. DDG HTML & Lite
        if len(results) < 6:
            _merge("DDG HTML", self._search_via_ddg_html(query, max_results=max_results))
        if len(results) < 6:
            _merge("DDG Lite", self._search_via_ddg_lite(query, max_results=max_results))

        # 5. Bing & Yahoo
        if len(results) < 8:
            _merge("Bing", self._search_via_bing_html(query, max_results=max_results))
        if len(results) < 8:
            _merge("Yahoo", self._search_via_yahoo_html(query, max_results=max_results))

        return results

    # ------------------------------------------------------------------
    # 8 AÇIK API MODÜLÜ
    # ------------------------------------------------------------------
    def _enrich_github_user(self, login, wave_label):
        low = login.lower()
        with self.lock:
            if low in self.processed_github:
                return
            self.processed_github.add(low)
        try:
            r = requests.get(f"https://api.github.com/users/{urllib.parse.quote(login)}", headers={"User-Agent": "NexusSupreme-OSINT/4.0", "Accept": "application/vnd.github+json"}, timeout=8)
            if r.status_code != 200:
                return
            d = r.json()
            url = d.get("html_url", f"https://github.com/{login}")
            parts = [f"{lbl}: {d[k]}" for k, lbl in (("name", "İsim"), ("company", "Şirket"), ("location", "Konum"), ("bio", "Biyo"), ("blog", "Web"), ("email", "E-posta"), ("twitter_username", "X/Twitter")) if d.get(k)]
            self._add_finding("GitHub API", wave_label, f"GitHub Profili: {login}", url, " | ".join(parts), "", f"user:{low}")
            if d.get("name"):
                self._record_entity("names", d["name"], wave_label, "GitHub API", url, f"GitHub @{login}")
                self._record_pivot(wave_label, "GitHub API", f"@{login}", "İsim", d["name"], url, "GitHub profil adı")
            if d.get("email"):
                em = d["email"].lower()
                self._record_entity("emails", em, wave_label, "GitHub API", url, f"GitHub @{login}")
                self._record_pivot(wave_label, "GitHub API", f"@{login}", "E-posta", em, url, "GitHub açık e-posta")
            if d.get("twitter_username"):
                tw = d["twitter_username"].lstrip("@").lower()
                self._record_entity("usernames", tw, wave_label, "GitHub API", f"https://x.com/{tw}", f"GitHub @{login}")
                self._record_pivot(wave_label, "GitHub API", f"@{login}", "Kullanıcı Adı", tw, url, "GitHub bağlantılı X")
            if d.get("blog"):
                blog_u = d["blog"] if d["blog"].startswith("http") else f"https://{d['blog']}"
                self._record_entity("urls", blog_u, wave_label, "GitHub API", blog_u, f"GitHub @{login}")
                self._record_pivot(wave_label, "GitHub API", f"@{login}", "Web/Domain", blog_u, url, "GitHub kişisel web sitesi")
        except Exception:
            pass

    def _enrich_gravatar(self, email, wave_label):
        em_l = email.lower().strip()
        with self.lock:
            if em_l in self.processed_gravatar:
                return
            self.processed_gravatar.add(em_l)
        try:
            h = hashlib.md5(em_l.encode("utf-8")).hexdigest()
            r = requests.get(f"https://en.gravatar.com/{h}.json", headers=self.headers, timeout=8)
            if r.status_code != 200:
                return
            entries = r.json().get("entry", [])
            if not entries:
                return
            e = entries[0]
            prof_url = e.get("profileUrl", f"https://gravatar.com/{h}")
            dname, pref, about, loc = e.get("displayName", ""), e.get("preferredUsername", ""), e.get("aboutMe", ""), e.get("currentLocation", "")
            self._add_finding("Gravatar API", wave_label, f"Gravatar Profili ({em_l})", prof_url, f"Ad: {dname} | Nick: {pref} | Konum: {loc} | Hakkında: {about}", "", f"email:{em_l}")
            if dname:
                self._record_entity("names", dname, wave_label, "Gravatar API", prof_url, f"{em_l} Gravatar")
                self._record_pivot(wave_label, "Gravatar API", em_l, "İsim", dname, prof_url, "Gravatar profil adı")
            if pref:
                self._record_entity("usernames", pref.lower(), wave_label, "Gravatar API", prof_url, f"{em_l} Gravatar")
                self._record_pivot(wave_label, "Gravatar API", em_l, "Kullanıcı Adı", pref.lower(), prof_url, "Gravatar kullanıcı adı")
            for acc in e.get("accounts", []):
                if acc.get("url"):
                    self._add_finding("Gravatar API", wave_label, f"Gravatar Bağlantı: {acc.get('shortname', '')}", acc["url"], f"{em_l} bağlı hesabı", "", f"email:{em_l}")
                    self._record_pivot(wave_label, "Gravatar API", em_l, "Platform", acc["url"], prof_url, "Gravatar bağlı hesapları")
        except Exception:
            pass

    def _search_public_apis(self, query_text, wave_label):
        found, q_enc = 0, urllib.parse.quote_plus(query_text)
        try:
            r = requests.get(f"https://api.github.com/search/users?q={q_enc}&per_page=5", headers={"User-Agent": "NexusSupreme-OSINT/4.0", "Accept": "application/vnd.github+json"}, timeout=8)
            if r.status_code == 200:
                for u in r.json().get("items", []):
                    if u.get("login"):
                        found += 1
                        self._enrich_github_user(u["login"], wave_label)
        except Exception:
            pass
        for lang in ("tr", "en"):
            try:
                r = requests.get(f"https://{lang}.wikipedia.org/w/api.php?action=opensearch&search={q_enc}&limit=3&format=json", headers=self.headers, timeout=7)
                if r.status_code == 200 and len(r.json()) >= 4:
                    arr = r.json()
                    for title, desc, url in zip(arr[1], arr[2], arr[3]):
                        if url.startswith("http"):
                            found += 1
                            self._add_finding(f"Wikipedia ({lang.upper()})", wave_label, title, url, desc or "Ansiklopedi kaydı", "", "ROOT")
            except Exception:
                pass
        try:
            r = requests.get(f"https://hn.algolia.com/api/v1/search?query={q_enc}&hitsPerPage=4", timeout=7)
            if r.status_code == 200:
                for hit in r.json().get("hits", []):
                    title = hit.get("title") or hit.get("story_title") or ""
                    url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"
                    if title and url:
                        found += 1
                        self._add_finding("Hacker News API", wave_label, title, url, f"Yazar: {hit.get('author', '?')}", "", "ROOT")
        except Exception:
            pass
        try:
            r = requests.get(f"https://www.reddit.com/search.json?q={q_enc}&limit=4", headers={"User-Agent": "NexusSupreme-OSINT/4.0"}, timeout=8)
            if r.status_code == 200:
                for child in r.json().get("data", {}).get("children", []):
                    d = child.get("data", {})
                    if d.get("title") and d.get("permalink"):
                        found += 1
                        self._add_finding("Reddit API", wave_label, d["title"], f"https://www.reddit.com{d['permalink']}", f"r/{d.get('subreddit', '')} | u/{d.get('author', '')} | {(d.get('selftext') or '')[:220]}", "", "ROOT")
        except Exception:
            pass
        try:
            r = requests.get(f"https://pub.orcid.org/v3.0/search/?q={q_enc}&rows=3", headers={"Accept": "application/json", "User-Agent": "NexusSupreme-OSINT/4.0"}, timeout=8)
            if r.status_code == 200:
                for item in r.json().get("result", [])[:3]:
                    oid = item.get("orcid-identifier", {}).get("path", "")
                    if oid:
                        found += 1
                        self._add_finding("ORCID API", wave_label, f"ORCID Akademik Profil ({query_text})", f"https://orcid.org/{oid}", f"ORCID ID: {oid}", "", "ROOT")
        except Exception:
            pass
        if " " in query_text:
            try:
                r = requests.get(f"https://api.crossref.org/works?query.author={q_enc}&rows=3", headers={"User-Agent": "NexusSupreme-OSINT/4.0"}, timeout=8)
                if r.status_code == 200:
                    for it in r.json().get("message", {}).get("items", [])[:3]:
                        title = (it.get("title") or [""])[0]
                        url = it.get("URL", "")
                        if title and url:
                            found += 1
                            self._add_finding("Crossref API", wave_label, f"Yayın: {title[:120]}", url, f"Tür: {it.get('type', '')} | Yayıncı: {it.get('publisher', '')}", "", "ROOT")
            except Exception:
                pass
        return found

    def _check_keybase_user(self, username, wave_label):
        try:
            r = requests.get(f"https://keybase.io/_/api/1.0/user/lookup.json?usernames={urllib.parse.quote(username)}", timeout=7)
            if r.status_code == 200:
                them = r.json().get("them", [])
                if them and them[0]:
                    prof = them[0].get("profile", {}) or {}
                    url = f"https://keybase.io/{username}"
                    fname, bio = prof.get("full_name", ""), prof.get("bio", "")
                    self._add_finding("Keybase API", wave_label, f"Keybase: {username}", url, f"İsim: {fname} | Biyo: {bio}", "", f"user:{username}")
                    if fname:
                        self._record_entity("names", fname, wave_label, "Keybase API", url, f"Keybase @{username}")
                        self._record_pivot(wave_label, "Keybase API", f"@{username}", "İsim", fname, url, "Keybase profil adı")
        except Exception:
            pass

    # ------------------------------------------------------------------
    # ARAÇ MODÜLLERİ
    # ------------------------------------------------------------------
    def task_dork_engine(self, wave_label, extra_targets=None):
        self.set_tool_status("Dork + API", "Çalışıyor...")
        targets = extra_targets if extra_targets else [x for x in [self.name, self.username, self.phone, self.email, self.domain] if x]
        if not targets:
            self.set_tool_status("Dork + API", "Atlandı")
            return

        queries = []
        for t in targets:
            # Geniş + kesin ana aramalar (Google/Startpage/Brave/DDG/Bing/Yahoo hepsinde)
            queries.append(f"{t}")
            queries.append(f'"{t}"')
            # Her sosyal medya için AYRI odak sorgusu (büyük OR zincirleri sonuç kaybeder!)
            queries.append(f'site:instagram.com "{t}"')
            queries.append(f'site:instagram.com/p "{t}"')
            queries.append(f'site:instagram.com {t}')
            queries.append(f'site:instagram.com/reel "{t}"')
            queries.append(f'site:facebook.com "{t}"')
            queries.append(f'site:x.com "{t}"')
            queries.append(f'site:twitter.com "{t}"')
            queries.append(f'site:linkedin.com "{t}"')
            queries.append(f'site:tiktok.com "{t}"')
            queries.append(f'site:youtube.com "{t}"')
            queries.append(f'site:github.com "{t}"')
            queries.append(f'site:medium.com "{t}"')
            queries.append(f'site:reddit.com "{t}"')
            queries.append(f'site:eksisozluk.com "{t}"')
            queries.append(f'site:donanimhaber.com "{t}"')
            queries.append(f'site:sikayetvar.com "{t}"')
            queries.append(f'"{t}" filetype:pdf')
            queries.append(f'"{t}" filetype:docx OR filetype:xlsx')
            # Genişletilmiş kişi odaklı açık web & biyografi / yayın / portföy / TR forum sorguları
            queries.append(f'"{t}" (haber OR röportaj OR biyografi OR hakkında OR kimdir OR CV OR özgeçmiş)')
            queries.append(f'"{t}" (iletişim OR contact OR bio OR linktree OR "about me")')
            queries.append(f'"{t}" -site:instagram.com -site:facebook.com -site:tiktok.com -site:spotify.com -site:adobe.com')
            queries.append(f'site:linktr.ee "{t}"')
            queries.append(f'site:scholar.google.com "{t}"')
            queries.append(f'site:researchgate.net "{t}"')
            queries.append(f'site:academia.edu "{t}"')
            queries.append(f'site:dergipark.org.tr "{t}"')
            queries.append(f'site:behance.net "{t}"')
            queries.append(f'site:stackoverflow.com "{t}"')
            queries.append(f'site:gitlab.com "{t}"')
            queries.append(f'site:substack.com "{t}"')
            queries.append(f'site:technopat.net "{t}"')
            queries.append(f'site:r10.net "{t}"')
            queries.append(f'site:kariyer.net "{t}"')
            queries.append(f'site:kizlarsoruyor.com "{t}"')

        # Okul, dershane, mezuniyet, derece duyuruları için özel TR sorguları
        if self.name and not extra_targets:
            queries.append(f'"{self.name}" (dershane OR okul OR lise OR üniversite OR mezun OR derece OR tebrik)')
            queries.append(f'{self.name} instagram')

        if self.phone and not extra_targets:
            _, variants = analyze_phone_locally(self.phone)
            for v in variants[:4]:
                queries.append(f'"{v}"')

        if not extra_targets and len(targets) >= 2:
            queries.append(" ".join([f'"{t}"' for t in targets[:3]]))

        for kw in self.keywords:
            if self.name:
                queries.append(f'"{self.name}" "{kw}"')
                queries.append(f"{self.name} {kw}")
            if self.username:
                queries.append(f'"{self.username}" "{kw}"')
            if self.phone:
                queries.append(f'"{self.phone}" "{kw}"')

        unique_q = list(dict.fromkeys(queries))
        self.log(f"[{wave_label} | Dork+API] {len(unique_q)} detaylı sosyal medya/web sorgusu + 8 arama motoru + 8 açık API başlatıldı...")

        count, scraped_count, combo_scraped = 0, 0, 0
        max_general_scrape, max_combo_scrape = 160, 60
        kw_lowers = [self._normalize_tr(kw) for kw in self.keywords if kw.strip()]
        relevance_terms = [
            self._normalize_tr(x)
            for x in ([self.name, self.username, self.email, self.domain] + list(self.keywords))
            if x and len(x.strip()) >= 2
        ]
        if self.name:
            for part in self._normalize_tr(self.name).split():
                if len(part) >= 3 and part not in relevance_terms:
                    relevance_terms.append(part)
        if self.phone and len(re.sub(r"[^\d]", "", self.phone)) >= 10:
            relevance_terms.append(re.sub(r"[^\d]", "", self.phone)[-10:])
        multi_target_combo_q = " ".join([f'"{t}"' for t in targets[:3]]) if (not extra_targets and len(targets) >= 2) else None
        backend_hits = {"Google": 0, "Startpage": 0, "Brave": 0, "DDGS": 0, "DDG HTML": 0, "DDG Lite": 0, "Bing": 0, "Yahoo": 0, "API": 0}

        for t in targets[:3]:
            if self.stop_event.is_set():
                break
            if "@" in t:
                self._enrich_gravatar(t, wave_label)
            else:
                api_cnt = self._search_public_apis(t, wave_label)
                count += api_cnt
                backend_hits["API"] += api_cnt

        for q in unique_q:
            if self.stop_event.is_set():
                break
            try:
                hits = self._run_web_query(q, max_results=10)
                q_low = self._normalize_tr(q)
                is_combo = (multi_target_combo_q and q == multi_target_combo_q) or any(kl in q_low for kl in kw_lowers)
                per_q_limit = 7
                q_scraped = 0
                for src, r in hits:
                    url = r.get("url", "")
                    scraped = ""
                    # İlk 3 siteyi her zaman kazı; 4–7 arası sitelerde TR/büyük-küçük harf duyarsız eşleşme varsa kazı
                    preview_blob = self._normalize_tr(f"{r.get('title', '')} {r.get('body', '')} {url}")
                    has_target_hint = is_combo or any(rt in preview_blob for rt in relevance_terms)
                    within_quota = (
                        (is_combo and combo_scraped < max_combo_scrape)
                        or (scraped_count < max_general_scrape)
                    )
                    can_scrape = (
                        self.deep_scrape
                        and q_scraped < per_q_limit
                        and within_quota
                        and (q_scraped < 3 or has_target_hint)
                    )
                    if can_scrape:
                        scraped = self._scrape_page_content(url)
                        if scraped:
                            q_scraped += 1
                            scraped_count += 1
                            if is_combo:
                                combo_scraped += 1
                    count += 1
                    backend_hits[src] = backend_hits.get(src, 0) + 1
                    self._add_finding(f"Web ({src})", wave_label, r.get("title"), url, r.get("body"), scraped, "ROOT")
                time.sleep(0.18)
            except Exception as e:
                self.log(f"[Dork] Sorgu uyarısı ({q}): {e}")

        self.set_tool_status("Dork + API", f"Tamam ({count})")
        summary = ", ".join([f"{k}:{v}" for k, v in backend_hits.items() if v > 0]) or "0"
        self.log(f"[{wave_label} | Dork] Toplam {count} sonuç | Kazınan: {scraped_count} | Dağılım -> {summary}")

    def task_maigret(self, target_user, wave_label):
        """Dayanıklı Maigret: sürüm uyuşmazlıklarını aşar, cwd ve reports/ içinde JSON arar, gerçek hatayı günlüğe yazar."""
        if not target_user:
            return
        cmd_base, _ = self.tm.get_python_tool_cmd("maigret", ["maigret"])
        if not cmd_base:
            self.set_tool_status("Maigret", "Yüklü Değil")
            return

        self.set_tool_status("Maigret", f"Taranıyor ({target_user})")
        self.log(f"[{wave_label} | Maigret] '{target_user}' taranıyor...")
        os.makedirs(REPORTS_DIR, exist_ok=True)
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["NO_COLOR"] = "1"
        start_ts = time.time()

        # Farklı Maigret sürümlerinde çalışan komut varyantları
        variants = [
            cmd_base + [target_user, "--json", "simple", "--timeout", "8", "--no-progressbar"],
            cmd_base + [target_user, "-J", "simple", "--timeout", "8"],
            cmd_base + [target_user, "--timeout", "8"],
        ]

        tmp_maigret_dir = tempfile.mkdtemp(prefix="nexus_maigret_")
        res = None
        last_err = ""
        for idx, cmd in enumerate(variants):
            try:
                res = subprocess.run(
                    cmd,
                    cwd=tmp_maigret_dir,
                    capture_output=True,
                    text=True,
                    timeout=170,
                    encoding="utf-8",
                    errors="replace",
                    stdin=subprocess.DEVNULL,
                    env=env,
                )
                combined_err = strip_ansi((res.stderr or "") + "\n" + (res.stdout or "")).strip()
                if res.returncode == 0 or "http" in combined_err:
                    break
                last_err = combined_err
                if idx < len(variants) - 1 and any(k in combined_err.lower() for k in ("unrecognized", "usage:", "error: argument", "no such option")):
                    continue
                break
            except Exception as exc:
                last_err = str(exc)
                continue

        found = 0
        # Rapor dosyasını önce geçici klasörde, yedek olarak REPORTS_DIR / APP_DIR / cwd içinde ara
        json_candidates = []
        cleanup_paths = []
        for search_dir in (tmp_maigret_dir, REPORTS_DIR, APP_DIR, os.getcwd()):
            if os.path.isdir(search_dir):
                for fp in glob.glob(os.path.join(search_dir, f"*report*{target_user}*.json")):
                    try:
                        if os.path.getmtime(fp) >= start_ts - 5:
                            if fp not in json_candidates:
                                json_candidates.append(fp)
                            if search_dir != tmp_maigret_dir:
                                cleanup_paths.append(fp)
                    except Exception:
                        pass
                # Maigret'in aynı anda ürettiği diğer ham/boş report_*.json dosyalarını da temizlik listesine al
                if search_dir != tmp_maigret_dir:
                    for fp in glob.glob(os.path.join(search_dir, "report_*_simple.json")):
                        try:
                            if os.path.getmtime(fp) >= start_ts - 5 and fp not in cleanup_paths:
                                cleanup_paths.append(fp)
                        except Exception:
                            pass

        seen_u = set()
        for r_path in json_candidates:
            try:
                with open(r_path, "r", encoding="utf-8", errors="replace") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                for site, info in data.items():
                    if isinstance(info, dict) and info.get("status", {}).get("status") == "Claimed":
                        u_url = info.get("url_user", "")
                        if u_url and u_url.lower() not in seen_u:
                            seen_u.add(u_url.lower())
                            found += 1
                            meta = info.get("status", {}).get("ids", {}) or {}
                            scraped = self._scrape_page_content(u_url) if found <= 10 else ""
                            self._add_finding("Maigret", wave_label, f"{site} ({target_user})", u_url, f"Platform: {site} | Meta: {meta}", scraped, f"user:{target_user}")
                            self._add_node(f"site:{site}:{target_user}", site, "platform")
                            self._add_edge(f"user:{target_user}", f"site:{site}:{target_user}", "Hesap")
                            self._record_pivot(wave_label, "Maigret", f"@{target_user}", "Platform", f"{site}: {u_url}", u_url, "Maigret taraması")
                            if isinstance(meta, dict):
                                for mk in ("fullname", "name", "username"):
                                    mv = meta.get(mk)
                                    if mv and isinstance(mv, str) and len(mv.strip()) >= 3:
                                        self._record_entity("usernames" if mk == "username" else "names", mv.strip(), wave_label, "Maigret", u_url, f"{site} meta")
            except Exception:
                continue

        if found == 0 and res is not None:
            out_clean = strip_ansi(res.stdout or "")
            for line in out_clean.splitlines():
                if "[+]" in line and "http" in line:
                    for u in re.findall(r"https?://[^\s\"'>\]]+", line):
                        uk = u.rstrip(".,)").lower()
                        if uk not in seen_u:
                            seen_u.add(uk)
                            found += 1
                            self._add_finding("Maigret", wave_label, f"Maigret ({target_user})", u.rstrip(".,)"), line.strip()[:220], "", f"user:{target_user}")

        # Ham Maigret JSON artıklarını otomatik temizle (reports/ klasörü sadece okunabilir uygulama raporu tutsun)
        for cp in cleanup_paths:
            try:
                if os.path.exists(cp):
                    os.remove(cp)
            except Exception:
                pass
        try:
            shutil.rmtree(tmp_maigret_dir, ignore_errors=True)
        except Exception:
            pass

        if found == 0 and res is not None and res.returncode != 0:
            self.set_tool_status("Maigret", "Hata")
            tail = (last_err or strip_ansi(res.stderr or "")).strip().splitlines()
            short_err = tail[-1][:200] if tail else f"Çıkış kodu {res.returncode}"
            self.log(f"[{wave_label} | Maigret] Hata detayı: {short_err}")
        else:
            self.set_tool_status("Maigret", f"Tamam ({found})")
            self.log(f"[{wave_label} | Maigret] '{target_user}' -> {found} profil bulundu.")

    def task_sherlock(self, target_user, wave_label):
        if not target_user:
            return
        cmd_base, _ = self.tm.get_python_tool_cmd("sherlock", ["sherlock_project", "sherlock"])
        if not cmd_base:
            self.set_tool_status("Sherlock", "Yüklü Değil")
            return
        self.set_tool_status("Sherlock", f"Taranıyor ({target_user})")
        out_f = os.path.join(REPORTS_DIR, f"sherlock_{target_user}_{int(time.time())}.txt")
        try:
            cmd = cmd_base + [target_user, "--timeout", "6", "--output", out_f, "--print-found"]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=110, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
            found = 0
            if os.path.exists(out_f):
                with open(out_f, "r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        line_s = strip_ansi(line).strip()
                        if line_s.startswith("http"):
                            found += 1
                            self._add_finding("Sherlock", wave_label, f"Sherlock ({target_user})", line_s, f"Doğrulanmış hesap: {line_s}", "", f"user:{target_user}")
                            dom = urllib.parse.urlparse(line_s).netloc.replace("www.", "")
                            if dom:
                                self._add_node(f"site:{dom}:{target_user}", dom, "platform")
                                self._add_edge(f"user:{target_user}", f"site:{dom}:{target_user}", "Sherlock")
                            self._record_pivot(wave_label, "Sherlock", f"@{target_user}", "Platform", line_s, line_s, "Sherlock doğrulaması")
                try:
                    os.remove(out_f)
                except Exception:
                    pass
            elif res.stdout:
                for u in re.findall(r"https?://[^\s\"']+", strip_ansi(res.stdout)):
                    found += 1
                    self._add_finding("Sherlock", wave_label, f"Sherlock ({target_user})", u, f"Doğrulanmış hesap: {u}", "", f"user:{target_user}")
            self.set_tool_status("Sherlock", f"Tamam ({found})")
            self.log(f"[{wave_label} | Sherlock] '{target_user}' -> {found} profil bulundu.")
        except Exception as e:
            self.set_tool_status("Sherlock", "Hata")
            self.log(f"[Sherlock] Uyarı: {e}")

    def _parse_blackbird_results_dir(self, start_ts, target, wave_label, parent):
        found = 0
        res_dir = os.path.join(BLACKBIRD_DIR, "results")
        if not os.path.isdir(res_dir):
            return 0
        for pat in ("**/*.json", "**/*.csv", "**/*.txt"):
            for fpath in glob.glob(os.path.join(res_dir, pat), recursive=True):
                try:
                    if os.path.getmtime(fpath) < start_ts - 2:
                        continue
                    if fpath.endswith(".json"):
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            raw = json.load(f)
                        items = raw if isinstance(raw, list) else (raw.get("sites", []) if isinstance(raw, dict) else [])
                        for it in items:
                            if isinstance(it, dict):
                                url = it.get("url") or it.get("uri_pretty") or ""
                                if url.startswith("http") and str(it.get("status", "")).upper() in ("FOUND", "CLAIMED", "TRUE", ""):
                                    found += 1
                                    name = it.get("name") or it.get("app") or "Blackbird"
                                    self._add_finding("Blackbird", wave_label, f"{name} ({target})", url, f"Blackbird JSON | {name}", "", parent)
                                    self._record_pivot(wave_label, "Blackbird", target, "Platform", url, url, "Blackbird results JSON")
                    elif fpath.endswith(".csv"):
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            for row in csv.DictReader(f):
                                url = row.get("url") or row.get("URL") or ""
                                if url.startswith("http"):
                                    found += 1
                                    self._add_finding("Blackbird", wave_label, f"Blackbird ({target})", url, str(row)[:220], "", parent)
                    else:
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            for u in re.findall(r"https?://[^\s\"']+", f.read()):
                                found += 1
                                self._add_finding("Blackbird", wave_label, f"Blackbird ({target})", u, "Blackbird metin çıktısı", "", parent)
                except Exception:
                    continue
        return found

    def task_blackbird(self, target, wave_label):
        cmd_base, _ = self.tm.get_blackbird_cmd()
        if not target or not cmd_base:
            self.set_tool_status("Blackbird", "Yüklü Değil" if not cmd_base else "Atlandı")
            return
        self.set_tool_status("Blackbird", f"Taranıyor ({target})")
        start_ts = time.time()
        try:
            flag = "-u" if "@" not in target else "-e"
            cmd = cmd_base + [flag, target, "--json", "--no-update"]
            res = subprocess.run(cmd, cwd=BLACKBIRD_DIR, capture_output=True, text=True, timeout=130, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
            combined = strip_ansi((res.stdout or "") + "\n" + (res.stderr or ""))
            if "unrecognized arguments" in combined.lower() and "--no-update" in combined.lower():
                res = subprocess.run(cmd_base + [flag, target, "--json"], cwd=BLACKBIRD_DIR, capture_output=True, text=True, timeout=130, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
                combined = strip_ansi((res.stdout or "") + "\n" + (res.stderr or ""))
            found, seen_u = 0, set()
            parent = f"email:{target.lower()}" if "@" in target else f"user:{target.lower()}"
            for line in combined.splitlines():
                if "http" in line and not any(skip in line.lower() for skip in ("github.com/p1ngul1n0", "update", "version")):
                    for u in re.findall(r"https?://[^\s\"'>\]]+", line):
                        uk = u.rstrip(".,)").lower()
                        if uk not in seen_u:
                            seen_u.add(uk)
                            found += 1
                            self._add_finding("Blackbird", wave_label, f"Blackbird ({target})", u.rstrip(".,)"), line.strip()[:240], "", parent)
                            self._record_pivot(wave_label, "Blackbird", target, "Platform", u.rstrip(".,)"), u.rstrip(".,)"), "Blackbird stdout")
            found += self._parse_blackbird_results_dir(start_ts, target, wave_label, parent)
            self.set_tool_status("Blackbird", f"Tamam ({found})")
            self.log(f"[{wave_label} | Blackbird] '{target}' -> {found} sonuç.")
        except Exception as e:
            self.set_tool_status("Blackbird", "Hata")
            self.log(f"[Blackbird] Uyarı: {e}")

    def task_holehe(self, target_email, wave_label):
        if not target_email:
            return
        em_l = target_email.lower()
        with self.lock:
            if em_l in self.processed_emails:
                return
            self.processed_emails.add(em_l)
        cmd_base, _ = self.tm.get_python_tool_cmd("holehe", ["holehe"])
        if not cmd_base:
            self.set_tool_status("Holehe", "Yüklü Değil")
            return
        self.set_tool_status("Holehe", f"Taranıyor ({em_l})")
        try:
            res = subprocess.run(cmd_base + [em_l, "--only-used", "--no-color"], capture_output=True, text=True, timeout=110, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
            found = 0
            for line in strip_ansi(res.stdout or "").splitlines():
                if "[+]" in line:
                    srv = line.replace("[+]", "").strip()
                    if srv:
                        found += 1
                        srv_url = f"https://{srv}" if "." in srv else ""
                        self._add_finding("Holehe", wave_label, f"Kayıtlı Servis: {srv}", srv_url, f"{em_l} adresi {srv} platformunda kayıtlı.", "", f"email:{em_l}")
                        self._add_node(f"srv:{srv}", srv, "platform")
                        self._add_edge(f"email:{em_l}", f"srv:{srv}", "Üyelik")
                        self._record_pivot(wave_label, "Holehe", em_l, "Platform", srv, srv_url, "E-posta üyelik doğrulaması")
            self.set_tool_status("Holehe", f"Tamam ({found})")
            self.log(f"[{wave_label} | Holehe] '{em_l}' -> {found} kayıtlı servis bulundu.")
        except Exception as e:
            self.set_tool_status("Holehe", "Hata")
            self.log(f"[Holehe] Uyarı: {e}")

    def task_phoneinfoga(self, target_phone, wave_label):
        if not target_phone:
            return
        norm_p = normalize_tr_phone(target_phone)
        with self.lock:
            if norm_p in self.processed_phones:
                return
            self.processed_phones.add(norm_p)
        self.set_tool_status("PhoneInfoga", f"Analiz ({norm_p})")
        local_info, variants = analyze_phone_locally(norm_p)
        found = 0
        if local_info:
            found += 1
            self._add_finding("PhoneInfoga (Yerel)", wave_label, f"Numara Analizi ({norm_p})", f"tel:{norm_p}", f"{local_info} | Varyantlar: {', '.join(variants[:4])}", "", f"phone:{norm_p}")
            self._record_entity("phones", norm_p, wave_label, "PhoneInfoga (Yerel)", f"tel:{norm_p}", local_info)
        cmd_base, _ = self.tm.get_phoneinfoga_cmd()
        if cmd_base:
            try:
                res = subprocess.run(cmd_base + ["scan", "-n", norm_p], capture_output=True, text=True, timeout=80, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
                out_txt = strip_ansi((res.stdout or "") + "\n" + (res.stderr or "")).strip()
                if out_txt:
                    found += 1
                    self._add_finding("PhoneInfoga", wave_label, f"PhoneInfoga Tarama ({norm_p})", f"tel:{norm_p}", out_txt[:1000], "", f"phone:{norm_p}")
                    for du in re.findall(r"https?://[^\s\"']+", out_txt)[:6]:
                        self._record_pivot(wave_label, "PhoneInfoga", norm_p, "Web/Domain", du, du, "PhoneInfoga tarama bağlantısı")
            except Exception as e:
                self.log(f"[PhoneInfoga] Uyarı: {e}")
        self.set_tool_status("PhoneInfoga", f"Tamam ({found})" if cmd_base else "Yerel+Web")

    def task_wayback(self, users_list, wave_label):
        if not users_list:
            return
        self.set_tool_status("Wayback CDX", "Arşiv Taranıyor...")
        domains = ["twitter.com", "x.com", "instagram.com", "linkedin.com/in", "github.com", "facebook.com"]
        found = 0
        for u in list(users_list)[:4]:
            self._check_keybase_user(u, wave_label)
            for d in domains:
                if self.stop_event.is_set():
                    return
                target = f"{d}/{u}"
                try:
                    resp = requests.get(f"https://web.archive.org/cdx/search/cdx?url={target}&output=json&limit=3", timeout=8)
                    if resp.status_code == 200 and len(resp.json()) > 1:
                        data = resp.json()
                        found += 1
                        wb_url = f"https://web.archive.org/web/*/{target}"
                        self._add_finding("Wayback CDX", wave_label, f"Eski Arşiv: {target}", wb_url, f"{len(data)-1} eski kayıt. İlk tarih: {data[1][1]}", "", f"user:{u}")
                        self._add_node(f"wb:{target}", f"Arşiv:{d}", "archive")
                        self._add_edge(f"user:{u}", f"wb:{target}", "Eski İz")
                        self._record_pivot(wave_label, "Wayback CDX", f"@{u}", "Platform", wb_url, wb_url, f"Arşivlenmiş eski sayfa ({data[1][1]})")
                except Exception:
                    continue
        self.set_tool_status("Wayback CDX", f"Tamam ({found})")

    def task_domain_intel(self, domains_list, wave_label):
        if not domains_list:
            return
        self.set_tool_status("Domain/WHOIS", "Sorgulanıyor...")
        found = 0
        for dom in list(domains_list)[:4]:
            with self.lock:
                if dom in self.processed_domains:
                    continue
                self.processed_domains.add(dom)
            try:
                info_parts = []
                if whois is not None:
                    w = whois.whois(dom)
                    info_parts.extend([f"Registrar: {w.registrar}", f"Oluşturma: {w.creation_date}", f"E-postalar: {w.emails}"])
                    if w.emails:
                        for em in (w.emails if isinstance(w.emails, list) else [w.emails]):
                            if em and "@" in str(em):
                                em_l = str(em).lower().strip()
                                self._record_entity("emails", em_l, wave_label, "WHOIS / Domain", f"https://{dom}", f"{dom} WHOIS")
                                self._record_pivot(wave_label, "WHOIS / Domain", dom, "E-posta", em_l, f"https://{dom}", "Domain WHOIS kaydı")
                scraped = self._scrape_page_content(f"https://{dom}")
                self._add_finding("WHOIS / Domain", wave_label, f"Domain Kaydı: {dom}", f"https://{dom}", (" | ".join(info_parts) or dom)[:500], scraped, f"dom:{dom}")
                found += 1
                crt = requests.get(f"https://crt.sh/?q=%.{dom}&output=json", timeout=10)
                if crt.status_code == 200:
                    subs = set([entry["name_value"] for entry in crt.json()[:10] if entry.get("name_value")])
                    if subs:
                        self._add_finding("CRT.sh Subdomain", wave_label, f"Alt Alan Adları ({dom})", f"https://crt.sh/?q={dom}", f"Subdomainler: {', '.join(list(subs)[:8])}", "", f"dom:{dom}")
                        found += 1
            except Exception:
                continue
        self.set_tool_status("Domain/WHOIS", f"Tamam ({found})")

    # ------------------------------------------------------------------
    # ÇOK DALGALI PIVOT ÇIKARICI
    # ------------------------------------------------------------------
    def _quick_finding_weight(self, item):
        blob = f"{item['title']} {item['snippet']} {item['scraped_text']} {item['url']}".lower()
        w = 0.2
        if self.name and (fuzz.partial_ratio(self.name.lower(), blob) >= 82 or fuzz.partial_ratio(self._normalize_tr(self.name), self._normalize_tr(blob)) >= 84):
            w += 1.4
        if any(u in blob for u in self.all_usernames):
            w += 1.2
        if any(em in blob for em in self.all_emails):
            w += 1.4
        if any(kw.lower() in blob for kw in self.keywords):
            w += 0.65
        if item["engine"] in ("GitHub API", "Gravatar API", "Keybase API", "WHOIS / Domain", "Maigret", "Sherlock", "Blackbird", "Holehe", "PhoneInfoga", "Web (Google)"):
            w += 0.8
        return w

    def _select_hybrid_candidates(self, cand_map, limit):
        """
        Hibrit seçim: (limit - 1) kontenjanı en yüksek puan + tekrar sayısına göre,
        1 kontenjanı ise güvenilir bir kaynaktan yeni gelen tekil bir ize ayırır.
        """
        if not cand_map:
            return []
        ranked = sorted(cand_map.items(), key=lambda kv: (kv[1]["score"], kv[1]["freq"]), reverse=True)
        if len(ranked) <= limit:
            return [k for k, _ in ranked]
        picked = [k for k, _ in ranked[: max(limit - 1, 1)]]
        trusted = {"GitHub API", "Gravatar API", "Keybase API", "WHOIS / Domain", "Maigret", "Sherlock", "Blackbird", "Holehe", "PhoneInfoga", "Web (Google)"}
        unique_bonus = next(
            (k for k, v in ranked[max(limit - 1, 1):] if v["freq"] == 1 and v["engine"] in trusted),
            None,
        )
        if unique_bonus and unique_bonus not in picked:
            picked.append(unique_bonus)
        else:
            picked.append(ranked[max(limit - 1, 1)][0])
        return picked[:limit]

    def harvest_new_pivots(self, wave_label):
        email_re = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
        handle_re = re.compile(r"(?:instagram\.com/|twitter\.com/|x\.com/|github\.com/|t\.me/|@)([a-zA-Z0-9_.]{3,25})")
        phone_re = re.compile(r"(?:\+90|0)?\s*5\d{2}[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}")
        ignore_doms = {"instagram.com", "twitter.com", "x.com", "facebook.com", "linkedin.com", "github.com", "google.com", "youtube.com", "duckduckgo.com", "bing.com", "yahoo.com", "startpage.com", "brave.com", "archive.org", "reddit.com", "medium.com", "pastebin.com", "wikipedia.org", "news.ycombinator.com", "microsoft.com", "apple.com", "crt.sh", "orcid.org", "crossref.org", "gravatar.com", "keybase.io", "tiktok.com", "eksisozluk.com", "donanimhaber.com", "sikayetvar.com"}
        ignore_handles = {"in", "p", "reel", "reels", "status", "explore", "home", "share", "intent", "search", "login", "signup", "privacy", "terms", "about", "settings", "help", "support", "contact", "media", "static", "assets", "font", "fonts", "keyframes", "import", "charset", "page", "supports", "gmail", "yahoo", "hotmail", "outlook", "example", "users"}

        with self.lock:
            snapshot = list(self.findings)

        email_cands, user_cands, phone_cands, dom_cands = {}, {}, {}, {}

        def _bump(cmap, val, weight, eng, p_node, src_label, src_url, title):
            ent = cmap.get(val)
            if ent is None:
                cmap[val] = {"score": weight, "freq": 1, "engine": eng, "parent": p_node, "src_label": src_label, "url": src_url, "title": title}
            else:
                ent["score"] += weight * 0.65
                ent["freq"] += 1

        for item in snapshot:
            blob = f"{item['title']} {item['snippet']} {item['scraped_text']} {item['url']}"
            w = self._quick_finding_weight(item)
            eng = item["engine"]
            p_node, src_label, src_url = item.get("parent_node", "ROOT"), f"{eng} ({item['title'][:38]})", item.get("url", "")

            for em in email_re.findall(blob):
                em_l = em.lower()
                if em_l not in self.all_emails and not em_l.endswith((".png", ".jpg", ".jpeg", ".js", ".css", ".svg", ".webp")) and not em_l.startswith(("noreply@", "no-reply@")):
                    _bump(email_cands, em_l, w, eng, p_node, src_label, src_url, item["title"])

            for h in handle_re.findall(blob):
                h_l = h.lower().strip("._")
                if len(h_l) >= 3 and h_l not in self.all_usernames and h_l not in ignore_handles:
                    _bump(user_cands, h_l, w, eng, p_node, src_label, src_url, item["title"])

            for ph in phone_re.findall(blob):
                clean_ph = normalize_tr_phone(ph)
                if clean_ph and len(clean_ph) >= 12 and clean_ph not in self.all_phones:
                    _bump(phone_cands, clean_ph, w, eng, p_node, src_label, src_url, item["title"])

            for u in re.findall(r"https?://([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", item["url"]):
                dom_l = u.lower().replace("www.", "")
                if not any(ig in dom_l for ig in ignore_doms) and dom_l not in self.all_domains:
                    _bump(dom_cands, dom_l, w, eng, p_node, src_label, src_url, item["title"])

        new_emails = self._select_hybrid_candidates(email_cands, 4)
        new_users = self._select_hybrid_candidates(user_cands, 4)
        new_domains = self._select_hybrid_candidates(dom_cands, 3)
        new_phones = self._select_hybrid_candidates(phone_cands, 3)

        for em_l in new_emails:
            info = email_cands[em_l]
            self.all_emails.add(em_l)
            self._add_node(f"email:{em_l}", em_l, "email")
            self._add_edge(info["parent"], f"email:{em_l}", "Keşfedilen Mail")
            self._record_entity("emails", em_l, wave_label, info["engine"], info["url"], info["title"])
            self._record_pivot(wave_label, info["engine"], info["src_label"], "E-posta", em_l, info["url"], f"Hibrit öncelik ({info['freq']} kaynak, puan {info['score']:.1f})")

        for h_l in new_users:
            info = user_cands[h_l]
            self.all_usernames.add(h_l)
            self._add_node(f"user:{h_l}", f"@{h_l}", "username")
            self._add_edge(info["parent"], f"user:{h_l}", "Keşfedilen Nick")
            self._record_entity("usernames", h_l, wave_label, info["engine"], info["url"], info["title"])
            self._record_pivot(wave_label, info["engine"], info["src_label"], "Kullanıcı Adı", f"@{h_l}", info["url"], f"Hibrit öncelik ({info['freq']} kaynak, puan {info['score']:.1f})")

        for clean_ph in new_phones:
            info = phone_cands[clean_ph]
            self.all_phones.add(clean_ph)
            self._add_node(f"phone:{clean_ph}", clean_ph, "phone")
            self._add_edge(info["parent"], f"phone:{clean_ph}", "Keşfedilen Tel")
            self._record_entity("phones", clean_ph, wave_label, info["engine"], info["url"], info["title"])
            self._record_pivot(wave_label, info["engine"], info["src_label"], "Telefon", clean_ph, info["url"], f"Hibrit öncelik ({info['freq']} kaynak, puan {info['score']:.1f})")

        for dom_l in new_domains:
            info = dom_cands[dom_l]
            self.all_domains.add(dom_l)
            self._add_node(f"dom:{dom_l}", dom_l, "domain")
            self._add_edge(info["parent"], f"dom:{dom_l}", "Bağlantılı Site")
            self._record_entity("domains", dom_l, wave_label, info["engine"], info["url"], info["title"])
            self._record_pivot(wave_label, info["engine"], info["src_label"], "Web/Domain", dom_l, info["url"], f"Hibrit öncelik ({info['freq']} kaynak, puan {info['score']:.1f})")

        return new_emails, new_users, new_domains, new_phones

    # ------------------------------------------------------------------
    # KARESEL KESİŞİM PUANLAMA
    # ------------------------------------------------------------------
    def compute_priority_ranking(self):
        # Kullanıcının girdiği asıl değerler ile sonradan türetilen (pivot) değerleri kesin olarak ayır
        base_name = self.name.lower() if self.name else None
        base_name_tr = self._normalize_tr(self.name) if self.name else None
        base_user = self.username.lower() if self.username else None
        base_email = self.email.lower() if self.email else None
        base_domain = self.domain.lower() if self.domain else None
        base_phone_10 = re.sub(r"[^\d]", "", self.phone)[-10:] if self.phone and len(re.sub(r"[^\d]", "", self.phone)) >= 10 else None

        derived_names = {n.strip().lower() for n in self.all_names if n and n.strip().lower() != base_name}
        derived_users = {u.strip().lower() for u in self.all_usernames if u and u.strip().lower() != base_user}
        derived_emails = {em.strip().lower() for em in self.all_emails if em and em.strip().lower() != base_email}
        derived_domains = {d.strip().lower() for d in self.all_domains if d and d.strip().lower() != base_domain}
        derived_phones = {
            re.sub(r"[^\d]", "", p)[-10:]
            for p in self.all_phones
            if p and len(re.sub(r"[^\d]", "", p)) >= 10 and re.sub(r"[^\d]", "", p)[-10:] != base_phone_10
        }

        ranked, seen_urls = [], set()
        for item in self.findings:
            u_key = item["url"].rstrip("/").lower()
            if u_key and u_key in seen_urls:
                continue
            if u_key:
                seen_urls.add(u_key)
            blob = f"{item['title']} {item['snippet']} {item['scraped_text']} {item['url']}".lower()
            blob_tr = self._normalize_tr(blob)
            digits_blob = re.sub(r"[^\d]", "", blob)

            user_matched, derived_matched = [], []
            weight = 0.0

            # 1) Kullanıcının ilk girdiği ASIL değerler (en yüksek öncelik)
            if base_name and (fuzz.partial_ratio(base_name, blob) >= 82 or fuzz.partial_ratio(base_name_tr, blob_tr) >= 84):
                user_matched.append("İsim")
                weight += 1.5
            if base_user and self._normalize_tr(base_user) in blob_tr:
                user_matched.append("Kullanıcı Adı")
                weight += 1.4
            if base_phone_10 and base_phone_10 in digits_blob:
                user_matched.append("Telefon")
                weight += 1.8
            if base_email and self._normalize_tr(base_email) in blob_tr:
                user_matched.append("E-posta")
                weight += 1.7
            if base_domain and self._normalize_tr(base_domain) in blob_tr:
                user_matched.append("Domain")
                weight += 1.35
            for kw in self.keywords:
                if self._normalize_tr(kw) in blob_tr:
                    user_matched.append(f"İpucu:{kw}")
                    weight += 1.0

            # 2) Sonradan türetilen / pivot ile bulunan değerler (ikincil öncelik)
            if any(fuzz.partial_ratio(dn, blob) >= 82 or fuzz.partial_ratio(self._normalize_tr(dn), blob_tr) >= 84 for dn in derived_names if len(dn) >= 3):
                derived_matched.append("Türetilmiş:İsim")
                weight += 0.55
            if any(self._normalize_tr(du) in blob_tr for du in derived_users if len(du) >= 3):
                derived_matched.append("Türetilmiş:Kullanıcı Adı")
                weight += 0.55
            if any(dp in digits_blob for dp in derived_phones):
                derived_matched.append("Türetilmiş:Telefon")
                weight += 0.75
            if any(self._normalize_tr(de) in blob_tr for de in derived_emails if len(de) >= 5):
                derived_matched.append("Türetilmiş:E-posta")
                weight += 0.7
            if any(self._normalize_tr(dd) in blob_tr for dd in derived_domains if len(dd) >= 4):
                derived_matched.append("Türetilmiş:Domain")
                weight += 0.5

            if item["engine"] in ("Maigret", "Sherlock", "Blackbird", "Holehe", "PhoneInfoga", "PhoneInfoga (Yerel)", "WHOIS / Domain", "GitHub API", "Gravatar API", "Keybase API", "ORCID API"):
                weight = max(weight, 0.8)

            user_matched = sorted(set(user_matched))
            derived_matched = sorted(set(derived_matched))
            item["user_matched"] = user_matched
            item["derived_matched"] = derived_matched
            item["user_match_count"] = len(user_matched)
            item["derived_match_count"] = len(derived_matched)
            item["matched_parameters"] = user_matched + derived_matched
            item["match_count"] = item["user_match_count"] + item["derived_match_count"]
            item["priority_score"] = round((weight ** 2) * 10, 1)
            ranked.append(item)

        # Sıralama: 1) Asıl girdi sayısı -> 2) Asıl+Türetilmiş birlikteliği -> 3) Türetilmiş sayısı -> 4) Ağırlıklı puan
        ranked.sort(
            key=lambda x: (
                x["user_match_count"],
                1 if (x["user_match_count"] > 0 and x["derived_match_count"] > 0) else 0,
                x["derived_match_count"],
                x["priority_score"],
            ),
            reverse=True,
        )
        return ranked

    # ------------------------------------------------------------------
    # 7 BAŞLIKLI TAM RAPOR
    # ------------------------------------------------------------------
    def build_structured_sections(self, ranked):
        high_priority = [r for r in ranked if r["match_count"] >= 2]
        out = [
            "=" * 68, "1. BULUNAN E-POSTA ADRESLERİ", "=" * 68,
        ]
        if self.entity_sources["emails"]:
            for em, srcs in sorted(self.entity_sources["emails"].items()):
                s_txt = "; ".join([f"{s['tool']} ({s['wave']})" + (f" -> {s['url']}" if s['url'] else "") for s in srcs[:3]])
                out.append(f"• {em}\n    Kaynak: {s_txt}")
        else:
            out.append("• Açık kaynaklarda yeni bir e-posta adresi tespit edilemedi.")

        out.extend(["", "=" * 68, "2. BULUNAN TELEFON NUMARALARI", "=" * 68])
        if self.entity_sources["phones"]:
            for ph, srcs in sorted(self.entity_sources["phones"].items()):
                loc_info, _ = analyze_phone_locally(ph)
                s_txt = "; ".join([f"{s['tool']} ({s['wave']})" + (f" -> {s['url']}" if s['url'] else "") for s in srcs[:3]])
                out.append(f"• {ph}\n    Bilgi: {loc_info}\n    Kaynak: {s_txt}")
        else:
            out.append("• Açık kaynaklarda telefon numarası tespit edilemedi.")

        out.extend(["", "=" * 68, "3. BULUNAN İSİMLER & KULLANICI ADLARI", "=" * 68])
        if self.entity_sources["names"]:
            out.append("[İsimler]")
            for nm, srcs in sorted(self.entity_sources["names"].items()):
                out.append(f"• {nm}  —  Kaynak: " + "; ".join([f"{s['tool']} ({s['wave']})" for s in srcs[:3]]))
        if self.entity_sources["usernames"]:
            out.append("[Kullanıcı Adları]")
            for un, srcs in sorted(self.entity_sources["usernames"].items()):
                out.append(f"• @{un}  —  Kaynak: " + "; ".join([f"{s['tool']} ({s['wave']})" for s in srcs[:3]]))
        if not self.entity_sources["names"] and not self.entity_sources["usernames"]:
            out.append("• İsim veya kullanıcı adı kaydı bulunamadı.")

        out.extend(["", "=" * 68, "4. BULUNAN WEB ADRESLERİ, DOMAİNLER VE PROFİLLER", "=" * 68])
        if self.entity_sources["domains"]:
            out.append("[Domainler]")
            for dm, srcs in sorted(self.entity_sources["domains"].items()):
                out.append(f"• {dm}  —  Kaynak: " + "; ".join([f"{s['tool']} ({s['wave']})" for s in srcs[:2]]))
        out.append("[Öne Çıkan Bağlantılar]")
        for r in ranked[:50]:
            if r["url"]:
                out.append(f"• [{r['engine']}] {r['title']} -> {r['url']}")
        if not ranked:
            out.append("• Web bağlantısı bulunamadı.")

        out.extend(["", "=" * 68, f"5. YÜKSEK ÖNCELİKLİ KESİŞİMLER — 2+ PARAMETRE EŞLEŞENLER ({len(high_priority)} ADET)", "=" * 68])
        if high_priority:
            for r in high_priority:
                out.append(f"• [Puan: {r['priority_score']} | {r['match_count']} Parametre] {r['title']}\n    Eşleşenler: {', '.join(r['matched_parameters'])}\n    Motor / Dalga: {r['engine']} / {r['wave']}\n    URL: {r['url']}")
        else:
            out.append("• Aynı kayıtta 2+ parametre kesişimi oluşmadı.")

        out.extend(["", "=" * 68, f"6. ZİNCİRLEME KEŞİF SÜRECİ & BAĞLANTI AKIŞI ({len(self.pivot_chain)} ADIM)", "=" * 68])
        if self.pivot_chain:
            for p in self.pivot_chain[:65]:
                src_ref = f" ({p['source_url']})" if p.get("source_url") else ""
                out.append(f"{p['step']}. [{p['wave']} | {p['source_tool']}] '{p['source_entity']}' -> {p['discovered_type']}: '{p['discovered_value']}' ({p['reason']}){src_ref}")
        else:
            out.append("• Ek zincirleme pivot adımı kaydedilmedi.")
        return "\n".join(out)

    def analyze_with_ollama(self, ranked):
        structured = self.build_structured_sections(ranked)
        if not ranked:
            return structured + "\n\nAçık kaynaklarda analiz edilecek yeterli veri bulunamadı."
        online, models, status_msg = self.tm.ensure_ollama_running(wait_seconds=20)
        if not online:
            self.set_tool_status("Ollama AI", "Çevrimdışı")
            return structured + f"\n\n[AI SENTEZ NOTU]\n{status_msg}"

        chosen_model = self.model
        if models and chosen_model not in models:
            prefix = chosen_model.split(":")[0]
            chosen_model = next((m for m in models if m.startswith(prefix)), models[0])

        self.set_tool_status("Ollama AI", f"Analiz ({chosen_model})")
        compact_findings = [
            {"puan": r["priority_score"], "dalga": r["wave"], "eslesenler": r["matched_parameters"], "motor": r["engine"], "baslik": r["title"], "url": r["url"], "ozet": r["snippet"][:260], "sayfa_ici": r["scraped_text"][:360]}
            for r in ranked[:28]
        ]
        prompt = f"""Sen kıdemli bir OSINT analistisin. Yalnızca aşağıdaki verilere dayan; uydurma bilgi ekleme.
"Şu kaynakta şu mail bulundu → şu servis doğrulandı → şu sayfadan şu telefon/isim/sosyal medya çıktı" şeklinde TÜM süreci adım adım anlat.
Birden fazla parametrenin kesiştiği yüksek öncelikli kayıtları öne çıkar ve yanlış pozitifleri ayıkla.

ZİNCİRLEME ADIMLAR:
{json.dumps(self.pivot_chain[:45], ensure_ascii=False, indent=2)}

VARLIKLAR:
E-postalar: {list(self.entity_sources['emails'].keys())}
Telefonlar: {list(self.entity_sources['phones'].keys())}
İsimler: {list(self.entity_sources['names'].keys())}
Kullanıcı Adları: {list(self.entity_sources['usernames'].keys())}
Domainler: {list(self.entity_sources['domains'].keys())}

BULGULAR:
{json.dumps(compact_findings, ensure_ascii=False, indent=2)}
"""
        ai_narrative = ""
        try:
            hw_opts = {"num_ctx": 4096, "use_mmap": True}
            if self.windows_hw_mode:
                hw_opts.update({"num_gpu": 99, "num_thread": max(os.cpu_count() or 4, 2), "low_vram": False})
            resp = requests.post("http://127.0.0.1:11434/api/chat", json={"model": chosen_model, "messages": [{"role": "user", "content": prompt}], "stream": False, "options": hw_opts}, timeout=200)
            if resp.status_code == 200:
                ai_narrative = resp.json().get("message", {}).get("content", "").strip()
            if not ai_narrative and ollama is not None:
                ai_narrative = ollama.chat(model=chosen_model, messages=[{"role": "user", "content": prompt}])["message"]["content"]
            self.set_tool_status("Ollama AI", "Tamam")
        except Exception as e:
            self.set_tool_status("Ollama AI", "Fallback Rapor")
            ai_narrative = f"Ollama analizi sırasında hata ({e}). Yukarıdaki 6 yapılandırılmış başlık tüm bulguları eksiksiz içerir."
        return structured + "\n\n" + "=" * 68 + f"\n7. YAPAY ZEKA SÜREÇ & İSTİHBARAT DEĞERLENDİRMESİ ({chosen_model})\n" + "=" * 68 + "\n" + (ai_narrative or "Yanıt boş döndü.")


# ------------------------------------------------------------------
# MODERN KOYU TEMALI GUI (NEXUS SUPREME v4.0)
# ------------------------------------------------------------------
class NexusSupremeGUI:
    BG, PANEL, SURFACE, BORDER = "#0B0F19", "#111827", "#0F172A", "#1E293B"
    TEXT, MUTED, ACCENT, SUCCESS, WARN, DANGER = "#F8FAFC", "#94A3B8", "#38BDF8", "#10B981", "#F59E0B", "#EF4444"

    def __init__(self, root):
        self.root = root
        self.root.title("NEXUS SUPREME v5.0 — Ultimate Cross-Platform OSINT İstasyonu")
        self.root.geometry("1400x920")
        self.root.minsize(1140, 750)

        self.log_q, self.status_q = queue.Queue(), queue.Queue()
        self.tool_vars, self.tool_labels = {}, {}
        self.tm = ToolManager(self.push_log)

        self.backend = None
        self.ranked_data, self.filtered_data = [], []
        self.ai_text_cache = ""
        self.graph_nodes, self.graph_edges, self.graph_zoom = {}, set(), 1.0

        self._setup_theme()
        self._build_layout()
        self._refresh_tool_panel()
        self._poll_queues()
        threading.Thread(target=self._init_ollama_async, daemon=True).start()

    def _setup_theme(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        self.root.configure(bg=self.BG)
        style.configure(".", background=self.BG, foreground=self.TEXT, font=(UI_FONT, 10))
        style.configure("TFrame", background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL)
        style.configure("Card.TFrame", background=self.SURFACE)
        style.configure("TLabelframe", background=self.PANEL, foreground=self.ACCENT, bordercolor=self.BORDER, relief="solid", borderwidth=1)
        style.configure("TLabelframe.Label", background=self.PANEL, foreground=self.ACCENT, font=(UI_FONT, 10, "bold"))
        style.configure("TLabel", background=self.PANEL, foreground=self.TEXT, font=(UI_FONT, 10))
        style.configure("Bg.TLabel", background=self.BG, foreground=self.TEXT, font=(UI_FONT, 10))
        style.configure("Muted.TLabel", background=self.BG, foreground=self.MUTED, font=(UI_FONT, 9))
        style.configure("Title.TLabel", background=self.BG, foreground=self.ACCENT, font=(UI_FONT, 16, "bold"))
        style.configure("Badge.TLabel", background="#1E293B", foreground=self.SUCCESS, font=(UI_FONT, 9, "bold"), padding=(8, 2))
        style.configure("ToolName.TLabel", background=self.SURFACE, foreground="#BAE6FD", font=(UI_FONT, 9, "bold"))
        style.configure("ToolStat.TLabel", background=self.SURFACE, foreground=self.SUCCESS, font=(UI_FONT, 9))
        style.configure("StatNum.TLabel", background=self.BG, foreground=self.ACCENT, font=(UI_FONT, 10, "bold"))
        style.configure("TEntry", fieldbackground="#0A0E17", foreground=self.TEXT, insertcolor=self.TEXT, bordercolor=self.BORDER, padding=5)
        style.configure("TCombobox", fieldbackground="#0A0E17", foreground=self.TEXT, background=self.PANEL, arrowcolor=self.ACCENT, padding=4)
        style.map("TCombobox", fieldbackground=[("readonly", "#0A0E17")], foreground=[("readonly", self.TEXT)])
        style.configure("TCheckbutton", background=self.PANEL, foreground=self.TEXT, font=(UI_FONT, 10))
        style.map("TCheckbutton", background=[("active", self.PANEL)])
        style.configure("TButton", background="#1E293B", foreground=self.TEXT, bordercolor=self.BORDER, font=(UI_FONT, 9, "bold"), padding=(10, 6))
        style.map("TButton", background=[("active", "#334155"), ("disabled", "#0F172A")], foreground=[("disabled", "#475569")])
        style.configure("Primary.TButton", background="#0284C7", foreground="#FFFFFF", font=(UI_FONT, 10, "bold"), padding=(14, 7))
        style.map("Primary.TButton", background=[("active", "#0369A1"), ("disabled", "#1E293B")])
        style.configure("Danger.TButton", background="#991B1B", foreground="#FFFFFF", font=(UI_FONT, 9, "bold"), padding=(10, 6))
        style.map("Danger.TButton", background=[("active", "#B91C1C"), ("disabled", "#1E293B")])
        style.configure("Success.TButton", background="#047857", foreground="#FFFFFF", font=(UI_FONT, 9, "bold"), padding=(10, 6))
        style.map("Success.TButton", background=[("active", "#059669"), ("disabled", "#1E293B")])
        style.configure("TNotebook", background=self.BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=self.PANEL, foreground=self.MUTED, padding=(14, 7), font=(UI_FONT, 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#1E293B")], foreground=[("selected", self.ACCENT)])
        style.configure("Treeview", background="#0D121D", foreground=self.TEXT, fieldbackground="#0D121D", rowheight=27, font=(UI_FONT, 9), borderwidth=0)
        style.configure("Treeview.Heading", background="#1E293B", foreground="#7DD3FC", font=(UI_FONT, 9, "bold"), padding=5)
        style.map("Treeview", background=[("selected", "#0369A1")], foreground=[("selected", "#FFFFFF")])
        style.configure("TProgressbar", background=self.ACCENT, troughcolor=self.SURFACE, bordercolor=self.BORDER, thickness=10)

    def _build_layout(self):
        top = ttk.Frame(self.root, padding=(16, 12, 16, 8))
        top.pack(fill="x")
        tw = ttk.Frame(top)
        tw.pack(side="left")
        ttk.Label(tw, text="NEXUS SUPREME", style="Title.TLabel").pack(side="left")
        ttk.Label(tw, text="v5.0 FINAL", style="Badge.TLabel").pack(side="left", padx=(8, 12))
        ttk.Label(tw, text="8 Arama Motoru (Google dahil) • 8 Açık API • Derin Sosyal Medya • 7 Başlıklı Rapor", style="Muted.TLabel").pack(side="left", pady=(3, 0))

        self.btn_install = ttk.Button(top, text="⚡ Tüm Araçları Kur / Onar", style="Success.TButton", command=self.auto_install_tools)
        self.btn_install.pack(side="right", padx=(8, 0))
        self.btn_ollama = ttk.Button(top, text="🤖 Ollama Başlat", command=self.start_ollama_clicked)
        self.btn_ollama.pack(side="right", padx=(8, 0))
        self.global_status = tk.StringVar(value="Hazır")
        ttk.Label(top, textvariable=self.global_status, foreground=self.SUCCESS, background=self.BG, font=(UI_FONT, 10, "bold")).pack(side="right", padx=10)

        form = ttk.LabelFrame(self.root, text="  Hedef Parametreleri & Derin Tarama Ayarları  ", padding=(14, 10))
        form.pack(fill="x", padx=16, pady=4)
        self.inputs = {}
        for key, lbl, r, c in [("name", "Tam İsim:", 0, 0), ("username", "Kullanıcı Adı:", 0, 2), ("phone", "Telefon (+90...):", 1, 0), ("email", "E-posta Adresi:", 1, 2), ("domain", "Web Sitesi / Domain:", 2, 0), ("keywords", "Ek İpuçları (virgülle):", 2, 2)]:
            ttk.Label(form, text=lbl).grid(row=r, column=c, sticky="w", padx=(4, 8), pady=4)
            ent = ttk.Entry(form, width=32, font=(UI_FONT, 10))
            ent.grid(row=r, column=c + 1, sticky="ew", padx=(0, 18), pady=4)
            self.inputs[key] = ent

        ttk.Label(form, text="Yerel Ollama Modeli:").grid(row=3, column=0, sticky="w", padx=(4, 8), pady=4)
        mr = ttk.Frame(form, style="Panel.TFrame")
        mr.grid(row=3, column=1, sticky="ew", padx=(0, 18), pady=4)
        self.model_var = tk.StringVar(value="qwen3.5:2b-q4_K_M")
        self.model_combo = ttk.Combobox(mr, textvariable=self.model_var, values=DEFAULT_OLLAMA_MODELS)
        self.model_combo.pack(side="left", fill="x", expand=True)
        ttk.Button(mr, text="İndir", command=self.pull_model_clicked).pack(side="left", padx=(6, 0))

        opts = ttk.Frame(form, style="Panel.TFrame")
        opts.grid(row=3, column=2, columnspan=2, sticky="w", padx=4)
        ttk.Label(opts, text="Pivot Dalgası:").pack(side="left", padx=(0, 4))
        self.wave_spin = ttk.Spinbox(opts, from_=1, to=5, width=4, font=(UI_FONT, 10))
        self.wave_spin.set(3)
        self.wave_spin.pack(side="left", padx=(0, 14))
        self.deep_scrape_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts, text="Sayfa İçi Derin Kazıma", variable=self.deep_scrape_var).pack(side="left", padx=(0, 14))
        ttk.Label(opts, text="Bölge:").pack(side="left", padx=(0, 4))
        self.region_var = tk.StringVar(value="TR + Global")
        ttk.Combobox(opts, textvariable=self.region_var, values=["TR + Global", "Global"], width=11, state="readonly").pack(side="left", padx=(0, 12))
        self.windows_hw_var = tk.BooleanVar(value=IS_WINDOWS)
        ttk.Checkbutton(opts, text="Windows Modu (GPU/RAM/CPU/Disk)", variable=self.windows_hw_var).pack(side="left")
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        tf = ttk.LabelFrame(self.root, text="  Entegre OSINT Araçlarının Canlı Durumu  ", padding=(10, 6))
        tf.pack(fill="x", padx=16, pady=4)
        for idx, t_name in enumerate(["Dork + API", "Maigret", "Sherlock", "Blackbird", "Holehe", "PhoneInfoga", "Wayback CDX", "Domain/WHOIS", "Ollama AI"]):
            box = ttk.Frame(tf, style="Card.TFrame", padding=(6, 5))
            box.grid(row=0, column=idx, padx=3, sticky="ew")
            ttk.Label(box, text=t_name, style="ToolName.TLabel").pack()
            var = tk.StringVar(value="Kontrol...")
            lbl = ttk.Label(box, textvariable=var, style="ToolStat.TLabel")
            lbl.pack()
            self.tool_vars[t_name], self.tool_labels[t_name] = var, lbl
            tf.columnconfigure(idx, weight=1)

        ctrl = ttk.Frame(self.root, padding=(16, 6))
        ctrl.pack(fill="x")
        self.btn_start = ttk.Button(ctrl, text="▶ Taramayı ve Tam Raporu Başlat", style="Primary.TButton", command=self.start_scan)
        self.btn_start.pack(side="left", padx=(0, 6))
        self.btn_stop = ttk.Button(ctrl, text="■ Durdur", style="Danger.TButton", command=self.stop_scan, state="disabled")
        self.btn_stop.pack(side="left", padx=(0, 6))
        ttk.Button(ctrl, text="🌍 Google'da Detaylı Aç", command=self.open_google_dorks_in_browser).pack(side="left", padx=(0, 10))
        ttk.Label(ctrl, text="Ara:", style="Bg.TLabel").pack(side="left", padx=(2, 4))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._apply_filter())
        ttk.Entry(ctrl, textvariable=self.filter_var, width=18).pack(side="left", padx=(0, 10))
        self.metrics_var = tk.StringVar(value="Bulgu: 0  |  Kesişim: 0  |  Adım: 0  |  Düğüm: 0")
        ttk.Label(ctrl, textvariable=self.metrics_var, style="StatNum.TLabel").pack(side="left", padx=4)
        self.btn_save_html = ttk.Button(ctrl, text="🌐 HTML", command=self.save_html, state="disabled")
        self.btn_save_html.pack(side="right", padx=(5, 0))
        self.btn_save = ttk.Button(ctrl, text="💾 JSON", command=self.save_json, state="disabled")
        self.btn_save.pack(side="right")
        self.pbar = ttk.Progressbar(ctrl, mode="indeterminate", length=140)
        self.pbar.pack(side="right", padx=8)

        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=(4, 12))

        t1 = ttk.Frame(self.tabs)
        self.tabs.add(t1, text="  📊 Bulgular & Detay  ")
        paned = ttk.PanedWindow(t1, orient="vertical")
        paned.pack(fill="both", expand=True)
        top_pane = ttk.Frame(paned)
        paned.add(top_pane, weight=3)
        self.tree = ttk.Treeview(top_pane, columns=("score", "wave", "matches", "engine", "title", "url"), show="headings")
        for col_id, text, w in [("score", "Puan", 75), ("wave", "Dalga", 105), ("matches", "Eşleşen Parametreler", 190), ("engine", "Motor", 145), ("title", "Bulgu Başlığı", 330), ("url", "Bağlantı (URL)", 380)]:
            self.tree.heading(col_id, text=text, command=lambda c=col_id: self._sort_tree(c))
            self.tree.column(col_id, width=w, anchor="center" if col_id in ("score", "wave", "engine") else "w")
        self.tree.tag_configure("high", background="#0C2431", foreground="#E0F2FE")
        self.tree.tag_configure("med", background="#0F1B26", foreground="#E2E8F0")
        self.tree.tag_configure("low", background="#0D121D", foreground="#CBD5E1")
        sb = ttk.Scrollbar(top_pane, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self._open_selected_url())
        self.tree.bind("<<TreeviewSelect>>", self._on_row_select)

        bot_pane = ttk.LabelFrame(paned, text="  Seçili Bulgu Detayı  ", padding=8)
        paned.add(bot_pane, weight=1)
        det_bar = ttk.Frame(bot_pane, style="Panel.TFrame")
        det_bar.pack(fill="x", pady=(0, 4))
        ttk.Button(det_bar, text="Tarayıcıda Aç", command=self._open_selected_url).pack(side="left", padx=(0, 6))
        ttk.Button(det_bar, text="URL Kopyala", command=self._copy_selected_url).pack(side="left")
        self.detail_box = scrolledtext.ScrolledText(bot_pane, wrap="word", height=6, bg="#080C14", fg="#E2E8F0", font=(UI_FONT, 9), padx=8, pady=6, borderwidth=0)
        self.detail_box.pack(fill="both", expand=True)

        t_graph = ttk.Frame(self.tabs)
        self.tabs.add(t_graph, text="  🕸️ Görsel Bağlantı Haritası  ")
        g_bar = ttk.Frame(t_graph, padding=(8, 6))
        g_bar.pack(fill="x")
        ttk.Button(g_bar, text="＋ Yakınlaş", command=lambda: self._zoom_graph(1.2)).pack(side="left", padx=(0, 6))
        ttk.Button(g_bar, text="－ Uzaklaş", command=lambda: self._zoom_graph(0.83)).pack(side="left", padx=(0, 6))
        ttk.Button(g_bar, text="↻ Yeniden Çiz", command=lambda: self._draw_network_graph(self.graph_nodes, self.graph_edges)).pack(side="left")
        ttk.Label(g_bar, text="● Hedef  ● İsim  ● Kullanıcı Adı  ● Telefon  ● E-posta  ● Domain  ● Platform  ● Arşiv", style="Muted.TLabel").pack(side="right")
        self.graph_canvas = tk.Canvas(t_graph, bg="#070A11", highlightthickness=0)
        self.graph_canvas.pack(fill="both", expand=True)

        t2 = ttk.Frame(self.tabs)
        self.tabs.add(t2, text="  🧠 Tam İstihbarat & Süreç Raporu  ")
        ai_bar = ttk.Frame(t2, padding=(8, 6))
        ai_bar.pack(fill="x")
        ttk.Button(ai_bar, text="📋 Raporu Kopyala", command=self._copy_ai_report).pack(side="left")
        self.ai_box = scrolledtext.ScrolledText(t2, wrap="word", bg="#0B111E", fg="#F1F5F9", font=(MONO_FONT, 10), padx=16, pady=14, borderwidth=0)
        self.ai_box.pack(fill="both", expand=True)

        t3 = ttk.Frame(self.tabs)
        self.tabs.add(t3, text="  ⚙️ Canlı Motor & Kurulum Günlüğü  ")
        log_bar = ttk.Frame(t3, padding=(8, 6))
        log_bar.pack(fill="x")
        ttk.Button(log_bar, text="🧹 Günlüğü Temizle", command=lambda: self.log_box.delete("1.0", "end")).pack(side="left")
        self.log_box = scrolledtext.ScrolledText(t3, wrap="word", bg="#06090F", fg="#7DD3FC", font=(MONO_FONT, 10), padx=10, pady=10, borderwidth=0)
        self.log_box.pack(fill="both", expand=True)
        for tag, col in (("ok", "#34D399"), ("warn", "#FBBF24"), ("err", "#F87171"), ("info", "#7DD3FC")):
            self.log_box.tag_configure(tag, foreground=col)

        t4 = ttk.Frame(self.tabs)
        self.tabs.add(t4, text="  🛠️ Araç & Sistem Durumu  ")
        self.sys_tree = ttk.Treeview(t4, columns=("tool", "status", "detail"), show="headings", height=12)
        for c_id, h_t, w_v in [("tool", "Araç", 180), ("status", "Durum", 130), ("detail", "Yol / Bilgi", 800)]:
            self.sys_tree.heading(c_id, text=h_t)
            self.sys_tree.column(c_id, width=w_v, anchor="center" if c_id == "status" else "w")
        self.sys_tree.pack(fill="both", expand=True, padx=10, pady=10)
        sys_btns = ttk.Frame(t4, padding=(10, 0, 10, 10))
        sys_btns.pack(fill="x")
        ttk.Button(sys_btns, text="🔄 Durumları Yenile", command=self._refresh_tool_panel).pack(side="left", padx=(0, 8))
        ttk.Button(sys_btns, text="⚡ Eksik Tüm Araçları Kur / Onar", style="Success.TButton", command=self.auto_install_tools).pack(side="left")

    def open_google_dorks_in_browser(self):
        target = self.inputs["name"].get().strip() or self.inputs["username"].get().strip() or self.inputs["phone"].get().strip() or self.inputs["email"].get().strip()
        if not target:
            messagebox.showwarning("Eksik Giriş", "Lütfen önce isim, kullanıcı adı, telefon veya e-posta girin.")
            return
        dorks = [
            f'"{target}"',
            f'site:instagram.com "{target}"',
            f'site:facebook.com "{target}"',
            f'site:x.com "{target}" OR site:linkedin.com "{target}"',
            f'"{target}" filetype:pdf',
        ]
        for q in dorks:
            webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote_plus(q)}&hl=tr&gl=TR")

    def _set_badge_color(self, name, text):
        lbl = self.tool_labels.get(name)
        if not lbl:
            return
        tl = text.lower()
        if any(k in tl for k in ("tamam", "hazır", "aktif")):
            lbl.configure(foreground=self.SUCCESS)
        elif any(k in tl for k in ("taran", "çalış", "kurul", "sorgu", "analiz", "arşiv")):
            lbl.configure(foreground=self.ACCENT)
        elif any(k in tl for k in ("hata", "çevrimdışı", "yüklü değil")):
            lbl.configure(foreground=self.DANGER)
        else:
            lbl.configure(foreground=self.WARN)

    def _refresh_tool_panel(self):
        statuses = self.tm.get_all_statuses()
        for r in self.sys_tree.get_children():
            self.sys_tree.delete(r)
        for name, info in statuses.items():
            stat_txt = ("Aktif" if info["ok"] else "Kapalı/Eksik") if name == "Ollama AI" else ("Hazır" if info["ok"] else "Eksik")
            if name in self.tool_vars:
                self.tool_vars[name].set(stat_txt)
                self._set_badge_color(name, stat_txt)
            self.sys_tree.insert("", "end", values=(name, stat_txt, info["path"]))

    def _init_ollama_async(self):
        online, models = self.tm.check_ollama_status(timeout=2)
        if online and models:
            self.root.after(0, lambda: self._update_ollama_models(models))
        elif not online and self.tm.get_ollama_exe():
            self.push_log("[OLLAMA] Kurulu bulundu ama kapalı; tarama sonunda otomatik başlatılacak.")

    def _update_ollama_models(self, models):
        if not models:
            return
        self.model_combo.configure(values=list(dict.fromkeys(models + DEFAULT_OLLAMA_MODELS)))
        if self.model_var.get() not in models:
            self.model_var.set(models[0])
        self._refresh_tool_panel()

    def start_ollama_clicked(self):
        self.btn_ollama.config(state="disabled")
        self.tabs.select(3)

        def _worker():
            if not self.tm.get_ollama_exe():
                self.tm.install_ollama_portable()
            online, models, msg = self.tm.ensure_ollama_running(wait_seconds=22)
            self.push_log(f"[OLLAMA] {msg}")
            if online and models:
                self.root.after(0, lambda: self._update_ollama_models(models))
            self.root.after(0, self._refresh_tool_panel)
            self.root.after(0, lambda: self.btn_ollama.config(state="normal"))

        threading.Thread(target=_worker, daemon=True).start()

    def pull_model_clicked(self):
        model_name = self.model_var.get().strip()
        if not model_name:
            return
        self.tabs.select(3)

        def _worker():
            online, _, msg = self.tm.ensure_ollama_running(wait_seconds=20)
            if not online:
                self.push_log(f"[OLLAMA HATA] {msg}")
                return
            self.tm.pull_ollama_model(model_name)
            _, models = self.tm.check_ollama_status()
            if models:
                self.root.after(0, lambda: self._update_ollama_models(models))

        threading.Thread(target=_worker, daemon=True).start()

    def auto_install_tools(self):
        self.btn_install.config(state="disabled")
        self.tabs.select(3)

        def _worker():
            try:
                self.tm.install_all(target_model=self.model_var.get().strip())
            except Exception as e:
                self.push_log(f"[KURULUM HATASI] {e}")
            finally:
                self.root.after(0, self._refresh_tool_panel)
                self.root.after(0, lambda: self.btn_install.config(state="normal"))

        threading.Thread(target=_worker, daemon=True).start()

    def _zoom_graph(self, factor):
        self.graph_zoom = max(0.5, min(2.4, self.graph_zoom * factor))
        self._draw_network_graph(self.graph_nodes, self.graph_edges)

    def _draw_network_graph(self, nodes, edges):
        c = self.graph_canvas
        c.delete("all")
        if not nodes:
            c.create_text(450, 250, text="Henüz bağlantı haritası oluşturulmadı.", fill=self.MUTED, font=(UI_FONT, 12))
            return
        w, h = max(c.winfo_width(), 960), max(c.winfo_height(), 600)
        cx, cy = w // 2, h // 2
        colors = {"target": "#EF4444", "name": "#3B82F6", "username": "#10B981", "phone": "#F59E0B", "email": "#8B5CF6", "domain": "#EC4899", "platform": "#06B6D4", "archive": "#64748B"}
        coords = {"ROOT": (cx, cy)}
        other_ids = [nid for nid in nodes if nid != "ROOT"][:56]
        total, base_r = len(other_ids), min(w, h) * 0.42 * self.graph_zoom
        for idx, nid in enumerate(other_ids):
            angle = (2 * math.pi * idx) / max(total, 1)
            radius = base_r * (0.55 if idx % 2 == 0 else 0.96)
            coords[nid] = (cx + int(radius * math.cos(angle)), cy + int(radius * math.sin(angle)))
        for src, dst, rel in edges:
            if src in coords and dst in coords:
                x1, y1 = coords[src]
                x2, y2 = coords[dst]
                c.create_line(x1, y1, x2, y2, fill="#1E293B", width=1.4)
                c.create_text((x1 + x2) // 2, (y1 + y2) // 2, text=rel, fill="#475569", font=(UI_FONT, 8))
        for nid, (nx, ny) in coords.items():
            info = nodes[nid]
            fill_col = colors.get(info["type"], self.ACCENT)
            r = 24 if nid == "ROOT" else 13
            c.create_oval(nx - r - 2, ny - r - 2, nx + r + 2, ny + r + 2, fill="#0F172A", outline=fill_col, width=1.2)
            c.create_oval(nx - r, ny - r, nx + r, ny + r, fill=fill_col, outline="#F8FAFC", width=1.2)
            c.create_text(nx, ny + r + 12, text=info["label"], fill="#E2E8F0", font=(UI_FONT, 9, "bold" if nid == "ROOT" else "normal"))

    def push_log(self, msg):
        self.log_q.put(f"[{time.strftime('%H:%M:%S')}] {msg}\n")

    def push_status(self, tool_name, state_text):
        self.status_q.put((tool_name, state_text))

    def _poll_queues(self):
        while not self.log_q.empty():
            line = self.log_q.get_nowait()
            low = line.lower()
            tag = "ok" if any(k in low for k in ("[ok]", "tamamlandı", "hazır!", "başarıyla")) else ("err" if any(k in low for k in ("[hata", "kurulamadı", "hata detayı")) else ("warn" if any(k in low for k in ("[uyarı", "[!]", "eksik")) else "info"))
            self.log_box.insert("end", line, tag)
            self.log_box.see("end")
        while not self.status_q.empty():
            t_name, st = self.status_q.get_nowait()
            if t_name in self.tool_vars:
                self.tool_vars[t_name].set(st)
                self._set_badge_color(t_name, st)
        self.root.after(120, self._poll_queues)

    def _render_table(self, items):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for item in items:
            m_str = ", ".join(item["matched_parameters"]) if item["matched_parameters"] else "Tekil/Pivot Eşleşme"
            tag = "high" if item["match_count"] >= 2 or item["priority_score"] >= 30 else ("med" if item["priority_score"] >= 15 else "low")
            self.tree.insert("", "end", values=(item["priority_score"], item["wave"], m_str, item["engine"], item["title"], item["url"]), tags=(tag,))

    def _apply_filter(self):
        q = self.filter_var.get().strip().lower()
        self.filtered_data = list(self.ranked_data) if not q else [r for r in self.ranked_data if q in f"{r['title']} {r['url']} {r['engine']} {r['snippet']} {' '.join(r['matched_parameters'])}".lower()]
        self._render_table(self.filtered_data)

    def _sort_tree(self, col):
        if not self.filtered_data:
            return
        keymap = {"score": lambda x: x["priority_score"], "wave": lambda x: x["wave"], "engine": lambda x: x["engine"], "title": lambda x: x["title"].lower(), "matches": lambda x: x["match_count"], "url": lambda x: x["url"].lower()}
        self.filtered_data.sort(key=keymap[col], reverse=col in ("score", "matches"))
        self._render_table(self.filtered_data)

    def _get_selected_item(self):
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return next((r for r in self.ranked_data if r["url"] == vals[5] and r["title"] == vals[4]), None)

    def _on_row_select(self, _event):
        item = self._get_selected_item()
        if not item:
            return
        self.detail_box.delete("1.0", "end")
        txt = f"Başlık: {item['title']}\nMotor: {item['engine']} | Dalga: {item['wave']} | Puan: {item['priority_score']}\nEşleşenler: {', '.join(item['matched_parameters']) or 'Tekil/Pivot'}\nURL: {item['url']}\n\nÖzet:\n{item['snippet'] or '(Özet yok)'}\n"
        if item.get("scraped_text"):
            txt += f"\nSayfa İçi Derin Kazıma:\n{item['scraped_text']}\n"
        self.detail_box.insert("1.0", txt)

    def _open_selected_url(self):
        item = self._get_selected_item()
        if item and item["url"].startswith("http"):
            webbrowser.open(item["url"])

    def _copy_selected_url(self):
        item = self._get_selected_item()
        if item and item["url"]:
            self.root.clipboard_clear()
            self.root.clipboard_append(item["url"])

    def _copy_ai_report(self):
        if self.ai_text_cache:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.ai_text_cache)
            messagebox.showinfo("Kopyalandı", "Tam istihbarat ve süreç raporu panoya kopyalandı.")

    def start_scan(self):
        params = {k: v.get() for k, v in self.inputs.items()}
        params["model"] = self.model_var.get().strip() or "qwen3.5:2b-q4_K_M"
        params["max_waves"] = int(self.wave_spin.get())
        params["deep_scrape"] = self.deep_scrape_var.get()
        params["region_mode"] = self.region_var.get()
        params["windows_hw_mode"] = self.windows_hw_var.get()
        if not any([params["name"].strip(), params["username"].strip(), params["phone"].strip(), params["email"].strip(), params["domain"].strip()]):
            messagebox.showwarning("Eksik Giriş", "Lütfen en az bir hedef parametresi girin.")
            return
        for r in self.tree.get_children():
            self.tree.delete(r)
        self.detail_box.delete("1.0", "end")
        self.ai_box.delete("1.0", "end")
        self.log_box.delete("1.0", "end")
        self.graph_canvas.delete("all")
        self.ranked_data, self.filtered_data = [], []
        self.metrics_var.set("Bulgu: 0  |  Kesişim: 0  |  Adım: 0  |  Düğüm: 0")
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.btn_save.config(state="disabled")
        self.btn_save_html.config(state="disabled")
        self.pbar.start(10)
        self.tabs.select(3)
        self.backend = NexusSupremeEngine(params, self.push_log, self.push_status, tool_manager=self.tm)
        threading.Thread(target=self._run_multi_wave_pipeline, daemon=True).start()

    def stop_scan(self):
        if self.backend:
            self.backend.stop_event.set()
            self.push_log("[!] Durdurma sinyali gönderildi. Mevcut veriler raporlanıyor...")
            self.btn_stop.config(state="disabled")

    def _run_multi_wave_pipeline(self):
        b = self.backend
        ordered_users = list(dict.fromkeys(([b.username.lower()] if b.username else []) + sorted(b.all_usernames)))
        wave1_users = ordered_users[:4]
        self.root.after(0, lambda: self.global_status.set("1. Dalga: Tüm motorlar paralel çalıştırılıyor..."))
        wave1_tasks = [
            lambda: b.task_dork_engine("1. Dalga"),
            lambda: b.task_holehe(b.email, "1. Dalga"),
            lambda: b.task_phoneinfoga(b.phone, "1. Dalga"),
            lambda: b.task_wayback(wave1_users, "1. Dalga"),
            lambda: b.task_domain_intel(b.all_domains, "1. Dalga"),
        ]
        if wave1_users:
            primary_u = wave1_users[0]
            wave1_tasks.append(lambda u=primary_u: b.task_maigret(u, "1. Dalga"))
            wave1_tasks.append(lambda u=primary_u: b.task_sherlock(u, "1. Dalga"))
            wave1_tasks.append(lambda t=(b.username or primary_u): b.task_blackbird(t, "1. Dalga"))
            b.processed_usernames.add(primary_u)
            for alt_u in wave1_users[1:]:
                wave1_tasks.append(lambda u=alt_u: b.task_sherlock(u, "1. Dalga"))
                b.processed_usernames.add(alt_u)
        if b.email:
            wave1_tasks.append(lambda t=b.email: b.task_blackbird(t, "1. Dalga"))

        w1_workers = min(max(os.cpu_count() or 4, 4), 8) if b.windows_hw_mode else 6
        with ThreadPoolExecutor(max_workers=w1_workers) as ex:
            for f in as_completed([ex.submit(fn) for fn in wave1_tasks]):
                try:
                    f.result()
                except Exception as exc:
                    self.push_log(f"[Dalga 1] Uyarı: {exc}")

        for wave_num in range(2, b.max_waves + 1):
            if b.stop_event.is_set():
                break
            w_label = f"{wave_num}. Dalga (Pivot)"
            new_ems, new_usrs, new_doms, new_phs = b.harvest_new_pivots(w_label)
            if not (new_ems or new_usrs or new_doms or new_phs):
                self.push_log(f"[{w_label}] Yeni zincirleme varlık bulunamadı, döngü tamamlandı.")
                break
            self.root.after(0, lambda w=w_label: self.global_status.set(f"{w}: Keşfedilen izler aktarılıyor..."))
            self.push_log(f"[{w_label}] Yeni İzler -> Mail: {new_ems} | Nick: {new_usrs} | Tel: {new_phs} | Domain: {new_doms}")
            pivot_tasks = []
            extra_dork = new_ems[:2] + new_usrs[:2] + new_phs[:2]
            if extra_dork:
                pivot_tasks.append(lambda et=extra_dork, wl=w_label: b.task_dork_engine(wl, extra_targets=et))
            for em in new_ems:
                pivot_tasks.extend([lambda e=em, wl=w_label: b.task_holehe(e, wl), lambda e=em, wl=w_label: b.task_blackbird(e, wl), lambda e=em, wl=w_label: b._enrich_gravatar(e, wl)])
            for usr in new_usrs:
                if usr not in b.processed_usernames:
                    b.processed_usernames.add(usr)
                    pivot_tasks.extend([lambda u=usr, wl=w_label: b.task_maigret(u, wl), lambda u=usr, wl=w_label: b.task_sherlock(u, wl), lambda u=usr, wl=w_label: b.task_wayback([u], wl)])
            for dom in new_doms:
                pivot_tasks.append(lambda d=dom, wl=w_label: b.task_domain_intel([d], wl))
            for ph in new_phs:
                pivot_tasks.append(lambda p=ph, wl=w_label: b.task_phoneinfoga(p, wl))
            with ThreadPoolExecutor(max_workers=5) as ex_p:
                for f in as_completed([ex_p.submit(fn) for fn in pivot_tasks]):
                    try:
                        f.result()
                    except Exception as exc:
                        self.push_log(f"[{w_label}] Uyarı: {exc}")

        ranked = b.compute_priority_ranking()
        self.ranked_data, self.filtered_data = ranked, list(ranked)
        self.graph_nodes, self.graph_edges = dict(b.graph_nodes), set(b.graph_edges)
        self.root.after(0, lambda: self._fill_table_and_graph(ranked, self.graph_nodes, self.graph_edges, len(b.pivot_chain)))
        self.root.after(0, lambda: self.global_status.set("7 başlıklı tam istihbarat ve süreç raporu hazırlanıyor..."))
        ai_summary = b.analyze_with_ollama(ranked)
        self.ai_text_cache = ai_summary
        self.root.after(0, lambda: self._finalize_ui(ai_summary))

    def _fill_table_and_graph(self, ranked, nodes, edges, pivot_cnt):
        self._render_table(ranked)
        self._draw_network_graph(nodes, edges)
        self.metrics_var.set(f"Bulgu: {len(ranked)}  |  Kesişim: {sum(1 for r in ranked if r['match_count'] >= 2)}  |  Adım: {pivot_cnt}  |  Düğüm: {len(nodes)}")

    def _build_html_report(self):
        rows_html = [f"<tr><td>{r['priority_score']}</td><td>{html_lib.escape(r['wave'])}</td><td>{html_lib.escape(', '.join(r['matched_parameters']) or 'Tekil/Pivot')}</td><td>{html_lib.escape(r['engine'])}</td><td>{html_lib.escape(r['title'])}</td><td><a href='{html_lib.escape(r['url'])}' target='_blank'>{html_lib.escape(r['url'])}</a></td></tr>" for r in self.ranked_data]
        return f"""<!doctype html><html lang='tr'><head><meta charset='utf-8'><title>NEXUS SUPREME v5.0 — Tam İstihbarat Raporu</title>
<style>body{{background:#0B0F19;color:#F1F5F9;font-family:system-ui,sans-serif;margin:28px;line-height:1.55}}h1,h2{{color:#38BDF8}}pre{{background:#111827;padding:18px;border-radius:10px;white-space:pre-wrap;border:1px solid #1E293B;font-size:13px}}table{{width:100%;border-collapse:collapse;background:#111827;margin-top:12px}}th,td{{padding:10px;border-bottom:1px solid #1E293B;text-align:left;font-size:13px}}th{{background:#1E293B;color:#7DD3FC}}a{{color:#38BDF8}}</style></head>
<body><h1>NEXUS SUPREME v5.0 — Tam İstihbarat & Süreç Raporu</h1><pre>{html_lib.escape(self.ai_text_cache)}</pre><h2>Tüm Benzersiz Bulgular ({len(self.ranked_data)})</h2><table><thead><tr><th>Puan</th><th>Dalga</th><th>Eşleşenler</th><th>Motor</th><th>Başlık</th><th>URL</th></tr></thead><tbody>{''.join(rows_html)}</tbody></table></body></html>"""

    def _build_json_payload(self):
        return {
            "ozet_rapor": self.ai_text_cache,
            "toplam_bulgu": len(self.ranked_data),
            "yuksek_oncelikli_kesisim": [r for r in self.ranked_data if r["match_count"] >= 2],
            "entities": self.backend.entity_sources if self.backend else {},
            "pivot_chain": self.backend.pivot_chain if self.backend else [],
            "findings": self.ranked_data,
        }

    def _auto_save_scan_report(self):
        """Uygulamadaki okunabilir raporu her tarama sonunda reports/<hedef>_<tarih>/ içine otomatik kaydeder."""
        if not self.ranked_data and not self.ai_text_cache:
            return None
        raw_target = "tarama"
        if self.backend:
            for cand in (self.backend.username, self.backend.fullname, self.backend.email, self.backend.phone, self.backend.domain):
                if cand and str(cand).strip():
                    raw_target = str(cand).strip()
                    break
        safe_target = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_target).strip("_")[:40] or "tarama"
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        out_dir = os.path.join(REPORTS_DIR, f"{safe_target}_{stamp}")
        os.makedirs(out_dir, exist_ok=True)
        try:
            with open(os.path.join(out_dir, "RAPOR.txt"), "w", encoding="utf-8") as f:
                f.write(self.ai_text_cache or "")
            with open(os.path.join(out_dir, "RAPOR.html"), "w", encoding="utf-8") as f:
                f.write(self._build_html_report())
            with open(os.path.join(out_dir, "RAPOR.json"), "w", encoding="utf-8") as f:
                json.dump(self._build_json_payload(), f, ensure_ascii=False, indent=2)
            return out_dir
        except Exception as exc:
            self.push_log(f"[Rapor Kayıt Uyarı] Otomatik kayıt başarısız: {exc}")
            return None

    def _finalize_ui(self, ai_summary):
        self.ai_box.insert("1.0", ai_summary)
        self.pbar.stop()
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.btn_save.config(state="normal")
        self.btn_save_html.config(state="normal")
        saved_dir = self._auto_save_scan_report()
        self.global_status.set(f"Tamamlandı — {len(self.ranked_data)} benzersiz kayıt")
        if saved_dir:
            self.push_log(f"[OK] Tamamlandı! Raporlar kaydedildi -> {saved_dir} (RAPOR.txt / RAPOR.html / RAPOR.json)")
        else:
            self.push_log(f"[OK] Tamamlandı! {len(self.ranked_data)} benzersiz bulgu ve 7 başlıklı süreç raporu hazır.")
        self.tabs.select(2)

    def save_json(self):
        if not self.ranked_data:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")], initialfile=f"nexus_supreme_v5_{int(time.time())}.json")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._build_json_payload(), f, ensure_ascii=False, indent=2)
            messagebox.showinfo("Başarılı", f"JSON rapor kaydedildi:\n{path}")

    def save_html(self):
        if not self.ranked_data:
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html")], initialfile=f"nexus_supreme_v5_{int(time.time())}.html")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self._build_html_report())
        messagebox.showinfo("Başarılı", f"HTML rapor kaydedildi:\n{path}")


if __name__ == "__main__":
    root = tk.Tk()
    app = NexusSupremeGUI(root)
    root.mainloop()