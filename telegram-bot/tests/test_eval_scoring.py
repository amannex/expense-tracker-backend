import importlib.util
import json
from datetime import date
from pathlib import Path

from bot.extractor import Expense, Outcome

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("run_eval", ROOT / "eval" / "run_eval.py")
run_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_eval)


def sample(expected, confirm=False):
    return {"id": 1, "text": "x", "today": "2026-12-20", "expected": expected, "confirm": confirm}


def test_perfect_answer_is_exact():
    s = sample([{"amount": 20, "category": "Food", "date": "2026-12-19"}])
    row = run_eval.score(s, Outcome(expenses=[Expense("Chai", 20, "Food", date(2026, 12, 19))]))
    assert row["exact"] and row["category_ok"] == 1 and row["date_ok"] == 1


def test_wrong_date_and_extra_item_are_caught():
    s = sample([{"amount": 20, "category": "Food", "date": "2026-12-19"}])
    row = run_eval.score(s, Outcome(expenses=[Expense("Chai", 20, "Food", date(2026, 12, 20)),
                                              Expense("X", 5, "Other", date(2026, 12, 20))]))
    assert not row["exact"] and row["date_ok"] == 0 and row["extra"] == 1


def test_alternative_categories_and_question_counts_as_asking():
    s = sample([{"amount": 3200, "category": ["Travel", "Housing"], "date": "2026-12-20"}])
    assert run_eval.score(s, Outcome(expenses=[Expense("Hotel", 3200, "Housing", date(2026, 12, 20))]))["exact"]
    ask = run_eval.score(sample([], confirm=True), Outcome(question="Kitne ka?"))
    assert ask["exact"] and ask["asked"]


def test_samples_file_is_well_formed():
    lines = (ROOT / "eval" / "samples.jsonl").read_text().splitlines()
    rows = [json.loads(line) for line in lines]
    assert len(rows) == 50 and len({r["id"] for r in rows}) == 50
    summary = run_eval.summarize([run_eval.score(r, Outcome()) for r in rows])
    assert summary["messages"] == 50
