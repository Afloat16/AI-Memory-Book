// Scoring is delegated unchanged to the hash-pinned upstream module.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { strict as assert } from 'node:assert';

const [datasetPath, metricPath, output] = process.argv.slice(2);
if (!datasetPath || !metricPath || !output) throw new Error('dataset, metric source and output directory required');
const sha = file => createHash('sha256').update(readFileSync(file)).digest('hex');
assert.equal(sha(datasetPath), '79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4');
assert.equal(sha(metricPath), 'b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8');
const { aggregateMetrics } = await import(pathToFileURL(resolve(metricPath)));
const data = JSON.parse(readFileSync(datasetPath, 'utf8')).slice(0, 2);
const sessions = data.map(c => Object.entries(c.conversation)
  .filter(([k, v]) => Array.isArray(v) && !k.endsWith('_date_time'))
  .map(([, v]) => v.filter(x => x?.dia_id)));
const categories = ['', 'multi_hop', 'temporal', 'open_domain', 'single_hop', 'adversarial'];
const results = [];
for (const trial of JSON.parse(readFileSync(join(output, 'ranks.json'), 'utf8'))) {
  assert.equal(trial.results.length, 2);
  const rows = data.flatMap((conversation, ci) => {
    assert.equal(trial.results[ci].length, conversation.qa.length);
    return conversation.qa.map((q, qi) => {
      const coordinates = trial.results[ci][qi];
      assert.ok(coordinates.length <= 10);
      const ids = coordinates.map(([s, p]) => {
        assert.ok(Number.isInteger(s) && Number.isInteger(p) && s >= 0 && p >= 0);
        return sessions[ci][s][p].dia_id;
      });
      assert.equal(new Set(ids).size, ids.length);
      return { questionId: `conv${ci}_q${qi}`, relevantIds: (q.evidence ?? []).filter(e => typeof e === 'string' && e),
        retrievedIds: ids, category: categories[q.category] ?? `cat_${q.category}` };
    });
  });
  const { perQuestion, ...metrics } = aggregateMetrics(rows);
  assert.equal(metrics.at10.questionCount, 302);
  const result = { name: trial.name, selection: trial.selection, ...metrics,
    perConversation: data.map((_, i) => aggregateMetrics(rows.filter(r => r.questionId.startsWith(`conv${i}_`))).at10) };
  results.push(result);
  console.log(JSON.stringify({ name: result.name, hit: result.at10.hitRate, recall: result.at10.evidenceRecall,
    all: result.at10.allEvidenceRecall, multihop: result.perCategory.multi_hop.allEvidenceRecallAt10,
    mrr: result.at10.mrr }));
}
writeFileSync(join(output, 'scores.json'), JSON.stringify(results, null, 2) + '\n');
