/** Prove official 525-row source/gold parity without running a retriever. */
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { stripTypeScriptTypes } from "node:module";

function requireThat(value, reason) { if (!value) throw new Error(reason); }
function sha(data) { return createHash("sha256").update(data).digest("hex"); }
function writeOnce(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  if (fs.existsSync(file)) requireThat(fs.readFileSync(file).equals(Buffer.from(data)), `Existing bytes differ: ${file}`);
  else fs.writeFileSync(file, data, { flag: "wx" });
}
const cache = path.resolve(process.argv[2] ?? "");
requireThat(process.argv.length === 3, "Usage: node prepare_inputs.mjs CACHE");
const manifest = JSON.parse(fs.readFileSync(path.join(cache, "source-manifest.json")));
const official = path.join(cache, "official");
const harness = fs.readFileSync(path.join(official, "scripts/bench-convomem.ts"), "utf8");
requireThat(sha(harness) === manifest.officialFiles["scripts/bench-convomem.ts"].sha256, "Harness source pin");
const start = harness.indexOf("function messageIdsForEvidence(");
const end = harness.indexOf("\nmain().catch", start);
requireThat(start > 0 && end > start, "Official evidence-helper extraction boundary");
// Execute the exact pinned official helper after the Node standard-library type stripper.
const helper = stripTypeScriptTypes(harness.slice(start, end), { mode: "strip" });
const officialEvidence = new Function(`${helper}\nreturn messageIdsForEvidence;`)();
const referenceBytes = fs.readFileSync(path.join(official, "docs/artifacts/convomem-525-retrieval.json"));
requireThat(sha(referenceBytes) === manifest.officialFiles["docs/artifacts/convomem-525-retrieval.json"].sha256, "Reference source pin");
const reference = JSON.parse(referenceBytes);
requireThat(reference.perQuestion.length === 525, "Published artifact must retain 525 rows");

const sourceOnly = [], evaluationOnly = [], selected = [], byCategory = {};
let originalMessages = 0, scoreableMessages = 0, emptyConversations = 0;
let smallCases = 0, smallScoreable = 0, referenceBeyondCap = 0;
for (const file of [...manifest.rawFiles].sort((a, b) => a.category.localeCompare(b.category))) {
  const raw = fs.readFileSync(path.join(cache, "raw", `${file.category}.json`));
  requireThat(raw.length === file.bytes && sha(raw) === file.sha256, `Raw source pin: ${file.category}`);
  const parsed = JSON.parse(raw), items = parsed.evidence_items;
  requireThat(Array.isArray(items), "Raw evidence_items must be an array");
  const normalized = JSON.stringify(items, null, 1); // Exact official downloader format.
  writeOnce(path.join(cache, "selected", `${file.category}.json`), normalized);
  selected.push({ category: file.category, rows: items.length, bytes: Buffer.byteLength(normalized), sha256: sha(normalized) });
  byCategory[file.category] = { inputQuestions: items.length, scoreableQuestions: 0, sourceMessages: 0, smallCorpusQuestions: 0 };
  for (const item of items) {
    const index = sourceOnly.length, sessions = [], sourceIds = [], coordinates = [];
    requireThat(typeof item.question === "string" && Array.isArray(item.conversations), `Bad source shape ${index}`);
    let messageIndex = 0;
    for (const [sessionIndex, conversation] of item.conversations.entries()) {
      requireThat(typeof conversation.id === "string" && Array.isArray(conversation.messages), `Bad conversation ${index}`);
      const messages = [];
      if (!conversation.messages.length) emptyConversations++;
      for (const [turnIndex, message] of conversation.messages.entries()) {
        requireThat(typeof message.speaker === "string" && typeof message.text === "string", `Bad original message ${index}`);
        messages.push({ speaker: message.speaker, text: message.text });
        sourceIds.push(`${conversation.id}:${messageIndex++}`);
        coordinates.push([sessionIndex, turnIndex]);
      }
      sessions.push(messages);
    }
    const gold = officialEvidence(item);
    requireThat(new Set(sourceIds).size === sourceIds.length, `Duplicate official source ID ${index}`);
    requireThat(new Set(gold).size === gold.length && gold.every(id => sourceIds.includes(id)), `Gold outside original sources ${index}`);
    const questionId = `${file.category}_${index}`, published = reference.perQuestion[index];
    requireThat(published.questionId === questionId && published.category === file.category, `Published question order differs at ${index}`);
    requireThat(JSON.stringify(published.relevantIds) === JSON.stringify(gold), `Published original gold-ID array differs at ${index}`);
    requireThat(published.retrievedIds.every(id => sourceIds.includes(id)), `Published result ID outside original sources at ${index}`);
    const cap = Math.min(10, Math.max(0, sourceIds.length - 1));
    if (sourceIds.length <= 10) { smallCases++; byCategory[file.category].smallCorpusQuestions++; if (gold.length) smallScoreable++; }
    if (published.retrievedIds.length > cap) referenceBeyondCap++;
    if (gold.length) { byCategory[file.category].scoreableQuestions++; scoreableMessages += sourceIds.length; }
    byCategory[file.category].sourceMessages += sourceIds.length;
    originalMessages += sourceIds.length;
    sourceOnly.push({ question: item.question, sessions });
    evaluationOnly.push({ questionId, category: file.category, relevantIds: gold, sourceIds, coordinates });
  }
}
requireThat(sourceOnly.length === 525 && evaluationOnly.filter(row => row.relevantIds.length).length === 387, "525/387 denominator parity");
const user = selected.find(row => row.category === "user_evidence");
requireThat(user.sha256 === reference.dataset.sha256, "Historical user_evidence selected-file byte hash differs");
const payload = JSON.stringify(sourceOnly) + "\n", evaluation = JSON.stringify(evaluationOnly) + "\n";
writeOnce(path.join(cache, "source-only.json"), payload);
writeOnce(path.join(cache, "evaluation-only.json"), evaluation);
const audit = {
  status: "PASS: source-unit, question-order, exact original gold-ID and historical selected-file parity before retrieval",
  datasetRevision: manifest.revision, officialCommit: manifest.officialCommit,
  inputQuestions: sourceOnly.length, scoreableQuestions: 387, emptyGoldQuestions: 138,
  originalMessages, scoreableMessages, referenceReportedMessages: reference.messages,
  emptyConversations, smallCorpusQuestions: smallCases, smallCorpusScoreableQuestions: smallScoreable,
  referenceRowsExceedingOurCap: referenceBeyondCap,
  categories: byCategory, selectedFiles: selected,
  sourceOnly: { bytes: Buffer.byteLength(payload), sha256: sha(payload) },
  evaluationOnly: { bytes: Buffer.byteLength(evaluation), sha256: sha(evaluation) },
  sourceManifestSha256: sha(fs.readFileSync(path.join(cache, "source-manifest.json"))),
  officialGoldHelperSha256: sha(harness.slice(start, end)),
  note: "No candidate retrieval or scoring. The original helper is executed unchanged; only TypeScript types are stripped. Empty-gold rows are preserved."
};
writeOnce(path.join(cache, "input-preflight.json"), JSON.stringify(audit, null, 2) + "\n");
console.log(JSON.stringify(audit, null, 2));
