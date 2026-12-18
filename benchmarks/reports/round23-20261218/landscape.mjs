// Run with Node 24. Pass a local checkout at the catalog snapshot and the draft JSON.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
const [base, draft] = process.argv.slice(2);
const code = resolve(base,'web/src/lib/analyses/benchmarks.ts');
if (createHash('sha256').update(readFileSync(code)).digest('hex') !== '46740d92e214631acbd74513cbf97fc6b815a6ec31787631dc5cf47ef6409f7c') {
    throw Error('Catalog ranking code changed');
}
const { extractScores, leaderboard } = await import(pathToFileURL(code));
const load = path => extractScores(JSON.parse(readFileSync(path, 'utf8')).records);
const old = load(resolve(base, 'data/landscape.json'));
const proposed = load(draft);
for (const name of ['LongMemEval', 'LoCoMo']) {
    const before = leaderboard(old, name, old.length);
    const after = leaderboard(proposed, name, proposed.length);
    const entries = after.filter(row => row.record_name === 'AI-Memory-Book');
    if (entries.length !== 1 || before.some(row => row.record_name === 'AI-Memory-Book')) {
        throw Error('Unexpected entry count');
    }
    console.log(name, {
        references: old.filter(x => x.benchmark === name).length,
        parsedRows: before.length, visibleRows: leaderboard(old, name, 8).length,
        leader: before[0].record_name, leaderScore: before[0].score,
        draftScore: entries[0].score, draftPosition: after.indexOf(entries[0]) + 1
    });
}
