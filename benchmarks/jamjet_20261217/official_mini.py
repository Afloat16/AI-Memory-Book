"""Offline request builder for the unmodified LongMemEval mini judge.

Pass the original src/evaluation/evaluate_qa.py at REVISION to load_prompt.
Only its checksum-verified prompt function is loaded. No API calls or SDK.
"""
import ast
import hashlib
from pathlib import Path

REVISION = "9e0b455f4ef0e2ab8f2e582289761153549043fc"
URL = f"https://raw.githubusercontent.com/xiaowu0162/LongMemEval/{REVISION}/src/evaluation/evaluate_qa.py"
SHA256 = "ecce9c4c79dc89d99534ac17b383a5cbb5b9f0c69ee98adaf0684742e3d95251"
MODEL = "gpt-4o-mini-2024-07-18"


def load_prompt(path):
    source = Path(path).read_bytes()
    if hashlib.sha256(source).hexdigest() != SHA256:
        raise ValueError("LongMemEval judge checksum mismatch")
    name = "get_anscheck_prompt"
    fn, = (n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
    scope = {"__builtins__": {"NotImplementedError": NotImplementedError}}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), "exec"), scope)
    return scope[name]


def payload(prompt_fn, reference, hypothesis):
    """reference has question_id/question_type/question/answer. hypothesis is the model text."""
    prompt = prompt_fn(reference["question_type"], reference["question"], reference["answer"],
                       hypothesis, abstention="_abs" in reference["question_id"])
    return {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 10, "n": 1}


def label(content):
    """Exact upstream convention for choices[0].message.content, including substring matches."""
    return "yes" in content.strip().lower()
