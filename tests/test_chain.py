from dataclasses import replace

from voice_assistance.adapters.ffmpeg_master import FfmpegVoiceMaster, _db2lin
from voice_assistance.domain.preset import PRESETS


def _graph(model_path=None, preset_name="narracion"):
    m = FfmpegVoiceMaster(ffmpeg="ffmpeg", model_path=model_path)
    return m, m.build_graph(PRESETS[preset_name])


def test_falls_back_to_afftdn_without_model():
    m, g = _graph()
    assert "afftdn" in g and "arnndn" not in g
    assert not m.uses_rnnoise


def test_uses_rnnoise_when_model_present(tmp_path):
    model = tmp_path / "rnnoise.rnnn"
    model.write_bytes(b"fake")
    m, g = _graph(model)
    assert "arnndn=m=rnnoise.rnnn" in g
    assert m.uses_rnnoise
    assert m._cwd == str(tmp_path)


def test_dynamic_deesser_uses_crossover():
    _, g = _graph()  # narracion = de-ess dinámico
    assert "acrossover=split=" in g
    assert "[dlo][dhc]amix=inputs=2:normalize=0[dm]" in g
    # el compresor de de-ess actúa rápido sobre la banda alta
    assert "attack=1:release=40" in g


def test_graph_starts_at_input_ends_at_pre_without_loudnorm():
    _, g = _graph()
    assert g.startswith("[0:a]")
    assert g.endswith("[pre]")
    assert "loudnorm" not in g


def test_static_mode_is_linear_no_crossover():
    m = FfmpegVoiceMaster(ffmpeg="ffmpeg", model_path=None)
    p = replace(PRESETS["narracion"], deess_mode="static")
    g = m.build_graph(p)
    assert "acrossover" not in g
    assert "equalizer=f=6500.0" in g  # dip estático de de-ess


def test_narracion_has_exciter_limpieza_does_not():
    _, gn = _graph(preset_name="narracion")
    _, gl = _graph(preset_name="limpieza")
    assert "aexciter" in gn
    assert "aexciter" not in gl


def test_ends_with_limiter_stage_before_pre():
    _, g = _graph()
    assert "alimiter=limit=" in g


def test_db2lin():
    assert abs(_db2lin(0.0) - 1.0) < 1e-9
    assert abs(_db2lin(-6.0) - 0.5012) < 1e-3
