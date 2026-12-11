// Validate complete source-coordinate coverage and rescore all raw shard rows.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { strict as assert } from 'node:assert';

const [datasetPath, metricsPath, freezePath, output, ...directories] = process.argv.slice(2);
if (!output || !directories.length) throw Error('dataset, metrics, freeze, fresh output, and shard directories required');
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');
assert.equal(sha(datasetPath), '79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4');
assert.equal(sha(metricsPath), 'b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8');
const { aggregateMetrics } = await import(pathToFileURL(resolve(metricsPath)));
const data = JSON.parse(readFileSync(datasetPath, 'utf8'));
const categories = ['', 'multi_hop', 'temporal', 'open_domain', 'single_hop', 'adversarial'];
const expected = new Map();
const valid = data.map(c => new Set(Object.entries(c.conversation)
  .filter(([key, value]) => Array.isArray(value) && !key.endsWith('_date_time'))
  .flatMap(([, turns]) => turns.filter(t => t?.dia_id).map(t => t.dia_id))));
data.forEach((c, ci) => c.qa.forEach((q, qi) => expected.set(`conv${ci}_q${qi}`, {
  conversation: ci, evidence: (q.evidence ?? []).filter(e => typeof e === 'string' && e),
  category: categories[q.category] ?? `cat_${q.category}`,
})));
assert.equal(expected.size, 1986);
const rows = { baseline: [], hybrid: [] };
const seenConversations = new Set();
const shards = [];
for (const directory of directories) {
  const summary = JSON.parse(readFileSync(join(directory, 'measurement.json'), 'utf8'));
  assert.equal(summary.mode, 'full');
  assert.equal(summary.complete, true);
  assert.equal(summary.freezeSha256, sha(freezePath));
  assert.equal(summary.datasetSha256, sha(datasetPath));
  assert.equal(summary.metricsSha256, sha(metricsPath));
  assert.equal(summary.evaluation, 'shared-quality');
  for (const ci of summary.conversations) {
    assert.ok(Number.isInteger(ci) && ci >= 0 && ci < 10 && !seenConversations.has(ci));
    seenConversations.add(ci);
  }
  for (const variant of ['baseline', 'hybrid']) {
    const filename = join(directory, `${variant}-questions.jsonl`);
    assert.equal(sha(filename), summary.variants[variant].questionFileSha256);
    const shardRows = readFileSync(filename, 'utf8').trim().split('\n').map(line => JSON.parse(line));
    assert.equal(shardRows.length, summary.submittedQuestions);
    for (const row of shardRows) {
      const reference = expected.get(row.questionId);
      assert.ok(reference && summary.conversations.includes(reference.conversation));
      assert.deepEqual(row.relevantIds, reference.evidence);
      assert.equal(row.category, reference.category);
      assert.ok(row.retrievedIds.length <= 10);
      assert.equal(new Set(row.retrievedIds).size, row.retrievedIds.length);
      assert.ok(row.retrievedIds.every(id => valid[reference.conversation].has(id)));
      if (variant === 'baseline') assert.ok(!('latencyMs' in row));
      else assert.ok(Number.isFinite(row.latencyMs) && row.latencyMs >= 0);
    }
    rows[variant].push(...shardRows);
  }
  shards.push(summary);
}
assert.equal(seenConversations.size, 10);
mkdirSync(output);
const report = {
  status: 'complete fresh previously-exposed regression; not a hidden holdout or accepted leaderboard rank',
  evaluation: 'shared-quality', submittedQuestions: 1986, k: 10,
  datasetSha256: sha(datasetPath), metricsSha256: sha(metricsPath), freezeSha256: sha(freezePath),
  sourceMembershipVerified: true, allQuestionIdsAndEvidenceVerified: true,
  shardMeasurements: shards, variants: {},
};
const order = new Map([...expected.keys()].map((key, i) => [key, i]));
for (const variant of ['baseline', 'hybrid']) {
  assert.equal(rows[variant].length, 1986);
  assert.equal(new Set(rows[variant].map(r => r.questionId)).size, 1986);
  rows[variant].sort((a, b) => order.get(a.questionId) - order.get(b.questionId));
  const { perQuestion, ...metrics } = aggregateMetrics(rows[variant]);
  assert.equal(metrics.at10.questionCount, 1982);
  const filename = join(output, `${variant}-questions.jsonl`);
  writeFileSync(filename, perQuestion.map(row => JSON.stringify(row) + '\n').join(''));
  report.variants[variant] = { ...metrics,
    latency: variant === 'baseline' ? null : metrics.latency,
    latencyStatus: variant === 'baseline' ? 'unmeasured in shared-quality mode' : 'measured search calls; see shard hardware and execution context',
    questionFileSha256: sha(filename),
    development01: aggregateMetrics(rows[variant].filter(r => /^conv[01]_/.test(r.questionId))).at10,
    exposedRegression29: aggregateMetrics(rows[variant].filter(r => /^conv[2-9]_/.test(r.questionId))).at10,
  };
}
const paired = { hitImproved: 0, hitLost: 0, allImproved: 0, allLost: 0, recallImproved: 0, recallLost: 0 };
for (let i = 0; i < rows.hybrid.length; i++) {
  const a = rows.baseline[i], b = rows.hybrid[i];
  assert.equal(a.questionId, b.questionId);
  if (!b.relevantIds.length) continue;
  const gold = new Set(b.relevantIds);
  const before = a.retrievedIds.filter(id => gold.has(id)).length;
  const after = b.retrievedIds.filter(id => gold.has(id)).length;
  if (!before && after) paired.hitImproved++;
  if (before && !after) paired.hitLost++;
  if (before < gold.size && after === gold.size) paired.allImproved++;
  if (before === gold.size && after < gold.size) paired.allLost++;
  if (after > before) paired.recallImproved++;
  if (after < before) paired.recallLost++;
}
report.paired = paired;
report.complete = true;
writeFileSync(join(output, 'measurement.json'), JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify({ baseline: report.variants.baseline.at10, hybrid: report.variants.hybrid.at10, paired }, null, 2));
