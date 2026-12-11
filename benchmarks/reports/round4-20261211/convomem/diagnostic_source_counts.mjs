/** Post-result source-count diagnostic. Does not alter headline or reference. */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { gunzipSync } from "node:zlib";
import { createHash } from "node:crypto";
const here = path.dirname(fileURLToPath(import.meta.url));
if (process.argv.length !== 3) throw new Error("Usage: node diagnostic_source_counts.mjs CACHE");
const cache = path.resolve(process.argv[2]);
const sha = value => createHash("sha256").update(value).digest("hex");
const freeze = JSON.parse(fs.readFileSync(path.join(here, "freeze.json")));
const evaluationBytes = fs.readFileSync(path.join(cache, "evaluation-only.json"));
if (sha(evaluationBytes) !== freeze.inputs.evaluationOnly.sha256) throw new Error("Evaluator pin changed");
const evaluation = JSON.parse(evaluationBytes);
const manifest = JSON.parse(fs.readFileSync(path.join(here, "source-manifest.json")));
const scorer = path.join(cache, "official/scripts/lib/bench-metrics.ts");
if (sha(fs.readFileSync(scorer)) !== manifest.officialFiles["scripts/lib/bench-metrics.ts"].sha256) throw new Error("Scorer pin changed");
const { aggregateMetrics } = await import(pathToFileURL(scorer));
const referenceBytes = fs.readFileSync(path.join(cache, "official/docs/artifacts/convomem-525-retrieval.json"));
if (sha(referenceBytes) !== manifest.officialFiles["docs/artifacts/convomem-525-retrieval.json"].sha256) throw new Error("Reference pin changed");
const reference = JSON.parse(referenceBytes), summary = JSON.parse(fs.readFileSync(path.join(here, "summary.json")));
const baselineBytes = fs.readFileSync(path.join(here, "trial-1/scored.json.gz"));
if (sha(baselineBytes) !== summary.trials[0].scoredSha256) throw new Error("Native baseline pin changed");
const native = JSON.parse(gunzipSync(baselineBytes));
if (!summary.allTrialRankingsIdentical) throw new Error("Diagnostic assumes verified identical native rankings");
const groups = {};
for (const [name, predicate] of [["N_gt_10", n => n > 10], ["N_le_10", n => n <= 10]]) {
  const indices = evaluation.map((row, index) => predicate(row.sourceIds.length) ? index : -1).filter(index => index >= 0);
  const publishedRows = indices.map(index => reference.perQuestion[index]), nativeRows = indices.map(index => native.perQuestion[index]);
  const a = aggregateMetrics(nativeRows), b = aggregateMetrics(publishedRows);
  groups[name] = { inputQuestions: indices.length, scoreableQuestions: a.at10.questionCount,
    nativeAt10: a.at10, publishedReferenceAt10: b.at10,
    delta: Object.fromEntries(["hitRate", "evidenceRecall", "allEvidenceRecall"].map(key => [key, a.at10[key] - b.at10[key]])) };
}
const result = { status: "Post-result source-count diagnostic only; headline and original reference unchanged", groups,
  interpretation: "Groups depend only on original source-message count. They are not selected for tuning or new headline claims.",
  sourceSha256: sha(fs.readFileSync(fileURLToPath(import.meta.url))), nativeBaselineSha256: sha(baselineBytes) };
const output = JSON.stringify(result, null, 2) + "\n", file = path.join(here, "source-count-diagnostic.json");
if (fs.existsSync(file)) { if (fs.readFileSync(file, "utf8") !== output) throw new Error("Refusing to replace existing diagnostic"); }
else fs.writeFileSync(file, output, { flag: "wx" });
console.log(output);
