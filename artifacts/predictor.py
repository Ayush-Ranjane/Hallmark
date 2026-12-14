
import json
from pathlib import Path
from collections import OrderedDict

import torch
import torch.nn as nn
from torchvision import transforms
from torchvision.models import resnet18
from PIL import Image


class SteelDefectPredictor:

    def __init__(self, model_path, config_path, device=None):

        with open(config_path) as f:
            self.config = json.load(f)

        self.device = torch.device(
            device or (
                "cuda" if torch.cuda.is_available()
                else "cpu"
            )
        )

        self.threshold = float(self.config["threshold"])

        self.model = resnet18(weights=None)

        self.model.fc = nn.Sequential(
            OrderedDict([
                ("fc1", nn.Linear(512, 128)),
                ("relu", nn.ReLU()),
                ("dropout", nn.Dropout(0.3)),
                ("fc2", nn.Linear(128, 1))
            ])
        )

        checkpoint = torch.load(
            model_path,
            map_location="cpu",
            weights_only=True
        )

        self.model.load_state_dict(
            checkpoint["model_state_dict"]
        )

        self.model.to(self.device).eval()

        self.transform = transforms.Compose([
            transforms.Resize(
                (
                    self.config["input_height"],
                    self.config["input_width"]
                ),
                interpolation=getattr(
                    transforms.InterpolationMode,
                    self.config["interpolation"]
                ),
                antialias=self.config["antialias"]
            ),
            transforms.ToTensor(),
            transforms.Normalize(
                self.config["normalization_mean"],
                self.config["normalization_std"]
            )
        ])

    def preprocess(self, image_path):

        with Image.open(image_path) as image:
            return self.transform(image.convert("RGB"))

    @torch.inference_mode()
    def predict_batch(self, image_paths, batch_size=16):

        if batch_size < 1:
            raise ValueError("Batch size must be positive.")

        image_paths = list(image_paths)
        results = []

        for start in range(0, len(image_paths), batch_size):

            paths = image_paths[start:start + batch_size]

            images = torch.stack([
                self.preprocess(path)
                for path in paths
            ]).to(self.device)

            logits = self.model(images).reshape(-1)

            if not torch.isfinite(logits).all():
                raise FloatingPointError("Invalid model output.")

            probabilities = torch.sigmoid(logits).cpu().tolist()

            for path, probability in zip(paths, probabilities):

                prediction = int(probability >= self.threshold)

                results.append({
                    "image": str(path),
                    "prediction": prediction,
                    "class_name": self.config["class_mapping"][
                        str(prediction)
                    ],
                    "defect_probability": float(probability),
                    "threshold": self.threshold
                })

        return results

    def predict(self, image_path):

        return self.predict_batch(
            [image_path],
            batch_size=1
        )[0]
