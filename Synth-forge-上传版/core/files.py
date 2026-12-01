"""Workspace file handling, SHA-256 checksums, and sequence format parsers."""
from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path
from typing import Any

from Bio import SeqIO

from core.config import RUNS_DIR, TMP_DIR, WORKSPACE_DIR


def ensure_workspace_dirs() -> None:
    for d in (WORKSPACE_DIR, RUNS_DIR, TMP_DIR):
        d.mkdir(parents=True, exist_ok=True)


def create_run_dirs(run_id: str) -> tuple[Path, Path, Path]:
    ensure_workspace_dirs()
    run_dir = RUNS_DIR / run_id
    inputs_dir = run_dir / "inputs"
    outputs_dir = run_dir / "outputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    outputs_dir.mkdir(parents=True, exist_ok=True)
    return run_dir, inputs_dir, outputs_dir


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def save_input_file(inputs_dir: Path, filename: str, content: bytes | str) -> Path:
    safe_name = Path(filename).name.replace("..", "_")
    target = inputs_dir / safe_name
    if isinstance(content, str):
        target.write_text(content, encoding="utf-8")
    else:
        target.write_bytes(content)
    return target


def clean_dna_sequence(raw: str) -> str:
    """Extract clean uppercase DNA bases from raw text or FASTA input."""
    lines = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith(">") or s.startswith(";"):
            continue
        lines.append(s)
    joined = "".join(lines).upper().replace("U", "T")
    return re.sub(r"[^ATGCN]", "", joined)


def parse_fasta_records(text: str) -> list[dict[str, str]]:
    """Parse single or multi-FASTA text into [{id, description, sequence}]."""
    stripped = text.strip()
    if not stripped:
        return []
    if not stripped.startswith(">"):
        seq = clean_dna_sequence(stripped)
        return [{"id": "sequence_1", "description": "raw sequence", "sequence": seq}] if seq else []
    records: list[dict[str, str]] = []
    handle = io.StringIO(stripped)
    for rec in SeqIO.parse(handle, "fasta"):
        seq = re.sub(r"[^ATGCN]", "", str(rec.seq).upper().replace("U", "T"))
        if seq:
            records.append({"id": rec.id, "description": rec.description, "sequence": seq})
    return records


def parse_genbank_text(text: str) -> dict[str, Any]:
    """Parse GenBank text into sequence, topology, and feature list."""
    handle = io.StringIO(text.strip())
    record = SeqIO.read(handle, "genbank")
    features: list[dict[str, Any]] = []
    for feat in record.features:
        if feat.type == "source":
            continue
        label = (
            feat.qualifiers.get("label", [None])[0]
            or feat.qualifiers.get("gene", [None])[0]
            or feat.qualifiers.get("product", [None])[0]
            or feat.type
        )
        features.append(
            {
                "name": str(label),
                "type": str(feat.type),
                "start": int(feat.location.start) + 1,  # 1-based inclusive
                "end": int(feat.location.end),
                "strand": int(feat.location.strand or 1),
            }
        )
    topology = str(record.annotations.get("topology", "circular")).lower()
    return {
        "name": record.name or record.id or "construct",
        "description": record.description,
        "sequence": str(record.seq).upper(),
        "is_circular": topology == "circular",
        "features": features,
    }
