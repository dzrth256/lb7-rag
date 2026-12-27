"""Локальний застосунок. Запуск з каталогу проєкту: streamlit run web_app.py"""
import json
from time import perf_counter

import pandas as pd
import streamlit as st
from markdown_it import MarkdownIt

import config
from step4_retrieve import Retriever
from step5_generate import answer, cited_numbers
from step7_eval import LABELED, LABELS, QUESTIONS, load_questions, read_csv

st.set_page_config(page_title="OWASP · Безпека ШІ", layout="wide")
assets = config.BASE_DIR / "assets"
retrieval = LABELED.parent / "retrieval/owasp_cheatsheets_k6.csv"
md = MarkdownIt("commonmark", {"html": False}).disable(["image", "link"]).enable("table")
state = st.session_state

MODELS = ["gemma3:4b", "gemma4:e4b", "gemma4:31b"]


def summary(df):
    rows = []
    for model in MODELS:
        data = df[df.model == model]
        rag = data[data["mode"] == "rag"]
        neg = rag[rag.type != "in"]
        row = {"model": model, "seconds": pd.to_numeric(rag.seconds, errors="coerce").mean(),
               "invented": (neg.short == "вигадка").sum() if len(neg) else None}
        for mode in ["closed", "rag"]:
            subset = data[(data.type == "in") & (data["mode"] == mode)]
            row[mode] = (subset.short == "правильна").sum() if len(subset) else None
        rows.append(row)
    return pd.DataFrame(rows)


@st.cache_resource
def get_retriever():
    return Retriever()


def example(rows):
    """Показує збережену відповідь без нового виклику моделі."""
    r = next((r for r in rows if r["id"] == "q19" and r["model"] == MODELS[2]
              and r["mode"] == "rag"), None)
    if not r or not retrieval.exists() or not config.CHUNKS_PATH.exists():
        return None
    match = next((x for x in read_csv(retrieval) if x["id"] == r["id"]), None)
    if not match:
        return None
    chunks = {c["id"]: c for c in map(json.loads, config.CHUNKS_PATH.read_text("utf8").splitlines())}
    hits = []
    for hit in match["hits"].split(" | "):
        key, score = hit.rsplit(" ", 1)
        if key not in chunks:
            return None
        hits.append(dict(chunks[key], similarity=float(score)))
    return dict(question=r["question"], model=r["model"], html=r["html"], hits=hits,
                seconds=r["seconds"], cited=cited_numbers(r["answer"]), warnings=[],
                threshold=config.MIN_SIMILARITY, passed=True, demo=True)


@st.cache_data
def report(stamps):
    rows = read_csv(LABELED) if LABELED.exists() else []
    for r in rows:
        r["short"] = LABELS.get(r["label"], "без оцінки")
        r["html"] = md.render(r["answer"])
    stats = json.loads(summary(pd.DataFrame(rows)).to_json(orient="records")) if rows else []
    return dict(rows=rows, stats=stats, questions=load_questions() if QUESTIONS.exists() else [],
                example=example(rows))


def process():
    request = state.ui.request
    if not request or request["id"] == state.get("last"):
        return
    state.last = request["id"]
    state.error = ""
    if request.get("clear"):
        state.turns = []
        return
    model, question = request["model"], request["question"].strip()
    if not question or model not in MODELS:
        state.error = "Перевірте запитання й модель."
        return
    try:
        engine = get_retriever()
        start = perf_counter()
        result = answer(question, engine, model=model)
        state.turns.append(dict(question=question, model=model, html=md.render(result["answer"]),
                                seconds=perf_counter()-start, hits=result["hits"],
                                warnings=result["warnings"], passed=result["refused"] != "threshold",
                                threshold=config.MIN_SIMILARITY, cited=[s["n"] for s in result["sources"]]))
    except Exception as exc:
        state.error = f"Перевірте Ollama, модель та індекс ChromaDB. {exc}"


state.setdefault("turns", [])
st.html("""<style>header[data-testid="stHeader"],[data-testid="stToolbar"]{display:none}
.stMainBlockContainer,.block-container{padding:0!important;max-width:none!important}
.stMainBlockContainer > div > div{gap:0!important}</style>""")
ui = st.components.v2.component("owasp_workspace", html='<div id="app"></div>',
                               css=(assets/"style.css").read_text("utf8"),
                               js=(assets/"ui.js").read_text("utf8"))
files = [LABELED, QUESTIONS, retrieval, config.CHUNKS_PATH]
data = report(tuple(p.stat().st_mtime_ns if p.exists() else None for p in files))
ui(key="ui", on_request_change=process,
   data=dict(**data, models=MODELS, turns=state.turns, last=state.get("last"),
             error=state.get("error"), threshold=config.MIN_SIMILARITY,
             docs=len(list(config.DOCS_DIR.glob("*.md"))),
             default=config.LLM_MODEL if config.LLM_MODEL in MODELS else MODELS[0]))
