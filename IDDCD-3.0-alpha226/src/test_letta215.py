"""Small offline adversarial checks for the dedicated Alpha 215 MemFS projection."""
import concurrent.futures
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from letta215 import _env, _git, export215, focus215, read215

HERE = Path(__file__).resolve().parent
NODE = shutil.which("node")
if NODE:
    try:
        major = subprocess.check_output([NODE, "--version"], text=True, timeout=10).strip().lstrip("v").split(".")[0]
        if int(major) < 24:
            NODE = None
    except (OSError, subprocess.SubprocessError, ValueError):
        NODE = None
NPM = any((root / "node_modules/@letta-ai/letta-code/package.json").is_file()
          for root in [HERE / ".runtime", HERE])


class Focus(unittest.TestCase):
    def test_bounded_retention(self):
        d = (.35, .60, .49, .51, .1)
        self.assertEqual(focus215(d), (1, 3))
        self.assertEqual(focus215(d, (1, 2)), (1, 2))
        self.assertEqual(focus215((.745, .744, .1, .1, .1), (1,), capacity=1), (0,))
        self.assertEqual(focus215((.80, .79, .1, .1, .1), (1,), capacity=1), (0,))
        self.assertEqual(focus215((.054, .055, 0, 0, 0), (0,), capacity=1), (1,))

    def test_finite_random_capacity_and_urgency(self):
        rng = random.Random(215811)
        for i in range(4096):
            g = [rng.random() for _ in range(5)]
            prev = rng.sample(range(5), 2)
            slots = i % 6
            chosen = focus215(g, prev, capacity=slots)
            urgent = sorted((j for j, gap in enumerate(g) if gap >= .745),
                            key=lambda j: -g[j])[:slots]
            self.assertEqual(list(chosen[:len(urgent)]), urgent)
            self.assertEqual(len(set(chosen)), slots)
            self.assertEqual(chosen, focus215(g, prev, capacity=slots))

    def test_reject_invalid_input(self):
        for item in (False, math.nan, math.inf, -1, 2, "1"):
            with self.assertRaises(ValueError):
                focus215([0, 0, 0, 0, item])
        for previous in [(-1,), (False,), (1, 1), (6,)]:
            with self.assertRaises(ValueError):
                focus215([0]*5, previous)
        with self.assertRaises(ValueError):
            focus215([0]*5, capacity=True)


@unittest.skipUnless(os.name == "posix" and shutil.which("git"), "needs Git and POSIX")
class MemFS(unittest.TestCase):
    def setUp(self):
        # Test repositories are isolated and discarded, never a live memory home.
        td = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.kw = dict(agent="甲", epoch=1, seq=14, gaps=[.2,.1,.3,.5,.8],
                       focus=[4,3], refs=[8,3])
        self.scope = {k: self.kw[k] for k in ("agent", "epoch", "seq")}

    def test_idempotent_cross_scope_and_rollback(self):
        first = export215(self.root, **self.kw)
        self.assertEqual(export215(self.root, **self.kw), first)
        for override in (dict(epoch=2), dict(agent="B"), dict(seq=13), dict(refs=[])):
            with self.assertRaises(ValueError):
                export215(self.root, **{**self.kw, **override})
        self.assertEqual(read215(self.root, **self.scope, revision=first["revision"]), first)
        newer = export215(self.root, **{**self.kw, "seq":15, "refs":[]})
        self.assertNotEqual(first["revision"], newer["revision"])
        self.assertEqual(_git(self.root, "rev-parse", "HEAD^"), first["revision"])
        for override in (dict(epoch=3), dict(agent="B"), dict(seq=14),
                         dict(revision=first["revision"])):
            with self.assertRaises(ValueError):
                read215(self.root, **{**self.scope, "seq":15, **override})

    def test_invalid_before_writes(self):
        for override in (dict(agent="bad\nactor"), dict(seq=-1), dict(epoch=False),
                         dict(refs=[15]), dict(refs=[0]), dict(refs=[True]),
                         dict(refs=[4,4]), dict(focus=[0,5]), dict(compile="bad")):
            with self.assertRaises(ValueError):
                export215(self.root, **{**self.kw, **override})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_parallel_projection(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(lambda _: export215(self.root, **self.kw), range(4)))
        self.assertTrue(all(view == replies[0] for view in replies))
        self.assertEqual(_git(self.root, "rev-list", "--count", "HEAD"), "1")

    @unittest.skipUnless(NODE and NPM, "optional @letta-ai/letta-code package not installed")
    def test_real_npm_preset_and_validator(self):
        first = export215(self.root, **self.kw, compile="npm")
        packed = first["letta"]
        self.assertEqual(packed["validator"], "npm")
        self.assertEqual(packed["npm_version"], "0.34.128")
        self.assertGreater(packed["prompt_chars"], packed["core_chars"])
        src = read215(self.root, **self.scope, revision=first["revision"], compile=True)["letta"]
        for key in ("revision", "focus", "core_chars", "files", "deferred_index"):
            self.assertEqual(src[key], packed[key])
        # A local revision can remove the pointers without overwriting prior commits.
        later = export215(self.root, **{**self.kw, "seq":15, "refs":[]}, compile="npm")
        self.assertEqual(later["refs"], [])
        self.assertEqual(_git(self.root, "rev-parse", "HEAD^"), first["revision"])

    @unittest.skipUnless(NODE, "official upstream TypeScript modules need Node 24")
    def test_context_roundtrip_in_agent(self):
        from mind215 import Individual215
        from scenes214 import Habitat214
        w = Habitat214(653110, "switch")
        baseline, agent = Individual215(), Individual215()
        n_refs = n_exports = 0
        for _ in range(97):
            ctx = None
            if agent.t in (0, 31, 64, 96):
                active = {e["seq"] for e in agent.episodes}
                refs = [n for n in agent.refs if n in active]
                pack = export215(self.root, agent=agent.actor, epoch=agent.epoch, seq=agent.t,
                                 gaps=w.gaps, focus=agent.focal, refs=refs,
                                 compile="npm" if NPM else True)
                ctx = pack["letta"]["focus"]
                self.assertEqual(tuple(ctx), baseline.focal)
                n_exports += 1
                n_refs += len(refs)
                if ctx:
                    with self.assertRaises(ValueError):
                        agent.decide(w.public, w.gaps, context=ctx[::-1])
            before = agent.encoded
            act = agent.decide(w.public, w.gaps, context=ctx)
            self.assertEqual(baseline.decide(w.public, w.gaps), act)
            self.assertEqual(agent.encoded, before)
            self.assertEqual(agent.bindings, baseline.bindings)
            self.assertEqual(agent.focal, baseline.focal)
            receipt = w.step(act, agent.last["tokens"])
            baseline.receive(receipt)
            agent.receive(receipt)
        self.assertEqual(n_exports, 4)
        self.assertGreater(n_refs, 0)
        self.assertEqual(agent.episodes, baseline.episodes)
        self.assertEqual(agent.controls, 97)

    def test_preserve_unmanaged_and_dirty_files(self):
        private = self.root / "mine"
        private.write_text("private", encoding="utf-8")
        with self.assertRaises(ValueError):
            export215(self.root, **self.kw)
        self.assertEqual(private.read_text(encoding="utf-8"), "private")
        work = self.root / "test"
        export215(work, **self.kw)
        target = work / "focus.md"
        target.write_text("local edit", encoding="utf-8")
        with self.assertRaises(ValueError):
            export215(work, **{**self.kw, "seq":15})
        self.assertEqual(target.read_text(encoding="utf-8"), "local edit")
        with self.assertRaises(ValueError):
            read215(work, **self.scope)
        link = self.root / "other"
        link.symlink_to(work, target_is_directory=True)
        with self.assertRaises(ValueError):
            read215(link, **self.scope)

    @unittest.skipUnless(NODE, "official upstream TypeScript modules need Node 24")
    def test_real_letta_local_compiler(self):
        start = export215(self.root, **{**self.kw,"seq":0,"refs":[]}, compile=True)
        self.assertEqual(start["letta"]["validator"], "source")
        packet = export215(self.root, **self.kw, compile=True)
        self.assertEqual(packet["letta"]["revision"], packet["revision"])
        self.assertEqual(packet["letta"]["files"], 5)
        self.assertEqual(packet["letta"]["deferred_index"], True)
        self.assertLess(packet["letta"]["core_chars"], 1024)
        self.assertEqual(packet["letta"]["focus"], [4,3])
        self.assertEqual(packet, read215(self.root, **self.scope,
                                         revision=packet["revision"], compile=True))
        # An arbitrary working-tree edit must not appear in the compiled prompt.
        (self.root / "focus.md").write_text("forged active topic", encoding="utf-8")
        cmd = [NODE, str(HERE/"letta_check215.mjs"), str(self.root), "source"]
        check = subprocess.run(cmd, input=json.dumps(packet), env=_env(), text=True,
                               capture_output=True, timeout=45, check=True)
        self.assertEqual(json.loads(check.stdout), packet["letta"])
        with self.assertRaises(ValueError):
            read215(self.root, **self.scope, compile=True)

    @unittest.skipUnless(NODE, "official upstream TypeScript modules need Node 24")
    def test_native_rejects_invalid_committed_frontmatter(self):
        # Independent negative control: call the native validator directly.
        packet = export215(self.root, **self.kw)
        f = self.root / "focus.md"
        f.write_text(f.read_text(encoding="utf-8").replace("name: focus", "extra: bad"),
                     encoding="utf-8")
        _git(self.root, "add", "--", "focus.md")
        _git(self.root, "-c", "user.name=IDDCD-Test", "-c", "user.email=test@iddcd.invalid",
             "commit", "--only", "-qm", "Synthetic invalid projection", "--", "focus.md")
        packet["revision"] = _git(self.root, "rev-parse", "HEAD")
        for mode in (("source", "npm") if NPM else ("source",)):
            cmd = [NODE, str(HERE/"letta_check215.mjs"), str(self.root), mode]
            check = subprocess.run(cmd, input=json.dumps(packet), env=_env(), text=True,
                                   capture_output=True, timeout=45)
            self.assertNotEqual(check.returncode, 0)
            self.assertIn("focus.md: unknown frontmatter key 'extra'", check.stderr)


if __name__ == "__main__":
    unittest.main()
