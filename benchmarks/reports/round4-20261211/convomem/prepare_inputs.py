"""Acquire only the six pinned public sample files, then prove input parity.

No retrieval or candidate scoring occurs here. Raw data stays outside git.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request

HERE = Path(__file__).resolve().parent
HF_REVISION = "e3e9b39115b02346824c70d349350de738f8be41"
MEMOS_REVISION = "aa01c7e9efddf81a2b0ab75747315ca7431a7ebc"
PERSONA = "0050e213-5032-42a0-8041-b5eef2f8ab91_Telemarketer.json"
FILES = [
    ("user_evidence", "1_evidence", 963691, "3149c825c62e510b25e3acf966886808e1e99aa534882170a7bdc54b46c58ae1"),
    ("assistant_facts_evidence", "1_evidence", 835480, "1807c8d15377131efc03961890e2876e829d356fd0e003da1fc7369b26b9522b"),
    ("changing_evidence", "2_evidence", 1443501, "d477c45ab67365e2eb5c810be4ed4b6822a25c06449b75ef6f2dd920c1208f6b"),
    ("abstention_evidence", "1_evidence", 1016458, "c411644287287c749c5dda0cb675e9d2b360af430e19d2c54d625515594d7377"),
    ("preference_evidence", "1_evidence", 1259473, "d1cc1965065d69ea85dac687f6595e0d62d37e96eb2fbdfaed96f7067dc7fe62"),
    ("implicit_connection_evidence", "1_evidence", 341658, "2efe52f431bb1b8c71b0235d1d4370268aa512c75989f42218b814720f0e7c48"),
]
OFFICIAL = {
    "scripts/bench-convomem.ts": (10565, "52753b182ed11cd007c415c0e18f8b7827bf4cdebc48f927dd6409698d724dc7"),
    "scripts/download-convomem.ts": (2986, "d0e7f522d7a95889a8b7a1a0812dce8e79e77f093a9e696cf97448cfddb394db"),
    "scripts/lib/bench-metrics.ts": (11130, "b057679e1e1b1376605f3ee3dd01b4881f134869fc70c4534469680546581dd8"),
    "docs/artifacts/convomem-525-retrieval.json": (422421, "4f9074b10545ccdd7a0d44b1eeae5e3df000500569d3798b4773b20666563552"),
    "LICENSE": (1067, "16adfb82a7dd014fc6282abfd47b9c2dbcae31c5a3400deb1aeb950166cec61e"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink(), f"Symlink destination: {path}")
    if path.exists():
        require(path.read_bytes() == data, f"Refusing to replace different bytes: {path}")
    else:
        with path.open("xb") as handle:
            handle.write(data)


def download(url, maximum):
    request = urllib.request.Request(url, headers={"User-Agent": "AI-Memory-Book-pinned-evaluation"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(maximum + 1)
    require(len(data) <= maximum, f"Oversized response: {url}")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--memos", required=True, type=Path)
    args = parser.parse_args()
    cache = args.cache.absolute()
    require(not cache.is_symlink(), "Cache root must not be a symlink")
    cache.mkdir(parents=True, exist_ok=True)
    require(shutil.disk_usage(cache).free > 40 * 1024 * 1024, "Need at least 40 MiB free for the small sample and receipts")
    manifest = {"dataset": "Salesforce/ConvoMem", "revision": HF_REVISION,
                "license": "CC-BY-NC-4.0", "officialCommit": MEMOS_REVISION,
                "rawFiles": [], "officialFiles": {}}
    for category, evidence_dir, size, sha in FILES:
        directory = f"core_benchmark/evidence_questions/{category}/{evidence_dir}"
        path = f"{directory}/{PERSONA}"
        tree_url = f"https://huggingface.co/api/datasets/Salesforce/ConvoMem/tree/{HF_REVISION}/{directory}?limit=100"
        tree_raw = download(tree_url, 1024 * 1024)
        tree = json.loads(tree_raw)
        candidates = sorted(row["path"] for row in tree if row["path"].endswith(".json"))
        require(candidates and candidates[0] == path, f"First-file selection differs for {category}")
        metadata = next(row for row in tree if row["path"] == path)
        require(metadata["size"] == size and metadata["lfs"]["oid"] == sha, f"HF metadata mismatch: {path}")
        url = f"https://huggingface.co/datasets/Salesforce/ConvoMem/resolve/{HF_REVISION}/{path}"
        target = cache / "raw" / f"{category}.json"
        raw = target.read_bytes() if target.exists() else download(url, size)
        require(len(raw) == size and digest(raw) == sha, f"Raw input hash mismatch: {path}")
        write_once(target, raw)
        manifest["rawFiles"].append({"category": category, "path": path, "url": url,
                                     "bytes": size, "sha256": sha,
                                     "selectionTreeUrl": tree_url,
                                     "selectionTreeSha256": digest(tree_raw)})
        print(f"verified {category}: {size} bytes", flush=True)
    card_url = f"https://huggingface.co/datasets/Salesforce/ConvoMem/resolve/{HF_REVISION}/README.md"
    card = download(card_url, 1024 * 1024)
    require(b"license: cc-by-nc-4.0" in card, "Dataset license declaration changed")
    write_once(cache / "dataset-card.md", card)
    manifest["datasetCard"] = {"url": card_url, "bytes": len(card), "sha256": digest(card)}
    for rel, (size, sha) in OFFICIAL.items():
        data = subprocess.check_output(["git", "-C", str(args.memos), "show", f"{MEMOS_REVISION}:{rel}"])
        require(len(data) == size and digest(data) == sha, f"Official source mismatch: {rel}")
        write_once(cache / "official" / rel, data)
        manifest["officialFiles"][rel] = {"bytes": size, "sha256": sha}
    manifest_raw = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
    write_once(cache / "source-manifest.json", manifest_raw)
    subprocess.run(["node", str(HERE / "prepare_inputs.mjs"), str(cache)], check=True)
    print("Input parity complete; no candidate retrieval has run.", flush=True)


if __name__ == "__main__":
    main()
