# SmartScapes

## Run locally

```bash
cd "/Users/nupoorjoshi/VIPR Project_New/SmartScapes"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

App URL: http://127.0.0.1:5000

## AI backend setup (optional but recommended)

Set your API key before starting Flask:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

Optional model override:

```bash
export SMARTSCAPES_MODEL="gpt-4.1-mini"
```

If no API key is set, the app still works with built-in fallback puzzles.
