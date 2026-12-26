'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const {Core, assess, executeSkill} = require('../index.cjs');

const noDrive = {d: 0, a: 1, l: 0, tonic: 0, sensitivity: 0};
const lesson = (job, skill, x, y) => ({type: 'lesson', job, skill, x, y});
const contract = [0, 2, 4, 5].map(x => ({x, y: 2 * (x + 1)}));
const trainC = core => core.schedule(0, lesson('c1', 'C', 1, 4))
  .schedule(1, lesson('c2', 'C', 3, 8));

test('无动力时自动活动可形成协调结构，去掉示例或冻结安装则无执行能力', () => {
  for (const variant of ['learn', 'no-examples', 'freeze']) {
    const c = new Core({needs: [noDrive], install: variant !== 'freeze'});
    if (variant !== 'no-examples') trainC(c);
    assert.equal(assess(c.inspect().skills, contract).matched, 0);
    for (let i = 0; i < 2; i++) {
      const frame = c.step();
      assert.deepEqual(frame.generated, [0]);
      assert.equal(frame.m, 0);
      assert.equal(frame.next.m, 0);
      assert.equal(frame.action, null);
      assert.ok(frame.channels.every(row => row.directed === 0));
    }
    const {skills} = c.inspect();
    if (variant === 'no-examples') assert.deepEqual(skills.lessons, []);
    else assert.deepEqual(skills.lessons[0].candidates, [['A', 'B']]);
    assert.equal(assess(skills, contract).matched, variant === 'learn' ? 4 : 0);
    assert.equal(executeSkill(skills, 'C', 9), variant === 'learn' ? 20 : null);
  }
});

test('低于资源阈值的示例仍在队列中，恢复后只处理一次', () => {
  const c = new Core({needs: [noDrive], body: {initial: .8, regen: .1}});
  c.schedule(0, lesson('waiting', 'C', 3, 8));
  const blocked = c.step();
  const row = blocked.channels.find(channel => channel.kind === 'task');
  assert.equal(row.allocation, .48);
  assert.equal(row.feasible, false);
  assert.deepEqual(blocked.completed, []);
  const pending = c.inspect();
  assert.equal(pending.jobs[0].spec.job, 'waiting');
  assert.equal(pending.jobs[0].left, 1);
  assert.equal(pending.jobs[0].due, 1);
  assert.deepEqual(pending.skills.lessons, []);
  const resumed = Core.resume(JSON.parse(JSON.stringify(c.snapshot())));
  const completed = c.step();
  assert.deepEqual(resumed.step(), completed);
  assert.deepEqual(completed.completed, ['waiting']);
  assert.deepEqual(c.inspect().jobs, []);
  assert.equal(executeSkill(c.inspect().skills, 'C', 4), 10);
  assert.deepEqual(c.step().completed, []);
  assert.equal(c.inspect().skills.lessons[0].cases.length, 1);
});

test('同刻刚完成的安装不改变同刻执行结果，下一批才可调用', () => {
  const c = new Core({needs: [noDrive]});
  const limits = {auto: .35, threshold: .3};
  const task = {type: 'compute', skill: 'C', x: 9, ...limits};
  c.schedule(0, {...lesson('learn', 'C', 3, 8), ...limits})
    .schedule(0, {...task, job: 'too-soon'})
    .schedule(1, {...task, job: 'ready'});
  const first = c.step();
  assert.deepEqual(first.completed, ['learn']);
  assert.deepEqual(first.failed, ['too-soon']);
  assert.deepEqual(first.results, []);
  assert.deepEqual(c.step().results, [{type: 'result', id: 'ready', skill: 'C', x: 9, y: 20}]);
});

test('第二层协调 D=CC 使自动路径可执行，撤销和恢复 C 会联动 D', () => {
  const c = trainC(new Core({needs: [noDrive], edges: [
    {id: 'composed', skill: 'D', input: 5, auto: .4}
  ]}));
  // (-1,2) 同时兼容 AC、CC，第二个示例才区分二者。
  c.schedule(2, lesson('d1', 'D', -1, 2))
    .schedule(3, lesson('d2', 'D', 3, 18))
    .schedule(5, {type: 'forget', skill: 'C'})
    .schedule(6, lesson('restore', 'C', 1, 4));
  for (let t = 0; t < 4; t++) assert.equal(c.step().action, null);
  const d = c.inspect().skills.installed.find(r => r.skill === 'D');
  assert.deepEqual(d.parts, ['C', 'C']);
  for (let t = 4; t <= 5; t++) {
    const frame = c.step();
    assert.equal(frame.m, 0);
    assert.equal(frame.action.at, t);
    assert.equal(frame.action.id, 'composed');
    assert.equal(frame.action.value, 26);
    assert.equal(frame.action.goal, null);
    c.feedback(frame.action.token, 1);
  }
  assert.deepEqual(c.inspect().skills.installed, [d]);
  assert.equal(executeSkill(c.inspect().skills, 'D', 5), null);
  assert.equal(c.step().action, null);
  assert.equal(c.inspect().graph.edges[0].n, 2);
  assert.equal(executeSkill(c.inspect().skills, 'D', 5), 26);
  const reopened = c.step();
  assert.equal(reopened.action.value, 26);
  assert.deepEqual(c.inspect().skills.installed.find(r => r.skill === 'D'), d);
});

test('动力充足也不能提前执行缺少技能的路径，真实反馈只在交付后改变需要', () => {
  const c = trainC(new Core({needs: [{...noDrive, d: 1}],
    edges: [{id: 'supply', skill: 'C', input: 8}]}));
  assert.equal(c.step().action, null);
  const learning = c.step();
  assert.equal(learning.m, 1);
  assert.equal(learning.action, null);
  const act = c.step();
  assert.equal(act.action.goal, 'supply');
  assert.equal(act.action.value, 18);
  assert.equal(act.next.d[0], 1);
  c.feedback(act.action.token, 1);
  const received = c.step();
  assert.equal(received.feedback.length, 1);
  assert.equal(received.next.d[0], .52);
});

function concurrent(reverse, topK = 1) {
  const jobs = [
    {type: 'compute', job: 'left', skill: 'A', x: 4, steps: 2, auto: .3, threshold: .2},
    {type: 'compute', job: 'right', skill: 'B', x: 9, steps: 2, auto: .3, threshold: .2},
    {type: 'compute', job: 'child', skill: 'B', after: 'right'}
  ];
  const c = new Core({needs: [noDrive], mind: {topK}});
  for (const job of reverse ? jobs.reverse() : jobs) c.schedule(0, job);
  c.schedule(1, {type: 'cancel', job: 'left'});
  const frames = Array.from({length: 5}, () => c.step());
  return {frames, state: c.snapshot()};
}

test('同时完成的结果不被同刻取消覆盖，依赖任务等待指定结果进入可察觉内容', () => {
  const forward = concurrent(false);
  assert.deepEqual(forward, concurrent(true));
  const [started, done, readOne, readTwo, child] = forward.frames;
  assert.deepEqual(started.completed, []);
  assert.deepEqual(done.cancelled, []);
  assert.deepEqual(done.results.map(row => [row.id, row.y]), [['left', 5], ['right', 18]]);
  assert.deepEqual(done.visible, []);
  assert.deepEqual(readOne.visible.map(row => row.id), ['left']);
  assert.deepEqual(readTwo.visible.map(row => row.id), ['right']);
  for (const frame of [started, done, readOne, readTwo])
    assert.ok(!frame.channels.some(channel => channel.id === 'child'));
  assert.deepEqual(child.results, [{type: 'result', id: 'child', skill: 'B', x: 18, y: 36}]);
  const closed = concurrent(false, 0);
  assert.deepEqual(closed.frames[1].results, done.results);
  assert.deepEqual(closed.frames[4].results, []);
  assert.equal(closed.state.state.jobs[0].spec.job, 'child');
  assert.equal(closed.state.state.jobs[0].input, null);
});
