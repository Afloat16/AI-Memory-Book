"""Optional offline estimate using a locally cached o200k_base tokenizer."""
import json
from pathlib import Path
import sys


def profile(root):
    import tiktoken
    encoding = tiktoken.get_encoding("o200k_base")
    reader = root / "reader"

    def count(path):
        return len(encoding.encode_ordinary(path.read_text(encoding="utf-8")))

    values = [count(f) for f in sorted(reader.glob("[0-9][0-9][0-9][0-9].txt"))]
    instruction = count(reader / "instructions.txt")
    return dict(prompts=len(values), input_tokens=sum(values), instructions_each=instruction,
                total_input=sum(values) + instruction * len(values), max_input=max(values) + instruction)


if __name__ == "__main__":
    print(json.dumps(profile(Path(sys.argv[1])), indent=2))
