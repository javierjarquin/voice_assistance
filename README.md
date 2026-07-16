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
python -m pytest -q
```
