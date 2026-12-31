"""Replay the first pre-specified gain or loss in the Alpha 221 paired audit.

The event selection is frozen in audit_plan221.md. The planning diagnostics
are a retrospective explanation only. No second branch reaches the learner.
"""
from argparse import ArgumentParser
from pathlib import Path
from fractions import Fraction
import json
from unittest.mock import patch

import audit221 as audit
from prev212 import ACTIONS212, LABELS179


def mixture():
    """Exact extension of the pre-specified enumeration, for equal action costs."""
    grid = audit.exact()
    same, other = [], []
    for label in ("split", "pool"):
        row = grid[label]
        denominator = row["first_U"]
        audit.require(denominator*2 == row["tables"], "distinct first-sample marginals")
        same.append(Fraction(row["same_U"], denominator))
        other.append(Fraction(row["other_U"], denominator))
    left, right = (a-b for a, b in zip(same, other, strict=True))
    pivot = -left/(right-left)
    common = (1-pivot)*same[0] + pivot*same[1]
    audit.require(left < 0 < right and common == (1-pivot)*other[0]+pivot*other[1],
                  "no reversal of the optimal second test")
    return dict(tables=grid, same=list(map(str, same)), other=list(map(str, other)),
                pivot=str(pivot), at_tie=str(common))


def status(need):
    return LABELS179[need] if need is not None and need != -1 else "未知"


def describe(agent, frame, known):
    report = agent.trace221
    current = frame.site
    action = frame.code & 7
    fresh = report.get("start") == agent.t
    target = report["target"] if fresh else None
    display = dict(report["lens"]) if fresh else {}
    origin = report["source"] if fresh else None
    # A forecast here refers to a temporary view used for planning. A later
    # key press can be owed under an older commitment or a meter reading.
    place = current if action in (4, 5) else audit.SITE.get(target)
    view = None if place is None else display.get(audit.SITES212[place])
    if place == current and view is not None:
        audit.require(view[0] == known, "prior label differs from the factual book")
    return dict(when=agent.t, site=current, action=action, target=audit.SITE.get(target),
                kind=agent.last["kind"], actual=frame.need, prior=known,
                view_site=place, view=view, pair=origin["pair"] if origin else None,
                counter=bool(agent._view.get("started")), gaps=frame.gaps)


def run_example(arm, seed, block):
    """Generate the factual prefix, then the two 32-step service assignments."""
    audit.require(1 <= block <= audit.BLOCKS, "block")
    subject = audit.policy(arm, audit.allocation(seed))
    env = audit.Habitat212(seed, "pristine")
    state = subject, env, audit.Witness()
    base = env.law.copy()
    phases = list(audit.phases(seed, base))
    phase = phases[block-1]
    u, v, w, x = phase.roles
    prefix = []

    with patch.object(audit.Habitat212, "__getattribute__", audit.NoWorld.read), \
            audit.record_calls() as calls:
        audit.NoWorld.test(env)

        def advance(law, n, shock=audit.CLEAR):
            prefix.extend(audit.play(state, law, shock, n, calls)[0])

        advance(base, audit.WARM)
        for earlier in phases[:block-1]:
            advance(base, audit.WAIT, earlier.closed)
            advance(earlier.lead, audit.LEAD, earlier.hidden)
            advance(earlier.pair, audit.OPEN)
            advance(base, audit.AFTER)
        advance(base, audit.WAIT, phase.closed)
        advance(phase.lead, audit.LEAD, phase.hidden)
        opposite = audit.clone(*state)

        def branch(trajectory, law):
            agent, world, watch = trajectory
            world.law = law
            records, trail, matching = [], [], []
            for _ in range(audit.OPEN):
                old = agent.wm.service.get(world.public.site, (None,))[0]
                frame, info = watch.advance(agent, world, audit.CLEAR, calls, True)
                records.append(describe(agent, frame, old))
                trail.append(frame)
                matching.append(info)
            return records, trail, matching

        left, p, xp = branch(state, phase.pair)
        right, c, xc = branch(opposite, phase.cycle)
    sites = audit.episodes(phases[:block], prefix+p, [], [], (),
                           [base[s][0] for s in audit.SITES212])[-1]["evidence"]
    j = audit.distinguish(xp, xc, u, w)
    onset = len(prefix)+1
    summary = dict(seed=seed, block=block, positions=list(phase.roles), sites=sites,
                   open=onset, j=j, destination=p[j].site if j < audit.OPEN else -1,
                   pair=audit.window(p, u), cycle=audit.window(c, u))
    return dict(summary=summary, pair=left, cycle=right), prefix, p, c


def reproduce(root, key):
    stored = json.loads((root/audit.REPORT).read_bytes())
    audit.require(stored["meta"] == audit.metadata(), "unmatched controller or plan")
    item = stored["results"]["twin"]["adaptive221"]["first"][key]
    if item is None:
        return None
    seed, block = item["seed"], item["block"]
    actual, prefix, pair, cycle = run_example("adaptive221", seed, block)
    audit.require(actual["summary"] == item, "different example")
    actual["ledger_checked"] = False
    if (root/audit.DATA).is_file():
        audit.require(audit.digest(root/audit.DATA) == stored["sha256"], "changed actions")
        row = next(r for r in audit.load_rows(root/audit.DATA)
                   if (r["seed"], r["arm"], r["case"]) == (seed, "adaptive221", "pair"))
        k = 48*(block-1)
        audit.require(row["actions"][:len(prefix)+32] == [x.code for x in prefix+pair]
                      and row["branches"][k:k+32] == [x.code for x in cycle],
                      "prefix or matched actions differ")
        actual["ledger_checked"] = True
    return actual


def print_result(out, details):
    if out is None:
        print("没有符合原定双向阈值的此类事件。")
        return
    h = out["summary"]
    u, v, w, x = h["positions"]
    print(f"种子 {h['seed']}，第 {h['block']} 段，第 {h['open']} 步重开。"
          + ("已逐步核对前缀与两路记录。" if out["ledger_checked"] else "已核对留存摘要。"))
    print("U、V、W、X 分别为"+"、".join(map(status, (u,v,w,x)))+"。")
    print(f"重开前已亲见 U 改为 V 的站号 {h['sites'][0]}，W 改为 X 的站号 {h['sites'][1]}。")
    if h["destination"] >= 0:
        print(f"第 {h['open']+h['j']} 步在 {h['destination']} 号站首次能区分两路。"
              "含该步在内，两边决策完全相同。")
    for mode, label in (("pair", "两组分别互换"), ("cycle", "四组循环")):
        print(f"{label}　等候 U {h[mode]['T']} 步，U 平均缺口 {h[mode]['U']:.5f}。")
        if details:
            for r in out[mode]:
                line = f"  {r['when']:4d} 步　{r['site']:2d} 号站　{ACTIONS212[r['action']]}"
                if r["target"] is not None:
                    line += f"　目标 {r['target']}"
                if r["view"] is not None:
                    current, _, _, used, _ = r["view"]
                    line += f"　规划视图 {r['view_site']} 号站 {status(current)}→{status(used)}"
                if r["kind"] in ("trial", "measured"):
                    line += "　履行按键承诺"
                if r["actual"] >= 0:
                    line += f"　收到{status(r['actual'])}"
                if r["counter"]:
                    line += "　发起核验"
                print(line)
    print("单次事例解释可见信息与后果。规划视图不等同于选择原因，核验收益需另行比较。")


def main():
    p = ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--example", choices=("loss", "gain"), default="loss")
    mode.add_argument("--inverse", action="store_true", help="exact identification example")
    p.add_argument("--out", type=Path, default=audit.HERE)
    p.add_argument("--steps", action="store_true", help="print each action and the temporary planning label")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if args.inverse:
        info = mixture()
        if args.json:
            print(audit.jsonline(info))
        else:
            print("两种规则下，指定原 V 站提供 U 的边际概率都是 1/2。"
                  "已见该站提供 U 后，再比较其他站。")
            for i, name in enumerate(("组内均匀拆分", "互换与循环各半")):
                print(f"{name}　另一原 V 站提供 U 的概率 {info['same'][i]}，"
                      f"原 X 站提供 U 的概率 {info['other'][i]}。")
            print(f"若第二站代价相同，整组规则权重为 {info['pivot']} 时，"
                  f"两者同为 {info['at_tie']}。以上为补充推导。")
        return
    out = reproduce(args.out, args.example)
    if args.json:
        print(audit.jsonline(out))
    else:
        print_result(out, args.steps)


if __name__ == "__main__":
    main()

