"""Download a pinned tokenizer as data; never loads model weights or remote code."""

import hashlib
from pathlib import Path

import httpx

from smartregression.adapters.llm.nvidia import TOKENIZER_SHA256

ROOT = Path(__file__).resolve().parents[2]
REVISION = "a9904d24bcc1d289a1950fa9d2b978c47cf903b9"
URL = (
    "https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16/resolve/"
    + REVISION
    + "/tokenizer.json"
)


def main():
    path = ROOT / "var/ai/nvidia/tokenizer.json"
    if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("unsafe_tokenizer_path")
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == TOKENIZER_SHA256:
        print("Pinned NVIDIA tokenizer already verified.")
        return
    raw = bytearray()
    with httpx.stream("GET", URL, timeout=45, follow_redirects=True) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(65536):
            raw.extend(chunk)
            if len(raw) > 25000000:
                raise ValueError("tokenizer_limit")
    if hashlib.sha256(raw).hexdigest() != TOKENIZER_SHA256:
        raise ValueError("tokenizer_hash_mismatch")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    print("Pinned NVIDIA tokenizer verified and saved in var/ai/nvidia/tokenizer.json.")


if __name__ == "__main__":
    main()
