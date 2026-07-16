"""Presets de masterización de voz: describen la cadena "de estudio" de forma
pura (sin ffmpeg). Un preset dice cuánto denoise, qué EQ, cuánta compresión y a
qué loudness dejar la narración. El adaptador de ffmpeg lo traduce a filtros."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EqBand:
    """Banda de ecualización paramétrica (peaking)."""

    freq: float      # Hz
    q: float         # ancho (mayor = más angosto)
    gain: float      # dB (+ realza, - atenúa)


@dataclass(frozen=True)
class VoicePreset:
    name: str
    # 1. Restauración
    highpass: float = 80.0            # corta rumble por debajo
    lowpass: float | None = 12000.0   # corta hiss por encima (None = sin corte)
    denoise: str = "auto"             # auto | rnnoise | afftdn | off
    denoise_db: float = 12.0          # reducción de ruido (dB) para afftdn
    dehum: int | None = None          # 50 o 60 Hz (quita zumbido eléctrico); None = off
    # 2. Tonal
    eq: tuple[EqBand, ...] = ()
    # 3. Dinámica
    #   de-ess dinámico real: separa la banda alta (acrossover), comprime solo
    #   los picos de sibilancia y vuelve a mezclar. "static" = dip fijo de EQ
    #   (fallback), "off" = sin de-ess.
    deess_mode: str = "dynamic"       # dynamic | static | off
    deess_split: float = 5500.0       # crossover de la banda de sibilancia
    deess_threshold: float = -26.0    # umbral del compresor de la banda alta
    deess_ratio: float = 4.0
    deess_freq: float = 6500.0        # (solo modo static) centro del dip
    deess_gain: float = -4.0          # (solo modo static)
    exciter: float | None = None      # aire/brillo (aexciter amount); None = off
    gate: bool = False                # puerta suave (respiraciones/silencios)
    gate_threshold: float = -42.0
    comp_threshold: float = -20.0
    comp_ratio: float = 3.0
    comp_attack: float = 6.0
    comp_release: float = 120.0
    comp_makeup: float = 3.0
    # 4. Loudness / final
    limit_db: float = -1.5            # techo del limitador (dBFS)
    lufs: float = -16.0               # loudness integrado objetivo
    tp: float = -1.5                  # true peak máximo
    lra: float = 11.0                 # rango de loudness objetivo


# Voz cálida y presente para narración de historias (-16 LUFS, estándar de voz).
NARRACION = VoicePreset(
    name="narracion", exciter=1.5,
    eq=(EqBand(250, 1.2, -2.5), EqBand(3000, 1.0, 2.5), EqBand(9000, 1.5, 2.0)),
)

# Más brillo y pegada, loudness de YouTube/Shorts (-14 LUFS).
YOUTUBE = VoicePreset(
    name="youtube", lufs=-14.0, comp_ratio=3.5, comp_makeup=3.5, exciter=2.5,
    eq=(EqBand(250, 1.2, -2.0), EqBand(3500, 1.0, 3.0), EqBand(10000, 1.5, 2.5)),
)

# Tomas caseras ruidosas: denoise fuerte + gate + de-hum (sin exciter, no realza ruido).
LIMPIEZA = VoicePreset(
    name="limpieza", denoise="afftdn", denoise_db=20.0, gate=True, dehum=60,
    deess_threshold=-24.0,
    eq=(EqBand(200, 1.2, -3.0), EqBand(3000, 1.0, 2.0), EqBand(8000, 1.5, 1.5)),
)

PRESETS: dict[str, VoicePreset] = {p.name: p for p in (NARRACION, YOUTUBE, LIMPIEZA)}
DEFAULT_PRESET = "narracion"
