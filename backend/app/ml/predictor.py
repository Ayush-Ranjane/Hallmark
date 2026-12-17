"""CPU inference adapted from the immutable Module 11 artifacts/predictor.py."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import file_digest, sha256
from itertools import islice
from pathlib import Path
from typing import BinaryIO

import torch
from PIL import Image
from torchvision import transforms

from app.ml.artifact_metadata import MODEL_FILENAME


ImageSource = str | Path | BinaryIO
EAGER_MODEL_FILENAME = "steel_defect_resnet18.pth"
MODEL_CONTRACT = {
    "model_name": "ResNet18",
    "model_version": "1.0.0",
    "classification_head": [512, 128, 1],
    "dropout": 0.3,
    "input_height": 128,
    "input_width": 800,
    "channels": 3,
    "color_mode": "RGB",
    "normalization_mean": [0.485, 0.456, 0.406],
    "normalization_std": [0.229, 0.224, 0.225],
    "interpolation": "BILINEAR",
    "antialias": True,
    "threshold": 0.16132855415344238,
    "class_mapping": {"0": "Non-defective", "1": "Defective"},
    "precision": "FP32",
}


@dataclass(frozen=True)
class Prediction:
    predicted_class: int
    label: str
    defect_probability: float
    threshold: float


class TorchScriptPredictor:
    def __init__(self, artifact_dir: Path, batch_size: int = 4) -> None:
        if batch_size < 1:
            raise ValueError("Batch size must be positive")
        self.batch_size = batch_size

        manifest = json.loads((artifact_dir / "manifest.json").read_bytes())
        hashes = {entry["filename"]: entry["sha256"] for entry in manifest}
        self.eager_artifact_sha256 = hashes.get(EAGER_MODEL_FILENAME)
        config_bytes = (artifact_dir / "config.json").read_bytes()
        if sha256(config_bytes).hexdigest() != hashes.get("config.json"):
            raise ValueError("Artifact checksum mismatch or missing manifest entry for config.json")

        self.config = json.loads(config_bytes)
        for key, expected in MODEL_CONTRACT.items():
            if self.config.get(key) != expected:
                raise ValueError(f"Unexpected model configuration for {key}")

        self.threshold = self.config["threshold"]
        self.transform = transforms.Compose([
            transforms.Resize(
                (self.config["input_height"], self.config["input_width"]),
                interpolation=transforms.InterpolationMode[self.config["interpolation"]],
                antialias=self.config["antialias"],
            ),
            transforms.ToTensor(),
            transforms.Normalize(
                self.config["normalization_mean"],
                self.config["normalization_std"],
            ),
        ])

        with (artifact_dir / MODEL_FILENAME).open("rb") as model_file:
            self.artifact_sha256 = file_digest(model_file, "sha256").hexdigest()
            if self.artifact_sha256 != hashes.get(MODEL_FILENAME):
                raise ValueError(f"Artifact checksum mismatch or missing manifest entry for {MODEL_FILENAME}")
            model_file.seek(0)
            self.model = torch.jit.load(model_file, map_location="cpu").eval()

    def preprocess(self, source: ImageSource) -> torch.Tensor:
        with Image.open(source) as image:
            return self.transform(image.convert("RGB"))

    @torch.inference_mode()
    def predict_batch(self, sources: Iterable[ImageSource]) -> list[Prediction]:
        remaining = iter(sources)
        results = []
        while batch := list(islice(remaining, self.batch_size)):
            images = torch.stack([self.preprocess(source) for source in batch])
            logits = self.model(images)
            if logits.shape != (len(batch), 1) or not torch.isfinite(logits).all():
                raise FloatingPointError("Invalid model output")

            for score in logits.sigmoid().flatten().tolist():
                predicted_class = int(score >= self.threshold)
                results.append(Prediction(
                    predicted_class=predicted_class,
                    label=self.config["class_mapping"][str(predicted_class)],
                    defect_probability=score,
                    threshold=self.threshold,
                ))
        return results

    def predict(self, source: ImageSource) -> Prediction:
        return self.predict_batch([source])[0]
