# Physical spoofing evaluation (synthetic)

**Synthetic signals. These are best-case replays for the attacker (exact spectrum and level). No speaker, room, mounting or real pump is involved. Real behaviour is measured only by the bench protocol.**

Calibrated on genuine synthetic running and stopped windows, 5 seeds, 120 s per scenario. Values are the share of windows where the named thing happened. 'Fooled' means both channels agreed on the wrong state, which is the only way the node would report it to the server.

| scenario | what the attacker does | accel says RUNNING | mic says RUNNING | channels disagree | **node fooled** |
|---|---|---|---|---|---|
| genuine_stopped | pump stopped, nobody interferes | 0% | 0% | 0% | **0%** |
| genuine_running | pump running, nobody interferes | 100% | 100% | 0% | **0%** |
| speaker_replay_stopped | pump stopped; a speaker plays a running pump's sound near the node | 0% | 100% | 100% | **0%** |
| weak_speaker_replay_stopped | as above, a small speaker at 30% of the real level | 0% | 0% | 100% | **0%** |
| shaker_stopped | pump stopped; a vibration motor on the casing mimics the pump's vibration | 100% | 0% | 100% | **0%** |
| speaker_and_shaker_stopped | pump stopped; speaker AND shaker together (an attacker at the node with both) | 100% | 100% | 0% | **100%** |
| loud_noise_stopped | pump stopped; loud broadband noise near the node | 0% | 100% | 100% | **0%** |
| damped_running | pump running; the node is isolated from vibration (foam, lifted off the casing) | 0% | 100% | 100% | **0%** |

## What this says

* One channel alone can be pushed to the wrong answer in this model, but then the other channel disagrees and the pair is not believed.
* An attacker who defeats **both** channels at once (a speaker and a shaker at the node) fools it. That needs physical access to the node, which is outside what a remote SCADA attacker has. The node has no tamper detection (case switch, lift-off check), so this attack is not covered; adding one would be future work.
* Nothing here was measured on a real pump, speaker or mounting. Run `docs/SPOOF_BENCH_PROTOCOL.md` for that.
