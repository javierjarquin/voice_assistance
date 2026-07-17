# voice_assistance

Masteriza un audio y lo deja **a nivel de estudio para narraciones**. Recibe
cualquier audio (voz cruda, TTS, toma casera) y devuelve una narración limpia,
presente y con loudness consistente.

Cadena (motor híbrido: denoise ML + ffmpeg):

```
denoise (RNNoise/afftdn) → highpass/lowpass → EQ (barro-, presencia+, aire+)
   → de-ess → [gate] → compresión → limitador → loudnorm 2 pasadas
```

El **loudnorm de 2 pasadas** (mide y luego aplica) es lo que da consistencia real,
no solo "normalizar".

## Requisitos
- **ffmpeg** en el PATH (o `--ffmpeg <ruta>`; en Windows detecta el de winget/Gyan).
  Necesita los filtros `arnndn`, `afftdn`, `acompressor`, `alimiter`, `loudnorm`.
- Python 3.10+. **Sin dependencias de Python** (solo stdlib).
- Opcional: modelo RNNoise en `models/rnnoise.rnnn` para el denoise ML. Sin él,
  cae a `afftdn` (denoise nativo de ffmpeg) automáticamente.

## Uso

```bash
python -m voice_assistance entrada.wav salida.wav
python -m voice_assistance toma.mp3 narracion.wav --preset narracion
python -m voice_assistance ruidoso.wav limpio.wav --preset limpieza
python -m voice_assistance voz.wav yt.wav --preset youtube --lufs -14
```

O tras instalar (`pip install -e .`): `voice-assistance in.wav out.wav`.

### Opciones
- `--preset narracion|youtube|limpieza`
- `--lufs <N>`  override del loudness objetivo
- `--denoise auto|rnnoise|afftdn|off`
- `--model <ruta.rnnn>`  modelo RNNoise
- `--ffmpeg <ruta>`  binario o carpeta bin de ffmpeg
- `--no-stats`  no medir loudness antes/después

## Presets
| Preset | Loudness | Para qué |
|--------|:--------:|----------|
| `narracion` | −16 LUFS | Voz cálida y presente (default) |
| `youtube`   | −14 LUFS | Más brillo/pegada, estándar YouTube/Shorts |
| `limpieza`  | −16 LUFS | Tomas ruidosas: denoise fuerte + gate + de-hum |

## Cómo grabar (para que la herramienta tenga que corregir lo mínimo)

La masterización no hace magia: cuanto mejor entra el audio, mejor sale. De
mayor a menor impacto:

1. **Cerca del micrófono — 15-20 cm** (una mano abierta de distancia). Entra
   más fuerte tu voz relativa al ruido del cuarto; menos "inflar" volumen
   después, que es lo que hace más audible cualquier ruido de fondo.
2. **Apuntá a picos de -12 a -6 dBFS** al grabar (mirá el medidor de nivel de
   tu app). Ni tan flojo (ruido relativamente más fuerte) ni tan fuerte que
   corte.
3. **Apagá fuentes de ruido constante antes de grabar**: ventilador, aire
   acondicionado, cargador cerca del micrófono, notificaciones del teléfono.
   Este es justo el ruido más difícil de quitar después sin dañar la voz.
4. **Cuarto con tela, no cuarto vacío**: ropa, cortinas, alfombra, sofá —
   cualquier superficie blanda reduce el eco. Evitá baños/cocinas (paredes
   duras y paralelas).
5. **Mantené la misma distancia todo el take** (un soporte/atril ayuda). Si
   te alejás a mitad de grabación, la voz queda más floja ahí y el ruido de
   fondo se nota más por contraste.
6. **WAV en vez de m4a/AAC si tu app lo permite** — no es grave si no, pero
   da más margen para trabajar.
7. **Hablá ligeramente al costado del micrófono**, no directo de frente —
   reduce los "pops" de p/b/t sin necesitar filtro antipop.
8. **Grabá 10 segundos de prueba primero**, procesalos y escuchá — así
   detectás problemas de ambiente antes de grabar todo el take.

## Si no suena bien: qué tocar

Los defaults de `narracion`/`youtube` están afinados con audio real, pero
"óptimo" depende de cuánto ruido tenga tu grabación y de tu ritmo de habla.
Si algo no convence, estos son los parámetros que más importan (en
`domain/preset.py`):

| Síntoma | Parámetro | Qué hacer |
|---|---|---|
| Se come consonantes (s/f/ch suenan apagadas) | `denoise_mix` | Bajarlo (ej. 0.5) |
| Queda ruido de fondo audible durante el habla | `denoise_polish_db` | Subirlo (ej. 6-8) — cuesta algo de sibilancia, es un trade-off |
| Se escucha "bombeo"/respiración en el volumen | `comp_ratio` (+ `comp_makeup` igual) | Bajarlo (ej. 1.5) |
| Ruido de fondo entre palabras/pausas | `gate_threshold` | Subirlo más cerca de 0 (ej. -38) si sigue sonando; bajarlo si corta voz floja |
| Pausas cortas (respiraciones) no cierran bien | `gate_release` | Bajarlo más (ej. 30) |

No hay combinación que sirva para todo — es un balance entre "limpio" y
"natural". Los valores de este repo están validados con grabaciones caseras
reales (ver commits para el detalle de las mediciones).

## Arquitectura (hexagonal)
```
domain/preset.py     VoicePreset + presets (puro)
domain/ports.py      AudioEnhancerPort
adapters/ffmpeg_master.py   FfmpegVoiceMaster (cadena + loudnorm 2-pass)
application/enhance_audio.py  EnhanceAudio (caso de uso + A/B loudness)
infrastructure/ffmpeg_locator.py   localiza ffmpeg
cli.py               CLI
```
Un backend DeepFilterNet (de-reverb ML más fuerte) se puede enchufar luego
implementando `AudioEnhancerPort`.

## Tests
```bash
pip install -e ".[dev]"
python -m pytest -q
```
