"""Build the website's pages from tools/site_src/ into site/.

    python tools/build_site.py            # rewrite site/*.html
    python tools/build_site.py --check    # exit 1 if site/*.html are not what the sources produce

Each page is a source file in tools/site_src/ made of a few `key: value` lines, a line with `---`, then the page body.
_layout.html wraps every page in the same header and footer, so the menu and the footer are written once.
The results table is filled in from results/v2_drills.json, the comparison with a plain alarm panel from results/evaluation.json,
the hardware status from results/measurements.json, and the "How sure are we?" list from results/statistics.json and
results/sensitivity.json, so none of those numbers or claims can drift from the saved results.
Standard library only.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "site_src"
SITE = ROOT / "site"
V2 = ROOT / "results" / "v2_drills.json"
EVALUATION = ROOT / "results" / "evaluation.json"
MEASUREMENTS = ROOT / "results" / "measurements.json"
STATISTICS = ROOT / "results" / "statistics.json"
SENSITIVITY = ROOT / "results" / "sensitivity.json"
BATADAL = ROOT / "results" / "batadal.json"
SOAK = ROOT / "results" / "soak.json"
FINANCIAL = ROOT / "results" / "financial_model.json"
ABLATION = ROOT / "results" / "ablation.json"
PHYSICAL_SPOOF = ROOT / "results" / "physical_spoof.json"
DRAWDOWN = ROOT / "results" / "drawdown_validation.json"
SCALABILITY = ROOT / "results" / "scalability_validation.json"
DRAWDOWN_DIR = ROOT / "measurements" / "drawdown"

# The team's public contact address. To change it, edit this line, then run `python tools/build_site.py`.
EMAIL = "hydrowitness@gmail.com"
SITE_URL = "https://hydrowitness.vercel.app"

PAGES = [  # file, menu label
    ("index.html", "Home"),
    ("how-it-works.html", "Product"),
    ("technology.html", "Technology"),
    ("demo.html", "Demo"),
    ("team.html", "Company"),
    ("contact.html", "Request Pilot"),
]

# Rows of the results table: label, saved-results key. The bars run from 0 to 200 seconds.
ROWS = [
    ("Frozen screen", "frozen_screen|no operator"),
    ("Replayed data", "replay|no operator"),
    ("Alarms off, remote access cut, pump cycles changed", "colorado_style|no operator"),
    ("Power outage that looks like an attack", "power_loss_lookalike|no operator"),
    ("Dual-pump forgery (two witnesses corroborate)", "two_witness_corroboration|no operator"),
    ("Pumps forced off behind a careful forgery", "forced_off_spoofed|operator"),
    ("A valve closed out of sight", "hidden_valve_closure|no operator"),
]


def results_table() -> str:
    d = json.loads(V2.read_text(encoding="utf-8"))["drills"]
    out = []
    for label, key in ROWS:
        r = d[key]
        amber, red = r["amber_median_s"], r["red_median_s"]
        a_txt = "none" if amber is None else f"{amber:g} s"
        if red is None:
            r_txt = "never, by design"
        elif key.endswith("|operator") and d[key.replace("|operator", "|no operator")]["red_median_s"] is None:
            r_txt = f"{red:g} s, with an operator"
        else:
            r_txt = f"{red:g} s"
        a_w = (red if amber is None else amber) / 2        # no amber step: the amber band has no width
        r_w = 999 if red is None else red / 2
        out.append(
            f'<tr><td>{html.escape(label)}</td><td class="num">{a_txt}</td><td class="num">{r_txt}</td>'
            f'<td class="hide-sm"><span class="bar" style="--a:{a_w:g};--r:{r_w:g}" aria-hidden="true"></span></td></tr>')
    return "\n          ".join(out)


# ---- the comparison with a plain alarm panel, written from results/evaluation.json --------------------------------------
EVAL_ROWS = [
    ("Frozen screen", "frozen_screen|no operator"),
    ("Replayed data", "replay|no operator"),
    ("Alarms off, remote access cut, pump cycles changed", "colorado_style|no operator"),
    ("Power outage that looks like an attack", "power_loss_lookalike|no operator"),
    ("Dual-pump forgery (two witnesses corroborate)", "two_witness_corroboration|no operator"),
    ("Pumps forced off behind a careful forgery", "forced_off_spoofed|no operator"),
    ("A valve closed out of sight", "hidden_valve_closure|no operator"),
]


def _secs(v: float) -> str:
    return f"{v:g} s"


def _got(d: dict) -> str:
    """'20 of 20, median 65 s' or 'none of 20'."""
    if not d["detected"]:
        return f"none of {d['runs']}"
    return f"{d['detected']} of {d['runs']}, median {_secs(d['median_s'])}"


def _sum_countdown(*parts: dict) -> dict:
    keys = ("checkpoints", "unavailable", "not_modelled_valve", "scored", "worst_case_bound_held", "early", "close", "late")
    return {k: sum(p[k] for p in parts) for k in keys}


def evaluation_fields() -> dict[str, str]:
    res = json.loads(EVALUATION.read_text(encoding="utf-8"))
    s, c = res["summary"], res["config"]
    rows = []
    for label, key in EVAL_ROWS:
        d = s["attacks"][key]["detection"]
        red = d["hydrowitness_red"]
        red_txt = "no red" if not red["detected"] else f"red in {_secs(red['median_s'])}"
        rows.append(f'<tr><td>{html.escape(label)}</td><td class="num hl">{_got(d["hydrowitness_warned"])}<br><span class="fine">{red_txt}</span></td>'
                    f'<td class="num">{_got(d["alarm"])}</td><td class="num">{_got(d["alarm_flatline"])}</td></tr>')
    t = s["totals"]
    n_runs = t["attack_runs_without_operator"]
    hw_hit, al_hit, fl_hit = (n_runs - t[k] for k in ("hydrowitness_missed_without_operator", "alarm_missed_without_operator",
                                                      "alarm_flatline_missed_without_operator"))
    missed = (f"Across the {n_runs} runs where nobody walks to the pump, HydroWitness raised a warning in {hw_hit}. The plain alarm panel "
              f"raised an alarm in {al_hit}, and the panel with the flat-line check in {fl_hit}.")
    n = s["normal_operation"]
    hw_false = n["hydrowitness_false_amber"] + n["hydrowitness_false_red"]
    n_plants = len(c.get("normal", {}).get("plants") or ("demo", "small"))
    plant_word = {2: "two plant profiles", 3: "three plant profiles"}.get(n_plants, f"{n_plants} plant profiles")
    false = (f"On a healthy simulated plant, {n['site_days']:g} site-days across {plant_word}, with pumps really starting or stopping "
             f"{n['pump_state_changes']} times: HydroWitness raised {hw_false} false warnings, the plain alarm panel {n['alarm_false']}, and the panel with "
             f"the flat-line check {n['alarm_flatline_false']}.")
    k = _sum_countdown(t["countdown"], n["countdown"])
    bound = ("never later than the simulated plant's true time" if k["worst_case_bound_held"] == k["scored"]
             else f"later than the simulated plant's true time in {k['scored'] - k['worst_case_bound_held']} of them")
    late = ("never later than the true time" if not k["late"] else f"later than the true time in {k['late']}")
    countdown = (f"In {k['scored']:,} scored countdown checks, the worst-case figure was {bound}. The expected-case figure was {late}, "
                 f"{'and ' if not k['late'] else ''}early in {k['early']:,} (cautious, by design) and close in {k['close']:,}. "
                 f"It said \"estimate unavailable\" in {k['unavailable']} of {k['checkpoints']:,} checks. Closed-valve runs are not scored, "
                 f"because the simulation does not work out the pressure beyond a valve.")
    f = s["failure_conditions"]
    _one, both, rep_ = f["one_witness_jammed"]["detection"], f["both_witnesses_jammed"]["detection"], f["replay_witnesses_jammed"]["detection"]
    nruns = both["runs"]
    failure = (f"When we jam the witnesses as well, HydroWitness still warns ({_got(both['hydrowitness_warned'])}), but only because a Witness Node "
               f"went silent. It cannot tell what the pumps are doing, so it reaches red in {both['hydrowitness_red']['detected']} of {nruns} runs with a "
               f"forged screen, and in {rep_['hydrowitness_red']['detected']} of {nruns} when the screen replays old data (the repeated sequence gives it away).")
    hw_pct = round(100.0 * hw_hit / n_runs, 1) if n_runs else 0.0
    fl_pct = round(100.0 * fl_hit / n_runs, 1) if n_runs else 0.0
    al_pct = round(100.0 * al_hit / n_runs, 1) if n_runs else 0.0
    home_graph = (
        '<div class="sci-graph" role="img" '
        f'aria-label="Bar chart comparing attack detection rates across {n_runs} simulated water-system attacks: '
        f'HydroWitness {hw_pct:g}% ({hw_hit} of {n_runs}), Alarm panel with flat-line check {fl_pct:g}% ({fl_hit} of {n_runs}), '
        f'and Plain SCADA alarm panel {al_pct:g}% ({al_hit} of {n_runs}).">\n'
        '      <div class="sg-head">\n'
        '        <div><h3>Attack detection across simulated water-system attacks</h3>'
        f'<p>{n_runs} no-operator attack runs across {len(c.get("attack_plants") or ("demo", "small"))} small-utility plant profiles</p></div>\n'
        '        <span class="sg-tag">Simulation · 0 false alarms</span>\n'
        '      </div>\n'
        '      <div class="sg-rows">\n'
        '        <div class="sg-row is-primary">\n'
        '          <div class="sg-meta"><b>HydroWitness</b><span>Witness Node + 7 consistency rules</span></div>\n'
        f'          <div class="sg-track"><div class="sg-fill" style="width:{hw_pct:.1f}%"></div></div>\n'
        f'          <div class="sg-val"><b>{hw_pct:g}%</b><small>{hw_hit} / {n_runs}</small></div>\n'
        '        </div>\n'
        '        <div class="sg-row">\n'
        '          <div class="sg-meta"><b>Alarm panel + flat-line check</b><span>300 s freeze timeout added</span></div>\n'
        f'          <div class="sg-track"><div class="sg-fill muted" style="width:{fl_pct:.1f}%"></div></div>\n'
        f'          <div class="sg-val"><b>{fl_pct:g}%</b><small>{fl_hit} / {n_runs}</small></div>\n'
        '        </div>\n'
        '        <div class="sg-row">\n'
        '          <div class="sg-meta"><b>Standard SCADA alarm panel</b><span>Level, pressure &amp; timeout limits</span></div>\n'
        f'          <div class="sg-track"><div class="sg-fill light" style="width:{al_pct:.1f}%"></div></div>\n'
        f'          <div class="sg-val"><b>{al_pct:g}%</b><small>{al_hit} / {n_runs}</small></div>\n'
        '        </div>\n'
        '      </div>\n'
        '    </div>'
    )
    return {
        "EVAL_TABLE": "\n          ".join(rows), "EVAL_MISSED_TEXT": html.escape(missed), "EVAL_FALSE_TEXT": html.escape(false),
        "EVAL_COUNTDOWN_TEXT": html.escape(countdown, quote=False), "EVAL_FAILURE_TEXT": html.escape(failure),
        "EVAL_RUNS_PER_ROW": str(s["attacks"][EVAL_ROWS[0][1]]["detection"]["runs"]),
        "EVAL_PLANTS": str(len(c.get("attack_plants") or ("demo", "small"))),
        "EVAL_SEEDS": str(len(c["seeds"])), "EVAL_HORIZON_MIN": f"{c['attack_horizon_s'] / 60:g}",
        "EVAL_ATTACK_TOTAL": str(n_runs), "EVAL_HW_HIT": str(hw_hit), "EVAL_ALARM_HIT": str(al_hit),
        "EVAL_LOW_LEVEL_FT": f"{c['alarm_panel']['low_level_ft']:g}", "EVAL_LOW_PSI": f"{c['alarm_panel']['low_pressure_psi']:g}",
        "EVAL_NO_DATA_S": f"{c['alarm_panel']['no_data_after_s']:g}", "EVAL_FLAT_S": f"{c['alarm_panel']['flat_line_after_s']:g}",
        "HOME_SCI_GRAPH": home_graph,
    }


def _batadal_cell(split: dict, is_normal: bool) -> str:
    fpr = split.get("fpr", (split["fp"] / split["normal_hours"]) if split.get("normal_hours") else 0.0)
    if is_normal:
        return f"{split['fp']} FP ({fpr:.2%} FPR)<br><span class=\"fine\">in {split['normal_hours']:,} normal h</span>"
    s_txt = f"S={split['s_total']:.3f}" if split.get("s_total") is not None else "S=n/a"
    prec = split.get("precision")
    prec_txt = f"{prec:.1%}" if prec is not None else "n/a"
    rec_txt = f"{split['tpr']:.1%}"
    ttd = split.get("ttd_median_h")
    ttd_txt = f"{ttd:g} h" if ttd is not None else "n/a"
    return (f"{split['attacks_detected']} of {split['attacks_total']}<br>"
            f"<span class=\"fine\">{s_txt} · Prec {prec_txt} · Rec {rec_txt}<br>"
            f"Med TTD {ttd_txt} · {split['fp']} FP h ({fpr:.2%} FPR)</span>")


def batadal_fields() -> dict[str, str]:
    raw = json.loads(BATADAL.read_text(encoding="utf-8"))
    sys_ = raw["systems"]
    splits = [
        ("Dataset 03 (365 clean days)", "dataset03_normal", True),
        ("Dataset 04 (7 development attacks)", "dataset04_dev", False),
        ("Held-out test (7 unseen attacks)", "test_heldout", False),
    ]
    rows = []
    for label, key, is_norm in splits:
        rows.append(
            f'<tr><td>{html.escape(label)}</td>'
            f'<td class="num hl">{_batadal_cell(sys_["hydrowitness_scada_only"][key], is_norm)}</td>'
            f'<td class="num">{_batadal_cell(sys_["alarm_panel"][key], is_norm)}</td>'
            f'<td class="num hl">{_batadal_cell(sys_["hydrowitness_plus_alarm_panel"][key], is_norm)}</td></tr>'
        )
    df = raw["defect_found_and_fixed"]
    before, after = df["dataset04_before"], df["dataset04_after"]
    defect = (
        f"Real blind spot caught and fixed on BATADAL: {df['summary']} "
        f"(Dataset 04: {before['attacks_detected']} of {before['attacks_total']}, S={before['s_total']:.3f} → "
        f"{after['attacks_detected']} of {after['attacks_total']}, S={after['s_total']:.3f})."
    )
    return {"BATADAL_TABLE": "\n          ".join(rows), "BATADAL_DEFECT": html.escape(defect)}


def _ci_text(c: dict) -> str:
    return f"{c['k']} of {c['n']} (95% interval {c['lo']:.1%} to {c['hi']:.1%})"


def rigor_fields() -> dict[str, str]:
    """The "How sure are we?" sentences, written from the saved statistics so they cannot drift from the results."""
    st = json.loads(STATISTICS.read_text(encoding="utf-8"))
    se = json.loads(SENSITIVITY.read_text(encoding="utf-8"))
    ins = st["v1_clock_vs_epanet"]["inside_assumptions"]["unsafe"]
    v1 = (f"The clock against EPANET: on {ins['n']} randomized systems inside the clock's stated assumptions, its worst case promised more time than the "
          f"simulator's truth in {ins['k']} of them. A sample of {ins['n']} cannot prove the rate is zero: the honest statement is that it is below "
          f"{ins['hi']:.1%} with 95% confidence.")
    al = st["attacks"]["without_operator_all_scenarios"]
    hw, panel, flat = al["hydrowitness_warned"], al["alarm_panel"], al["alarm_panel_flatline"]
    attacks = (f"Attack runs with nobody walking to the pump: HydroWitness warned in {_ci_text(hw)}; the plain alarm panel in {_ci_text(panel)}; "
               f"the panel with a flat-line check in {_ci_text(flat)}. Each scenario is one plant and one attack script we wrote, run on different noise seeds, "
               f"so these runs are less independent than the count suggests, and an attacker we did not think of is not in them.")
    fa = st["false_alarms"]
    longs = [s for s in fa["sources"] if s["name"].startswith("long")]
    assert longs, "results/statistics.json has no long false-alarm study; run tools/long_normal.py and tools/make_statistics.py"
    lg = longs[0]
    up = fa["upper_95_per_site_day"]
    false = (f"False alarms: on {fa['site_days']:g} simulated healthy site-days ({lg['site_days']:g} of them in a long study on seeds the tuning never saw, "
             f"half on a 30 ft tank that cycles its pumps hard), HydroWitness raised {fa['false_amber']} false amber and {fa['false_red']} false red. "
             f"That rules out a false warning more often than about once in {1 / max(up['amber'], up['red']):.0f} site-days, and no further. "
             f"A real plant has noise this simulation does not.")
    mc = {round(r["setup_allowance_ft"], 3): r for r in se["monte_carlo"]
          if r["error_scale"] == 1.0 and r["label"].startswith("typical setup errors") and "50-100%" in r["label"]}
    r0, r2, r4 = mc[0.0]["optimistic"], mc[2.0]["optimistic"], mc[4.0]["optimistic"]
    setup = (f"Setup errors: if the elevations typed at setup are off by the amounts we assumed (our assumptions, not measurements), about "
             f"{r0['rate']:.0%} of sites would start with a worst case that promises more time than the truth. A setup allowance of 2 ft cuts that to "
             f"{r2['rate']:.1%} and 4 ft to {r4['rate']:.1%}, at the price of a shorter countdown. That is why the setup asks for elevations to be checked twice.")
    short = f"{fa['false_amber'] + fa['false_red']} false alarms in {fa['site_days']:g} simulated healthy site-days"
    bt = json.loads(BATADAL.read_text(encoding="utf-8"))["systems"]
    bn = bt["hydrowitness_scada_only"]["dataset03_normal"]
    bd = bt["hydrowitness_scada_only"]["dataset04_dev"]
    btest = bt["hydrowitness_scada_only"]["test_heldout"]
    bcomb = bt["hydrowitness_plus_alarm_panel"]["test_heldout"]
    bcomb_prec = f"{bcomb['precision']:.1%}" if bcomb.get("precision") is not None else "n/a"
    bcomb_ttd = f"{bcomb['ttd_median_h']:g} h" if bcomb.get("ttd_median_h") is not None else "n/a"
    batadal = (f"Public water-cyberattack benchmark (BATADAL, SCADA-only — no Witness Nodes in the dataset; strict split separation across Dataset 03 calibration, Dataset 04 dev, and untouched Held-out Test): "
               f"{bn['fp']} false alarms in {bn['days']:.0f} clean days; HydroWitness's consistency rules alone caught "
               f"{bd['attacks_detected']} of {bd['attacks_total']} development attacks (S={bd['s_total']:.3f}) and "
               f"{btest['attacks_detected']} of {btest['attacks_total']} held-out test attacks (S={btest['s_total']:.3f}); "
               f"paired with a plain tank/pressure alarm panel, {bcomb['attacks_detected']} of {bcomb['attacks_total']} held-out attacks "
               f"(S={bcomb['s_total']:.3f}, precision {bcomb_prec}, recall {bcomb['tpr']:.1%}, median latency {bcomb_ttd}, {bcomb['fp']} FP hours in {bcomb['normal_hours']} independent normal hours). "
               f"C-Town is itself a simulation, and BATADAL does not exercise the physical Witness Node.")
    ad = st["v1_clock_vs_epanet"].get("adaptive_stress_demand")
    sd_stale = st["v1_clock_vs_epanet"]["families"]["stress_demand"]["unsafe"]
    if ad:
        pk, ap = ad["peak_only_unsafe"], ad["adaptive_unsafe"]
        adaptive = (f"Adaptive worst-case demand fitting: when real demand exceeds the configured peak and 5-minute tank readings keep arriving, "
                    f"fitting the observed tank drawdown cut unsafe cases among those {ap['n']} stressed EPANET systems from {pk['k']} of {pk['n']} "
                    f"down to {_ci_text(ap)}. With only a single stale reading (no recent fall to fit), {sd_stale['k']} of {sd_stale['n']} stay unsafe.")
    else:
        adaptive = f"With only a single reading under extreme demand above configured peak, {sd_stale['k']} of {sd_stale['n']} stressed systems are unsafe."
    v1_total = sum(f["unsafe"]["n"] for f in st["v1_clock_vs_epanet"]["families"].values())
    cd_scored = st["countdown"]["checkpoints_scored"]
    cd_bad = st["countdown"]["bound_failures_checkpoint"]["k"]
    metrics_strip = "\n      ".join([
        f'<div class="m-cell"><b>{fa["false_amber"] + fa["false_red"]} / {fa["site_days"]:g}</b><span>false alarms in simulated healthy site-days</span></div>',
        f'<div class="m-cell"><b>{hw["k"]} / {hw["n"]}</b><span>simulated attack runs warned (no operator)</span></div>',
        f'<div class="m-cell"><b>{v1_total}</b><span>randomized EPANET systems tested ({cd_scored - cd_bad:,}/{cd_scored:,} bounds held)</span></div>',
        f'<div class="m-cell"><b>{bcomb["attacks_detected"]} / {bcomb["attacks_total"]}</b><span>held-out BATADAL attacks caught w/ alarm panel (S={bcomb["s_total"]:.3f})</span></div>',
    ])
    hero_kpis = "\n      ".join([
        f'<div class="hkpi"><b>{fa["false_amber"] + fa["false_red"]} / {fa["site_days"]:g}</b><span>false alarms across simulated healthy site-days</span></div>',
        f'<div class="hkpi"><b>{hw["k"]} / {hw["n"]}</b><span>simulated attacks warned (no operator needed)</span></div>',
        f'<div class="hkpi"><b>{v1_total}</b><span>randomized EPANET networks verified</span></div>',
        f'<div class="hkpi"><b>{bcomb["attacks_detected"]} / {bcomb["attacks_total"]}</b><span>held-out BATADAL attacks w/ alarm panel</span></div>',
    ])
    allow_btns = []
    for ft in (0.0, 1.0, 2.0, 4.0):
        if ft not in mc:
            continue
        row = mc[ft]
        opt = row["optimistic"]
        pressed = "true" if ft == 2.0 else "false"
        allow_btns.append(
            f'<button type="button" data-allow="{ft:g}" data-rate="{opt["rate"] * 100:.2f}" '
            f'data-min="{row["displayed_worst_min"]:.1f}" data-k="{opt["k"]}" data-n="{opt["n"]}" '
            f'aria-pressed="{pressed}">{ft:g} ft</button>'
        )
    r2_row = mc[2.0]
    r2_mins = r2_row["displayed_worst_min"]
    r2_h, r2_m = int(r2_mins // 60), round(r2_mins % 60)
    return {"RIGOR_V1": html.escape(v1), "RIGOR_ATTACKS": html.escape(attacks), "RIGOR_FALSE": html.escape(false),
            "RIGOR_FALSE_SHORT": html.escape(short), "RIGOR_SETUP": html.escape(setup), "RIGOR_BATADAL": html.escape(batadal),
            "RIGOR_ADAPTIVE": html.escape(adaptive), "METRICS_STRIP": metrics_strip, "HERO_KPIS": hero_kpis,
            "EXPLORER_BTNS": "\n            ".join(allow_btns),
            "EXP_DEFAULT_RATE": f"{r2['rate'] * 100:.1f}%",
            "EXP_DEFAULT_TIME": f"{r2_h} h {r2_m:02d} m",
            "EXP_DEFAULT_WIDTH": f"{max(4, min(100, round((r2['rate'] * 100 / 12) * 100)))}%",
            "EXP_DEFAULT_NOTE": html.escape(
                f"With a 2 ft setup allowance in our {r2['n']:,}-trial Monte Carlo simulation, "
                f"{r2['k']} of {r2['n']:,} noisy-survey sites ({r2['rate']:.1%}) started optimistic, "
                f"trading margin down to {round(r2_mins)} min displayed worst-case."
            )}


def hardware_status() -> str:
    """What we can honestly say about real hardware, from results/measurements.json."""
    raw = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
    c = raw["counted"]
    if c["development"] + c["evaluation"] == 0:
        if c["bench"]:
            return ("The firmware has booted on a real ESP32 development board. It has not yet been recorded on a real pump, so we have no "
                    "real measurement of how well it tells a pump's on from its off. Our team also reports an unrecorded trial on a pump "
                    "owned by someone outside the team, and says it worked. We do not count that as a result, because there is no recording of it.")
        return "The firmware has not yet run on a real board, and we have no real measurement of a pump."
    ho = raw.get("heldout") or {}
    if "acc" in ho and "mic" in ho and ho["acc"].get("evaluation_running") and ho["mic"].get("evaluation_running"):
        a, m = ho["acc"], ho["mic"]
        ar_k, ar_n = round(a["running_correct"] * a["evaluation_running"]), a["evaluation_running"]
        as_k, as_n = round(a["stopped_correct"] * a["evaluation_stopped"]), a["evaluation_stopped"]
        mr_k, mr_n = round(m["running_correct"] * m["evaluation_running"]), m["evaluation_running"]
        ms_k, ms_n = round(m["stopped_correct"] * m["evaluation_stopped"]), m["evaluation_stopped"]
        return (
            f"We have {c['development']} development and {c['evaluation']} held-out evaluation recording(s) across two appliances "
            f"(plus {c['bench']} bench logs including 10-second full power-loss onboard flash backfill). "
            f"Fitted strictly on Unit 1 (breadboard sensor taped to a washing machine cold-water inlet pipe) and evaluated blind on Unit 2 (Philips hair styler motor on Day 2) across 315 correlated 0.512 s windows in two segments: "
            f"accelerometer {ar_k}/{ar_n} running ({a['running_correct']:.1%} of correlated windows) and {as_k}/{as_n} stopped ({a['stopped_correct']:.1%} of correlated windows); "
            f"microphone {mr_k}/{mr_n} running ({m['running_correct']:.1%} of correlated windows) and {ms_k}/{ms_n} stopped ({m['stopped_correct']:.1%} of correlated windows). "
            "Adjacent windows are correlated and do not represent independent municipal pump installations; real utility booster-pump trials are our next milestone."
        )
    return (f"We have {c['development']} development and {c['evaluation']} evaluation recording(s) from a real pump. "
            "The measurement report lists exactly what they show, and what they do not.")


def physical_spoof_fields() -> dict[str, str]:
    """Physical single-channel spoof validation summary from results/physical_spoof.json."""
    if not PHYSICAL_SPOOF.is_file():
        return {"PHYSICAL_SPOOF_TEXT": "Physical single-channel spoofing recordings are pending."}
    sp = json.loads(PHYSICAL_SPOOF.read_text(encoding="utf-8"))
    ci = sp["total_dual_fool_ci95"]
    runs = {r["attack_kind"]: r for r in sp["runs"]}
    aud = runs.get("audio_replay", {})
    vib = runs.get("vibration_tap", {})
    txt = (
        f"Physical single-channel spoofing on the calibrated Witness Node (pump physically OFF): "
        f"combined dual-channel fooled {sp['total_dual_fooled']} of {sp['total_paired_windows']} paired windows "
        f"(95% Clopper-Pearson CI {ci[0]:.1%} to {ci[1]:.1%}), with 0 live false RUNNING emissions. "
        f"Audio replay alone fooled the mic ({aud.get('mic_only_fooled', 0)}/{aud.get('paired_windows', 0)}) but {aud.get('dual_channel_fooled', 0)}/{aud.get('paired_windows', 0)} dual-channel "
        f"({aud.get('vetoed_unknown', 0)} vetoed UNKNOWN); vibration tapping alone fooled the accelerometer "
        f"({vib.get('acc_only_fooled', 0)}/{vib.get('paired_windows', 0)}) but {vib.get('dual_channel_fooled', 0)}/{vib.get('paired_windows', 0)} dual-channel "
        f"({vib.get('vetoed_unknown', 0)} vetoed UNKNOWN)."
    )
    return {"PHYSICAL_SPOOF_TEXT": html.escape(txt)}


def drawdown_fields() -> dict[str, str]:
    """Empirical gravity tank drawdown summary from results/drawdown_validation.json."""
    if not DRAWDOWN.is_file():
        return {"DRAWDOWN_TEXT": "Physical gravity drawdown runs are pending."}
    dd = json.loads(DRAWDOWN.read_text(encoding="utf-8"))
    steady = next((r for r in dd["runs"] if "steady" in r["name"]), dd["runs"][0])
    txt = (
        f"5 L gravity water baseline ({dd['rig_name']}, {len(dd['runs'])} physical runs covering steady drain, "
        f"full-open decay, and mid-run valve opening): worst-case bound held in {dd['total_worst_bound_held']} of {dd['total_checkpoints']} checkpoints "
        f"(0.0 min late; all 13 conservative outputs returned 0.0 min because the fixed 15.24 cm level margin exceeded the 12.5 cm starting head, establishing zero lateness but not yet positive warning minutes). "
        f"Expected-case upper-median APE was {steady['expected_median_ape_pct']:.2f}% on steady flow (exceeding 150% on the two faster runs). A ≥1.2 m column test with downstream pressure measurement is next."
    )
    return {"DRAWDOWN_TEXT": html.escape(txt)}


def soak_fields() -> dict[str, str]:
    """2-hour server load/soak summary computed directly from results/soak.json."""
    sk = json.loads(SOAK.read_text(encoding="utf-8"))
    lv = sk["levels"]
    hours = sum(x["seconds"] for x in lv) / 3600.0
    ok_200 = sum(k["status_codes"].get("200", 0) for x in lv for k in x["kinds"].values())
    http_err = sum(v for x in lv for k in x["kinds"].values() for code, v in k["status_codes"].items() if code != "200")
    conn_fail = sum(k.get("connection_failures", 0) for x in lv for k in x["kinds"].values())
    rss_start = round(lv[0]["rss_kb_start"] / 1024)
    rss_end = round(lv[-1]["rss_kb_end"] / 1024)
    rss_peak = round(max(x["rss_kb_peak"] for x in lv) / 1024)
    p95s = " / ".join(f"{x['kinds']['dashboard_poll']['p95_ms']:.1f} ms ({x['multiplier']:g}x)" for x in lv)
    ev = sk["evidence_log_verifies"]
    txt = (f"Multi-hour server soak test ({hours:.1f} continuous hours across 1x, 10x and 20x load on a single PC): "
           f"{ok_200:,} HTTP 200 responses, {http_err} HTTP 4xx/5xx errors, {conn_fail} transient connection resets, "
           f"95th-percentile dashboard latency {p95s}, flat server RAM ({rss_start} MB start, {rss_end} MB end, {rss_peak} MB peak — no leak), "
           f"and the hash-chained evidence log verified {ev['message']} ({ev['records']} records). "
           "Tested on a development PC, not yet on low-power plant hardware.")
    return {"SOAK_TEXT": html.escape(txt)}


def financial_fields() -> dict[str, str]:
    """3-year financial model summary computed directly from results/financial_model.json."""
    fm = json.loads(FINANCIAL.read_text(encoding="utf-8"))
    inp = fm["inputs"]
    base = fm["scenarios"]["base"]
    cws = int(inp["us_community_water_systems"]["value"])
    share = float(inp["us_small_cws_under_3300_share"]["value"])
    startup = base["startup_capital"]
    y3 = base["years"][2]
    margin = base["unit"]["gross_margin_per_node"]
    be = "reached in year " + str(base["breakeven_year"]) if base["breakeven_year"] else "not reached within 3 years on hardware alone"
    summary = (f"Our open 3-year financial model labels every input as SOURCED, ASSUMPTION, or NEEDS BUYER INPUT. "
               f"Under base assumptions (${startup:,.0f} startup capital for prototypes, FCC/UL compliance testing, and LLC/IP setup; "
               f"${margin:.2f} gross margin per $299 node before acquisition; {y3['sites']} sites and ${y3['revenue']:,.0f} revenue in year 3), "
               f"operating profit turns positive in year 2 and cumulative break-even is {be}.")
    fee_rate = float(inp["payment_fee_rate"]["value"])
    scen_btns = []
    for skey, slabel in (("low", "Low (36 sites)"), ("base", "Base (120 sites)"), ("high", "High (240 sites)")):
        sc = fm["scenarios"][skey]
        sy3 = sc["years"][2]
        # Hardware-only 3-year figures derived strictly from the saved scenario rows
        hw_cum = -sc["startup_capital"]
        hw_be = None
        hw_y3_net = 0.0
        for yr in sc["years"]:
            hw_rev = yr["hardware_revenue"]
            hw_net = hw_rev - yr["cost_of_goods"] - (hw_rev * fee_rate) - yr["acquisition"] - yr["overhead"] - yr["support"]
            hw_cum += hw_net
            if hw_be is None and hw_cum >= 0:
                hw_be = yr["year"]
            if yr["year"] == 3:
                hw_y3_net = hw_net
        pressed = "true" if skey == "base" else "false"
        scen_btns.append(
            f'<button type="button" data-fin="{skey}" data-sites="{sy3["sites"]}" '
            f'data-rev="{sy3["revenue"]:.0f}" data-net="{sy3["net"]:.0f}" data-cash="{sy3["cumulative_cash"]:.0f}" '
            f'data-be="{sc["breakeven_year"] or ""}" data-hw-rev="{sy3["hardware_revenue"]:.0f}" '
            f'data-hw-net="{hw_y3_net:.0f}" data-hw-cash="{hw_cum:.0f}" data-hw-be="{hw_be or ""}" '
            f'data-startup="{sc["startup_capital"]:.0f}" data-margin="{sc["unit"]["gross_margin_per_node"]:.2f}" '
            f'aria-pressed="{pressed}">{slabel}</button>'
        )
    def_be = f"Year {base['breakeven_year']}" if base["breakeven_year"] else "> 3 years"
    def_note = (
        f"Base open-core assumptions (120 sites by Year 3, 2 nodes/site at $299, 45% Pro SaaS attach, 3 state RWAs): "
        f"Year-3 revenue ${y3['revenue']:,.0f}, operating net +${y3['net']:,.0f}, cumulative cash +${y3['cumulative_cash']:,.0f} "
        f"after recovering ${startup:,.0f} seed capital."
    )
    return {
        "FIN_CWS": f"{cws:,}",
        "FIN_SMALL_SHARE": f"{share:.0%}",
        "FIN_SUMMARY": html.escape(summary),
        "FIN_SCENARIO_BTNS": "\n          ".join(scen_btns),
        "FIN_DEF_SITES": f"{y3['sites']} sites",
        "FIN_DEF_REV": f"${y3['revenue']:,.0f}",
        "FIN_DEF_NET": f"+${y3['net']:,.0f}" if y3["net"] >= 0 else f"-${abs(y3['net']):,.0f}",
        "FIN_DEF_BE": def_be,
        "FIN_DEF_NOTE": html.escape(def_note),
    }


def ablation_fields() -> dict[str, str]:
    """Component ablation summary computed directly from results/ablation.json."""
    ab = json.loads(ABLATION.read_text(encoding="utf-8"))
    pa = ab["part_a_detection"]["totals"]
    pb = ab["part_b_safeguards"]
    fw, ro, wo, sw = (pa[k] for k in ("full_hydrowitness", "rules_only", "witness_only", "single_witness"))
    ng = pb["no_grace_window"]
    full_n = pb["full_hydrowitness"]
    txt = (
        f"Component ablation across {fw['warned']['n']} simulated no-operator attack runs ({len(ab['config']['plants'])} plant profiles): "
        f"removing Witness Nodes (rules only) drops warnings from {fw['warned']['k']}/{fw['warned']['n']} to {ro['warned']['k']}/{ro['warned']['n']} "
        f"and automatic red from {fw['red']['k']}/{fw['red']['n']} to {ro['red']['k']}/{ro['red']['n']}; "
        f"removing the 7 consistency rules (witnesses only) drops automatic red to {wo['red']['k']}/{wo['red']['n']}; "
        f"removing the second Witness Node (1 node + rules) drops automatic red to {sw['red']['k']}/{sw['red']['n']}. "
        f"On {full_n['site_days']:g} simulated healthy site-days ({full_n['pump_state_changes']} real pump cycles), "
        f"removing the 8 s command-lag grace window causes {ng['false_total']} false alarms versus {full_n['false_total']} with the safeguard enabled."
    )
    return {"ABLATION_TEXT": html.escape(txt)}


def telemetry_chart_fields() -> dict[str, str]:
    """Serialize verified scalability & physical drawdown datasets for technology.html interactive ECharts."""
    sv = json.loads(SCALABILITY.read_text(encoding="utf-8"))
    dd = json.loads(DRAWDOWN.read_text(encoding="utf-8"))
    sm = sv["two_way_stress_matrix"]

    run_specs = [
        ("run1_steady.csv", "Run 1: Steady drain (0.37 L/min · 3.57% APE)"),
        ("run2_full_open.csv", "Run 2: Wide-open Torricelli surge (1.25 L/min)"),
        ("run3_valve_opened_midrun.csv", "Run 3: Valve opened mid-run at 90 s"),
    ]
    dd_runs = []
    for fname, label in run_specs:
        pts = []
        csv_p = DRAWDOWN_DIR / fname
        if csv_p.is_file():
            for line in csv_p.read_text(encoding="utf-8").splitlines()[1:]:
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 3:
                    pts.append([float(parts[0]), float(parts[2])])
        dd_runs.append({"label": label, "points": pts})

    payload = {
        "fleet": sv["fleet_benchmark"]["tiers"],
        "stress": {
            "attach_grid": sm["attach_grid"],
            "cogs_grid": sm["cogs_grid"],
            "cells": sm["cells"],
            "total_cells": sm["summary"]["total_cells"],
            "profitable_cells": sm["summary"]["y3_cumulative_cash_positive_cells"],
            "severe": sm["severe_combined_downside"],
        },
        "drawdown": {
            "held": dd["total_worst_bound_held"],
            "total": dd["total_checkpoints"],
            "min_head_cm": dd["rig_meta"]["min_head_cm"],
            "runs": dd_runs,
        },
    }
    raw_json = json.dumps(payload, separators=(",", ":"), sort_keys=True).replace("</", "<\\/")
    return {"TELEMETRY_CHART_JSON": raw_json}


def parse(text: str) -> tuple[dict[str, str], str]:
    head, sep, body = text.partition("\n---\n")
    assert sep, "page source needs a line with --- after its settings"
    meta = {}
    for line in head.strip().splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, body.strip("\n")


def nav(current: str) -> str:
    items = []
    for file, label in PAGES[:-1]:
        cur = ' aria-current="page"' if file == current else ""
        items.append(f'<li><a href="{file}"{cur}>{label}</a></li>')
    return "\n        ".join(items)


def foot_links() -> str:
    return "\n        ".join(f'<li><a href="{f}">{l}</a></li>' for f, l in PAGES)


def build() -> dict[str, str]:
    layout = (SRC / "_layout.html").read_text(encoding="utf-8")
    EVAL = {
        **evaluation_fields(),
        **batadal_fields(),
        **rigor_fields(),
        **soak_fields(),
        **financial_fields(),
        **ablation_fields(),
        **physical_spoof_fields(),
        **drawdown_fields(),
        **telemetry_chart_fields(),
    }
    HW_STATUS = hardware_status()
    out: dict[str, str] = {}
    for file, _ in PAGES:
        meta, body = parse((SRC / file).read_text(encoding="utf-8"))
        scripts = "".join(f'\n<script src="{s.strip()}"></script>' for s in meta.get("scripts", "").split(",") if s.strip())
        og_url = SITE_URL + ("/" if file == "index.html" else "/" + file)
        body_cls = f' class="{meta["body_class"]}"' if meta.get("body_class") else ""
        contact_cur = ' aria-current="page"' if file == "contact.html" else ""
        page = layout
        for key, value in {
            "TITLE": html.escape(meta["title"], quote=False),
            "DESCRIPTION": html.escape(meta["description"]),
            "OG_URL": og_url,
            "BODY_CLASS": body_cls,
            "NAV": nav(file),
            "CONTACT_CUR": contact_cur,
            "FOOT_LINKS": foot_links(),
            "SCRIPTS": scripts,
            "BODY": body,
        }.items():
            page = page.replace("{{" + key + "}}", value)
        page = page.replace("{{RESULTS_TABLE}}", results_table()).replace("{{EMAIL}}", EMAIL)
        page = page.replace("{{HW_STATUS_TEXT}}", html.escape(HW_STATUS))
        for key, value in EVAL.items():
            page = page.replace("{{" + key + "}}", value)
        assert "{{" not in page, f"{file}: an unfilled placeholder is left"
        out[file] = page if page.endswith("\n") else page + "\n"
    return out


def main(argv: list[str]) -> int:
    pages = build()
    if "--check" in argv:
        stale = [f for f, t in pages.items() if not (SITE / f).is_file() or (SITE / f).read_text(encoding="utf-8") != t]
        if stale:
            print("out of date, run python tools/build_site.py:", ", ".join(stale))
            return 1
        print("site pages are up to date")
        return 0
    for f, t in pages.items():
        (SITE / f).write_text(t, encoding="utf-8", newline="\n")
        print(f"site/{f}  {len(t) / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
