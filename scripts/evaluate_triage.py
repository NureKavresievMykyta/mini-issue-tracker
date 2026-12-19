"""Оцінювання FR-08 на контрольних заявках (методичка ЛР4, розділи 7–8).

Запуск без мережі (класифікатор за правилами + пошук карток):
    python scripts/evaluate_triage.py --dataset data/triage-test.jsonl --run-id rules-v1
Опційно з реальною моделлю (локальна Ollama; спільний ліміт 30 викликів):
    python scripts/evaluate_triage.py --provider llm --model qwen2.5:3b --run-id llm-basic

Класифікатор, пошук і модель отримують лише title і description; еталонні мітки використовує тільки оцінювач.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.triage import PROMPT_VERSION, RULES_VERSION, TriageService, load_cards  # noqa: E402

CARD_OF = {"account": "C-ACCOUNT", "backend": "C-BACKEND", "frontend": "C-FRONTEND", "other": "C-OTHER"}
LLM_CALL_BUDGET = 30


class BudgetedProvider:
    """Спільний лічильник викликів реальної моделі; після ліміту — відмова без звернення."""

    def __init__(self, inner, budget: int):
        self.inner, self.budget, self.calls = inner, budget, 0

    def generate(self, prompt: str) -> str:
        if self.calls >= self.budget:
            raise RuntimeError("LLM call budget exhausted")
        self.calls += 1
        return self.inner.generate(prompt)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pct(n: int, d: int) -> str:
    return "N/A" if d == 0 else f"{n}/{d} = {100 * n / d:.1f} %"


def evaluate(dataset: Path, run_id: str, provider_name: str, model: str | None, mode: str) -> dict:
    cards = load_cards()
    provider = None
    if provider_name == "llm":
        from app.providers import OllamaProvider

        provider = BudgetedProvider(OllamaProvider(model), LLM_CALL_BUDGET)
    service = TriageService(provider, source_name="llm", mode=mode, cards=cards)

    rows = []
    for i, item in enumerate(load_jsonl(dataset), start=1):
        issue = {"id": i, "title": item["title"], "description": item["description"]}  # без еталонних міток
        run = service.triage(issue)
        rows.append({
            "run_id": run_id, "id": item["id"], "algorithm": mode, "provider": provider_name,
            "model": model or "N/A", "prompt_version": PROMPT_VERSION if provider else "N/A",
            "rules_version": RULES_VERSION, "cards_version": "cards-v1",
            "expected_category": item["expected_category"], "expected_priority": item["expected_priority"],
            "category": run.suggestion.category, "priority": run.suggestion.priority, "summary": run.suggestion.summary,
            "source": run.source, "raw_valid": "N/A" if run.provider_calls == 0 else run.raw_valid,
            "fallback_used": run.fallback_used, "error_code": run.error_code, "provider_calls": run.provider_calls,
            "latency_ms": run.latency_ms, "selected_card_ids": run.selected_card_ids,
            "retrieved_card_ids": run.retrieved_card_ids, "actions": run.actions,
        })

    n = len(rows)
    cat = sum(r["category"] == r["expected_category"] for r in rows)
    pri = sum(r["priority"] == r["expected_priority"] for r in rows)
    both = sum(r["category"] == r["expected_category"] and r["priority"] == r["expected_priority"] for r in rows)
    hit = sum(CARD_OF[r["expected_category"]] in r["selected_card_ids"] for r in rows)
    attempts = sum(r["provider_calls"] for r in rows)
    valid = sum(1 for r in rows if r["raw_valid"] is True)
    fallbacks = sum(r["fallback_used"] for r in rows)
    lat = [r["latency_ms"] for r in rows]
    metrics = {
        "run_id": run_id, "dataset": str(dataset), "n": n, "provider": provider_name, "algorithm": mode,
        "accuracy_category": pct(cat, n), "accuracy_priority": pct(pri, n), "accuracy_both": pct(both, n),
        "hit_at_2": pct(hit, n), "schema_valid_share": pct(valid, attempts), "provider_calls": attempts,
        "fallback_share": pct(fallbacks, n), "latency_ms_median": statistics.median(lat), "latency_ms_max": max(lat),
        "latency_measurements": n,
        "errors": [{k: r[k] for k in ("id", "expected_category", "expected_priority", "category", "priority",
                                       "selected_card_ids")}
                   for r in rows if (r["category"], r["priority"]) != (r["expected_category"], r["expected_priority"])],
    }
    return {"rows": rows, "metrics": metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default="data/triage-test.jsonl", type=Path)
    parser.add_argument("--run-id", default="rules-v1")
    parser.add_argument("--provider", choices=["disabled", "llm"], default="disabled")
    parser.add_argument("--model", default=None)
    parser.add_argument("--mode", choices=["basic", "agent"], default="basic")
    parser.add_argument("--out", default="reports/lr4", type=Path)
    args = parser.parse_args()

    result = evaluate(args.dataset, args.run_id, args.provider, args.model, args.mode)
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / f"run-{args.run_id}.jsonl", "w", encoding="utf-8") as f:
        for row in result["rows"]:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (args.out / f"metrics-{args.run_id}.json").write_text(
        json.dumps(result["metrics"], ensure_ascii=False, indent=2), encoding="utf-8")
    m = result["metrics"]
    print(f"run {m['run_id']}: n={m['n']} provider={m['provider']} algorithm={m['algorithm']}")
    for key in ("accuracy_category", "accuracy_priority", "accuracy_both", "hit_at_2", "schema_valid_share",
                "fallback_share"):
        print(f"  {key}: {m[key]}")
    print(f"  latency_ms: median={m['latency_ms_median']} max={m['latency_ms_max']} n={m['latency_measurements']}")
    for e in m["errors"]:
        print(f"  ERROR {e['id']}: expected {e['expected_category']}/{e['expected_priority']}, "
              f"got {e['category']}/{e['priority']}, cards {e['selected_card_ids']}")


if __name__ == "__main__":
    main()
