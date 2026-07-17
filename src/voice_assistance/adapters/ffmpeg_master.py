"""Motor de masterización con ffmpeg: traduce un VoicePreset a un filtergraph y lo
aplica con loudnorm de 2 pasadas (medir -> aplicar), que es lo que deja la voz
consistente de verdad (no solo "normalizada").

Cadena (preset narración):
  arnndn/afftdn (denoise) -> highpass/lowpass -> EQ (barro-, presencia+, aire+)
  -> de-ess DINÁMICO (acrossover: comprime solo la banda de sibilancia)
  -> exciter (aire) -> [gate] -> acompressor -> alimiter -> loudnorm 2-pass

Sin dependencias de Python: solo subprocess + ffmpeg.
"""

import json
import logging
import re
import subprocess
from pathlib import Path

from voice_assistance.domain.preset import VoicePreset
from voice_assistance.infrastructure.ffmpeg_locator import resolve_ffmpeg

logger = logging.getLogger(__name__)

_CODEC_BY_EXT = {
    ".wav": ["-c:a", "pcm_s24le"],
    ".flac": ["-c:a", "flac"],
    ".mp3": ["-c:a", "libmp3lame", "-b:a", "192k"],
    ".m4a": ["-c:a", "aac", "-b:a", "192k"],
    ".aac": ["-c:a", "aac", "-b:a", "192k"],
    ".ogg": ["-c:a", "libvorbis", "-q:a", "5"],
}


class FfmpegVoiceMaster:
    def __init__(self, ffmpeg: str | None = None, model_path: Path | None = None,
                 sample_rate: int = 48000) -> None:
        self._ffmpeg = ffmpeg or resolve_ffmpeg("ffmpeg")
        self._model = model_path if (model_path and model_path.exists()) else None
        self._sr = sample_rate
        # ffmpeg corre con cwd = carpeta del modelo para referenciarlo por nombre
        # (evita romper el filtergraph con ':' o espacios de la ruta absoluta).
        self._cwd = str(self._model.parent) if self._model else None

    @property
    def uses_rnnoise(self) -> bool:
        return self._model is not None

    # ---- construcción del filtergraph (puro, testeable) -------------------
    def _denoise(self, preset: VoicePreset) -> str | None:
        mode = preset.denoise
        use_rnn = (mode == "rnnoise") or (mode == "auto" and self._model is not None)
        if use_rnn and self._model is not None:
            # cwd = carpeta del modelo. mix < 1.0: ver nota en VoicePreset.denoise_mix
            # (a 1.0 el modelo puede confundir sibilantes con ruido y comérselas).
            stage = f"arnndn=m={self._model.name}:mix={preset.denoise_mix}"
            if preset.denoise_polish_db:
                # pulido suave para el ruido de fondo constante que rnnoise no
                # ataca bien -- ver nota en VoicePreset.denoise_polish_db.
                stage += f",afftdn=nr={preset.denoise_polish_db}:nf=-25"
            return stage
        if mode != "off":
            return f"afftdn=nr={preset.denoise_db}:nf=-25"
        return None

    def denoise_label(self, preset: VoicePreset) -> str:
        """Qué denoise usa REALMENTE la cadena para este preset (para reportes)."""
        dn = self._denoise(preset)
        if dn is None:
            return "off"
        if dn.startswith("arnndn"):
            return "rnnoise (ML) + afftdn (pulido)" if "afftdn" in dn else "rnnoise (ML)"
        return "afftdn"

    def _pre_chain(self, preset: VoicePreset) -> list[str]:
        """Restauración + tonal (denoise, de-hum, HP/LP, EQ, de-ess estático)."""
        f: list[str] = []
        dn = self._denoise(preset)
        if dn:
            f.append(dn)
        if preset.dehum:
            for hz in (preset.dehum, preset.dehum * 2):
                f.append(f"equalizer=f={hz}:width_type=q:w=30:g=-18")
        f.append(f"highpass=f={preset.highpass}")
        if preset.lowpass:
            f.append(f"lowpass=f={preset.lowpass}")
        for b in preset.eq:
            f.append(f"equalizer=f={b.freq}:width_type=q:w={b.q}:g={b.gain}")
        if preset.deess_mode == "static" and preset.deess_gain:
            f.append(f"equalizer=f={preset.deess_freq}:width_type=q:w=2.0:g={preset.deess_gain}")
        return f

    def _post_chain(self, preset: VoicePreset) -> list[str]:
        """Exciter (aire) + gate + compresión + limitador."""
        f: list[str] = []
        if preset.exciter:
            f.append(f"aexciter=amount={preset.exciter}:freq=7500:blend=0")
        if preset.gate:
            f.append(f"agate=threshold={_db2lin(preset.gate_threshold):.5f}:ratio=2"
                     f":attack=10:release={preset.gate_release}")
        # threshold y makeup son lineales para ffmpeg (0..1 y 1..64) salvo que
        # se les ponga el sufijo "dB" explícito -- sin el "dB" en makeup, un
        # makeup=3 (pensado como +3dB) se aplicaba como x3 lineal (+9.5dB) y
        # saturaba el limitador (clipping real, confirmado con astats).
        f.append(
            f"acompressor=threshold={preset.comp_threshold}dB:ratio={preset.comp_ratio}"
            f":attack={preset.comp_attack}:release={preset.comp_release}:makeup={preset.comp_makeup}dB"
        )
        f.append(f"alimiter=limit={_db2lin(preset.limit_db):.5f}")
        return f

    def build_graph(self, preset: VoicePreset) -> str:
        """Filtergraph completo desde [0:a] hasta la etiqueta [pre] (sin loudnorm,
        que se añade por pasada). En modo `dynamic` inserta un de-esser real:
        separa la banda alta (acrossover), comprime solo sus picos y re-mezcla."""
        pre = ",".join(self._pre_chain(preset))
        post = ",".join(self._post_chain(preset))
        if preset.deess_mode == "dynamic":
            deess = (f"acompressor=threshold={preset.deess_threshold}dB"
                     f":ratio={preset.deess_ratio}:attack=1:release=40")
            return ";".join([
                f"[0:a]{pre}[t]",
                f"[t]acrossover=split={preset.deess_split}[dlo][dhi]",
                f"[dhi]{deess}[dhc]",
                f"[dlo][dhc]amix=inputs=2:normalize=0[dm]",
                f"[dm]{post}[pre]",
            ])
        return f"[0:a]{pre},{post}[pre]"  # static / off: cadena lineal

    def _loudnorm(self, preset: VoicePreset, extra: str) -> str:
        return f"loudnorm=I={preset.lufs}:TP={preset.tp}:LRA={preset.lra}{extra}"

    # ---- aplicación -------------------------------------------------------
    def enhance(self, src: Path, dest: Path, preset: VoicePreset) -> Path:
        # absolutas: ffmpeg corre con cwd en la carpeta del modelo, así que las
        # rutas relativas de entrada/salida se romperían.
        src, dest = src.resolve(), dest.resolve()
        if not src.exists():
            raise FileNotFoundError(f"No existe el audio de entrada: {src}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        graph = self.build_graph(preset)

        # Pass 1: medir loudness tras toda la cadena.
        p1 = self._run([
            "-i", str(src),
            "-filter_complex", f"{graph};[pre]{self._loudnorm(preset, ':print_format=json')}[out]",
            "-map", "[out]", "-f", "null", "-",
        ], capture=True)
        m = _parse_loudnorm_json(p1.stderr)

        # Pass 2: aplicar loudnorm con las mediciones (consistencia real).
        measured = (
            f":measured_I={m['input_i']}:measured_TP={m['input_tp']}"
            f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
            f":offset={m['target_offset']}:linear=true:print_format=summary"
        )
        codec = _CODEC_BY_EXT.get(dest.suffix.lower(), ["-c:a", "pcm_s24le"])
        self._run([
            "-y", "-i", str(src),
            "-filter_complex", f"{graph};[pre]{self._loudnorm(preset, measured)}[out]",
            "-map", "[out]", "-ar", str(self._sr), *codec, str(dest),
        ])
        logger.info("Masterizado -> %s (preset=%s)", dest, preset.name)
        return dest

    def measure_loudness(self, src: Path) -> dict:
        p = self._run([
            "-i", str(src.resolve()), "-af", "loudnorm=print_format=json", "-f", "null", "-",
        ], capture=True)
        return _parse_loudnorm_json(p.stderr)

    # ---- helpers ----------------------------------------------------------
    def _run(self, args: list[str], capture: bool = False) -> subprocess.CompletedProcess:
        cmd = [self._ffmpeg, "-hide_banner", "-nostdin", *args]
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=self._cwd)
        if proc.returncode != 0 and not capture:
            raise RuntimeError(f"ffmpeg falló:\n{proc.stderr[-2000:]}")
        return proc


def _db2lin(db: float) -> float:
    return 10 ** (db / 20.0)


def _parse_loudnorm_json(stderr: str) -> dict:
    """Extrae el bloque JSON que loudnorm imprime al final del stderr."""
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, re.DOTALL)
    if not matches:
        raise RuntimeError(f"No se pudo leer la medición de loudnorm:\n{stderr[-1500:]}")
    return json.loads(matches[-1])
