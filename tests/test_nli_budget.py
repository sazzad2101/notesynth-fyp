"""15 Nov: the checking model on a small server. Pairs are scored in order of length (same results, less padding),
duplicates once, and very big weeks use a shortlist / a cap. Below the limits (the evaluation corpus), unchanged."""
import torch

from notesynth.pipeline import conflict, nli, verify


class _Tok:
    def __call__(self, prem, hyp, **k):
        # one number per pair: its total length, so the fake model's answer depends on the pair
        return _Enc(torch.tensor([[float(len(p) + len(h))] for p, h in zip(prem, hyp)]))


class _Enc(dict):
    def __init__(self, x):
        super().__init__(x=x)

    def to(self, dev):
        return self


class _Model:
    calls = 0

    def __call__(self, x):
        _Model.calls += x.shape[0]
        v = x[:, 0]
        return type("O", (), {"logits": torch.stack([v / 100, torch.zeros_like(v), -v / 100], dim=1)})()


def _fake(monkeypatch):
    monkeypatch.setattr(nli, "_cache", {"tok": _Tok(), "model": _Model(), "dev": "cpu",
                                        "labels": ["entailment", "neutral", "contradiction"]})
    _Model.calls = 0


def test_scores_come_back_in_the_callers_order_and_duplicates_run_once(monkeypatch):
    _fake(monkeypatch)
    pairs = [("a long premise here", "h"), ("x", "y"), ("medium one", "hyp"), ("x", "y")]
    out = nli.probs(pairs, batch=2)
    expect = [torch.softmax(torch.tensor([n / 100, 0.0, -n / 100]), 0) for n in (20, 2, 13, 2)]
    for got, e in zip(out, expect):
        assert abs(got["entailment"] - float(e[0])) < 1e-6
    assert _Model.calls == 3                                  # the repeated pair was scored once
    assert out[1] is not out[3]                               # callers get their own copies


def _units(n):
    return {i: f"statement number {i}" for i in range(1, n + 1)}


def test_small_week_compares_every_statement(monkeypatch):
    seen = []
    monkeypatch.setattr(verify, "probs", lambda pairs: seen.extend(pairs) or [{"entailment": 0.1}] * len(pairs))
    claims = [{"text": f"claim {k}", "cites": [1]} for k in range(10)]
    verify.score_claims(claims, _units(50), sim_fn=lambda t: [[0.0] * len(t) for _ in t])
    assert len(seen) == 10 + 10 * 50                          # cited + all pairs, as evaluated


def test_big_week_uses_a_shortlist_that_keeps_the_cited_and_most_similar(monkeypatch):
    seen = []

    def fake_probs(pairs):
        seen.extend(pairs)
        return [{"entailment": 0.9 if p.endswith(" 77") else 0.1} for p, _ in pairs]
    monkeypatch.setattr(verify, "probs", fake_probs)
    units = _units(200)
    claims = [{"text": f"claim {k}", "cites": [3]} for k in range(30)]   # 30 x 200 = 6000 > MAX_ALL_PAIRS

    def sim(texts):                                           # statement 77 is the most similar to every claim
        return [[1.0 if t2.endswith(" 77") else 0.0 for t2 in texts] for _ in texts]
    out = verify.score_claims(claims, units, sim_fn=sim)
    assert len(seen) <= 30 + 30 * (verify.SHORTLIST + 1)
    assert all(o["best_id"] == 77 and o["best"] == 0.9 for o in out)


def test_disagreement_candidates_are_capped_to_the_most_similar(monkeypatch):
    monkeypatch.setattr(conflict, "MAX_PAIRS", 5)
    units = {i: {"text": f"fact {i} about subnets", "author": i} for i in range(1, 11)}   # 45 cross-author pairs
    S = [[0.9 if (x + y) % 7 == 0 else 0.6 for y in range(10)] for x in range(10)]
    got = []
    conflict.candidates(units, lambda pairs: got.extend(pairs) or [{"contradiction": 0.0}] * len(pairs), S)
    assert len(got) == 2 * 5


def test_on_a_cpu_the_models_run_in_float32(monkeypatch):
    """16 Nov: the NLI checkpoint loads as float16 under transformers 5, which is ~9x slower on a server CPU."""
    from types import SimpleNamespace
    from notesynth.pipeline import embed

    class Half(torch.nn.Linear):
        config = SimpleNamespace(id2label={0: "entailment", 1: "neutral", 2: "contradiction"}, num_labels=3)

    monkeypatch.setattr(nli, "_cache", {})
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
    monkeypatch.setattr(nli.AutoTokenizer, "from_pretrained", staticmethod(lambda name: object()))
    monkeypatch.setattr(nli.AutoModelForSequenceClassification, "from_pretrained",
                        staticmethod(lambda name: Half(2, 3).half()))
    assert next(nli._load()["model"].parameters()).dtype == torch.float32

    import sentence_transformers
    monkeypatch.setattr(embed, "_cache", {})
    monkeypatch.setattr(sentence_transformers, "SentenceTransformer",
                        lambda name, device=None: torch.nn.Linear(2, 3).half())
    try:
        embed.similarity_matrix(["a"])
    except Exception:
        pass                                      # the stand-in can't encode; only the loading matters here
    assert next(embed._cache["m"].parameters()).dtype == torch.float32
