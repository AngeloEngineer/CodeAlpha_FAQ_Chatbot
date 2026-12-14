# Data provenance

Every dataset used in this project is a published, citable dataset. Nothing in the knowledge base or in the evaluation set was written by the project author.

## Sources

| | COUGH | WebFAQ |
|---|---|---|
| What | COVID-19 FAQ retrieval dataset | FAQ question-answer pairs extracted from web pages |
| Used for | Knowledge base (FAQ items) and evaluation (real paraphrased user queries with relevance labels) | Real out-of-scope questions, to test that the chatbot refuses what it cannot answer |
| Origin | https://github.com/sunlab-osu/covid-faq (pinned commit) | https://huggingface.co/datasets/PaDaS-Lab/webfaq (pinned revision, English subset) |
| Licence | CC BY-NC-SA 4.0: research and education only, attribution required | CC BY 4.0 for the collection; texts belong to the source websites |
| Citation | Zhang, Sun, Yue, Lin, Sun. COUGH. EMNLP 2021. arXiv:2010.12800 | Dinzinger, Caspari, Ghosh Dastidar, Mitrovic, Granitzer. WebFAQ. arXiv:2502.20936 (2025) |
| Traceability | `List_of_websites.txt` lists the 55 source sites | every sampled question keeps its `origin`, `url` and `webfaq_id` |

## Reproduce

```bash
pip install -r requirements-data.txt
python -m faq_chatbot.data_acquisition   # downloads + writes data/raw/MANIFEST.json
python -m faq_chatbot.profiling          # integrity check + data profile
```

`data/raw/MANIFEST.json` records, for each file: source URL, size, SHA-256, plus the COUGH commit, the WebFAQ revision, the sampling seed and sampling statistics. It is committed; the data itself is not (NC-SA licence). Re-running never overwrites a file silently: it verifies the checksum and refuses on any difference.

## Known limitations
- COUGH is a COVID-19 dataset collected in 2020. Its answers are a historical snapshot, not current health or policy advice.
- COUGH relevance labels come from crowd annotators and contain some noise.
- WebFAQ questions are written by website editors, not typed by end users.
- The out-of-scope sample is random (seeded), capped at 5 questions per website, and excludes health vocabulary. A few questions may still be answerable by COUGH (for example about unemployment benefits): the top-scoring ones are audited by hand in the evaluation phase.