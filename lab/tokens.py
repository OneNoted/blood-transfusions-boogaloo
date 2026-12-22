import argparse
import io
import json
import zipfile
from pathlib import Path

from .corpus import encode
from .dataset import lines, sha
from .sft import encode_sample

SPLITS = ("train", "validation", "test")


def checked(data, digest, name):
    if sha(data) != digest:
        raise ValueError(f"{name} digest differs from the training archive")
    return data


def samples(archive):
    manifest = json.loads(archive.read("manifest.json"))
    listing = checked(archive.read("index.jsonl"), manifest["index_sha256"], "Index")
    rows = [json.loads(line) for line in listing.splitlines()]
    if manifest["version"] != 1 or len(rows) != manifest["records"]:
        raise ValueError("Expected a complete version 1 training archive")
    if any(row["split"] not in SPLITS for row in rows):
        raise ValueError("Unknown split")
    projects = {}
    for split in SPLITS:
        group = manifest["splits"][split]
        data = checked(archive.read(split + ".jsonl"), group["sha256"], split)
        index = [row for row in rows if row["split"] == split]
        if len(index) != group["records"]:
            raise ValueError(f"Incorrect number of {split} records")
        for i, (entry, raw) in enumerate(zip(index, data.splitlines(), strict=True), 1):
            if (
                entry["line"] != i
                or projects.setdefault(entry["project"], split) != split
            ):
                raise ValueError("Inconsistent line number or overlapping projects")
            checked(raw, entry["sha256"], f"{split} line {i}")
            yield entry, json.loads(raw)


def add(archive, name, payload):
    archive.writestr(zipfile.ZipInfo(name), payload, compress_type=zipfile.ZIP_DEFLATED)


def convert(source, output, tokenizer, limit, provenance):
    if limit <= 0:
        raise ValueError("Choose a positive context length")
    if output.exists():
        raise FileExistsError(output)
    if output.suffix != ".zip":
        raise ValueError("Choose a .zip output")
    index = []
    counts = {}
    buffers = {}
    for split in SPLITS:
        for folder in ("", "overflow/"):
            filename = f"{folder}{split}.jsonl"
            buffers[filename] = io.BytesIO()
            counts[filename] = {"records": 0, "tokens": 0, "supervised": 0}

    with zipfile.ZipFile(source) as archive:
        source_manifest = sha(archive.read("manifest.json"))
        for entry, sample in samples(archive):
            try:
                pair = encode_sample(tokenizer, sample)
            except ValueError as exc:
                raise ValueError(
                    f"{entry['split']} line {entry['line']}: {exc}"
                ) from exc
            n = len(pair["input_ids"])
            kept = sum(t != -100 for t in pair["labels"])
            folder = "overflow/" if n > limit else ""
            filename = f"{folder}{entry['split']}.jsonl"
            row = encode(pair).encode()
            buffers[filename].write(row + b"\n")
            stats = counts[filename]
            stats["records"] += 1
            stats["tokens"] += n
            stats["supervised"] += kept
            index.append(
                {
                    "project": entry["project"],
                    "base": entry["base"],
                    "head": entry["head"],
                    "source_line": entry["line"],
                    "source_sha256": entry["sha256"],
                    "file": filename,
                    "line": stats["records"],
                    "sha256": sha(row),
                    "tokens": n,
                    "supervised": kept,
                }
            )
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, buffer in buffers.items():
            payload = buffer.getvalue()
            counts[name]["sha256"] = sha(payload)
            add(archive, name, payload)
            buffer.close()
        listing = lines(index)
        add(archive, "index.jsonl", listing)
        manifest = {
            "version": 1,
            "source_manifest_sha256": source_manifest,
            "context_length": limit,
            "tokenizer": provenance,
            "records": len(index),
            "index_sha256": sha(listing),
            "files": counts,
        }
        add(archive, "manifest.json", encode(manifest).encode() + b"\n")
    with output.open("xb") as file:
        file.write(stream.getbuffer())
    return manifest


def main():
    parser = argparse.ArgumentParser(
        description="Prepare complete conversations with assistant-only labels using a local tokenizer"
    )
    parser.add_argument("archive", type=Path)
    parser.add_argument("--tokenizer", required=True, type=Path)
    parser.add_argument("--limit", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.tokenizer.is_dir():
        parser.error("--tokenizer must be an existing local directory")
    from transformers import AutoTokenizer, __version__

    tokenizer = AutoTokenizer.from_pretrained(
        args.tokenizer, local_files_only=True, trust_remote_code=False
    )
    if not tokenizer.is_fast or not tokenizer.eos_token or not tokenizer.chat_template:
        parser.error(
            "Choose a fast tokenizer with an EOS token and a tool-use chat template"
        )
    provenance = {
        "class": type(tokenizer).__name__,
        "transformers": __version__,
        "tokenizer_sha256": sha(tokenizer.backend_tokenizer.to_str().encode()),
        "template_sha256": sha(encode(tokenizer.chat_template).encode()),
        "eos_id": tokenizer.eos_token_id,
    }
    print(encode(convert(args.archive, args.output, tokenizer, args.limit, provenance)))


if __name__ == "__main__":
    main()
