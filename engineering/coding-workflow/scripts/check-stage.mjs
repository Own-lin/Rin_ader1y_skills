import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { lstatSync, readFileSync, readlinkSync, realpathSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// 绑定工作树、提交、分支、索引及未提交内容。同一 HEAD 上的不同工作区不能混用。
export function snapshot(cwd = process.cwd()) {
  const git = (...args) => execFileSync('git', ['--no-optional-locks', ...args], {
    cwd, maxBuffer: 64 * 1024 * 1024, encoding: 'utf8',
  });
  const root = realpathSync(git('rev-parse', '--show-toplevel').trim());
  if (realpathSync(cwd) !== root) throw new Error('请在目标工作树根目录运行');
  const head = git('rev-parse', '--verify', 'HEAD').trim();
  const branch = git('branch', '--show-current').trim();
  const hash = createHash('sha256').update(JSON.stringify([root, branch, head]));
  hash.update(git('ls-files', '--stage', '-z'));
  const files = git('status', '--porcelain=v1', '-z', '--no-renames', '--untracked-files=all')
    .split('\0').filter(Boolean);
  for (const entry of files) {
    const path = join(root, entry.slice(3));
    const stat = lstatSync(path, { throwIfNoEntry: false });
    if (!stat && !entry.slice(0, 2).includes('D')) throw new Error('文件消失，请重新核对快照');
    if (stat && !stat.isFile() && !stat.isSymbolicLink()) throw new Error('含特殊路径，需人工核对');
    const content = !stat ? null : createHash('sha256')
      .update(stat.isSymbolicLink() ? readlinkSync(path) : readFileSync(path)).digest('hex');
    hash.update(JSON.stringify([entry, stat?.mode, content]));
  }
  return { root, branch, head, snapshot: hash.digest('hex'), files };
}

const text = value => typeof value === 'string' && value.trim().length > 0;

function passed(run) {
  return text(run?.evidence) && Number.isSafeInteger(run.required) && run.required > 0 &&
    run.passed === run.required && run.failed === 0 && run.skipped === 0 && run.errors === 0;
}

// 只核对已核实的证据摘要。用户身份、授权范围、断言覆盖和审查结论仍需调度方对照原件。
export function checkStage(input, current) {
  const issues = [];
  const ensure = (ok, reason) => { if (!ok) issues.push(reason); };
  const { action, task, request, result, processed, scope, baseline, validation, review } = input;
  ensure(['edit', 'test', 'review', 'repair', 'report', 'accept'].includes(action), '未知动作');
  ensure(text(task) && task === result?.task, '任务不匹配');
  ensure(text(request) && request === result?.request && action === result?.action, '非本次请求');
  ensure(Array.isArray(processed) && !processed.includes(request), '已处理或缺少处理记录');
  ensure(result?.kind === 'final' && text(result?.evidence), '缺少正式结果');
  ensure(text(current) && result?.snapshot === current, '结果快照失效');
  ensure(text(input.plan) && text(input.authorization), '缺少方案或用户实施授权依据');
  ensure(input.pendingDecision === false, '尚有未决事项');
  ensure(['existing', 'new', 'docs'].includes(scope), '缺少变更类型');
  if (scope === 'existing') {
    ensure(passed(baseline) && text(baseline.snapshot) && text(baseline.suite), '既有行为基线未全部通过');
    if (action === 'edit' || action === 'repair') {
      ensure(baseline?.snapshot === current, '基线与改前快照不一致');
    }
  } else {
    ensure(text(input.exemption), '缺少无需改前回归的依据');
  }

  if (action === 'test') {
    ensure(scope !== 'docs', '纯文档无需委托功能测试');
    ensure(result?.role === 'Plan&Coding', '交给 TestCaser 前需实施方的正式交付');
  }
  if (action === 'repair') {
    ensure(review?.independent === true && review.snapshot === current &&
      text(review.evidence) && review.verdict === 'changes', '缺少当前快照的独立审查问题报告');
    ensure(text(input.repairPlan) && text(input.repairAuthorization), '缺少修复方案或授权');
    ensure(Number.isSafeInteger(input.rounds) && input.rounds >= 0 && input.rounds < 2, '需人工接手修复');
    ensure(input.highRisk === false || (input.highRisk === true && input.repairDecision?.snapshot === current &&
      text(input.repairDecision.evidence)), '高风险修复需人工决定');
    ensure(input.stalled === false, '无进展或未核对修复进展');
  }
  if (['review', 'report', 'accept'].includes(action)) {
    ensure(validation?.snapshot === current && text(validation?.evidence) && validation?.checks === 'pass',
      '缺少当前快照的工程检查');
    if (scope === 'existing') {
      ensure(passed(validation?.regression) && validation.regression.required === baseline?.required &&
        validation.regression.suite === baseline?.suite && text(baseline?.suite), '回归未覆盖原基线');
    }
    if (scope !== 'docs') {
      const { checksBy, testRequest, testReport } = validation ?? {};
      ensure(checksBy === 'Plan&Coding', '工程检查应由 Plan&Coding 提供');
      ensure(text(testRequest) && testRequest !== request && testReport?.request === testRequest &&
        testReport.task === task, 'TestCaser 报告与任务或测试委托不匹配');
      ensure(testReport?.role === 'TestCaser' && testReport.kind === 'final' &&
        text(testReport.evidence), '缺少 TestCaser 正式报告');
      ensure(testReport?.snapshot === current && testReport?.verdict === 'pass',
        'TestCaser 未在当前快照验证通过');
      ensure(passed(validation?.behavior), '新增或改变的行为未验过');
    }
  }
  if (action === 'report' || action === 'accept') {
    ensure(review?.snapshot === current && review?.independent === true && text(review?.evidence),
      '缺少当前快照的独立审查');
    ensure(review?.verdict === 'pass' && review?.open === 0, '存在审查阻断项或待补证');
    for (const key of ['intent', 'consistency', 'regression', 'standards']) {
      const finding = review?.[key];
      ensure(finding === 'pass' || (finding?.status === 'na' && text(finding.reason)),
        '未完成审查项 ' + key);
    }
    ensure(input.highRisk === false || (input.highRisk === true &&
      input.humanReview?.snapshot === current && text(input.humanReview.evidence)), '高风险需当前快照的人工审查');
  }
  if (action === 'accept') {
    ensure(input.report?.snapshot === current && text(input.report.evidence), '缺少最终变更报告');
    ensure(input.acceptance?.snapshot === current && text(input.acceptance.evidence), '缺少本次验收依据');
  }
  return { allowed: issues.length === 0, action, issues };
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    if (process.argv.length !== 3) throw new Error('用法：check-stage.mjs --snapshot | <文件.json> | -');
    const arg = process.argv[2];
    const current = snapshot();
    if (arg === '--snapshot') {
      console.log(JSON.stringify(current));
    } else {
      const data = JSON.parse(readFileSync(arg === '-' ? 0 : arg, 'utf8').replace(/^\uFEFF/, ''));
      const result = checkStage(data, current.snapshot);
      console.log(JSON.stringify(result));
      if (!result.allowed) process.exitCode = 1;
    }
  } catch (error) {
    console.error(JSON.stringify({ allowed: false, error: error.message }));
    process.exitCode = 2;
  }
}
