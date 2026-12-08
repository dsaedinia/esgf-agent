# ESGF Agent

A natural-language agent for finding CMIP6 and CMIP7 climate model data on [ESGF](https://esgf.llnl.gov/). Ask in plain English, for example "monthly sea surface temperature from CanESM5 under SSP5-8.5", and the agent finds the matching variables, converts your terms to the official ESGF search values, and writes a runnable [intake-esgf](https://github.com/esgf2-us/intake-esgf) script to retrieve the data.

Built with [Google ADK](https://google.github.io/adk-docs/). Through [LiteLLM](https://docs.litellm.ai/), it can run on a local model (Ollama) or a hosted API (Gemini, OpenAI, Anthropic, ...).

## What it can do

| Tool | What it does |
|---|---|
| `find_variable` | Semantic search over the CMIP6 variable tables (e.g. "near surface air temperature" → `tas`) |
| `find_variable_cmip7` | Semantic search over the CMIP7 Data Request, returning branded variable names, frequencies and regions |
| `normalize_esgf_facets` | Converts scenario, model, institution and frequency terms to official ESGF values, using all CMIP6 IDs plus common phrases (e.g. "ssp5-8.5" → `ssp585`) |
| `emit_intake_esgf_code` | Writes a runnable intake-esgf script that searches ESGF, and downloads the data if you ask for it |
| `explain_branded_variable` | Breaks a CMIP7 branded variable name (e.g. `tas_tavg-h2m-hxy-u`) into its parts |

## Requirements

- Python 3.12+
- [conda](https://docs.conda.io/) or [uv](https://docs.astral.sh/uv/)
- A language model that supports **tool/function calling**, one of:
  - a local model through [Ollama](https://ollama.com/), or
  - an API key for a hosted provider. Google AI Studio has a free tier for Gemini.

## Installation

### Option A: conda

```bash
git clone <repo-url>
cd esgf-agent

conda create -n esgf-agent -c conda-forge python=3.12
conda activate esgf-agent
pip install -e .
```

`pip install -e .` installs the agent and all its dependencies from `pyproject.toml` into the conda environment. Run it from the repository folder, with the environment activated.

### Option B: uv

```bash
git clone <repo-url>
cd esgf-agent
uv sync
```

### Running commands

The examples in this README use `uv run`. **With conda, activate the environment and leave out `uv run`:**

| uv | conda (environment activated) |
|---|---|
| `uv run adk run esgf_agent` | `adk run esgf_agent` |
| `uv run adk web` | `adk web` |
| `uv run python script.py` | `python script.py` |

## Choosing a model

Copy the example config and edit it:

```bash
cp .env.example .env
```

Set `ESGF_AGENT_MODEL` to a [LiteLLM model string](https://docs.litellm.ai/docs/providers) and add the matching API key:

```bash
# Local Ollama (the default if nothing is set)
ESGF_AGENT_MODEL=ollama_chat/gemma4:latest

# Or Gemini via Google AI Studio
ESGF_AGENT_MODEL=gemini/<model-id>
GEMINI_API_KEY=<your-key>
```

Notes:
- `.env` is git-ignored. Never commit API keys.
- `.env` is loaded automatically by the `adk` commands below. If you import the package from your own Python code, set the variables yourself.
- Free-tier hosted models may sometimes return `503` (high demand). Try again or switch models.

To check that your key and model work before starting the agent:

```bash
python -c "
from dotenv import load_dotenv; load_dotenv()
import os, litellm
r = litellm.completion(model=os.environ['ESGF_AGENT_MODEL'],
                       messages=[{'role': 'user', 'content': 'Say hi in five words.'}])
print(r.choices[0].message.content)"
```

(With uv, put `uv run` in front of `python`.)

## Running the agent

From the repository root:

```bash
# Chat in the terminal
uv run adk run esgf_agent

# Or the web UI (shows each tool call), then open http://localhost:8000
uv run adk web
```

**First run:** the agent downloads the CMIP6 CMOR tables and the CMIP7 Data Request, then builds a local search index. This takes a few minutes. Later runs use the cache in `~/.cache/NLP_for_ESGF/`.

## Example questions

- `Find CMIP6 sea surface temperature`
- `What CMIP7 variables are there for soil moisture?`
- `Compare near-surface air temperature in CMIP6 and CMIP7`
- `What does tas_tavg-h2m-hxy-u mean?`
- `Search for monthly CESM2 tas under ssp585`
- `Give me intake-esgf code for CMIP6 monthly sea surface temperature from CanESM5 under ssp585`

If you don't say whether you mean CMIP6 or CMIP7, the agent asks.

## Project layout

```
esgf_agent/
├── agent.py                        # root_agent, system prompt, variable-search tools
└── tools/
    ├── find_variables.py           # CMIP6 variable search (ChromaDB)
    ├── find_cmip7_variables.py     # CMIP7 variable search (CMIP7 Data Request)
    ├── cmip6_facet_normalization.py
    ├── emit_intake_esgf_code.py
    └── explain_branded_variable.py
```

## Known limitations

- **CMIP7 code generation not yet available.** intake-esgf supports CMIP7, but the agent hasn't been tested with it yet, so it explains CMIP7 variables but only writes retrieval code for CMIP6.
- **CMIP6 by default.** A bare variable ID like `tas` is assumed to be CMIP6. Mention CMIP7 explicitly to search CMIP7 variables.
- **Facet matching covers CMIP6 only.** It recognizes all official CMIP6 IDs (from `CMIP6_CV.json`) plus a small curated list of commonly used synonyms/terminology (e.g. "high emissions scenario"). We are currently making efforts to expand the curated list.
- **Small local models** may describe their reasoning in replies or call tools less reliably than larger models.


## License

License: to be added. Please contact the authors before reusing this code.