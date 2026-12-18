"""Optional local token estimate. Usage reported by the provider takes priority."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import tiktoken


def profile(folder):
    enc = tiktoken.get_encoding("o200k_base")
    guide = Path(__file__).with_name("reader.txt").read_bytes()
    assert sha256(guide).hexdigest() == "4cb0e5e76c959a8a30da8e5fea06393f2c0c852c9c5a54fd65fe24c04be0b914"
    instructions = len(enc.encode_ordinary(guide.decode()))
    blobs = [(folder / "prompts" / f"{i:04d}.txt").read_bytes() for i in range(3467)]
    tokens = [instructions + len(enc.encode_ordinary(b.decode())) for b in blobs]
    sizes = list(map(len, blobs))
    return {
        "estimated_total": sum(tokens),
        "estimated_mean": sum(tokens) / len(tokens),
        "instructions": instructions,
        "estimated_max": max(tokens),
        "calls": len(tokens),
        "unique_prompts": len(set(blobs)),
        "prompt_bytes": sum(sizes),
        "max_prompt_bytes": max(sizes),
    }


if __name__ == "__main__":
    print(json.dumps(profile(Path(sys.argv[1])), sort_keys=True, indent=2))
