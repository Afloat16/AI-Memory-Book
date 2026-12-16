"""Public research inputs only. ATM-Bench, Jingbiao Mei et al., CC BY-NC 4.0."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

REVISION = "78e826dc07e97466b2f54443831ef9a83ab8b27c"
FILES = {
    "image": (
        "processed_memory/image_batch_results.json",
        27531919,
        "7204e8b4ab1a0fea97f2003058213742d47589e09636941f8d83b2e77c33e0a1",
    ),
    "video": (
        "processed_memory/video_batch_results.json",
        1742096,
        "f6cdd14fb58dd9831ee07ae8ada47ce07b6d402c",
    ),
    "email": (
        "raw_memory/email/emails.json",
        5037231,
        "af7ad45baeffb2bcb6e7c2321c613ad82290e059",
    ),
    "main": (
        "atm-bench/atm-bench.json",
        319224,
        "74153683908616b6b8f48f0ff1ba8ebcd8f558c9",
    ),
    "hard": (
        "atm-bench/atm-bench-hard.json",
        21342,
        "3f92665d1bbda7e519e7e9416dbc703b994808c9",
    ),
}


def download(name):
    path, size, expected = FILES[name]
    url = f"https://huggingface.co/datasets/Jingbiao/ATM-Bench/resolve/{REVISION}/data/{path}"
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as f:
                data = f.read(size + 1)
            break
        except OSError:
            if attempt == 2:
                raise
    digest = (
        hashlib.sha256(data)
        if len(expected) == 64
        else hashlib.sha1(f"blob {len(data)}\0".encode() + data)
    )
    if len(data) != size or digest.hexdigest() != expected:
        raise ValueError(f"{name} file differs from released version")
    return name, json.loads(data)


def inputs():
    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(pool.map(download, FILES))
