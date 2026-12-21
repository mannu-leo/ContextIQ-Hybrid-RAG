# Measuring retrieval quality

Use three separate checks to answer different questions.

| Question | Experiment |
|---|---|
| Is the search pipeline working? | Run the 10-page CS notes example or the automated tests. |
| Does a chosen page rank highly? | Compare methods using a fixed book and labelled questions. |
| Did Gemini answer correctly and cite supporting evidence? | Read the passages and grade the answers separately. |

## Reproduce the book benchmark

1. Download the original [Think Python, second edition, version 2.4.1](https://greenteapress.com/thinkpython2/thinkpython2.pdf) by Allen B. Downey. The book is separate from this repository. Save it as `thinkpython2.pdf` next to `app.py`.
2. Activate the project environment and run `python large_pdf_test.py`. For a quicker check, add `--quick` to skip Focused. The script verifies the exact PDF using its digest, then builds an isolated in-memory index. No Gemini key is needed.
3. Read the timestamped CSV. Each row represents one query and method combination. A zero rank means none of the first five passages came from a labelled page.
4. For a visual comparison, index the book in the app. Select **Benchmarks → My PDFs → Score expected source pages**, choose the book and upload [think-python-labels.csv](think-python-labels.csv). Select all four modes. The live test searches every indexed document. If other PDFs are present, results may differ from the isolated run. Use a separate clean directory for a single-book app demo.

[Reference run](think-python.csv) used an on-disk local Qdrant collection on Linux. There were 20 questions, 244 PDF pages, 82,343 whitespace-delimited words and 994 chunks. All modes used the same page labels. Timing excludes indexing, model loading, the UI and answer generation. Index storage and hardware affect latency. One recording is not a production performance guarantee.

## Read the results

- **Hit@1** measures whether the first retrieved passage belongs to any expected page. **Hit@5** checks the first five. The ranks count passages, including repeated pages.
- **MRR@5** averages the reciprocal of the first correct rank. A miss contributes zero. A hit at rank two contributes 0.5.
- **Context reduction** compares retrieved words with extracted document words. Overlap between selected chunks is counted because the prompt includes it. Search-only runs send nothing to Gemini. The live app excludes empty results from context averages and reports them separately.

The question set is small. One query changes Hit@1 by five percentage points. A correct page may contain several paragraphs, one of which is useful. Other valid pages may be missing from the labels.

## Inspect a failure

For the unequal-length zip question, the target was page 141. Hybrid placed page 140 first, followed by 141. The first passage introduces zip, while the second page states how different input lengths affect the result. A top-five hit can hide this distinction. Compare the first passage with the actual citation before drawing conclusions about answer quality.

## Grade answers manually

Open [Scorecard.html](../Scorecard.html) from your local checkout in a browser. Keep only this book in the test index. Set a single method, enable Gemini and disable the optional outside explanation. Submit each exact question, inspect its cited evidence, and mark it correct, partial or unsupported. Test two additional out-of-book questions separately for abstention. Keep the original labels for the retrieval metric even if a different source page also contains valid evidence. Export the scorecard before closing the tab.

Record the model name, date, method, number graded, number fully supported and abstentions. Keep API errors separate. A quote check verifies that quoted text occurs in the cited passage. A person still has to check whether that quote answers the question. No aggregate live Gemini accuracy figure is claimed.

## Create a new test set

Write questions while reading a new PDF, before looking at model outputs. Enter physical PDF page numbers starting at 1. Separate alternative correct pages with a vertical bar. For questions requiring multiple pieces of evidence, this scorer checks whether any target was found. Assess complete coverage manually.

```csv
question,pages
What happens if a transfer fails midway?,4
"Which operation changes the list, and what does it return?",114|121
```

Use the sample CSV above for format only. Keep tuning questions separate from the final evaluation. A useful next experiment is to repeat the comparison on a second unseen subject with the same scoring rules.
