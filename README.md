# CodeAlpha FAQ Chatbot

A retrieval-based FAQ assistant built around published question-and-answer datasets. It ranks FAQ entries with TF-IDF and sentence embeddings, combines the scores with a configurable fusion weight, and returns an answer, a possible match with alternatives, or a polite no-match response.

The Streamlit interface provides an interactive chat and a session-only conversation history. The project also includes evaluation, data verification, profiling, and reproducible dataset acquisition tools.

> **Important:** The COUGH content is a 2020 snapshot about COVID-19. This project is for research and education, not medical, legal, or current policy advice. Check the original source page and the applicable jurisdiction.

## Requirements

- Python 3.10 or newer
- Internet access for dataset acquisition, NLTK resources, and the first embedding-model download
- Git, if you plan to contribute

## Quick Start

Run these commands from the repository root.

### 1. Create an environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

The hybrid matcher and its `sentence-transformers` dependency are included in `requirements.txt`. Prepare the NLTK resources used for tokenization, stop-word removal, and lemmatization:

```bash
python scripts/bootstrap_nltk.py
```

### 2. Acquire the datasets

Raw data is not included in this repository. The acquisition command downloads the pinned source files into `data/raw/` and writes or updates `data/raw/MANIFEST.json` with source URLs, revisions, file sizes, and SHA-256 checksums.

Install the extra acquisition dependencies and download both COUGH and the sampled WebFAQ out-of-scope questions:

```bash
python -m pip install -r requirements-data.txt
python -m faq_chatbot.data_acquisition
```

To download only COUGH:

```bash
python -m faq_chatbot.data_acquisition --skip-webfaq
```

To download only the WebFAQ sample:

```bash
python -m faq_chatbot.data_acquisition --skip-cough
```

The checked-in manifest pins the COUGH commit and WebFAQ revision used for this project. By default, the acquisition tool reuses those recorded revisions and verifies checksums for files already on disk. It will not silently overwrite modified or mismatched files. To intentionally replace data from a different COUGH commit, pass its SHA and `--force`:

```bash
python -m faq_chatbot.data_acquisition --commit <COUGH_COMMIT_SHA> --force
```

For source details, citations, and known limitations, see [Data Provenance](docs/DATA_PROVENANCE.md). The manifest is committed for traceability; raw files under `data/raw/` are ignored by Git.

### 3. Run the assistant

Start the Streamlit interface:

```bash
streamlit run app/streamlit_app.py
```

Or use the terminal interface:

```bash
python -m faq_chatbot.chatbot
```

The Streamlit app downloads the single required COUGH FAQ CSV from the pinned manifest entry when it is missing, then verifies its SHA-256 checksum. It also downloads missing NLTK resources on first startup. The first embedding-model load may take a minute or two and requires an internet connection. Streamlit caches the engine for the current server process. Conversation history is kept in browser-session state only and is cleared when that session is reset.

## Working With the Project

Useful commands, run from the repository root:

```bash
# Check the acquired data and write a verification report
python -m faq_chatbot.verification

# Run the automated tests
python -m pytest
```

Core modules live in `src/faq_chatbot/`. Matchers implement the shared `search(query, k)` interface; `chatbot.py` turns ranked matches into user-facing responses. The Streamlit entry point is in `app/`, and reusable interface components and theme styles are in `src/faq_chatbot/ui/`. Tests are in `tests/`.

When changing acquisition, matching, or response behavior, keep the provenance manifest and tests aligned with the change. Do not commit raw datasets, embedding caches, generated reports, or local virtual environments.

## Project Data and Licensing

### COUGH

COUGH is used for the FAQ knowledge base and retrieval evaluation. The original files are published by the dataset authors in the [COUGH repository](https://github.com/sunlab-osu/covid-faq). This project downloads a pinned commit rather than copying the dataset into GitHub.

COUGH is licensed **CC BY-NC-SA 4.0**. It is limited to noncommercial research and education, requires attribution, and carries the license's share-alike terms. The FAQ entries also refer to 55 source websites; consult `data/raw/cough/List_of_websites.txt` after downloading and credit the original sources as appropriate. Do not use this dataset or its contents for commercial purposes.

Citation:

> Zhang, Sun, Yue, Lin, and Sun. “COUGH: A Challenge Dataset and Models for COVID-19 FAQ Retrieval.” EMNLP 2021. [arXiv:2010.12800](https://arxiv.org/abs/2010.12800).

### WebFAQ

The project samples English, non-health questions from the [WebFAQ dataset on Hugging Face](https://huggingface.co/datasets/PaDaS-Lab/webfaq) as out-of-scope evaluation examples. The collection is licensed **CC BY 4.0**; the original webpage text remains subject to the source websites' rights and terms.

Citation:

> Dinzinger, Caspari, Ghosh Dastidar, Mitrovic, and Granitzer. “WebFAQ.” 2025. [arXiv:2502.20936](https://arxiv.org/abs/2502.20936).

See [docs/DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md) and `data/raw/MANIFEST.json` for the pinned revisions, per-file checksums, sampling details, and provenance records.
