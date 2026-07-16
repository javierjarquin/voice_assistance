"""Localiza ffmpeg/ffprobe: variable de entorno, PATH, o la instalación típica de
winget (Gyan) en Windows. Sin dependencias externas."""

import os
import shutil
from pathlib import Path


def _winget_candidates(exe: str) -> list[Path]:
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if not base.exists():
        return []
    return sorted(base.glob(f"Gyan.FFmpeg*/**/bin/{exe}"))


def resolve_ffmpeg(exe: str = "ffmpeg") -> str:
    """Ruta al binario `exe` (ffmpeg|ffprobe). Prioriza VOICE_FFMPEG, luego PATH,
    luego winget. Devuelve el nombre pelado si nada más aparece (que PATH resuelva)."""
    env = os.environ.get("VOICE_FFMPEG")
    if env:
        p = Path(env)
        # admite tanto el binario como la carpeta bin
        if p.is_dir():
            cand = p / (exe + (".exe" if os.name == "nt" else ""))
            if cand.exists():
                return str(cand)
        elif p.exists():
            if exe == "ffmpeg":
                return str(p)
            sibling = p.with_name(exe + p.suffix)
            if sibling.exists():
                return str(sibling)

    found = shutil.which(exe)
    if found:
        return found

    win = exe + ".exe"
    for cand in _winget_candidates(win):
        return str(cand)
    return exe
