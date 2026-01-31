"""
已破解 ZIP 密码缓存：持久化到本地文件，下次同路径 ZIP 可直接解压。
开发时使用 stage3_architect/cache/zip_passwords.json；
打包为 exe 后使用 %APPDATA%/BillAnalysis/zip_passwords.json。
"""
import json
import os
import sys
from pathlib import Path
from typing import Optional, Union

# stage3_architect 目录
_STAGE3_ROOT = Path(__file__).resolve().parent


def _get_cache_dir() -> Path:
    """获取缓存目录：frozen（exe）时用 APPDATA，否则用 stage3_architect/cache。"""
    if getattr(sys, "frozen", False):
        # PyInstaller 打包后
        base = os.environ.get("APPDATA") or os.environ.get("HOME") or "."
        return Path(base) / "BillAnalysis"
    return _STAGE3_ROOT / "cache"


def _get_cache_file() -> Path:
    return _get_cache_dir() / "zip_passwords.json"


def _normalize_key(zip_path) -> str:
    """zip 路径规范化为缓存键（绝对路径）。"""
    return os.path.normpath(os.path.abspath(str(zip_path)))


def _resolve_cache_path(cache_file: Optional[Union[Path, str]]) -> Path:
    """解析缓存文件路径：None 时用默认路径，否则用指定路径。"""
    if cache_file is None:
        return _get_cache_file()
    return Path(cache_file)


def load_cache(cache_file: Optional[Union[Path, str]] = None) -> dict:
    """加载密码缓存。返回 { zip_绝对路径: 密码 }。cache_file 为 None 时使用默认路径。"""
    path = _resolve_cache_path(cache_file)
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cache(cache: dict, cache_file: Optional[Union[Path, str]] = None) -> None:
    """保存密码缓存。cache_file 为 None 时使用默认路径。"""
    path = _resolve_cache_path(cache_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def get_password(zip_path, cache_file: Optional[Union[Path, str]] = None) -> Optional[str]:
    """根据 zip 路径取缓存密码；无则返回 None。cache_file 为 None 时使用默认路径。"""
    cache = load_cache(cache_file)
    return cache.get(_normalize_key(zip_path))


def set_password(zip_path, password: str, cache_file: Optional[Union[Path, str]] = None) -> None:
    """将 zip 路径与密码写入缓存。cache_file 为 None 时使用默认路径。"""
    cache = load_cache(cache_file)
    cache[_normalize_key(zip_path)] = password
    save_cache(cache, cache_file)
