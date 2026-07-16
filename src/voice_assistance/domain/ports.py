"""Puerto de masterización: cualquier motor (ffmpeg, DeepFilterNet, ...) que sepa
tomar un audio y devolverlo a nivel de estudio implementa esta interfaz."""

from pathlib import Path
from typing import Protocol

from voice_assistance.domain.preset import VoicePreset


class AudioEnhancerPort(Protocol):
    def enhance(self, src: Path, dest: Path, preset: VoicePreset) -> Path:
        """Procesa `src` según `preset` y escribe el resultado en `dest`."""
        ...

    def measure_loudness(self, src: Path) -> dict:
        """Loudness integrado/true-peak/LRA del audio (para reportes A/B)."""
        ...
