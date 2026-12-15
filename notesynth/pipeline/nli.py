"""
One NLI model, three jobs (spec section 3): checking a synthesised claim is
supported (R7), finding disagreements between students (R8), and the
claim/topic attribution decision (R9).

Plain English: given sentence A, does sentence B follow from it, contradict
it, or neither? Inference only - nothing is trained.
"""
import os

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from ..config import NLI_MODEL

_cache = {}


def _load():
    if not _cache:
        dev = "mps" if torch.backends.mps.is_available() else "cpu"
        if dev == "cpu":                            # 15 Nov: use every core of a small server
            torch.set_num_threads(max(1, os.cpu_count() or 1))
        tok = AutoTokenizer.from_pretrained(NLI_MODEL)
        model = AutoModelForSequenceClassification.from_pretrained(NLI_MODEL).to(dev).eval()
        if dev == "cpu":
            # 16 Nov: transformers 5 loads this checkpoint in its own format, float16. Apple's GPU (MPS) runs float16
            # fast, but a server CPU without native float16 maths takes a slow path: measured on the server's Intel
            # CPU, 16 pairs took 13.9 s in float16 and 1.5 s in float32, with outputs differing by at most 0.0009.
            model = model.float()
        labels = [model.config.id2label[i].lower() for i in range(model.config.num_labels)]
        _cache.update(tok=tok, model=model, dev=dev, labels=labels)
    return _cache


def probs(pairs: list[tuple[str, str]], batch: int = 16) -> list[dict[str, float]]:
    """pairs of (premise, hypothesis) -> {'entailment': p, 'neutral': p, 'contradiction': p}"""
    c = _load()
    # 15 Nov: same results, much less work. Pairs are run in order of length, so each batch is padded only to
    # pairs of similar length (one long statement used to make every batch it was in full-length), and a pair
    # that appears twice is scored once.
    pairs = [tuple(p) for p in pairs]
    uniq = list(dict.fromkeys(pairs))
    order = sorted(range(len(uniq)), key=lambda k: len(uniq[k][0]) + len(uniq[k][1]))
    scored = {}
    for i in range(0, len(order), batch):
        chunk = [uniq[k] for k in order[i:i + batch]]
        enc = c["tok"]([p for p, _ in chunk], [h for _, h in chunk], return_tensors="pt",
                       truncation=True, padding=True, max_length=512).to(c["dev"])
        with torch.no_grad():
            pr = torch.softmax(c["model"](**enc).logits, dim=-1).cpu()
        for pair, row in zip(chunk, pr):
            scored[pair] = {c["labels"][j]: float(row[j]) for j in range(len(c["labels"]))}
    return [dict(scored[p]) for p in pairs]
