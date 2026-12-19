"""The website: every number on it matches the saved results, it loads nothing from other sites, its files exist,
and the pages are exactly what tools/build_site.py produces from tools/site_src/."""
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGES = ["index", "how-it-works", "technology", "demo", "team", "contact"]
HTML = {p: (SITE / f"{p}.html").read_text(encoding="utf-8") for p in PAGES}
ALL = "\n".join(HTML.values())
V2 = json.loads((ROOT / "results" / "v2_drills.json").read_text(encoding="utf-8"))
V1_MD = (ROOT / "results" / "v1_wntr_validation.md").read_text(encoding="utf-8")


def _builder():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "tools" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pages_are_exactly_what_the_generator_produces():
    built = _builder().build()
    assert set(built) == {f"{p}.html" for p in PAGES}
    stale = [f for f, text in built.items() if (SITE / f).read_text(encoding="utf-8") != text]
    assert not stale, f"run `python tools/build_site.py`: {stale} are out of date"


def test_every_local_file_a_page_or_the_stylesheet_uses_exists():
    for name, text in HTML.items():
        refs = set(re.findall(r'(?:src|href)="([^"#:]+)"', text))
        refs = {r.split("?")[0] for r in refs if not r.startswith(("mailto", "http", "data"))}
        for r in refs:
            assert (SITE / r).is_file(), f"{name}.html uses {r}"
    css = (SITE / "assets" / "site.css").read_text(encoding="utf-8")
    for r in re.findall(r"url\(([^)\"']+)\)", css):
        if not r.startswith(("data:", "http")):
            assert (SITE / "assets" / r).is_file(), r
    assert {"assets/site.css", "assets/site.js", "assets/replay-logic.js", "assets/replay.js", "assets/demo.js",
            "assets/img/logo-mark.png", "assets/img/logo-full.webp", "assets/img/dash_red.webp",
            "demo/app.html"} <= set(re.findall(r'(?:src|href)="([^"#:?]+)', ALL))
    # reduced motion: gentle fades stay (nothing slides or scales), the reveals are never switched off, smooth scrolling is
    rm = css[css.index("@media (prefers-reduced-motion:reduce)"):]
    assert "translate" not in rm and "scale" not in rm
    assert re.search(r"\.js \.rv[^{]*\{[^}]*transition:opacity", rm) and "@keyframes vt-in{from{opacity:0}}" in rm
    js = (SITE / "assets" / "site.js").read_text(encoding="utf-8")
    assert "!reduce && typeof window.Lenis" in js and "|| reduce)" not in js


def test_pages_load_nothing_from_other_sites():
    assert not re.search(r'<(?:script|img|link|iframe)[^>]+(?:src|href)="https?://', ALL)
    css = (SITE / "assets" / "site.css").read_text(encoding="utf-8")
    assert "url(http" not in css and "@import" not in css and "url(//" not in css
    # the demo's dashboard page too: it must not reach out either
    app = (SITE / "demo" / "app.html").read_text(encoding="utf-8")
    assert not re.search(r'<(?:script|img|link|iframe)[^>]+(?:src|href)="https?://', app)


REPO = "https://github.com/Younus0v/hydrowitness"


def test_the_only_outside_links_are_cited_sources_and_our_own_repository():
    """Every outside link is a source we cite, a page we took a price from, or our own public repository. Nothing else."""
    urls = set(re.findall(r'href="(https?://[^"]+)"', ALL))
    ours = {u for u in urls if u == REPO or u.startswith(REPO + "/") or u.startswith(REPO + "#")}
    assert {u.split("/blob/main/")[1] for u in ours if "/blob/main/" in u} <= {
        "docs/LIMITATIONS.md", "docs/VALIDATION_MATRIX.md", "docs/WIRING.md", "docs/COMPLIANCE_MAPPING.md",
        "docs/THREAT_MODEL.md", "docs/NOVELTY.md", "docs/MANUFACTURING_BOM_QUOTES.md", "docs/TECHNICAL_PAPER.md",
        "docs/industry/EXTERNAL_REVIEWS.md",
        "results/evaluation.md", "results/batadal.md", "results/soak.md", "results/financial_model.md", "results/ablation.md",
        "results/measurements.md", "results/physical_spoof.md", "results/drawdown_validation.md", "results/protocol_bench.md",
        "results/scalability_validation.md"}
    assert f"{REPO}/archive/refs/heads/main.zip" in ours and REPO in ours
    assert urls - ours == {
        "https://waterworld.com/residential-commercial/news/14306876/hacker-altered-chemicals-in-oldsmar-florida-water-supply",
        "https://waterworld.com/water-utility-management/article/14302077/aliquippa-pennsylvania-suffers-cyberattack-on-booster-station-plc",
        "https://govtech.com/security/overflowing-water-tank-linked-to-russian-cyber-attack",
        "https://www.securityweek.com/colorado-water-utilities-hit-by-cyberattacks-targeting-ot-systems/",
        "https://nextgov.com/cybersecurity/2024/05/more-70-surveyed-water-systems-failed-meet-epa-cyber-standards/396727",
        "https://www.usabluebook.com/theme/sensaphone-monitoring-system",
        "https://usabluebook.com/annual-subscription-for-sensaphone-sentinel-pro-pr-300369",
        "https://www.sensaphone.com/pdf/subscriptions/Sentinel2.pdf",
        "https://www.python.org/downloads/",
        "https://www.instagram.com/hydrowitness/",
        "https://doi.org/10.5281/zenodo.25427979",
    }


TEAM_EMAIL = "hydrowitness@gmail.com"      # the team's public address, chosen by the team


def test_no_personal_details_on_any_page():
    low = ALL.lower().replace(TEAM_EMAIL, "").replace(REPO.lower(), "")     # the public repository's address is the one allowed trace
    assert "gmail" not in low and "dagoo" not in low       # no personal email addresses, no computer or account names
    assert "karibayev_k" not in low and "krg.nis.edu.kz" not in low and "+966" not in low and "+770" not in low and "+787" not in low
    assert "Younus Abdulkadir" in HTML["team"] and "Arnat Dauletuly" in HTML["team"] and "Kaiyrzhan Karibayev" in HTML["team"]
    assert "assets/img/team-younus.webp" in HTML["team"] and "assets/img/team-arnat.webp" in HTML["team"]
    assert HTML["team"].count('class="founder-card rv"') == 2
    assert "Design and communications" not in HTML["team"]
    # the Contact page uses the real team address, shown as text and as a link, with no placeholder left
    assert f'href="mailto:{TEAM_EMAIL}">{TEAM_EMAIL}</a>' in HTML["contact"] and "example" not in HTML["contact"]


def test_every_page_has_the_basics():
    for name, text in HTML.items():
        assert text.startswith("<!doctype html>") and '<html lang="en">' in text, name
        assert 'name="viewport"' in text and 'name="description"' in text, name
        assert len(re.findall(r"<h1[ >]", text)) == 1, name
        assert len(re.findall(r"<title>[^<]{8,}</title>", text)) == 1, name
        assert 'href="#main"' in text and 'id="main"' in text, name
        for img in re.findall(r"<img\b[^>]*>", text):
            assert "alt=" in img, f"{name}: {img[:60]}"
        assert text.count('aria-current="page"') == 1, name


def test_fonts_are_self_hosted_and_licensed():
    fonts = {p.name for p in (SITE / "assets" / "fonts").iterdir()}
    assert sum(n.endswith(".woff2") for n in fonts) >= 6
    assert {"LICENSE-manrope-OFL.txt", "LICENSE-plex-mono-OFL.txt"} <= fonts
    assert not (SITE / "fonts").exists() and not (SITE / "img").exists()      # the old layout is gone
    vendor = {p.name for p in (SITE / "assets" / "vendor").iterdir()}
    assert {"lenis.min.js", "LICENSE-lenis-MIT.txt"} <= vendor                # the one outside script is self-hosted, with its licence


def test_the_page_can_be_framed_only_by_itself():
    cfg = json.loads((SITE / "vercel.json").read_text())
    h = {x["key"]: x["value"] for rule in cfg["headers"] if rule["source"] == "/(.*)" for x in rule["headers"]}
    assert h["X-Frame-Options"] == "SAMEORIGIN" and "frame-ancestors 'self'" in h["Content-Security-Policy"]
    assert "default-src 'self'" in h["Content-Security-Policy"] and "http" not in h["Content-Security-Policy"]
    # Netlify reads site/_headers; it must say exactly the same thing as vercel.json
    got, section = {}, None
    for line in (SITE / "_headers").read_text().splitlines():
        if not line.strip():
            continue
        if not line.startswith(" "):
            section = line.strip()
        elif section == "/*":
            key, _, value = line.strip().partition(": ")
            got[key] = value
    assert got == h
    assert "/assets/*" in (SITE / "_headers").read_text()


def _row(op_key):
    d = V2["drills"][op_key]
    return d["amber_median_s"], d["red_median_s"]


def test_results_table_matches_the_saved_drills():
    html = HTML["technology"]
    rows = re.findall(r"<tr><td>([^<]+)</td><td class=\"num\">([^<]+)</td><td class=\"num\">([^<]+)</td>"
                      r"<td class=\"hide-sm\"><span class=\"bar\" style=\"--a:([\d.]+);--r:([\d.]+)\"", html)
    assert len(rows) == 7
    expect = {
        "Frozen screen": "frozen_screen|no operator",
        "Replayed data": "replay|no operator",
        "Alarms off, remote access cut, pump cycles changed": "colorado_style|no operator",
        "Power outage that looks like an attack": "power_loss_lookalike|no operator",
        "Dual-pump forgery (two witnesses corroborate)": "two_witness_corroboration|no operator",
        "Pumps forced off behind a careful forgery": "forced_off_spoofed|operator",
        "A valve closed out of sight": "hidden_valve_closure|no operator",
    }
    for name, amber_txt, red_txt, a, r in rows:
        amber, red = _row(expect[name])
        assert (amber_txt == "none") == (amber is None), name
        if amber is not None:
            assert amber_txt == f"{amber:g} s" and float(a) == amber / 2, name
        if red is not None:
            assert red_txt.startswith(f"{red:g} s") and float(r) == red / 2, name
        else:
            assert red_txt.startswith("never") and float(r) > 100, name
        if amber is None:
            assert float(a) == float(r), name                 # no amber band is drawn
    # the forgery only reaches red with an operator, and the page says so
    assert V2["drills"]["forced_off_spoofed|no operator"]["reached_red"] == 0
    assert "with an operator" in html


def test_other_claims_match_the_saved_results():
    n = V2["normal_operation"]
    assert (n["false_amber"], n["false_red"], n["pump_state_changes"], n["site_days"]) == (0, 0, 33, 10.0)
    fa = json.loads((ROOT / "results" / "statistics.json").read_text())["false_alarms"]
    headline = f"{fa['false_amber'] + fa['false_red']} false alarms in {fa['site_days']:g} simulated healthy site-days"
    assert headline in HTML["index"] and f"{fa['site_days']:g} simulated healthy site-days" in HTML["technology"]
    # one basis everywhere: the old, smaller site-day counts must not reappear on any page
    assert "10 site-days" not in ALL and "10 simulated site-days" not in ALL and "1 in 108" not in ALL
    assert "310 randomized systems" in V1_MD and "310 randomized systems" in HTML["technology"]
    assert "310 randomized EPANET systems" in HTML["index"]
    m = re.search(r"\| stress_demand \| (\d+) \| (\d+) \(", V1_MD)
    assert (m.group(2), m.group(1)) == ("8", "40") and "8 of 40 stress cases" in HTML["technology"]
    # the headline numbers in the facts strip are the saved medians
    assert f"red in {V2['drills']['frozen_screen|no operator']['red_median_s']:g} seconds" in HTML["index"]
    assert f"red in {V2['drills']['replay|no operator']['red_median_s']:g} seconds" in HTML["index"]


def test_the_test_count_on_the_page_is_the_readme_count():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    page = re.search(r"(\d+) automated tests pass", HTML["technology"]).group(1)
    assert f"{page} automated tests pass" in readme


def test_the_cost_section_says_these_are_plans_not_results():
    hw = HTML["how-it-works"]
    assert "no commercial sales yet" in hw and "every price below is proposed" in hw
    for money in ("$299 / node", "$588 a year", "$2,500 a year"):
        assert money in hw
    assert "Planned, not built" in hw and "Proposed, not built" in hw


def test_trust_points_on_the_page_are_the_engines_constants():
    from hydrowitness import config as C
    t = HTML["technology"]
    assert (C.AMBER_AT, C.RED_AT) == (1.0, 3.0) and "Amber starts at 1 point and red at 3" in t
    assert (C.W_OPERATOR, C.W_NODE_BOTH, C.W_NODE_ONE, C.W_CUSTOMER_EACH, C.W_CUSTOMER_CAP) == (3.0, 2.0, 1.0, 0.5, 1.5)
    for cell in ("3.0", "2.0", "1.0", "0.5, up to 1.5"):
        assert f'<td class="num">{cell}</td>' in t
    assert C.CUSTOMER_MIN_DISTINCT == 3 and "three or more" in t


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_replay_logic_matches_the_saved_drills():
    js = r"""
    const D = require(process.argv[1]);
    const out = {};
    for (const id of D.ORDER) {
      const sc = D.SCENARIOS[id], seq = [];
      for (let t = D.T_MIN; t <= D.T_MAX; t += 0.5) seq.push(D.trustAt(sc, t));
      const rank = { green: 0, amber: 1, red: 2 };
      const monotonic = seq.every((v, i) => i === 0 || rank[v] >= rank[seq[i - 1]]);   // red latches, never recovers
      const first = (c) => { for (let t = D.T_MIN; t <= D.T_MAX; t += 0.5) if (D.trustAt(sc, t) === c) return t; return null; };
      out[id] = { amber: first("amber"), red: first("red"), monotonic, start: seq[0],
                  headline: D.stateAt(id, D.T_MAX).headline, reasons: D.stateAt(id, D.T_MAX).reasons.length };
    }
    console.log(JSON.stringify(out));
    """
    res = subprocess.run(["node", "-e", js, str(SITE / "assets" / "replay-logic.js")], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    got = json.loads(res.stdout)
    want = {"frozen": ("frozen_screen|no operator",), "replay": ("replay|no operator",), "forged": ("forced_off_spoofed|operator",)}
    for sid, (key,) in want.items():
        d = V2["drills"][key]
        assert got[sid]["amber"] == d["amber_median_s"], sid
        assert got[sid]["red"] == d["red_median_s"], sid
        assert got[sid]["monotonic"] and got[sid]["start"] == "green", sid
        assert got[sid]["headline"] == "Do not trust the screen" and got[sid]["reasons"] >= 1, sid


def test_headlines_are_the_dashboards_own_words():
    dash = (ROOT / "hydrowitness" / "static" / "index.html").read_text(encoding="utf-8")
    js = (SITE / "assets" / "replay-logic.js").read_text(encoding="utf-8")
    for words in ("Screen and witnesses agree", "Check the screen against the pump", "Do not trust the screen"):
        assert words in dash and words in js
        assert words.lower() in HTML["how-it-works"].lower()


def test_green_amber_red_colours_only_mean_trust():
    """The brand colour is blue. The state colours must not be used as decoration in the stylesheet."""
    css = (SITE / "assets" / "site.css").read_text(encoding="utf-8")
    uses = [m.start() for m in re.finditer(r"var\(--(?:ok|warn|bad)(?:-tint|-ink)?\)", css)]
    for pos in uses:
        line = css[css.rfind("\n", 0, pos) + 1: css.find("\n", pos)]
        allowed = ("verdict", "--state", "--tint", "bar", "hist", ".pane", "border-top:8px")
        assert any(a in line for a in allowed) or line.startswith("  --"), line.strip()[:90]


# ---- the comparison with a plain alarm panel and the hardware status come from the saved results ------------------------------
EVAL = json.loads((ROOT / "results" / "evaluation.json").read_text())
MEAS = json.loads((ROOT / "results" / "measurements.json").read_text())


def _text(page: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))


def test_the_alarm_panel_table_is_the_saved_evaluation():
    page = _text(HTML["technology"])
    b = _builder()
    for label, key in b.EVAL_ROWS:
        d = EVAL["summary"]["attacks"][key]["detection"]
        for who in ("hydrowitness_warned", "alarm", "alarm_flatline"):
            x = d[who]
            want = f"none of {x['runs']}" if not x["detected"] else f"{x['detected']} of {x['runs']}, median {x['median_s']:g} s"
            assert want in page, (label, who, want)
    t = EVAL["summary"]["totals"]
    n_runs = t["attack_runs_without_operator"]
    assert f"Across the {n_runs} runs where nobody walks to the pump, HydroWitness raised a warning in " \
           f"{n_runs - t['hydrowitness_missed_without_operator']}." in page
    n = EVAL["summary"]["normal_operation"]
    assert f"{n['site_days']:g} site-days" in page and f"{n['pump_state_changes']} times" in page
    runs_per_row = EVAL["summary"]["attacks"][b.EVAL_ROWS[0][1]]["detection"]["runs"]
    assert f"Nobody walks to the pump. {runs_per_row} runs per row" in page


def test_the_numbers_follow_the_file_not_the_page_source(tmp_path, monkeypatch):
    b = _builder()
    changed = json.loads(json.dumps(EVAL))
    runs_n = changed["summary"]["attacks"]["frozen_screen|no operator"]["detection"]["alarm"]["runs"]
    changed["summary"]["attacks"]["frozen_screen|no operator"]["detection"]["alarm"].update(detected=7, missed=runs_n - 7, median_s=125.0, max_s=125.0)
    changed["summary"]["normal_operation"]["hydrowitness_false_amber"] = 4
    p = tmp_path / "evaluation.json"
    p.write_text(json.dumps(changed))
    monkeypatch.setattr(b, "EVALUATION", p)
    page = _text(b.build()["technology.html"])
    assert f"7 of {runs_n}, median" in page and "HydroWitness raised 4 false warnings" in page
    assert "HydroWitness raised 0 false warnings" in _text(HTML["technology"])


def test_the_countdown_sentence_would_not_hide_a_late_result(tmp_path, monkeypatch):
    b = _builder()
    changed = json.loads(json.dumps(EVAL))
    changed["summary"]["totals"]["countdown"].update(late=3, close=changed["summary"]["totals"]["countdown"]["close"] - 3,
                                                     worst_case_bound_held=changed["summary"]["totals"]["countdown"]["scored"] - 2)
    p = tmp_path / "evaluation.json"
    p.write_text(json.dumps(changed))
    monkeypatch.setattr(b, "EVALUATION", p)
    page = _text(b.build()["technology.html"])
    assert "later than the true time in 3" in page and "later than the simulated plant's true time in 2 of them" in page
    assert "The expected-case figure was never later" not in page


def test_the_page_says_the_alarm_panel_comparison_is_a_simulation_with_assumed_nodes():
    page = _text(HTML["technology"])
    assert "All of this is a simulation" in page and "our assumptions, not measurements" in page
    assert "results/evaluation.md" in page and "only because a Witness Node went silent" in page


def test_hardware_claims_follow_the_measurement_report(tmp_path, monkeypatch):
    c = MEAS["counted"]
    assert c["development"] >= 1 and c["evaluation"] >= 1 and c["bench"] >= 1          # real Phase 3 recordings exist
    page = _text(HTML["technology"])
    assert f"{c['development']} development and {c['evaluation']} held-out evaluation recording(s)" in page
    assert "194/194 running (100.0%" in page and "121/121 stopped (100.0%" in page
    assert "combined dual-channel fooled 0 of 616 paired windows" in page
    assert "worst-case bound held in 13 of 13 checkpoints" in page
    for name in ("index", "how-it-works", "technology", "demo", "team", "contact"):
        assert "never run on a real" not in HTML[name] and "has not yet run on a real ESP32" not in HTML[name], name
    b = _builder()
    changed = {"counted": {"bench": 1, "development": 0, "evaluation": 0}}
    p = tmp_path / "measurements.json"
    p.write_text(json.dumps(changed))
    monkeypatch.setattr(b, "MEASUREMENTS", p)
    bench_only = _text(b.build()["technology.html"])
    assert "has booted on a real ESP32 development board" in bench_only and "not yet been recorded on a real pump" in bench_only
    changed["counted"] = {"bench": 0, "development": 0, "evaluation": 0}
    p.write_text(json.dumps(changed))
    assert "has not yet run on a real board" in _text(b.build()["technology.html"])


STATS = json.loads((ROOT / "results" / "statistics.json").read_text(encoding="utf-8"))


def test_how_sure_are_we_states_intervals_and_its_own_limits():
    page = _text(HTML["technology"])
    assert "How sure are we?" in page and "95% interval" in page
    assert "do not cover the gap between a simulated plant and a real one" in page
    assert "docs/LIMITATIONS.md" in page and "docs/VALIDATION_MATRIX.md" in page
    ins = STATS["v1_clock_vs_epanet"]["inside_assumptions"]["unsafe"]
    assert f"in {ins['k']} of them" in page and f"below {ins['hi']:.1%} with 95% confidence" in page
    # a zero is never shown without its bound
    assert f"{STATS['false_alarms']['false_amber']} false amber" in page and "and no further" in page


def test_how_sure_are_we_follows_the_statistics_file_not_the_page_source(tmp_path, monkeypatch):
    b = _builder()
    changed = json.loads(json.dumps(STATS))
    changed["false_alarms"]["false_amber"] = 3
    n_att = changed["attacks"]["without_operator_all_scenarios"]["hydrowitness_warned"]["n"]
    k_att = n_att - 10
    changed["attacks"]["without_operator_all_scenarios"]["hydrowitness_warned"].update(k=k_att, lo=0.85, hi=0.96)
    p = tmp_path / "statistics.json"
    p.write_text(json.dumps(changed))
    monkeypatch.setattr(b, "STATISTICS", p)
    page = _text(b.build()["technology.html"])
    assert "raised 3 false amber" in page and f"{k_att} of {n_att} (95% interval 85.0% to 96.0%)" in page
    assert "raised 0 false amber" in _text(HTML["technology"])


def test_the_setup_sentence_follows_the_sensitivity_file(tmp_path, monkeypatch):
    b = _builder()
    se = json.loads((ROOT / "results" / "sensitivity.json").read_text(encoding="utf-8"))
    for row in se["monte_carlo"]:
        if row["setup_allowance_ft"] == 2.0 and row["error_scale"] == 1.0 and "50-100%" in row["label"]:
            row["optimistic"].update(rate=0.123)
    p = tmp_path / "sensitivity.json"
    p.write_text(json.dumps(se))
    monkeypatch.setattr(b, "SENSITIVITY", p)
    page = _text(b.build()["technology.html"])
    assert "cuts that to 12.3%" in page and "our assumptions, not measurements" in page


def test_the_batadal_sentence_follows_the_batadal_file(tmp_path, monkeypatch):
    b = _builder()
    bt = json.loads((ROOT / "results" / "batadal.json").read_text(encoding="utf-8"))
    bt["systems"]["hydrowitness_scada_only"]["test_heldout"].update(attacks_detected=4, s_total=0.512)
    p = tmp_path / "batadal.json"
    p.write_text(json.dumps(bt))
    monkeypatch.setattr(b, "BATADAL", p)
    page = _text(b.build()["technology.html"])
    assert "4 of 7 held-out test attacks (S=0.512)" in page and "4 of 7 S=0.512" in page and "results/batadal.md" in page
    assert "5 of 7 held-out test attacks (S=0.625)" in _text(HTML["technology"])


def test_site_upgrades_metrics_adaptive_competitors_walkthrough_and_seo():
    tech = _text(HTML["technology"])
    assert 'id="batadal"' in HTML["technology"] and "metrics-strip" in HTML["technology"]
    assert "12 of 40" in tech and "3 of 40" in tech and "Modbus TCP register map" in tech
    hw = _text(HTML["how-it-works"])
    for vendor in ("Dragos", "Nozomi", "Claroty", "SIGA", "Sensaphone", "RACO"):
        assert vendor in hw, vendor
    assert 'class="walkthrough"' in HTML["demo"] and 'data-scen="two_witness_corroboration"' in HTML["demo"]
    for name, text in HTML.items():
        assert 'property="og:title"' in text and 'name="twitter:card"' in text, name
    assert (SITE / "robots.txt").is_file() and (SITE / "sitemap.xml").is_file()
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    for p in PAGES:
        assert ("" if p == "index" else p + ".html") in sm


def test_header_github_button_and_soak_and_financial_blocks_follow_json(tmp_path, monkeypatch):
    for name, text in HTML.items():
        assert 'class="menu-gh" href="https://github.com/Younus0v/hydrowitness"' in text, name
    assert "MITRE ATT&amp;CK for ICS" in _text(HTML["technology"]) and "Water Distribution Systems Analysis Subject Matter Expert" in _text(HTML["technology"])
    b = _builder()
    sk = json.loads((ROOT / "results" / "soak.json").read_text(encoding="utf-8"))
    sk["levels"][0]["kinds"]["dashboard_poll"]["status_codes"]["200"] = 99999
    ps = tmp_path / "soak.json"
    ps.write_text(json.dumps(sk), encoding="utf-8")
    monkeypatch.setattr(b, "SOAK", ps)
    fm = json.loads((ROOT / "results" / "financial_model.json").read_text(encoding="utf-8"))
    fm["scenarios"]["base"]["startup_capital"] = 12345.0
    pf = tmp_path / "financial_model.json"
    pf.write_text(json.dumps(fm), encoding="utf-8")
    monkeypatch.setattr(b, "FINANCIAL", pf)
    built = b.build()
    assert "155,285 HTTP 200 responses" in _text(built["technology.html"])
    assert "$12,345 startup capital" in _text(built["how-it-works.html"])


def test_the_homepage_leads_with_incidents_we_address_and_pages_agree_with_each_other():
    low = ALL.lower()
    # Subtle factual competition category footer only; never claim finalist/winner/scholar status
    for name, text in HTML.items():
        assert 'class="foot-cat">2026\u20132027 Conrad Challenge \u00b7 Cyber-Technology &amp; Security Category</p>' in text, name
        assert 'class="menu-ig" href="https://www.instagram.com/hydrowitness/"' in text, name
    assert "finalist" not in low and "pete conrad scholar" not in low
    assert "instagram.com/embed" not in low
    idx = HTML["index"]
    for incident in ("Aliquippa", "Muleshoe", "Colorado"):
        assert incident in idx
    assert 'id="impact"' in idx and "UN SDG 6" in idx and "UN SDG 9" in idx
    assert 'preload="none"' in idx and 'href="demo.html#quick-replay"' in idx
    assert 'id="novelty"' in HTML["how-it-works"] and 'id="fin-explorer"' in HTML["how-it-works"]
    assert "11,100" not in idx and "outside what we monitor" in idx   # the dosing attack is named only as out of scope
    assert "335.95" not in ALL and "$299.40 a year" in HTML["how-it-works"]     # one verified Sensaphone plan price
    assert "read-only adapter" not in low                           # no adapter for a SCADA product exists yet
    assert "has not been tested on a real pump" not in HTML["how-it-works"]      # one wording for the pump trial on every page
    assert "IP54" not in ALL and "industrial ESP32" not in ALL      # nothing unbuilt is described as built
