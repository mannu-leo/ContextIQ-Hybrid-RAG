import csv
import json
from html import escape
from statistics import median
import streamlit as st
from .benchmarks import ROOT, export, run, summarize, METHODS, words

STYLE = """<style>
.block-container{padding-top:4rem;max-width:1150px;padding-bottom:4rem}
[data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding-top:2rem}
h1,h2,h3{letter-spacing:-.035em}
[data-testid=stText] pre, [data-testid=stText] {font-family:inherit!important;font-size:1rem;line-height:1.6}
.stButton button, .stDownloadButton button, .stFormSubmitButton button{border-radius:10px}
[data-testid=stForm]{padding:20px;background:#f4f8fa;border:1px solid #dbe5eb}
[data-baseweb=tab-list]{gap:26px;overflow:auto}
[data-baseweb=tab] p{font-weight:600}
.iq-brand{display:flex;gap:11px;align-items:center;font-size:24px;font-weight:760;letter-spacing:-1px;padding:8px 0 18px}
.iq-mark{background:#126a61;color:white;border-radius:12px;font:700 17px/39px sans-serif;width:39px;text-align:center}
.iq-panel{background:#102e39;color:#fff;border-radius:18px;padding:24px 26px;margin:6px 0}
.iq-panel h2{color:#fff;font-size:26px;line-height:1.2;margin:0!important;padding:7px 0 9px!important}
.iq-panel small,.iq-label{font-size:11px;letter-spacing:1.45px;font-weight:700;color:#77dfc1;text-transform:uppercase}
.iq-panel div{color:#d4e6eb;font-size:14px;line-height:1.6}
.iq-label{color:#176f66}
.iq-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(142px,1fr));gap:12px;margin:6px 0 12px}
.iq-card{padding:16px;border:1px solid #dce6ea;background:#fff;border-radius:14px}
.iq-card b{display:block;color:#123843;font-size:24px;letter-spacing:-.7px;margin:4px 0}
.iq-card small{color:#4d6873;font-size:12px}
.iq-card span{font-size:13px;font-weight:600;color:#1d635f}
.iq-row{display:grid;align-items:center;gap:12px;grid-template-columns:100px 1fr 93px;margin:14px 0;font-size:14px}
.iq-bar{height:12px;background:#edf2f6;border-radius:6px;overflow:hidden}
.iq-fill{height:100%;background:#128174;border-radius:6px}
.iq-val{text-align:right;font-variant-numeric:tabular-nums;font-weight:650}
@media(max-width:600px){.iq-row{grid-template-columns:82px 1fr 80px;gap:6px;font-size:13px}.iq-panel{padding:18px}.iq-card{padding:11px}.iq-cards{gap:7px;grid-template-columns:repeat(2,1fr)}[data-baseweb=tab-list]{gap:14px}}
</style>"""


def panel(label, title, desc):
    st.html(
        f'<section class="iq-panel"><small>{escape(label)}</small><h2>{escape(title)}</h2><div>{escape(desc)}</div></section>'
    )


def cards(items):
    tiles = "".join(
        f'<div class="iq-card"><span>{escape(a)}</span><b>{escape(b)}</b><small>{escape(c)}</small></div>'
        for a, b, c in items
    )
    st.html(f'<div class="iq-cards">{tiles}</div>')


def bars(items, maximum):
    html = ""
    for name, value, label, color in items:
        width = max(0, min(100, 100 * value / max(1, maximum)))
        html += f'<div class="iq-row"><div>{escape(name)}</div><div class="iq-bar"><div class="iq-fill" style="width:{width}%;background:{color}"></div></div><div class="iq-val">{escape(label)}</div></div>'
    st.html("<div>" + html + "</div>")


def footprint(item):
    full = item.get("total", 0)
    if not full or not item["hits"]:
        return
    selected = words(item["hits"])
    delta = 1 - selected / full
    with st.container(border=True):
        st.markdown("**Document context**")
        bars(
            [
                ("Full library", full, f"{full:,}", "#617b99"),
                ("Selected", selected, f"{selected:,}", "#128174"),
            ],
            max(full, selected),
        )
        direction = "fewer" if delta >= 0 else "more"
        st.write(
            f"**{abs(delta):.1%} {direction} words** across {len(item['hits'])} selected passages compared with including the entire library."
        )
        st.caption(
            "Counts extracted words. Selected passages include overlaps. Excludes prompts and questions. Token use, API cost and generation speed are separate."
        )
        if not item["ai"]:
            st.caption("Local retrieval only. No passages were sent to Gemini.")


def benchmarks():
    st.subheader("Compare retrieval methods")
    st.caption(
        "Controlled sample  /  CS-notes.pdf  ·  20 labelled questions  ·  No Gemini calls"
    )
    if st.button("Run benchmark on this computer", type="primary"):
        progress = st.progress(0)
        try:
            results = run(
                lambda i, n, m: progress.progress(
                    i / n, text=f"{m}   ·   {i} of {n} searches"
                )
            )
            st.session_state.scores = results
        except Exception as err:
            st.error(
                f"Benchmark stopped ({type(err).__name__}). Check model downloads. Any previous results remain labelled below."
            )
        finally:
            progress.empty()
    local = "scores" in st.session_state
    rows = (
        st.session_state.scores
        if local
        else json.loads((ROOT / "sample-results.json").read_text(encoding="utf8"))
    )
    data = summarize(rows)
    top = max(data, key=lambda r: r["mrr"])
    best = " and ".join(r["mode"] for r in data if r["mrr"] == top["mrr"])
    fast = min(data, key=lambda r: r["ms"])
    panel(
        "Your latest run" if local else "Bundled reference run · Linux",
        f"{best} tied for best ranking" if " and " in best else f"{best} ranked first",
        f"Best MRR@5 was {top['mrr']:.3f}. {fast['mode']} had the lowest median retrieval time at {fast['ms']:.2f} ms. This test measures page retrieval only.",
    )
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown("**Correct page ranked first**")
        bars(
            [
                (r["mode"], r["first"], f'{r["first"]}/{r["n"]}', "#128174")
                for r in data
            ],
            top["n"],
        )
    with b:
        st.markdown("**Median retrieval time**")
        bars(
            [(r["mode"], r["ms"], f'{r["ms"]:.2f} ms', "#5776ad") for r in data],
            max(r["ms"] for r in data),
        )
    st.markdown("**What happens when a question repeats?**")
    mode = st.selectbox("Method", METHODS, index=2, key="benchmark_method")
    r = next(d for d in data if d["mode"] == mode)
    cards(
        [
            ("Fresh search", f'{r["ms"]:.2f} ms', "Median retrieval"),
            ("Cache lookup", f'{1000*r["cached"]:.2f} µs', "Exact question and mode"),
            ("Less context", f'{r["reduction"]:.1%}', "Mean word reduction"),
            ("Top five", f'{r["top"]}/{r["n"]}', "Correct page retrieved"),
        ]
    )
    st.caption(
        "Cache hits skip retrieval. Generating another Gemini answer still takes time and may incur charges."
    )
    st.dataframe(
        [
            {
                "Method": d["mode"],
                "Hit@1": f'{d["first"]/d["n"]:.0%}',
                "Hit@5": f'{d["top"]/d["n"]:.0%}',
                "MRR@5": f'{d["mrr"]:.3f}',
                "Median ms": round(d["ms"], 2),
            }
            for d in data
        ],
        hide_index=True,
        width="stretch",
    )
    with st.expander("How the measurements work"):
        st.write(
            "Each mode runs in an isolated sample index after warm-up. We clear the retrieval cache before each question and time seven identical lookups afterwards. Cache lookup time is the median of those per-question medians. Timings exclude indexing, the UI and Gemini."
        )
        st.write(
            "Hit@k checks whether the labelled page occurs within the first k results. MRR@5 averages 1 divided by the correct page rank, counting misses as zero. Context reduction averages the share of extracted library words left out of each query. The sample is small and cannot establish performance on other PDFs."
        )
        st.dataframe([r for r in rows if r["method"] == mode], hide_index=True)
    st.download_button(
        "Export all 80 searches · CSV",
        export(rows),
        "contextiq-results.csv",
        "text/csv",
    )


def activity(db, rows, total, chunks):
    info = db.cached.cache_info()
    cards(
        [
            ("Library words", f"{total:,}", "Extracted text"),
            ("Passages", str(chunks), "Indexed chunks"),
            ("Cache hits", str(info.hits), "Since index update"),
            ("Saved searches", str(len(rows)), "Up to 50 on disk"),
        ]
    )
    st.subheader("Your search activity")
    data = []
    for m in METHODS:
        group = [r for _, r in rows if r["mode"] == m]
        fresh = [r["ms"] for r in group if not r["cached"]]
        if group:
            data.append(
                {
                    "Mode": m,
                    "Saved": len(group),
                    "Cache hits": len(group) - len(fresh),
                    "Fresh median": f"{median(fresh):.2f} ms" if fresh else "—",
                }
            )
    if data:
        st.dataframe(data, hide_index=True, width="stretch")
    else:
        st.info("Enable local history in the sidebar to compare your saved searches.")
    st.caption(
        "Cache counters reset after restart or an index change. Saved activity may include earlier sessions."
    )


def live_benchmark(db, sources, total):
    from .live import read_cases, compare, aggregate, safe_csv

    st.subheader("Test your indexed PDFs")
    if not sources:
        st.info("Load the sample notes or index a PDF from the sidebar to start.")
        return
    st.caption(
        f"{len(sources)} file(s) · {total:,} extracted words · Local retrieval only · No Gemini calls"
    )
    labelled = st.toggle("Score expected source pages")
    target = None
    cases = []
    if labelled:
        target = st.selectbox(
            "Expected document",
            list(sources),
            format_func=lambda key: f"{sources[key]} · {key[:8]}",
        )
        st.caption(
            "The entire library competes. A hit must match this file and a labelled physical page. Use | for alternative pages."
        )
        st.download_button(
            "Get example CSV for CS-notes.pdf",
            (ROOT / "docs" / "sample-labels.csv").read_bytes(),
            "sample-labels.csv",
            "text/csv",
        )
        uploaded = st.file_uploader(
            "Upload labels with columns question,pages", type="csv"
        )
        if uploaded:
            try:
                cases = read_cases(uploaded.getvalue())
            except (ValueError, csv.Error) as e:
                st.error(str(e))
    else:
        last = st.session_state.get("result", {}).get("question", "")
        queries = st.text_area(
            "Questions for all methods · one per line",
            value=last,
            placeholder="What does atomicity guarantee?",
            height=100,
        )
        cases = [(s.strip(), set()) for s in queries.splitlines() if s.strip()]
        if len(cases) > 100 or any(len(q) > 600 for q, _ in cases):
            st.error("Use up to 100 questions of at most 600 characters each.")
            cases = []
        st.caption(
            "For accuracy scores, enable expected pages. Timing alone cannot establish whether a result is relevant."
        )
    methods = st.multiselect("Search methods", METHODS, default=list(METHODS[:3]))
    signature = (tuple(sorted(sources)), target, cases, methods)
    if st.button(
        "Compare on my library", type="primary", disabled=not (cases and methods)
    ):
        bar = st.progress(0)
        st.session_state.pop("live_result", None)
        try:
            report = compare(
                db,
                total,
                cases,
                methods,
                target,
                lambda i, n, m: bar.progress(i / n, text=f"{m} · {i} of {n}"),
            )
            st.session_state.live_result = (signature, report)
        except Exception as exc:
            st.error(
                f"Comparison stopped ({type(exc).__name__}). Check the embedding models and try again."
            )
        finally:
            bar.empty()
    previous = st.session_state.get("live_result")
    if not previous or previous[0] != signature:
        return
    rows = previous[1]
    st.markdown(f"**{len(rows)} searches across {len(cases)} questions**")
    st.dataframe(aggregate(rows), hide_index=True, width="stretch")
    st.caption(
        "After one warm-up per method. Excludes cache lookups, indexing and generation. Word averages exclude empty results. These are document words, not API tokens."
    )
    if labelled:
        st.caption(
            "Rank 0 means no labelled page occurred in the five returned passages. Inspect the passage to check whether it answers the question."
        )
    with st.expander(
        "See each question and its retrieved pages", expanded=len(cases) == 1
    ):
        st.dataframe(
            [
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("target", "library_words")
                    and (labelled or k not in ("rank", "expected"))
                }
                for row in rows
            ],
            hide_index=True,
            width="stretch",
        )
    st.download_button(
        "Download live results", safe_csv(rows), "library-results.csv", "text/csv"
    )
