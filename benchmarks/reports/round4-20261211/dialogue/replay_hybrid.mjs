// Exact upstream scoring of raw-source-coordinate retrieval, after a dev freeze.
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { cpus, arch, platform } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { strict as assert } from 'node:assert';

const [datasetPath, metricsPath, freezePath, output, mode = 'full', evaluation = 'independent', subset] = process.argv.slice(2);
if (![datasetPath, metricsPath, freezePath, output].every(Boolean) || !['full', 'development'].includes(mode) ||
    !['independent', 'shared-quality'].includes(evaluation)) {
  throw Error('dataset, metrics, freeze, fresh output, full/development, independent/shared-quality, optional conversation numbers required');
}
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const sha = file => digest(readFileSync(file));
assert.equal(sha(datasetPath), '79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4');
assert.equal(sha(metricsPath), 'b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8');
const { aggregateMetrics } = await import(pathToFileURL(resolve(metricsPath)));
const original = JSON.parse(readFileSync(datasetPath, 'utf8'));
assert.equal(original.length, 10);
assert.equal(original.flatMap(c => c.qa).length, 1986);
const indices = subset ? subset.split(',').map(Number) : (mode === 'development' ? [0, 1] : [...original.keys()]);
assert.ok(indices.length > 0 && indices.every(i => Number.isInteger(i) && i >= 0 && i < 10));
assert.equal(new Set(indices).size, indices.length);
if (mode === 'development') assert.ok(indices.every(i => i < 2));
const data = indices.map(i => original[i]);
const sessions = data.map(c => Object.entries(c.conversation)
  .filter(([key, value]) => Array.isArray(value) && !key.endsWith('_date_time'))
  .map(([, turns]) => turns.filter(t => t?.dia_id)));
const payload = data.map((c, ci) => ({
  sessions: sessions[ci].map(ss => ss.map(t => [t.speaker, t.text])),
  queries: c.qa.map(q => q.question),
}));
const categories = ['', 'multi_hop', 'temporal', 'open_domain', 'single_hop', 'adversarial'];
const here = fileURLToPath(new URL('.', import.meta.url));
mkdirSync(output);
const summary = {
  status: mode === 'full' ? 'fresh previously-exposed full regression; not an unseen holdout or accepted rank' : 'fresh development replay',
  mode, evaluation, conversations: indices, submittedQuestions: data.flatMap(c => c.qa).length, k: 10,
  datasetSha256: sha(datasetPath), metricsSha256: sha(metricsPath), freezeSha256: sha(freezePath),
  modelInference: 'local CPU cross-encoder plus optional pinned local semantic candidate model; no reader or judge',
  hardware: { platform: platform(), arch: arch(), cpu: cpus()[0]?.model, node: process.version },
  variants: {},
};
const outputRows = {};
for (const workerVariant of (evaluation === 'shared-quality' ? ['paired'] : ['baseline', 'hybrid'])) {
  const child = spawnSync(process.env.PYTHON ?? 'python3', [join(here, 'search_worker.py'), workerVariant, resolve(freezePath)], {
    input: JSON.stringify(payload), encoding: 'utf8', maxBuffer: 20_000_000,
    stdio: ['pipe', 'pipe', 'inherit'],
    env: { ...process.env, MEMORY_BOOK_TEXT_BACKEND: 'native', PYTHONDONTWRITEBYTECODE: '1' },
  });
  if (child.status !== 0) throw Error(child.error || `retrieval failed: ${workerVariant}`);
  const run = JSON.parse(child.stdout);
  assert.equal(run.results.length, data.length);
 for (const variant of (workerVariant === 'paired' ? ['baseline', 'hybrid'] : [workerVariant])) {
  const unmeasured = workerVariant === 'paired' && variant === 'baseline';
  const rows = data.flatMap((c, ci) => {
    assert.equal(run.results[ci].rows.length, c.qa.length);
    return c.qa.map((q, qi) => {
      const retrieved = run.results[ci].rows[qi];
      const positions = retrieved[unmeasured ? 2 : 0];
      const latencyMs = unmeasured ? null : retrieved[1];
      assert.ok(positions.length <= 10 && (unmeasured || (Number.isFinite(latencyMs) && latencyMs >= 0)));
      const retrievedIds = positions.map(([s, p]) => {
        assert.ok(Number.isInteger(s) && Number.isInteger(p) && s >= 0 && p >= 0);
        assert.ok(sessions[ci][s]?.[p]?.dia_id);
        return sessions[ci][s][p].dia_id;
      });
      assert.equal(new Set(retrievedIds).size, retrievedIds.length);
      return { questionId: `conv${indices[ci]}_q${qi}`, relevantIds: (q.evidence ?? []).filter(e => typeof e === 'string' && e),
        retrievedIds, category: categories[q.category] ?? `cat_${q.category}`, ...(unmeasured ? {} : { latencyMs }) };
    });
  });
  const { perQuestion, ...metrics } = aggregateMetrics(rows);
  assert.equal(metrics.at10.questionCount, rows.filter(row => row.relevantIds.length).length);
  if (indices.length === 10) assert.equal(metrics.at10.questionCount, 1982);
  if (mode === 'development' && indices.length === 2) assert.equal(metrics.at10.questionCount, 302);
  const file = join(output, `${variant}-questions.jsonl`);
  writeFileSync(file, perQuestion.map(row => JSON.stringify(row) + '\n').join(''));
  outputRows[variant] = perQuestion;
  summary.variants[variant] = { ...metrics, latency: unmeasured ? null : metrics.latency,
    latencyStatus: unmeasured ? 'unmeasured: quality-only reconstruction from fresh preserved baseline40 trace' : 'measured end-to-end search calls',
    qualitySource: workerVariant === 'paired' ? 'fresh shared inference; original baseline40 batches kept separate' : 'independent fresh inference',
    questionFileSha256: sha(file),
    orderedRanksSha256: digest(JSON.stringify(perQuestion.map(q => [q.questionId, q.retrievedIds]))),
    seconds: unmeasured ? null : run.seconds, modelsSeconds: unmeasured ? null : run.modelsSeconds,
    indexSeconds: unmeasured ? null : run.results.reduce((sum, result) => sum + result.index_seconds, 0),
    runtime: { python: run.python, sqlite: run.sqlite, memory_book: run.memory_book, ...run.runtime },
    sourceHashes: run.sourceHashes, coreSourceHashes: run.coreSourceHashes,
    development01: aggregateMetrics(rows.filter(row => /^conv[01]_/.test(row.questionId))).at10,
    exposedRegression29: aggregateMetrics(rows.filter(row => /^conv[2-9]_/.test(row.questionId))).at10 };
  writeFileSync(join(output, 'measurement.json'), JSON.stringify(summary, null, 2) + '\n');
  console.log(JSON.stringify({ variant, at10: metrics.at10, latency: unmeasured ? null : metrics.latency,
    multiHop: metrics.perCategory.multi_hop, seconds: run.seconds }));
 }
}
let hitImproved = 0, hitLost = 0, allImproved = 0, allLost = 0;
for (const [i, after] of outputRows.hybrid.entries()) {
  const before = outputRows.baseline[i];
  assert.equal(before.questionId, after.questionId);
  if (!after.relevantIds.length) continue;
  const count = new Set(after.relevantIds).size;
  if (!before.relevantRetrievedAt10 && after.relevantRetrievedAt10) hitImproved++;
  if (before.relevantRetrievedAt10 && !after.relevantRetrievedAt10) hitLost++;
  if (before.relevantRetrievedAt10 < count && after.relevantRetrievedAt10 === count) allImproved++;
  if (before.relevantRetrievedAt10 === count && after.relevantRetrievedAt10 < count) allLost++;
}
summary.paired = { hitImproved, hitLost, allImproved, allLost };
summary.complete = true;
summary.fullCorpusComplete = indices.length === 10;
writeFileSync(join(output, 'measurement.json'), JSON.stringify(summary, null, 2) + '\n');
