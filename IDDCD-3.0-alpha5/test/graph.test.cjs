'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {createGraph, updateGraph, advise, validateGraph} = require('../src/graph.cjs');
const edge = (id, from = 'S', to = 'S', need = 0) => ({id, from, to, need});
const two = () => createGraph([edge('A'), edge('B')]);
const mail = (id, y, at) => ({id,y,at});
const ctx = (policy = 'joint', horizon = 8, retry = 'none') =>
  ({position: 'S', t: 24, d: [1], a: [1], options: {policy, horizon, retry}});
const near = (a,b) => assert.ok(Math.abs(a-b) < 1e-12, String(a) + ' vs ' + String(b));

test('graph | topology projection, duplicate and malformed snapshot validation', () => {
  const graph = createGraph([{...edge('路径'), hiddenProbability: 0.98, w: 1}]);
  assert.ok(validateGraph(graph, 1));
  assert.equal(graph.edges[0].w, 0.5);
  assert.equal(Object.hasOwn(graph.edges[0], 'hiddenProbability'), false);
  assert.throws(() => createGraph([edge('A'), edge('A')]), /duplicate/);
  assert.throws(() => validateGraph(graph, 0), /need/);
  for (const bad of [{n: -1}, {w: NaN}, {s: 3}, {last: 2}, {advantage: Infinity},
    {shadowAt: 6}, {id: ''}, {secret: 1}]) {
    assert.throws(() => validateGraph({...graph,edges:[{...graph.edges[0], ...bad}]}, 1));
  }
  assert.throws(() => updateGraph(graph, [mail('路径', 1, 3)], 2));
  assert.throws(() => updateGraph(graph, [mail('X', 0, 1)], 2));
  assert.throws(() => updateGraph(graph, [mail('路径', null, 1)], 2));
});

test('graph | UDM §10 matches single feedback, missing data and seven-failure bound', () => {
  const original = two();
  const first = updateGraph(original, [mail('A',0,0)], 1);
  assert.deepEqual(original, two());
  assert.equal(first.edges[0].w, 0.375);
  near(first.edges[0].eta, 0.265);
  assert.deepEqual(first.edges[1], original.edges[1]);
  assert.deepEqual(updateGraph(first, [], 2), first);
  assert.equal(first.version, 1);
  let g = first;
  for (let i = 1; i <= 6; i++) g = updateGraph(g, [mail('A',0,i)], i+1);
  assert.equal(g.edges[0].n, 7);
  near(g.edges[0].w, 0.06007609651448056);
  const score = c => advise(g, c)[0].weight;
  const base = score(ctx('learn'));
  assert.ok(base < 0.2);
  near(score(ctx('learn', 1, 'constant')), base + 0.15);
  near(score({...ctx('learn', 1, 'timed'), t: 13}), base + 0.075);
  near(score(ctx('learn', 1, 'timed')), base + 0.15);
  assert.equal(advise(g, ctx('learn', 1, 'timed'))[1].weight, 0.85);
});

test('graph | a whole delivery batch is simultaneous, atomic and reorder invariant', () => {
  const g = two();
  const items = [mail('A',1,1), mail('B',1,3), mail('A',0,0), mail('A',1,2)];
  for (const learning of ['fixed','frozen','adaptive','meta']) {
    const got = updateGraph(g, items, 5, {learning});
    assert.deepEqual(got, updateGraph(g, [...items].reverse(), 5, {learning}));
    assert.ok(validateGraph(got, 1));
    const a = got.edges[0];
    assert.deepEqual([a.n, a.s, a.last, got.version], [3, 2, 5, 1]);
    near(a.w, learning === 'frozen' ? 0.5 : 0.5 + 0.25 * (2/3 - 0.5));
    assert.equal(a.eta, learning === 'adaptive' ? 0.265 : 0.25);
  }
  assert.deepEqual(g, two());
});

test('graph | meta compares only future, same-edge outcomes; adaptation lags the update', () => {
  const step = (g, rows, t) => updateGraph(g, rows, t, {learning:'meta'});
  const g = step(two(), [mail('A',1,0)], 2);
  const before = g.edges[0];
  assert.deepEqual([before.w,before.eta,before.fast,before.slow], [0.625,0.25,0.7,0.55]);
  const stale = step(g, [mail('A',1,2),mail('B',0,3)], 4);
  const s = stale.edges[0];
  assert.deepEqual([s.eta, s.shadowAt, s.advantage], [0.25, 2, 0]);
  const after = step(stale, [mail('A',1,5)], 6).edges[0];
  near(after.w, s.w + 0.25 * (1-s.w));
  near(after.advantage, (1-0.55)**2 - (1-0.7)**2);
  assert.ok(after.eta > 0.25 && after.eta < 0.4);
  assert.ok(step(stale, [mail('A',0,5)], 6).edges[0].eta < 0.25);
  assert.deepEqual(step(g, [mail('B',1,6)], 7).edges[0], before);
});

test('graph | learned terminal weights steer upstream choice only in joint planning', () => {
  const edges = [edge('left','S','L',null), edge('right','S','R',null),
    edge('a','L','S'), edge('b','R','S')];
  const g = createGraph(edges);
  const learns = g => updateGraph(g, [mail('a',0,3), mail('b',1,4)], 6);
  const g2 = learns(g);
  const plan = ctx('plan', 2);
  const joint = ctx('joint', 2);
  assert.deepEqual(advise(g, plan), advise(g2, plan));
  assert.deepEqual(advise(g, ctx('learn')), advise(g2, ctx('learn')));
  const p = advise(g2, joint);
  assert.deepEqual(p, advise(learns(createGraph(edges.reverse())), joint));
  assert.deepEqual(p.map(v=>v.goal), ['a','b']);
  assert.deepEqual(p.map(v=>v.plan), [0.85,0.85]);
  assert.ok(p[0].weight < p[1].weight);
  assert.ok(advise(g2, ctx('joint',1)).every(x=>x.weight === 0 && x.goal === null));
  assert.equal(advise(g, {...joint, d:[0]})[0].plan, 0.25*0.85);
});

test('graph | cycles, unreachable goals, ties and hard horizon respect shortest terminal distance', () => {
  const g = createGraph([edge('start','S','I',null),edge('walk','I','J',null),
    edge('back','J','I',null),edge('e2','J','S'),edge('e1','J','S'),
    edge('lost','S','K',null),edge('spin','K','K',null)]);
  const p = advise(g,ctx('plan', 64));
  assert.deepEqual(p[0], {id:'lost',weight:0,plan:0,goal:null,steps:null});
  assert.equal(p[1].goal, 'e1');
  assert.equal(p[1].steps, 3);
  near(p[1].weight, 0.85**2);
  assert.deepEqual(advise(g,ctx('plan', 3)), p);
  assert.ok(advise(g,ctx('joint', 2)).every(x=>x.steps === null));
  assert.deepEqual(advise(g,{...ctx(), position:'unknown'}), []);
});

test('graph | zero edges, variable needs, horizon bounds and delayed delivery', () => {
  const empty = createGraph([]);
  assert.ok(validateGraph(empty, 1));
  assert.deepEqual(advise(empty, ctx()), []);
  assert.throws(() => advise(empty, ctx('plan', 65)));
  assert.throws(() => advise(empty, ctx('plan', 0)));
  const g = createGraph([edge('late','S','S',4)]);
  assert.ok(validateGraph(g,5));
  const seen = updateGraph(g, [mail('late',1,5)],6);
  const after = updateGraph(seen, [mail('late',0,2)],7);
  assert.deepEqual([after.edges[0].n,after.edges[0].s,after.edges[0].last],[2,1,7]);
  const obs = {...ctx(),d:[0,0,0,0,1],a:[0,0,0,0,1]};
  assert.equal(advise(after,obs)[0].plan, 1);
});

test('graph | compare 10,800 joint weights with exhaustive bounded paths', () => {
  let seed = 714;
  const sample = n => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return Math.floor(seed / 2**32 * n);
  };
  const nodes = ['A','B','C','D','E'];
  const d = [0.9,0.5,0.2], a = [1,0.2,1];
  let comparisons = 0;
  for (let trial = 0; trial < 200; trial++) {
    const edges = Array.from({length:9}, (_,i) =>
      edge('act'+i, nodes[sample(5)], nodes[sample(5)], sample(3) === 0 ? sample(3) : null));
    const rows = edges.filter(e=>e.need !== null).map(e=>mail(e.id,sample(2),0));
    const g = updateGraph(createGraph(edges), rows, 1);
    function brute(e, k) {
      if (e.need !== null) return (0.25 + 0.75 * d[e.need] * a[e.need]) * (e.w + 0.35/Math.sqrt(1+e.n));
      if (k === 1) return 0;
      const tails = g.edges.filter(f=>f.from === e.to).map(f=>brute(f,k-1));
      return 0.85 * Math.max(0, ...tails);
    }
    for (const position of nodes) for (let horizon = 1; horizon <= 6; horizon++) {
      const p = advise(g, {position,t:2,d,a,options:{policy:'joint',horizon}});
      for (const item of p) {
        near(item.weight, brute(g.edges.find(e=>e.id === item.id), horizon));
        comparisons++;
      }
    }
  }
  assert.equal(comparisons, 10800);
});
