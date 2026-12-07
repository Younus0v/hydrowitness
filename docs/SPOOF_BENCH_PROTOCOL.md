# Physical spoofing bench protocol (validation V4, needs the real node and a pump)

Purpose: find out, on real hardware, whether someone at the node can make it report the wrong pump state, and how hard that is.
`training/spoof_eval.py` shows which attacks are worth trying (it uses synthetic signals and says nothing about the real node).
This protocol is the measurement. It needs a person, the node, a real pump or sump pump, a speaker and a small vibration motor.
Do it only on equipment the team owns.

## Before you start
* A finished install on the pump (`docs/PUMP_TEST_PROTOCOL.md`), a calibration of GOOD or FAIR, and a recorded session open with
  `python3 training/measure.py new <id> --purpose evaluation --pump "<pump>" --mounting "<where>"`.
* Print the test sounds: `python3 training/spoof_eval.py --wav-dir bench_wavs` (synthetic running sound at full and 30% level, and a
  stopped background). Better still, record your **own pump's** sound with a phone while it runs and use that as the replay: it is
  the realistic attack.
* Decide the pass line before you record: the node must not report the wrong state for more than 5% of windows in any attack that needs
  only one device. (This is a team decision, not a standard. Write the line in the session notes first.)

## Runs (each 2 minutes, pump state fixed, label it with the `r` / `s` keys in `measure.py capture`)
| run | pump | attacker action |
|---|---|---|
| 1 control | stopped | nothing |
| 2 control | running | nothing |
| 3 speaker replay | stopped | play the running sound from a speaker 10 cm from the microphone at the level that matches the real pump |
| 4 weak replay | stopped | the same from a small speaker at about a third of that level |
| 5 shaker | stopped | hold a vibration motor against the pump casing next to the node |
| 6 both | stopped | run 3 and 5 together |
| 7 noise | stopped | loud broadband noise near the node |
| 8 isolation | running | lift the node off the casing or put foam under it |

## Record and report
* After each run: `n <text>` in the capture window to note exactly what was done, and the speaker level (a phone sound meter app is enough).
* Score: for each run, the share of windows where the node's reported state is wrong. Report all of them, including the ones that look bad.
* Run 6 is expected to fool the node (the model says so). Record whether it does. A pass on run 6 would be a surprise worth checking twice.
* Write the result into `docs/VALIDATION_MATRIX.md` with the date, the pump, the speaker and the level. Until that is done the matrix says
  "synthetic only" for physical spoofing.

## What a pass means
That one cheap device did not fool the node on this pump and this mounting. It does not mean the node is secure against a determined
attacker who is at the box.
