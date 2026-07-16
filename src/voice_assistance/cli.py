"""CLI: voice-assistance IN OUT [--preset ...] — deja un audio a nivel de estudio."""

import argparse
import logging
from dataclasses import replace
from pathlib import Path

from voice_assistance.adapters.ffmpeg_master import FfmpegVoiceMaster
from voice_assistance.application.enhance_audio import EnhanceAudio, EnhanceReport
from voice_assistance.domain.preset import DEFAULT_PRESET, PRESETS
from voice_assistance.infrastructure.ffmpeg_locator import resolve_ffmpeg

# models/rnnoise.rnnn en la raíz del proyecto (src/voice_assistance/cli.py -> ../../..)
DEFAULT_MODEL = Path(__file__).resolve().parents[2] / "models" / "rnnoise.rnnn"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="voice-assistance",
        description="Masteriza un audio a nivel de estudio para narraciones.",
    )
    ap.add_argument("input", help="audio de entrada (wav/mp3/m4a/flac/...)")
    ap.add_argument("output", help="audio de salida (extensión define el formato)")
    ap.add_argument("--preset", choices=list(PRESETS), default=DEFAULT_PRESET,
                    help=f"cadena a aplicar (def. {DEFAULT_PRESET})")
    ap.add_argument("--lufs", type=float, default=None, help="override del loudness objetivo")
    ap.add_argument("--denoise", choices=["auto", "rnnoise", "afftdn", "off"], default=None,
                    help="override del denoise")
    ap.add_argument("--model", default=str(DEFAULT_MODEL), help="modelo RNNoise .rnnn")
    ap.add_argument("--ffmpeg", default=None, help="ruta a ffmpeg (o carpeta bin)")
    ap.add_argument("--no-stats", action="store_true", help="no medir loudness antes/después")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    preset = PRESETS[args.preset]
    overrides = {}
    if args.lufs is not None:
        overrides["lufs"] = args.lufs
    if args.denoise is not None:
        overrides["denoise"] = args.denoise
    if overrides:
        preset = replace(preset, **overrides)

    model = Path(args.model) if args.model else None
    master = FfmpegVoiceMaster(
        ffmpeg=args.ffmpeg or resolve_ffmpeg("ffmpeg"), model_path=model,
    )
    report = EnhanceAudio(master).execute(
        Path(args.input), Path(args.output), preset, stats=not args.no_stats,
    )
    _print_report(report, master.denoise_label(preset))
    return 0


def _print_report(rep: EnhanceReport, denoise: str) -> None:
    print(f"\n[ok] {rep.dest}  (preset: {rep.preset})")
    print(f"     denoise: {denoise}")
    if rep.before and rep.after:
        b, a = rep.before, rep.after
        print(f"     loudness : {b.get('input_i')} -> {a.get('input_i')} LUFS")
        print(f"     true peak: {b.get('input_tp')} -> {a.get('input_tp')} dBTP")
        print(f"     LRA      : {b.get('input_lra')} -> {a.get('input_lra')}")
