"""Alpha 215. Provenance-gated episode retrieval using the upstream Mem0 ranker.

Only the IDDCD receipt ledger can produce events. Neither a retrieval score nor
the index itself is an observation. See memory215.md for the scope of the SDK.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from math import log
from pathlib import Path

from vendor.mem0.scoring import (
    ENTITY_BOOST_WEIGHT, get_bm25_params, normalize_bm25, score_and_rank,
)


def _site(s):
    if not (type(s) in (tuple, list) and len(s) == 3 and type(s[0]) is bool
            and type(s[1]) is int and s[1] in (0, 1)
            and type(s[2]) is int and 1 <= s[2] <= 5):
        raise ValueError("site requires (boolean,0/1,1..5)")
    return tuple(s)


def _scope(actor, epoch):
    if not (type(actor) is str and actor.strip() and type(epoch) is int and epoch >= 0):
        raise ValueError("invalid actor or epoch")


def event215(actor, epoch, seq, site, action, success):
    """Create only after receive() accepts a first-press receipt, not a retry."""
    _scope(actor, epoch)
    if (type(seq) is not int or seq < 1 or type(action) is not int
            or action not in (4, 5) or type(success) is not bool):
        raise ValueError("invalid first-press evidence")
    key = f"{actor}:{epoch}:{seq}"
    return dict(id=key, origin=key, actor=actor, epoch=epoch, seq=seq,
                site=list(_site(site)), action=action, success=success,
                kind="first", status="active")


def _ids(values):
    if isinstance(values, str):
        return {values}
    keys = set(values)
    if any(type(key) is not str for key in keys):
        raise ValueError("expected evidence IDs")
    return keys


def _eligible(rows, actor, epoch, before, candidate_ids, revoked):
    """Deduplicate against the ledger *before* computing corpus frequencies."""
    allowed = None if candidate_ids is None else _ids(candidate_ids)
    blocked = _ids(revoked)
    found = {}
    for row in rows:
        if (type(row) is not dict or row.get("actor") != actor
                or type(row.get("epoch")) is not int or row["epoch"] != epoch
                or type(row.get("seq")) is not int or not 1 <= row["seq"] < before
                or row.get("kind") != "first"):
            continue
        key = row.get("id")
        if (type(key) is not str or key != row.get("origin") or
                key != f"{actor}:{epoch}:{row['seq']}" or key in blocked
                or (allowed is not None and key not in allowed)):
            continue
        if row.get("status") != "active":
            blocked.add(key)
            continue
        try:
            loc = _site(row.get("site"))
        except ValueError:
            blocked.add(key)
            continue
        if (type(row.get("success")) is not bool or type(row.get("action")) is not int
                or row["action"] not in (4, 5)):
            blocked.add(key)
            continue
        signature = (row["seq"], loc, row["action"], row["success"])
        if key in found and found[key] != signature:
            blocked.add(key)  # quarantine incompatible copies of one receipt
        else:
            found[key] = signature
    return [(key, sig) for key, sig in found.items() if key not in blocked]


@lru_cache(maxsize=20)
def _tokens(site):
    return f"east{int(site[0])}", f"lane{site[1]}", f"panel{site[2]}"


def recall215(rows, actor, epoch, before, site, k=4, *,
              candidate_ids=None, revoked=(), exact=True):
    """Return canonical fresh copies, newest first under ties.

    `before` is an exclusive sequence bound. candidate_ids is a restriction,
    never a source of records. exact=False permits cross-site analogies only.
    """
    _scope(actor, epoch)
    site = _site(site)
    if (type(before) is not int or before < 0 or type(k) is not int
            or k < 0 or type(exact) is not bool):
        raise ValueError("invalid retrieval boundary")
    if not k:
        return ()
    pool = _eligible(rows, actor, epoch, before, candidate_ids, revoked)
    if exact:
        pool = [(key, sig) for key, sig in pool if sig[1] == site]
    if not pool:
        return ()
    pool.sort(key=lambda pair: pair[1][0], reverse=True)
    query = _tokens(site)
    phrase = " ".join(query)
    params = get_bm25_params(phrase, lemmatized=phrase)
    # Three distinct unit-frequency terms per record. Equal lengths make
    # the BM25 TF factor 1. IDF is computed only over eligible records.
    counts = Counter(word for _, sig in pool for word in _tokens(sig[1]))
    idf = {word: log((1 + len(pool)) / (0.5 + counts[word])) for word in query}
    vectors, keywords, entities = [], {}, {}
    for key, sig in pool:
        terms = _tokens(sig[1])
        hits = [w for w in terms if w in idf]
        # Cosine of two 9-dimensional, 3-hot public panel vectors.
        vectors.append(dict(id=key, score=len(hits) / 3, payload=sig))
        if hits:
            keywords[key] = normalize_bm25(sum(idf[w] for w in hits), *params)
        if sig[1] == site:
            entities[key] = ENTITY_BOOST_WEIGHT
    rank = score_and_rank(vectors, keywords, entities, threshold=0.1, top_k=k)
    return tuple(event215(actor, epoch, *result["payload"]) for result in rank)


class _PanelEmbedding:
    """Local, deterministic encoding of 20 panel labels. No language service."""

    def embed(self, text, memory_action=None):
        words = set(text.split())
        return [float(f"{field}{n}" in words)
                for field, domain in (("east", range(2)), ("lane", range(2)),
                                      ("panel", range(1, 6))) for n in domain]

    def embed_batch(self, texts, memory_action=None):
        return [self.embed(text) for text in texts]


def _offline_memory(root):
    """Optional mem0ai SDK, scoped to a local Qdrant store and SQLite history."""
    from importlib import metadata, util
    import os
    if util.find_spec("mem0") is None:
        raise RuntimeError("Mem0Index215 requires the optional mem0ai==2.2.1 SDK")
    if metadata.version("mem0ai") != "2.2.1":
        raise RuntimeError("offline adapter targets mem0ai==2.2.1")
    # Both optional components may attempt model downloads. This experiment
    # intentionally uses a clean, local-only environment without either.
    if any(util.find_spec(pkg) is not None for pkg in ("spacy", "fastembed")):
        raise RuntimeError("use a clean SDK environment without spaCy or fastembed")
    # mem0ai 2.2.1 captures these settings at import time. Restore the host
    # environment immediately. Start the dedicated SDK worker before threads.
    env = dict(MEM0_TELEMETRY="false", MEM0_DIR=str(root / "sdk"))
    prior = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        from mem0 import Memory
        from mem0.memory.telemetry import MEM0_TELEMETRY
    finally:
        for key, value in prior.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    if MEM0_TELEMETRY:
        raise RuntimeError("start with MEM0_TELEMETRY=false before importing mem0")
    # The SDK constructs two clients even for infer=False. Give them local
    # non-serving endpoints, then close and discard both before any operation.
    disabled = {"api_key": "unused-local", "openai_base_url": "http://127.0.0.1:9/v1"}
    mem = Memory.from_config({
        "vector_store": {"provider": "qdrant", "config": {
            "collection_name": "iddcd215", "embedding_model_dims": 9,
            "path": str(root / "qdrant"), "on_disk": True}},
        "history_db_path": str(root / "history.sqlite"),
        "llm": {"provider": "openai", "config": {
            **disabled, "openrouter_base_url": disabled["openai_base_url"]}},
        "embedder": {"provider": "openai", "config": dict(disabled)},
    })
    mem.llm.client.close()
    mem.embedding_model.client.close()
    mem.llm = None
    mem.embedding_model = _PanelEmbedding()
    return mem


class Mem0Index215:
    """Optional real SDK index. Rebuildable, single-writer, never authoritative."""

    def __init__(self, actor, epoch, path=None):
        import hashlib
        from tempfile import TemporaryDirectory
        _scope(actor, epoch)
        self.actor, self.epoch = actor, epoch
        self._temp = TemporaryDirectory(dir=".", prefix=".mem0-") if path is None else None
        base = Path(self._temp.name if self._temp else path).resolve()
        # Avoid using external actor strings as paths or wildcard filters.
        owner = hashlib.sha256(actor.encode()).hexdigest()
        self.scope = dict(user_id=owner, run_id=f"epoch{epoch}")
        root = base / owner / self.scope["run_id"]
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.mem = None
        try:
            self.mem = _offline_memory(root)
        except Exception:
            self.close()
            raise

    def add(self, row):
        """Index one valid ledger event idempotently. Return its ID."""
        if type(row) is not dict or type(row.get("seq")) is not int:
            raise ValueError("expected a ledger event")
        valid = _eligible([row], self.actor, self.epoch, row["seq"] + 1, None, ())
        if not valid:
            raise ValueError("unverified, revoked or foreign event")
        key, sig = valid[0]
        seq, site, action, success = sig
        text = " ".join(_tokens(site))
        info = dict(receipt_id=key, sequence=seq, pressed=action, served=success)
        prior = self.mem.get_all(filters={**self.scope, "receipt_id": key}, top_k=2)["results"]
        if prior:
            previous = prior[0]
            if (len(prior) != 1 or previous["memory"] != text or
                    any(previous["metadata"].get(k) != v for k, v in info.items())):
                raise ValueError("conflicting indexed event")
            return key
        result = self.mem.add(text, **self.scope, infer=False, metadata=info)["results"]
        if len(result) != 1 or result[0].get("event") != "ADD":
            raise RuntimeError("Mem0 did not acknowledge exactly one ADD")
        return key

    def search(self, site, k=16, *, before=None, since=1):
        """Candidate IDs for [since, before). Use k >= active count for replay."""
        query = " ".join(_tokens(_site(site)))
        if type(k) is not int or k <= 0 or type(since) is not int or since < 0:
            raise ValueError("invalid candidate window")
        filters = dict(self.scope)
        filters["sequence"] = {"gte": since}
        if before is not None:
            if type(before) is not int or before < 0:
                raise ValueError("invalid sequence bound")
            if before <= since:
                return ()
            filters["sequence"]["lt"] = before
        # Keep zero-overlap documents in the IDF corpus. The final semantic
        # gate in recall215 runs only after ledger checks and normalization.
        results = self.mem.search(query, top_k=k, filters=filters, threshold=0.0)["results"]
        ids = {}
        for hit in results:
            metadata = hit.get("metadata") or {}
            seq = metadata.get("sequence")
            if (type(seq) is not int or seq < max(since, 1) or (before is not None and seq >= before)
                    or any(hit.get(k) != v for k, v in self.scope.items())):
                continue
            key = metadata.get("receipt_id")
            if key == f"{self.actor}:{self.epoch}:{seq}":
                ids[key] = None
        return tuple(ids)

    def close(self):
        if self.mem is not None:
            try:
                self.mem.close()
            finally:
                self.mem.vector_store.client.close()
                self.mem = None
        if self._temp:
            self._temp.cleanup()
            self._temp = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
