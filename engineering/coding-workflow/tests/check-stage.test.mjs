import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { checkStage, snapshot } from '../scripts/check-stage.mjs';

function sample(action, current = 'now') {
  const tests = { required: 2, passed: 2, failed: 0, errors: 0, skipped: 0, evidence: 'test-log', suite: 'A,B' };
  return {
    action, task: 'issue-X', request: 'message-1', processed: [], plan: 'plan-1',
    authorization: 'owner-1', pendingDecision: false, scope: 'existing', highRisk: false,
    result: { kind: 'final', action, task: 'issue-X', request: 'message-1', snapshot: current, evidence: 'reply' },
    baseline: { ...tests, snapshot: ['edit', 'repair'].includes(action) ? current : 'before' },
    validation: {
      snapshot: current, checks: 'pass', checksBy: 'Plan&Coding', evidence: 'static-log',
      testRequest: 'test-1',
      testReport: {
        kind: 'final', role: 'TestCaser', task: 'issue-X', request: 'test-1',
        snapshot: current, verdict: 'pass', evidence: 'functional-report',
      },
      regression: { ...tests }, behavior: { ...tests, suite: 'C,D' },
    },
    review: {
      independent: true, evidence: 'review-1', snapshot: current, verdict: 'pass', open: 0,
      intent: 'pass', consistency: 'pass', regression: 'pass', standards: 'pass',
    },
    report: { snapshot: current, evidence: 'summary' },
    acceptance: { snapshot: current, evidence: 'owner-2' },
  };
}

for (const action of ['edit', 'review', 'report', 'accept']) {
  test(action + '：完整且对应当前快照的证据可放行', () => {
    assert.deepEqual(checkStage(sample(action), 'now'), { allowed: true, action, issues: [] });
  });
}

test('实现或修复后可交 TestCaser，改前基线保留原快照，尚无需改后报告', () => {
  const data = sample('test');
  data.result.role = 'Plan&Coding';
  delete data.validation;
  assert.deepEqual(checkStage(data, 'now'), { allowed: true, action: 'test', issues: [] });
  for (const update of [{ role: 'TestCaser' }, { snapshot: 'old' }, { kind: 'accepted' }]) {
    const result = { ...data.result, ...update };
    assert.equal(checkStage({ ...data, result }, 'now').allowed, false);
  }
  delete data.baseline;
  assert.equal(checkStage(data, 'now').allowed, false);
  data.scope = 'new';
  data.exemption = '独立新增';
  assert.equal(checkStage(data, 'now').allowed, true);
  data.scope = 'docs';
  assert.equal(checkStage(data, 'now').allowed, false);
});

for (const action of ['review', 'report', 'accept']) {
  test(action + '：有实施方自测计数也不能省略 TestCaser 正式报告', () => {
    const data = sample(action);
    delete data.validation.testReport;
    const result = checkStage(data, 'now');
    assert.equal(result.allowed, false);
    assert.match(result.issues.join(','), /TestCaser/);
  });
}

for (const [why, update] of [
  ['仅受理', { kind: 'accepted' }],
  ['实施方自报', { role: 'Plan&Coding' }],
  ['其他任务', { task: 'issue-Y' }],
  ['上轮委托', { request: 'test-0' }],
  ['修复前快照', { snapshot: 'before-repair' }],
  ['报告原件缺失', { evidence: ' ' }],
  ['必要集成受阻', { verdict: 'blocked' }],
  ['功能断言失败', { verdict: 'fail' }],
]) {
  test('送审拒绝无效的 TestCaser 回执：' + why, () => {
    const data = sample('review');
    Object.assign(data.validation.testReport, update);
    const result = checkStage(data, 'now');
    assert.equal(result.allowed, false);
    assert.match(result.issues.join(','), /TestCaser/);
  });
}

test('功能测试委托需单独登记，TestCaser 不能出具工程检查结论', () => {
  const data = sample('review');
  data.validation.testRequest = data.validation.testReport.request = '';
  assert.equal(checkStage(data, 'now').allowed, false);
  data.validation.testRequest = data.validation.testReport.request = data.request;
  assert.equal(checkStage(data, 'now').allowed, false);
  data.validation.testRequest = data.validation.testReport.request = 'test-2';
  data.validation.checksBy = 'TestCaser';
  assert.equal(checkStage(data, 'now').allowed, false);
});

for (const [why, change, reason] of [
  ['受理回执', x => x.result.kind = 'accepted', /正式结果/],
  ['跨需求', x => x.result.task = 'other', /任务不匹配/],
  ['过期回信', x => x.result.request = 'old', /本次请求/],
  ['动作错位', x => x.result.action = 'review', /本次请求/],
  ['重复消息', x => x.processed.push(x.request), /已处理/],
  ['未决问题', x => x.pendingDecision = true, /未决/],
  ['未授予实施权限', x => delete x.authorization, /授权/],
  ['缺少实施计划', x => x.plan = ' ', /方案/],
  ['旧快照', x => x.result.snapshot = 'old', /结果快照/],
  ['漏测', x => x.baseline.passed = 1, /基线/],
  ['零测试', x => x.baseline.required = x.baseline.passed = 0, /基线/],
  ['跳过', x => x.baseline.skipped = 1, /基线/],
  ['基线错误', x => x.baseline.errors = 1, /基线/],
  ['回归失败', x => x.validation.regression.failed = 1, /回归/],
  ['换用例凑数', x => x.validation.regression.suite = 'A,C', /回归/],
  ['行为未验', x => delete x.validation.behavior, /行为/],
  ['工程检查受阻', x => x.validation.checks = 'blocked', /工程检查/],
  ['旧验证', x => x.validation.snapshot = 'old', /工程检查/],
  ['仅自审', x => x.review.independent = false, /独立审查/],
  ['旧审查', x => x.review.snapshot = 'old', /独立审查/],
  ['未解决问题', x => x.review.open = 1, /阻断项/],
  ['待补证', x => x.review.verdict = 'unknown', /阻断项/],
  ['仅完成部分审查', x => delete x.review.consistency, /consistency/],
  ['不适用缺少理由', x => x.review.standards = { status: 'na' }, /standards/],
  ['高风险未人审', x => x.highRisk = true, /高风险/],
  ['过期变更报告', x => x.report.snapshot = 'old', /变更报告/],
  ['缺少验收', x => delete x.acceptance, /验收/],
]) {
  test('验收阻断：' + why, () => {
    const data = sample('accept');
    change(data);
    const result = checkStage(data, 'now');
    assert.equal(result.allowed, false);
    assert.match(result.issues.join(','), reason);
  });
}

test('改前代码变化时，即使基线跑过也要重新核实', () => {
  const data = sample('edit');
  data.baseline.snapshot = 'old';
  assert.equal(checkStage(data, 'now').allowed, false);
});

test('高风险只接受对应快照的人工审阅，确不适用的审查项需附依据', () => {
  const data = sample('report');
  data.highRisk = true;
  data.review.regression = { status: 'na', reason: '仅文案错字' };
  data.humanReview = { snapshot: 'old', evidence: 'owner-review' };
  assert.equal(checkStage(data, 'now').allowed, false);
  data.humanReview.snapshot = 'now';
  assert.equal(checkStage(data, 'now').allowed, true);
});

test('修复需有问题报告、修复授权和剩余预算，停滞后不能自动继续', () => {
  const data = sample('repair');
  data.review.verdict = 'changes';
  Object.assign(data, { rounds: 1, stalled: false, repairPlan: 'root-cause' });
  assert.equal(checkStage(data, 'now').allowed, false);
  data.repairAuthorization = 'owner-fix';
  assert.equal(checkStage(data, 'now').allowed, true);
  for (const update of [{ rounds: 2 }, { stalled: true }, { highRisk: true }, { review: undefined }]) {
    assert.equal(checkStage({ ...data, ...update }, 'now').allowed, false);
  }
});

test('自审或旧快照的发现不能作为独立审查后的自动修复依据', () => {
  const data = sample('repair');
  data.review.verdict = 'changes';
  Object.assign(data, { rounds: 0, stalled: false, repairPlan: 'root-cause', repairAuthorization: 'owner-fix' });
  for (const update of [{ independent: false }, { snapshot: 'old' }]) {
    const result = checkStage({ ...data, review: { ...data.review, ...update } }, 'now');
    assert.equal(result.allowed, false);
    assert.match(result.issues.join(','), /问题报告/);
  }
  data.highRisk = true;
  data.repairDecision = { snapshot: 'old', evidence: 'owner-review' };
  assert.equal(checkStage(data, 'now').allowed, false);
  data.repairDecision.snapshot = 'now';
  assert.equal(checkStage(data, 'now').allowed, true);
});

test('进入复审时不得用新的测试组替换改前保护组', () => {
  const data = sample('review');
  data.validation.regression.suite = 'A,C';
  assert.equal(checkStage(data, 'now').allowed, false);
  data.validation.regression.suite = 'A,B';
  assert.equal(checkStage(data, 'now').allowed, true);
});

test('纯文档提供豁免依据和文档检查后，无需功能测试报告', () => {
  const data = sample('review');
  delete data.baseline;
  data.validation = { snapshot: 'now', checks: 'pass', evidence: 'link-check' };
  data.scope = 'docs';
  assert.equal(checkStage(data, 'now').allowed, false);
  data.exemption = '仅说明文字';
  assert.equal(checkStage(data, 'now').allowed, true);
  delete data.validation.evidence;
  assert.equal(checkStage(data, 'now').allowed, false);
});

test('独立新增可免改前基线及回归，仍须 TestCaser 报告和新行为实测', () => {
  const data = sample('review');
  data.scope = 'new';
  data.exemption = '独立新增';
  delete data.baseline;
  delete data.validation.regression;
  assert.equal(checkStage(data, 'now').allowed, true);
  for (const missing of ['testReport', 'behavior']) {
    const validation = { ...data.validation };
    delete validation[missing];
    assert.equal(checkStage({ ...data, validation }, 'now').allowed, false);
  }
});

test('真实 Git 与 CLI：同一 HEAD 的未跟踪、暂存、未暂存变化均使旧证据失效', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'coding-workflow-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const git = (...args) => execFileSync('git', args, { cwd });
  git('init', '-q');
  git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgSign=false',
    '-c', 'core.hooksPath=disabled', 'commit', '--allow-empty', '-qm', 'base');
  const file = join(cwd, '变更 示例.txt');
  const cli = fileURLToPath(new URL('../scripts/check-stage.mjs', import.meta.url));
  const run = input => spawnSync(process.execPath, [cli, '-'], { input, encoding: 'utf8', cwd });
  const before = snapshot(cwd);
  const input = JSON.stringify(sample('report', before.snapshot));
  assert.equal(run(input).status, 0);
  writeFileSync(file, 'one');
  const untracked = snapshot(cwd);
  assert.notEqual(before.snapshot, untracked.snapshot);
  assert.equal(run(input).status, 1);
  git('add', '--', file);
  const staged = snapshot(cwd);
  assert.notEqual(staged.snapshot, untracked.snapshot);
  writeFileSync(file, 'two');
  const dirty = snapshot(cwd);
  assert.notEqual(dirty.snapshot, staged.snapshot);
  writeFileSync(file, 'three');
  assert.notEqual(dirty.snapshot, snapshot(cwd).snapshot);
  assert.equal(before.head, dirty.head);
  assert.equal(run('{').status, 2);
});
