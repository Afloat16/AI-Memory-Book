/** Offline-only provenance audit and unchanged official scoring of three trials. */
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { pathToFileURL, fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

function requireThat(value, reason) { if (!value) throw new Error(reason); }
function sha(data) { return createHash("sha256").update(data).digest("hex"); }
function load(file) { return JSON.parse(fs.readFileSync(file)); }
function writeOnce(file, data) {
  if (fs.existsSync(file)) requireThat(fs.readFileSync(file).equals(Buffer.from(data)), `Refusing to replace existing evidence: ${file}`);
  else fs.writeFileSync(file, data, { flag: "wx" });
}
function numbersEqual(a, b) { return typeof a === "number" && typeof b === "number" && Math.abs(a - b) < 1e-12; }
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../../../..");
requireThat(process.argv.length === 4, "Usage: node score_runs.mjs CACHE REPORT_DIRECTORY");
const cache = path.resolve(process.argv[2]), reportDirectory = path.resolve(process.argv[3]);
requireThat(reportDirectory === here, "Results must remain beside this separately frozen experiment");
const freezeBytes = fs.readFileSync(path.join(here, "freeze.json")), freeze = JSON.parse(freezeBytes);
requireThat(freeze.trials === 3 && freeze.variant === "native", "Only three frozen native trials are authorized");
for (const [rel, expected] of Object.entries(freeze.sourceHashes))
  requireThat(sha(fs.readFileSync(path.join(root, rel))) === expected, `Frozen source changed: ${rel}`);
const sourceRaw = fs.readFileSync(path.join(cache, "source-only.json"));
const evaluationRaw = fs.readFileSync(path.join(cache, "evaluation-only.json"));
requireThat(sha(sourceRaw) === freeze.inputs.sourceOnly.sha256, "Source-only input pin");
requireThat(sha(evaluationRaw) === freeze.inputs.evaluationOnly.sha256, "Evaluator-only input pin");
const sources = JSON.parse(sourceRaw), evaluation = JSON.parse(evaluationRaw);
requireThat(sources.length === 525 && evaluation.length === 525, "All original questions required");
const manifestRaw = fs.readFileSync(path.join(cache, "source-manifest.json"));
requireThat(sha(manifestRaw) === freeze.inputs.sourceManifestSha256, "Input manifest pin");
const manifest = JSON.parse(manifestRaw);
for (const [rel, pin] of Object.entries(manifest.officialFiles)) {
  const raw = fs.readFileSync(path.join(cache, "official", rel));
  requireThat(raw.length === pin.bytes && sha(raw) === pin.sha256, `Official source changed: ${rel}`);
}
const scorerPath = path.join(cache, "official/scripts/lib/bench-metrics.ts");
const { aggregateMetrics, evaluateQueryAtK } = await import(pathToFileURL(scorerPath));
const reference = load(path.join(cache, "official/docs/artifacts/convomem-525-retrieval.json"));
const referenceReport = aggregateMetrics(reference.perQuestion);
for (const depth of ["at5", "at10"])
  for (const key of ["hitRate", "evidenceRecall", "allEvidenceRecall", "mrr", "ndcg", "questionCount"])
    requireThat(numbersEqual(referenceReport[depth][key], reference.metrics[depth][key]), `Published reference/current original scorer mismatch: ${depth}.${key}`);

const trialReports = [], executions = new Set(), receiptHashes = new Set();
let previousEnd = null;
for (let trial = 1; trial <= 3; trial++) {
  const dir = path.join(here, `trial-${trial}`), completion = load(path.join(dir, "completion.json"));
  const started = load(path.join(dir, "started.json"));
  const raw = fs.readFileSync(path.join(dir, "retrieval.jsonl"));
  requireThat(completion.trial === trial && completion.inputQuestions === 525, `Incomplete/wrong trial ${trial}`);
  requireThat(completion.freezeSha256 === sha(freezeBytes) && completion.sourceOnlySha256 === sha(sourceRaw), "Trial freeze/input mismatch");
  requireThat(completion.rawSha256 === sha(raw), "Raw retrieval receipt hash changed");
  requireThat(started.executionId === completion.executionId && started.startedAt === completion.startedAt, "Start/completion identity mismatch");
  requireThat(!executions.has(completion.executionId) && !receiptHashes.has(completion.rawSha256), "A repeated trial must be a fresh execution, not copied evidence");
  executions.add(completion.executionId); receiptHashes.add(completion.rawSha256);
  const start = Date.parse(completion.startedAt), end = Date.parse(completion.completedAt);
  requireThat(Number.isFinite(start) && Number.isFinite(end) && end > start, "Invalid execution timestamps");
  requireThat(previousEnd === null || start >= previousEnd, "Frozen trials must be separate sequential executions");
  previousEnd = end;
  const lines = raw.toString("utf8").trimEnd().split("\n").map(line => JSON.parse(line));
  requireThat(lines.length === 525, "Partial trial cannot be scored");
  const rows = [], capCases = [];
  let messages = 0, returned = 0, indexMs = 0;
  for (const [index, receipt] of lines.entries()) {
    const source = sources[index], gold = evaluation[index], published = reference.perQuestion[index];
    const coordinates = [], ids = gold.sourceIds;
    for (const [session, turns] of source.sessions.entries())
      for (const [turn] of turns.entries()) coordinates.push([session, turn]);
    requireThat(JSON.stringify(coordinates) === JSON.stringify(gold.coordinates), `Evaluator coordinate map mismatch ${index}`);
    requireThat(new Set(ids).size === ids.length && coordinates.length === ids.length, `Original source-ID bijection ${index}`);
    requireThat(gold.questionId === published.questionId && gold.category === published.category &&
      JSON.stringify(gold.relevantIds) === JSON.stringify(published.relevantIds), `Published query/gold parity ${index}`);
    const count = coordinates.length, cap = Math.min(10, Math.max(0, count - 1));
    requireThat(receipt.index === index && receipt.sourceMessages === count && receipt.indexedMessages === count,
      `Source count/order mismatch ${index}`);
    requireThat(receipt.sourceAudit === true && receipt.effectiveCap === cap, `Source audit/cap mismatch ${index}`);
    requireThat(Array.isArray(receipt.coordinates) && receipt.coordinates.length <= cap, `Over-budget result ${index}`);
    requireThat(Number.isFinite(receipt.latencyMs) && receipt.latencyMs > 0 && Number.isFinite(receipt.indexLatencyMs) && receipt.indexLatencyMs >= 0,
      `Invalid measured timing ${index}`);
    const mapping = new Map(coordinates.map((coordinate, pos) => [JSON.stringify(coordinate), ids[pos]]));
    const keys = receipt.coordinates.map(coordinate => {
      requireThat(Array.isArray(coordinate) && coordinate.length === 2 && coordinate.every(Number.isInteger), `Invalid coordinate ${index}`);
      return JSON.stringify(coordinate);
    });
    requireThat(new Set(keys).size === keys.length && keys.every(key => mapping.has(key)), `Duplicate/cross-scope source coordinate ${index}`);
    const retrievedIds = keys.map(key => mapping.get(key));
    rows.push({ questionId: gold.questionId, category: gold.category, relevantIds: gold.relevantIds, retrievedIds, latencyMs: receipt.latencyMs });
    if (count <= 10) capCases.push({ questionId: gold.questionId, sourceMessages: count, effectiveCap: cap, scoreable: gold.relevantIds.length > 0, returned: retrievedIds.length });
    messages += count; returned += retrievedIds.length; indexMs += receipt.indexLatencyMs;
  }
  const score = aggregateMetrics(rows);
  requireThat(score.at10.questionCount === 387 && score.perQuestion.length === 525 && messages === 24696,
    "Scorer denominator or original message count changed");
  const paired = { hitWins: 0, hitLosses: 0, allEvidenceWins: 0, allEvidenceLosses: 0, evidenceRecallWins: 0, evidenceRecallLosses: 0 };
  for (const [index, row] of rows.entries()) {
    if (!row.relevantIds.length) continue;
    const ours = evaluateQueryAtK(row.relevantIds, row.retrievedIds, 10);
    const other = evaluateQueryAtK(row.relevantIds, reference.perQuestion[index].retrievedIds, 10);
    for (const [metric, name] of [["hitRate", "hit"], ["allEvidenceRecall", "allEvidence"], ["evidenceRecall", "evidenceRecall"]]) {
      if (ours[metric] > other[metric]) paired[`${name}Wins`]++;
      if (ours[metric] < other[metric]) paired[`${name}Losses`]++;
    }
  }
  const published = { benchmark: "convomem-retrieval-only", model: "AI-Memory-Book frozen native untuned transfer",
    sampledQuestions: 525, scoredQuestions: 387, skippedNoEvidence: 138, messages, topK: 10,
    effectiveCapPolicy: "min(10,max(0,N-1))", durationMs: completion.durationMs,
    metrics: { at5: score.at5, at10: score.at10 }, perCategory: score.perCategory, perQuestion: score.perQuestion,
    latency: score.latency, indexLatencyMs: indexMs, returnedSources: returned, smallCorpusCases: capCases,
    pairedAgainstPublishedReference: paired, provenance: completion };
  const output = gzipSync(Buffer.from(JSON.stringify(published) + "\n"), { level: 9, mtime: 0 });
  writeOnce(path.join(dir, "scored.json.gz"), output);
  trialReports.push({ trial, executionId: completion.executionId, startedAt: completion.startedAt, completedAt: completion.completedAt,
    metrics: published.metrics, perCategory: score.perCategory, latency: score.latency,
    durationMs: completion.durationMs, indexLatencyMs: indexMs, returnedSources: returned,
    pairedAgainstPublishedReference: paired, rawSha256: sha(raw), scoredSha256: sha(output),
    orderedRankingsSha256: sha(JSON.stringify(rows.map(row => row.retrievedIds))) });
}
function meanAndSd(values) {
  const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
  return { mean, sampleStandardDeviation: Math.sqrt(values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (values.length - 1)) };
}
const metrics = {};
for (const depth of ["at5", "at10"]) {
  metrics[depth] = {};
  for (const key of Object.keys(trialReports[0].metrics[depth]))
    metrics[depth][key] = meanAndSd(trialReports.map(row => row.metrics[depth][key]));
}
const summary = {
  status: "Complete three-trial untuned native transfer; not an accepted leaderboard entry",
  freezeSha256: sha(freezeBytes), datasetRevision: manifest.revision, officialCommit: manifest.officialCommit,
  sourceMessages: 24696, inputQuestions: 525, scoreableQuestions: 387, emptyGoldQuestions: 138,
  effectiveCapPolicy: "min(10,max(0,N-1))", smallCorpusQuestions: 29, smallCorpusScoreableQuestions: 14,
  publishedReferenceRowsExceedingOurCap: 24,
  trials: trialReports, metrics,
  publishedReference: { sha256: manifest.officialFiles["docs/artifacts/convomem-525-retrieval.json"].sha256,
    metrics: { at5: referenceReport.at5, at10: referenceReport.at10 }, perCategory: referenceReport.perCategory,
    metadata: { git: reference.git, timestamp: reference.timestamp, durationMs: reference.durationMs, messages: reference.messages } },
  at10DeltaAgainstPublishedReference: Object.fromEntries(["hitRate", "evidenceRecall", "allEvidenceRecall"].map(key => [key, metrics.at10[key].mean - referenceReport.at10[key]])),
  allTrialRankingsIdentical: new Set(trialReports.map(row => row.orderedRankingsSha256)).size === 1,
  caveats: ["All public sample questions, no hidden holdout or answer/judge evaluation.",
    "The 29 small-corpus cases use a stricter source-count-only cap; the published reference has 24 rows above this cap. No dummy sources or question drops.",
    "All 138 empty-gold queries were retrieved and retained; original scorer excludes them from recall metrics.",
    "One original message per source unit and a new store per question. No gold, answer, category, person ID or source ID reaches the retriever.",
    "Original frozen native retrieval only; no tuning and no paid API or neural model calls.",
    "The current official harness skips empty-gold rows, whereas its older published artifact retains all 525 and reports 24696 messages. This replay explicitly follows the published artifact scope.",
    "Source data is CC-BY-NC-4.0; MemOS scorer is MIT. Local timing is not a cross-host speed comparison."]
};
writeOnce(path.join(here, "summary.json"), JSON.stringify(summary, null, 2) + "\n");
console.log(JSON.stringify({ status: summary.status, metrics: summary.metrics.at10, delta: summary.at10DeltaAgainstPublishedReference, identicalRankings: summary.allTrialRankingsIdentical }, null, 2));
