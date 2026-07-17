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
    # Mezcla seca/húmeda del denoise ML (arnndn), -1..1, 1.0 = 100% procesado.
    # A 1.0, RNNoise puede confundir consonantes sibilantes (s/f/ch, energía
    # de banda ancha sin armónicos) con ruido y las atenúa fuerte -- medido:
    # hasta -28dB en una "s" real, mientras que el piso de ruido en las
    # pausas apenas cambiaba entre mix=1.0 y mix=0.3 en una grabación no muy
    # ruidosa. 0.6 conserva la mayor parte del denoise con mucho menos daño
    # a la voz; en una toma realmente ruidosa puede valer subirlo.
    denoise_mix: float = 0.6
    # Segunda pasada, MAS SUAVE, de afftdn despues de rnnoise -- rnnoise no es
    # muy efectivo contra ruido de fondo constante (hiss/rumble de sala) que
    # persiste DURANTE el habla, donde el gate no puede ayudar (solo actua en
    # pausas). Medido en una toma real: subir denoise_mix casi no reducia ese
    # ruido (+0.8dB nomas) y ya danaba sibilantes tanto como esto; afftdn en
    # cambio SI lo reduce, con daño a sibilantes proporcional y mas eficiente.
    # 0.0 = desactivado.
    denoise_polish_db: float = 4.0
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
    # release=200ms sonaba parejo en pausas LARGAS pero no le daba tiempo a
    # cerrar en pausas cortas (respiraciones entre palabras, 60-180ms) --
    # medido: desviacion de 11.2dB entre pausas (algunas a -94dB, otras a
    # -58dB), y un desvanecimiento lento y audible al final de cada frase.
    # 50ms cierra a tiempo incluso en pausas cortas (desviacion baja a
    # ~4.2dB) sin tocar la voz (no afecta sibilantes, viven en el ataque).
    gate_release: float = 50.0
    comp_threshold: float = -20.0
    # ratio=3.0 con release=120ms generaba "pumping" audible: medido con
    # audio real, la ganancia implicita del compresor oscilaba +3.0/-2.6dB
    # (rango 5.58dB) siguiendo el ritmo de las silabas. Probé alargar el
    # release (250/350ms) para suavizarlo -- empeoró (mas rango, no menos).
    # Lo que sí funciona es bajar el ratio: a 1.8 el rango de oscilación baja
    # a 3.72dB (-33%) y la variación cuadro a cuadro baja 34%, con buena
    # compresión igual (la nivelación final la termina loudnorm de todos
    # modos). Mientras mas bajo el ratio, mas suave -- 1.8 es buen punto
    # medio entre "no bombea" y "sigue siendo compresión real".
    comp_ratio: float = 1.8
    comp_attack: float = 6.0
    comp_release: float = 120.0
    comp_makeup: float = 1.8          # dB (ver nota en ffmpeg_master._post_chain)
    # 4. Loudness / final
    limit_db: float = -1.5            # techo del limitador (dBFS)
    lufs: float = -16.0               # loudness integrado objetivo
    tp: float = -1.5                  # true peak máximo
    lra: float = 11.0                 # rango de loudness objetivo


# Voz cálida y presente para narración de historias (-16 LUFS, estándar de voz).
# gate=True: el ruido de fondo del original (mic/sala) queda ~10-11dB mas
# audible tras subir el loudness al target -- medido: el piso de ruido en
# pausas sube justo lo mismo que sube el track entero (no es un artefacto de
# la cadena, es la grabación ya normalizada). El gate lo tapa en las pausas
# sin tocar la voz (las sibilantes, mas fuertes, quedan por encima del umbral).
NARRACION = VoicePreset(
    name="narracion", exciter=1.5, gate=True,
    eq=(EqBand(250, 1.2, -2.5), EqBand(3000, 1.0, 2.5), EqBand(9000, 1.5, 2.0)),
)

# Más brillo y pegada, loudness de YouTube/Shorts (-14 LUFS).
# comp_ratio/comp_makeup bajados en la misma proporción que NARRACION (ver
# nota de "pumping" en VoicePreset.comp_ratio) -- mismo problema, mismo fix.
YOUTUBE = VoicePreset(
    name="youtube", lufs=-14.0, comp_ratio=2.1, comp_makeup=2.1, exciter=2.5, gate=True,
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
