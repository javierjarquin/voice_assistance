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


def test_rnnoise_uses_partial_mix_not_full_wet(tmp_path):
    # mix=1.0 (100% procesado) confunde consonantes sibilantes con ruido y
    # las atenua fuerte -- medido con audio real: hasta -28dB en una "s".
    # denoise_mix debe ir en la cadena y no ser 1.0 por defecto.
    model = tmp_path / "rnnoise.rnnn"
    model.write_bytes(b"fake")
    m, g = _graph(model)
    assert "arnndn=m=rnnoise.rnnn:mix=0.6" in g


def test_rnnoise_gets_afftdn_polish_pass(tmp_path):
    # rnnoise solo no ataca bien el ruido de fondo CONSTANTE que persiste
    # durante el habla (el gate no ayuda ahi, solo actua en pausas). Una
    # segunda pasada suave de afftdn despues de arnndn lo reduce sin
    # comerse las sibilantes tanto como subir denoise_mix.
    model = tmp_path / "rnnoise.rnnn"
    model.write_bytes(b"fake")
    m, g = _graph(model)
    assert "arnndn=m=rnnoise.rnnn:mix=0.6,afftdn=nr=4.0:nf=-25" in g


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


def test_compressor_makeup_is_in_decibels():
    # acompressor.makeup es lineal en ffmpeg (rango 1-64) salvo que lleve el
    # sufijo "dB" -- sin él, un makeup pensado como dB se aplica en lineal
    # (mucho mas fuerte) y satura el limitador con clipping real (confirmado
    # con astats: Min level pinned en -1.0 exacto antes de este fix).
    import re

    _, g = _graph()
    assert re.search(r"makeup=1\.8dB\b", g), g


def test_compressor_ratio_is_gentle_to_avoid_pumping():
    # ratio=3.0 con release=120ms generaba "pumping" audible (medido: la
    # ganancia implicita del compresor oscilaba 5.58dB siguiendo el ritmo de
    # las silabas). Alargar el release lo empeoraba; bajar el ratio a 1.8 lo
    # redujo 33% sin perder compresion util (loudnorm nivela el resto).
    import re

    _, g = _graph()
    # el ratio del compresor PRINCIPAL (no el del de-esser, que es ratio=4.0
    # a proposito -- ese actua rapido solo sobre sibilantes, no pumpea igual)
    assert re.search(r"threshold=-20\.0dB:ratio=1\.8\b", g), g


def test_db2lin():
    assert abs(_db2lin(0.0) - 1.0) < 1e-9
    assert abs(_db2lin(-6.0) - 0.5012) < 1e-3
