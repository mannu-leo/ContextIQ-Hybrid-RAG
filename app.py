import os
from src.dashboard import (
    live_benchmark,
    STYLE,
    panel,
    cards,
    footprint,
    benchmarks,
    activity,
)
from src.benchmarks import library_size
from pathlib import Path
from time import perf_counter
import streamlit as st
from dotenv import load_dotenv
from src.search import Index, MODES
from src.answers import generate

from src.history import History

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="ContextIQ • PDF search", page_icon="🔎", layout="wide")


@st.cache_resource
def connect():
    return Index(str(ROOT / "qdrant_storage"))


try:
    db = connect()
except RuntimeError as err:
    if "already accessed" not in str(err):
        raise
    st.error(
        "This index is already open. Return to the original ContextIQ tab or stop the earlier Streamlit server with Ctrl+C and reload. Keep the storage directory intact."
    )
    st.stop()
history = History(ROOT / "history.sqlite")
st.html(STYLE)


@st.cache_data(show_spinner=False)
def measure_library(_db, signature):
    return library_size(_db)


with st.sidebar:
    st.html('<div class="iq-brand"><span class="iq-mark">IQ</span>ContextIQ</div>')
    st.markdown("**Document library**")
    sample = ROOT / "CS-notes.pdf"
    demo = st.button("Load sample notes", width="stretch")
    files = st.file_uploader("Add your PDFs", type=["pdf"], accept_multiple_files=True)
    add = st.button("Index files", disabled=not files, width="stretch")
    if demo or add:
        items = (
            [(sample.name, sample.read_bytes())]
            if demo
            else [(f.name, f.getvalue()) for f in files]
        )
        st.session_state.pop("result", None)
        for name, data in items:
            try:
                with st.spinner("Indexing locally. First run downloads models…"):
                    count = db.add(name, data)
                st.success(
                    f"{name} · {count} passages" if count else "Already indexed."
                )
            except Exception as exc:
                st.error(f"Could not index {name}. Check the PDF and model download.")
                st.text(str(exc)[:300])
    sources = db.sources()
    st.divider()
    st.caption(f"INDEXED FILES  /  {len(sources)}")
    for digest, name in sources.items():
        st.text(f"{name} · {digest[:6]}")
    if sources and st.checkbox("Remove index and saved history"):
        if st.button("Confirm removal"):
            db.clear()
            st.session_state.pop("live_result", None)
            history.clear()
            st.session_state.pop("result", None)
            st.rerun()

    st.divider()
    save = st.toggle("Save history locally", value=False)
    st.caption(
        "When enabled, saves the last 50 searches, including passages and answers, in SQLite. Turning it off keeps existing entries."
    )
    if st.button("Erase history"):
        history.clear()
        st.session_state.pop("result", None)
        st.rerun()


def display(item):
    st.caption("SEARCH RESULT   /   " + item["mode"].upper())
    st.subheader(item["question"])
    if item.get("total") and item["hits"]:
        timings = [
            ("Retrieval", f'{item["ms"]:.2f} ms', item["mode"]),
            ("Passages", str(len(item["hits"])), "Selected for context"),
            ("Search", "Cached" if item["cached"] else "Fresh", "Retrieval only"),
        ]
        if "gen_ms" in item:
            timings.append(
                (
                    "Gemini request",
                    f'{item["gen_ms"]/1000:.2f} s',
                    "Includes network time",
                )
            )
        cards(timings)
    hits = item["hits"]
    if not hits:
        st.info("No matching passages. Try another term.")
        return
    if not item["ai"] and hits[0].get("excerpt"):
        st.caption("CLOSEST SENTENCE   /   Check that it answers your question")
        st.text(hits[0]["excerpt"])
        st.caption(f"{hits[0]['source']} · Page {hits[0]['page']}")
    if item["failed"]:
        st.warning(
            "Could not validate a Gemini answer. Check model, network and quota. You can still inspect the passages."
        )
    elif item["ai"]:
        with st.container(border=True):
            st.caption("ANSWER FROM YOUR DOCUMENTS")
            if not item["claims"]:
                st.info("The retrieved passages do not establish an answer.")
            for sentence, i, *quotes in item["claims"]:
                quote = (
                    quotes[0] if quotes else "Saved before quote validation was added."
                )
                h = hits[i - 1]
                st.text(sentence)
                with st.expander(f"[{i}] {h['source']} · Page {h['page']} · Evidence"):
                    st.text(quote)
            if item["missing"]:
                st.warning("Missing evidence")
                st.text(item["missing"])
        if item.get("extra"):
            st.caption(
                "GEMINI EXPLANATION   /   Outside your documents · verify independently"
            )
            st.text(item["extra"])
    footprint(item)
    st.caption("RANKED PASSAGES   /   Scores are specific to each search mode.")
    for i, h in enumerate(hits, 1):
        with st.expander(
            f"{i:02}   ·   {h['source']}   /   Page {h['page']}",
            expanded=i == 1 and not item["claims"],
        ):
            st.text(h["text"])
            st.caption(
                f"Score {h['score']:.4f}   ·   File {h['digest'][:6]}   ·   Passage {h['part']+1}"
            )


total, chunks = measure_library(db, tuple(sorted(sources)))
st.html('<div class="iq-label">ContextIQ &nbsp; / &nbsp; Document research</div>')
search, bench, stats, saved = st.tabs(["Search", "Benchmarks", "Activity", "History"])
with search:
    ready = bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL"))
    if not sources:
        panel(
            "Welcome",
            "Ask a question about your PDFs",
            "Load the sample notes or upload a document from the sidebar. Open Benchmarks to compare search quality and speed.",
        )
    else:
        panel(
            "Search library",
            "Ask your documents",
            f"{len(sources)} PDF{'s' if len(sources)!=1 else ''}   ·   {total:,} words   ·   {chunks:,} indexed passages",
        )
    mode = st.radio(
        "Search method", ["Hybrid", "Focused", "BM25", "Semantic"], horizontal=True
    )
    if mode != "Focused":
        st.caption(
            {
                "Hybrid": "Combines keyword matches with meaning. A good starting point for most questions.",
                "BM25": "Matches keywords. Try specific names, IDs or technical terms.",
                "Semantic": "Finds related ideas even when the wording changes.",
            }[mode]
        )
    if mode == "Focused":
        st.caption(
            "Ranks up to 20 hybrid matches against your question. Downloads a local model on first use."
        )
    supplement = False
    ai = st.toggle("Generate a cited answer with Gemini", disabled=not ready)
    if ai:
        supplement = st.toggle("Explain missing concepts using general knowledge")
        st.caption(
            "Each submission sends the question and up to five passages to Google, even on cache hits. Charges may apply."
        )
    elif not ready:
        st.caption(
            "Search runs locally. Configure .env and restart for Gemini answers."
        )
    with st.form("search"):
        q = st.text_input(
            "Question",
            placeholder="What are the four conditions for deadlock?",
            max_chars=600,
        ).strip()
        run = st.form_submit_button(
            "Search notes", type="primary", disabled=not sources
        )

    if run:
        st.session_state.pop("result", None)
        if not q:
            st.warning("Enter a question first.")
        else:
            with st.spinner("Checking your notes…"):
                before = db.cached.cache_info().hits
                start = perf_counter()
                try:
                    hits = db.cached(q, mode)
                except Exception:
                    st.error(
                        "Search failed. Check your connection for model downloads. If Focused is unavailable, switch to Hybrid."
                    )
                    st.stop()
                ms = (perf_counter() - start) * 1000
                item = dict(
                    total=total,
                    question=q,
                    mode=mode,
                    cached=db.cached.cache_info().hits > before,
                    ms=ms,
                    hits=hits,
                    ai=ai,
                    extra="",
                    supplement=supplement,
                    failed=False,
                    claims=[],
                    missing="",
                )
                if ai and hits:
                    gen_start = perf_counter()
                    try:
                        item["claims"], item["missing"], item["extra"] = generate(
                            q, hits, supplement
                        )
                    except Exception:
                        item["failed"] = True
                    item["gen_ms"] = (perf_counter() - gen_start) * 1000
                st.session_state.result = item
                if save:
                    history.save(item)
    if "result" in st.session_state:
        st.divider()
        last = st.session_state.result
        if (
            last["mode"] == mode
            and last["ai"] == ai
            and last["question"] == q
            and last["supplement"] == supplement
        ):
            display(last)
        else:
            st.info("Select Search notes to run again with these settings.")

rows = history.recent()
with saved:
    if rows:
        st.caption(
            "LOCAL SNAPSHOTS   /   UTC   ·   Opening a saved result makes no API call."
        )
        choice = st.selectbox(
            "Saved questions",
            range(len(rows)),
            format_func=lambda i: rows[i][0] + " · " + rows[i][1]["question"][:70],
        )
        display(rows[choice][1])
    else:
        st.info(
            "Turn on Save history locally in the sidebar to revisit future searches."
        )

with stats:
    activity(db, rows, total, chunks)
with bench:
    choice = st.radio("Benchmark data", ["My PDFs", "Sample notes"], horizontal=True)
    if choice == "My PDFs":
        live_benchmark(db, sources, total)
    else:
        benchmarks()
