import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "tools"))
import financial_model as fm  # noqa: E402


def test_saved_files_match_a_fresh_run():
    assert fm.main(["--check"]) == 0


def test_arithmetic_adds_up():
    r = fm.compute()
    cash = -r["startup_capital"]
    for y in r["years"]:
        cost = y["cost_of_goods"] + y["payment_fees"] + y["hosting"] + y["support"] + y["acquisition"] + y["overhead"]
        assert abs(y["revenue"] - (y["hardware_revenue"] + y["hosted_revenue"] + y["association_revenue"])) < 0.01
        assert abs(y["net"] - (y["revenue"] - cost)) < 0.02
        cash += y["net"]
        assert abs(y["cumulative_cash"] - cash) < 0.05


def test_every_input_is_labelled_and_no_unsupported_market_size_is_used():
    assert {v[1] for v in fm.A.values()} <= {"SOURCED", "ASSUMPTION", "NEEDS BUYER INPUT"}
    text = open(os.path.join(os.path.dirname(fm.__file__), "..", "results", "financial_model.md"), encoding="utf-8").read()
    assert "38.28" not in text.split("**not used**")[1].split("\n\n")[1]


def test_breakeven_price_actually_breaks_even():
    p = fm.price_for_breakeven_by_year3()
    v = dict(fm.V)
    v["node_price"] = p
    assert fm.compute(v)["years"][2]["cumulative_cash"] >= 0
