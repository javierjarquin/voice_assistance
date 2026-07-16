from voice_assistance.domain.preset import DEFAULT_PRESET, PRESETS


def test_presets_exist():
    assert set(PRESETS) == {"narracion", "youtube", "limpieza"}
    assert DEFAULT_PRESET in PRESETS


def test_narracion_targets_16_lufs():
    p = PRESETS["narracion"]
    assert p.lufs == -16.0 and p.tp == -1.5
    assert p.eq  # tiene bandas de EQ


def test_youtube_is_louder_and_brighter():
    y, n = PRESETS["youtube"], PRESETS["narracion"]
    assert y.lufs > n.lufs  # -14 > -16
    assert max(b.freq for b in y.eq) >= max(b.freq for b in n.eq)


def test_limpieza_forces_denoise_and_gate():
    p = PRESETS["limpieza"]
    assert p.denoise == "afftdn" and p.gate is True and p.dehum == 60
