# Pika-01 starter

Experimental UI generation research. V0 = deterministic browser checks; V1 = Qwen3-4B-Instruct-2507 QLoRA smoke test. This project is not a trained model and contains only three original synthetic seed pages. The pages are static mocks, not production apps. Add diverse, manually reviewed examples you have rights to use before meaningful training.

## V0 (Python 3.10+)

```bash
pip install -r requirements.txt
python -m playwright install chromium
python evaluate.py examples/studio.html --out results/studio
```

Optional accessibility: `npm install axe-core`, then append `--axe node_modules/axe-core/axe.min.js`. Render only in a disposable environment; network blocked and candidate scripts restricted by CSP. External assets intentionally do not load. Heuristic score does not measure visual taste. Gradients are counted but not automatically penalized. Manually review screenshots for brief fidelity, composition, typography, and diversity.

## V1

1. Add one `examples/name.html` and `examples/name.txt` (brief) per approved design. Start with 30–50 distinct pages if possible. Keep separate unseen briefs for evaluation. Use assets/code you own or have permission to train and redistribute.
2. `python make_dataset.py` generates `datasets/train.jsonl`.
3. Open https://colab.research.google.com/github/unslothai/notebooks/blob/main/nb/Qwen3_(4B)-Instruct.ipynb ; choose a GPU runtime. Follow the official install and model cells; upload `train.jsonl` and replace the notebook's sample dataset formatting with:

```python
from datasets import load_dataset

raw = load_dataset("json", data_files="/content/train.jsonl", split="train")
dataset = raw.map(
    lambda row: {
        "text": tokenizer.apply_chat_template(
            row["messages"], tokenize=False, add_generation_prompt=False
        )
    }
)
```

Use the notebook's SFT trainer with `dataset`, `dataset_text_field='text'` (in SFTConfig if required), and a small run (e.g. max_steps=10 for smoke test, then 1 epoch with max_steps=-1). Use 2048–4096 context depending on GPU memory; check that full HTML fits, and do not train truncated outputs. If notebook variable names change adapt accordingly. First generate baseline outputs from the base model; repeat on identical unseen prompts after training. Render outputs and compare blind, using separate human scores for visual quality. Save adapter with `model.save_pretrained('Pika-01-4B')` and `tokenizer.save_pretrained('Pika-01-4B')`. Publish only after training succeeds and review dataset/model licenses. Qwen3 base license: Apache 2.0; Apple RLDF assets have research restrictions, don't use in a permissive release without clearance.

## Limitations
V0 is a heuristic prototype, not a trained reward model. Seed examples are tiny and illustrative. Training is not executed in this package. Do not claim superior design quality until held-out human evaluation supports it.
