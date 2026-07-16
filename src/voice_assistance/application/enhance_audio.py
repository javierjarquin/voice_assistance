"""Caso de uso: recibe un audio, lo masteriza según un preset y (opcional) reporta
el loudness antes/después para comparar."""

from dataclasses import dataclass
from pathlib import Path

from voice_assistance.domain.ports import AudioEnhancerPort
from voice_assistance.domain.preset import PRESETS, VoicePreset


@dataclass
class EnhanceReport:
    dest: Path
    preset: str
    before: dict
    after: dict


class EnhanceAudio:
    def __init__(self, enhancer: AudioEnhancerPort) -> None:
        self._enhancer = enhancer

    def execute(self, src: Path, dest: Path, preset: VoicePreset | str = "narracion",
                stats: bool = True) -> EnhanceReport:
        p = preset if isinstance(preset, VoicePreset) else PRESETS[preset]
        before = self._enhancer.measure_loudness(src) if stats else {}
        self._enhancer.enhance(src, dest, p)
        after = self._enhancer.measure_loudness(dest) if stats else {}
        return EnhanceReport(dest=dest, preset=p.name, before=before, after=after)
