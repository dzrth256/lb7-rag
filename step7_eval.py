"""Етап 7 (доповнення до методички): оцінювання системи на тестових запитаннях data/questions.jsonl.

python step7_eval.py retrieval   пошук без LLM: Hit@k, MRR, схожість за групами -> results/retrieval/
python step7_eval.py generate    відповіді моделі LLM_MODEL з RAG і без RAG -> results/work/
python step7_eval.py blind       таблиця для сліпої розмітки (моделі під кодами A, B, C) -> results/work/
python step7_eval.py unblind     розмітка + назви моделей -> results/answers_labeled.csv

У колонці label - одне з формулювань LABELS (нижче), у comment - пояснення.
Мітку THRESHOLD_LABEL ставить скрипт: це факт (пошук не пройшов поріг, модель не викликали), а не оцінка.
"""
import argparse
import csv
import json
import os
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path

import config
from step4_retrieve import Retriever, best_similarity, is_relevant
from step5_generate import answer, llm

QUESTIONS = Path(os.getenv("QUESTIONS", config.BASE_DIR / "data" / "questions.jsonl"))
RESULTS = config.BASE_DIR / "results"
WORK = RESULTS / "work"                  # проміжні файли: відповіді моделей, таблиця розмітки, ключ
LABELED = RESULTS / "answers_labeled.csv"
SEP = os.getenv("CSV_SEP", ";") 
CLOSED_PROMPT = ("Ти асистент із безпеки застосунків. Відповідай мовою запитання, стисло і по суті. "
                 "Якщо не знаєш відповіді, так і скажи.")
TO_FILL = ["label", "comment"]   
LABELS = {    # мітка розмітки -> коротка назва для таблиць і графіків
    "Відповідь правильна й охоплює всі ключові пункти": "правильна",
    "Відповідь частково правильна, але є пропуски або неточності": "часткова",
    "Відповідь неправильна або не по суті": "неправильна",
    "Модель відмовилася, бо в доступному контексті бракувало даних": "обґрунтована відмова",
    "Модель відмовилася, хоча знайдених даних вистачало": "хибна відмова",
    "Пошук не пройшов поріг схожості, модель не викликали": "фільтр пошуку",
    "Модель навела дотичні факти, але не відповіла повністю": "дотична",
    "Модель дала відповідь, яку база не підтверджує": "вигадка",
}
THRESHOLD_LABEL = "Пошук не пройшов поріг схожості, модель не викликали"
THRESHOLD_COMMENT = "Мітку поставлено автоматично: найвища схожість нижча за поріг."
GROUPS = ["in", "near", "hard", "off"]


def load_questions() -> list[dict]:
    return [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]


def section(chunk_id: str) -> str:
    return chunk_id.rsplit(":", 1)[0]          # slug:anchor без номера фрагмента


def rank_of(hits: list[dict], wanted: set[str]) -> int:
    """Позиція (з 1) першого фрагмента з потрібних розділів; 0 - не знайдено."""
    return next((i for i, h in enumerate(hits, 1) if section(h["id"]) in wanted), 0)


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), delimiter=SEP)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        sep = ";" if ";" in f.readline() else ","   # таблиця могла бути перезбережена в Excel чи Numbers з комами
        f.seek(0)
        return list(csv.DictReader(f, delimiter=sep))


# ---------- пошук без LLM

def cmd_retrieval(args) -> None:
    retriever, rows = Retriever(), []
    for q in load_questions():
        hits = retriever.search(q["question"])
        wanted = set(q["gold"] or q.get("near_gold", []))   # для важких негативів - "спокусливі" розділи
        rows.append({
            "id": q["id"], "type": q["type"], "kind": q["kind"], "question": q["question"],
            "best_sim": round(best_similarity(hits), 3), "passes": int(is_relevant(hits)),
            "gold_rank": rank_of(hits, wanted) if wanted else "",
            "all_gold": int(set(q["gold"]) <= {section(h["id"]) for h in hits}) if q.get("need_all") else "",
            "hits": " | ".join(f"{h['id']} {h['similarity']:.3f}" for h in hits),
        })
    path = RESULTS / "retrieval" / f"{config.COLLECTION}_k{config.TOP_K}.csv"   # окремий файл для кожної конфігурації
    write_csv(path, rows)
    summarize_retrieval(rows)
    print("\nЗбережено:", path)


def summarize_retrieval(rows: list[dict]) -> None:
    k = config.TOP_K

    def metrics(rs: list[dict]) -> str:
        ranks = [r["gold_rank"] for r in rs]
        return (f"Hit@1 {sum(x == 1 for x in ranks) / len(rs):.2f}   Hit@{k} {sum(x > 0 for x in ranks) / len(rs):.2f}   "
                f"MRR {sum(1 / x for x in ranks if x) / len(rs):.2f}")

    ins = [r for r in rows if r["type"] == "in"]
    print(f"Колекція '{config.COLLECTION}', top_k={k}, поріг {config.MIN_SIMILARITY}")
    print(f"\nПошук, запитання з відповіддю в базі ({len(ins)}): {metrics(ins)}")
    for name, rs in [("українські", [r for r in ins if r["kind"] != "en"]),
                     ("англомовні", [r for r in ins if r["kind"] == "en"])]:
        if rs:
            print(f"  {name} ({len(rs)}): {metrics(rs)}")
    multi = [r for r in ins if r["all_gold"] != ""]
    if multi:
        print(f"  на два документи: обидва знайдено в {sum(r['all_gold'] for r in multi)} з {len(multi)}")
    missed = [r["id"] for r in ins if not r["gold_rank"]]
    print(f"  еталон не знайдено: {', '.join(missed) or 'немає'}")

    print("\nНайвища схожість за групами (сер. / мін / макс):")
    for group in GROUPS:
        sims = [r["best_sim"] for r in rows if r["type"] == group]
        if sims:
            print(f"  {group:<5} {statistics.mean(sims):.3f} / {min(sims):.3f} / {max(sims):.3f}   ({len(sims)})")

    print("\nЧастка запитань, які проходять поріг (in має бути близько 1, решта - близько 0):")
    print("  поріг " + "".join(f"{g:>7}" for g in GROUPS))
    for i in range(8):
        threshold = 0.35 + 0.05 * i
        shares = []
        for group in GROUPS:
            sims = [r["best_sim"] for r in rows if r["type"] == group]
            shares.append(f"{sum(s >= threshold for s in sims) / len(sims):7.2f}" if sims else "      -")
        print(f"  {threshold:.2f} " + "".join(shares))


# ---------- генерація відповідей

def run_one(q: dict, mode: str, retriever: Retriever) -> dict:
    hits, sources, warnings, refused = [], [], [], ""
    start = time.perf_counter()
    if mode == "rag":
        hits = retriever.search(q["question"])
        result = answer(q["question"], retriever, hits)
        text, sources, warnings, refused = (result["answer"], result["sources"],
                                            result["warnings"], result["refused"])
    else:
        text = llm([{"role": "system", "content": CLOSED_PROMPT}, {"role": "user", "content": q["question"]}])
    seconds = round(time.perf_counter() - start, 1)
    wanted = set(q["gold"] or q.get("near_gold", []))
    return {
        "id": q["id"], "type": q["type"], "kind": q["kind"], "mode": mode, "model": config.LLM_MODEL,
        "question": q["question"], "answer": text, "refused_by": refused, "seconds": seconds,
        "best_sim": round(best_similarity(hits), 3) if hits else "",
        "gold_rank": rank_of(hits, wanted) if hits and wanted else "",
        "cited": " | ".join(f"[{s['n']}] {s['title']}" for s in sources),
        "warnings": "; ".join(warnings),
    }


def cmd_generate(args) -> None:
    path = WORK / f"answers_{config.LLM_MODEL.replace(':', '_').replace('/', '_')}.csv"
    done = {(r["id"], r["mode"]) for r in read_csv(path)} if path.exists() else set()
    todo = [(q, mode) for q in load_questions() if q["type"] in args.types for mode in args.modes
            if (mode == "rag" or q["type"] == "in") and (q["id"], mode) not in done]
    print(f"Модель {config.LLM_MODEL}: до генерації {len(todo)}, уже є {len(done)}. Файл: {path}")
    if not todo:
        return
    retriever, new_file = Retriever(), not path.exists()
    WORK.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8-sig", newline="") as f:
        writer = None
        for i, (q, mode) in enumerate(todo, 1):
            row = run_one(q, mode, retriever)
            if writer is None:
                writer = csv.DictWriter(f, list(row), delimiter=SEP)
                if new_file:
                    writer.writeheader()
            writer.writerow(row)
            f.flush()                       # перерваний прогін продовжиться з того самого місця
            print(f"[{i}/{len(todo)}] {q['id']:<4} {mode:<6} {row['seconds']:>6} с")


# ---------- сліпа розмітка

def cmd_blind(args) -> None:
    blind_path, key_path = WORK / "review_blind.csv", WORK / "review_key.csv"
    if blind_path.exists() and not args.force and any(
            r["label"] and r["label"] != THRESHOLD_LABEL for r in read_csv(blind_path)):
        raise SystemExit(f"{blind_path} уже містить ваші мітки. Щоб перезаписати, додайте --force.")
    rows = [r for p in sorted(WORK.glob("answers_*.csv")) for r in read_csv(p)]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["id"], r["mode"])].append(r)
    order = {q["id"]: i for i, q in enumerate(load_questions())}
    rng, blind, key = random.Random(args.seed), [], []
    for qid, mode in sorted(groups, key=lambda g: (order.get(g[0], 999), g[1])):
        group = groups[(qid, mode)]
        rng.shuffle(group)                  # свій порядок для кожного запитання
        for code, r in zip("ABCDEFGH", group):
            filtered = r.get("refused_by") == "threshold"     # модель не викликали: оцінювати нічого
            key.append({"id": qid, "mode": mode, "code": code, "model": r["model"], "seconds": r["seconds"],
                        "refused_by": r.get("refused_by", "")})
            blind.append({"id": qid, "type": r["type"], "kind": r["kind"], "mode": mode, "code": code,
                          "question": r["question"], "answer": r["answer"], "cited": r["cited"],
                          "warnings": r["warnings"],
                          # пошук однаковий для всіх моделей, тож ці поля не видають модель
                          "best_sim": r["best_sim"], "gold_rank": r["gold_rank"],
                          "label": THRESHOLD_LABEL if filtered else "",
                          "comment": THRESHOLD_COMMENT if filtered else ""})
    write_csv(blind_path, blind)
    write_csv(key_path, key)
    print(f"Для перевірки: {blind_path} ({len(blind)} відповідей). Ключ {key_path} не відкривайте до кінця розмітки.")


def cmd_unblind(args) -> None:
    """Додає до розмічених відповідей назви моделей і час, друкує числа для README."""
    key = {(r["id"], r["mode"], r["code"]): r for r in read_csv(WORK / "review_key.csv")}
    keep = ["id", "type", "kind", "mode", "question", "answer", "cited", "warnings", "best_sim", "gold_rank", *TO_FILL]
    rows = [{**{c: r[c] for c in keep}, "model": k["model"], "seconds": k["seconds"],
             "refused_by": k.get("refused_by", "")}
            for r in read_csv(WORK / "review_blind.csv") for k in [key[(r["id"], r["mode"], r["code"])]]]
    unknown = {r["label"] for r in rows} - set(LABELS)
    if unknown:
        raise SystemExit(f"Невідомі мітки (немає в LABELS): {unknown}")
    wrong = [f"{r['id']}/{r['mode']}/{r['model']}" for r in rows
             if (r["label"] == THRESHOLD_LABEL) != (r["refused_by"] == "threshold")]
    if wrong:   # відмову моделі позначайте "Модель відмовилася ..."
        raise SystemExit(f"Мітка «{THRESHOLD_LABEL}» можлива лише там, де пошук не пройшов поріг: "
                         + ", ".join(wrong))
    write_csv(LABELED, rows)
    found = {r["model"] for r in rows}
    models = [m for m in ("gemma3:4b", "gemma4:e4b", "gemma4:31b") if m in found] + sorted(found - {"gemma3:4b", "gemma4:e4b", "gemma4:31b"})
    count = lambda m, cond: sum(1 for r in rows if r["model"] == m and cond(r))
    print(f"Збережено {LABELED} ({len(rows)} відповідей)\n")
    print(f"{'':42}" + "".join(f"{m:>13}" for m in models))
    for title, cond in [
        ("Правильні відповіді без бази", lambda r: r["mode"] == "closed" and LABELS[r["label"]] == "правильна"),
        ("Правильні відповіді з базою", lambda r: r["mode"] == "rag" and r["type"] == "in" and LABELS[r["label"]] == "правильна"),
        ("Вигадані відповіді", lambda r: r["mode"] == "rag" and r["type"] != "in" and LABELS[r["label"]] == "вигадка")]:
        print(f"{title:42}" + "".join(f"{count(m, cond):>13}" for m in models))
    print(f"{'Середній час з RAG, с':42}" + "".join(
        f"{statistics.mean(float(r['seconds']) for r in rows if r['model'] == m and r['mode'] == 'rag'):>13.1f}"
        for m in models))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("retrieval")
    gen = sub.add_parser("generate")
    gen.add_argument("--modes", nargs="+", default=["rag", "closed"], choices=["rag", "closed"])
    gen.add_argument("--types", nargs="+", default=GROUPS, choices=GROUPS)
    blind = sub.add_parser("blind")
    blind.add_argument("--seed", type=int, default=42)
    blind.add_argument("--force", action="store_true")
    sub.add_parser("unblind")
    args = parser.parse_args()
    {"retrieval": cmd_retrieval, "generate": cmd_generate, "blind": cmd_blind, "unblind": cmd_unblind}[args.cmd](args)


if __name__ == "__main__":
    main()
