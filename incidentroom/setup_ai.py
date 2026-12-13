"""Fetch public FLAN-T5 files once. Never reads the case database."""
import hashlib

from incidentroom.rag import MODEL

REVISION = "0fc9ddf78a1e988dac52e2dac162b0ede4fd74ab"
FILES = ["config.json", "special_tokens_map.json", "spiece.model",
         "tokenizer.json", "tokenizer_config.json", "model.safetensors"]
WEIGHTS_SHA256 = "495fa51e204676f1a857a9fc13c4c89f3f5ba9f480b898cebca02add25e6d749"


def main():
    if not all((MODEL / name).is_file() for name in FILES):
        from huggingface_hub import snapshot_download
        snapshot_download("google/flan-t5-small", revision=REVISION, local_dir=MODEL,
                          allow_patterns=FILES, token=False)
    with (MODEL / "model.safetensors").open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != WEIGHTS_SHA256:
            raise SystemExit("Incorrect model checksum. Move the invalid weights aside and retry.")
    print("Verified local FLAN-T5 weights in", MODEL)


if __name__ == "__main__":
    main()
