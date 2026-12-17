import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from app.ml.artifact_metadata import MODEL_FILENAME


@dataclass(frozen=True)
class ManifestModelMetadata:
    config: dict[str, Any]
    artifact_sha256: str

    @property
    def threshold(self) -> float:
        return self.config["threshold"]

    @classmethod
    def load(cls, artifact_dir: Path) -> "ManifestModelMetadata":
        manifest = json.loads((artifact_dir / "manifest.json").read_bytes())
        hashes = {entry["filename"]: entry["sha256"] for entry in manifest}
        config_bytes = (artifact_dir / "config.json").read_bytes()
        if sha256(config_bytes).hexdigest() != hashes["config.json"]:
            raise ValueError("Model configuration checksum mismatch")
        return cls(json.loads(config_bytes), hashes[MODEL_FILENAME])
