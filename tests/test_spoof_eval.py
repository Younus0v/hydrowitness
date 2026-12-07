"""The physical-spoofing evaluation on synthetic signals: controls behave, a one-channel attack is not believed, a two-channel attack is."""
import wave

from training import spoof_eval as se


def test_controls_and_single_channel_attacks_do_not_fool_the_pair_but_a_two_channel_attack_does():
    rep = se.evaluate(seeds=(11, 12), seconds=60)
    s = rep["scenarios"]
    assert s["genuine_stopped"]["node_fooled"] == 0 and s["genuine_running"]["node_fooled"] == 0
    assert s["genuine_running"]["both_say_R"] > 0.9
    for name in ("speaker_replay_stopped", "shaker_stopped", "loud_noise_stopped", "damped_running"):
        assert s[name]["node_fooled"] < 0.1, name
    assert s["speaker_and_shaker_stopped"]["node_fooled"] > 0.9                  # stated plainly, not hidden
    assert "Synthetic" in rep["limits"]


def test_report_states_its_limits_and_the_wav_files_are_valid(tmp_path):
    rep = se.evaluate(seeds=(11,), seconds=40)
    md = se.markdown(rep)
    assert "Synthetic signals" in md and "no tamper detection" in md
    files = se.write_wavs(tmp_path, seconds=2)
    assert len(files) == 3
    with wave.open(str(files[0])) as w:
        assert w.getframerate() == 16000 and w.getsampwidth() == 2 and w.getnframes() == 32000
