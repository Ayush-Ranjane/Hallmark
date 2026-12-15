from collections import OrderedDict
from hashlib import file_digest
from pathlib import Path
from typing import BinaryIO

import torch
from PIL import Image
from torch import nn
from torchvision.models import resnet18

from app.ml.predictor import EAGER_MODEL_FILENAME, TorchScriptPredictor


TARGET_LAYER = "layer4"
METHOD_VERSION = "gradcam-v1"


def load_eager_model(artifact_dir: Path, expected_hash: str) -> nn.Module:
    """Restore the Module 11 eager architecture after verifying the weights."""
    with (artifact_dir / EAGER_MODEL_FILENAME).open("rb") as checkpoint_file:
        if file_digest(checkpoint_file, "sha256").hexdigest() != expected_hash:
            raise ValueError("Eager artifact checksum mismatch")
        checkpoint_file.seek(0)
        checkpoint = torch.load(checkpoint_file, map_location="cpu", weights_only=True)

    model = resnet18(weights=None)
    model.fc = nn.Sequential(OrderedDict([
        ("fc1", nn.Linear(512, 128)),
        ("relu", nn.ReLU()),
        ("dropout", nn.Dropout(0.3)),
        ("fc2", nn.Linear(128, 1)),
    ]))
    model.load_state_dict(checkpoint["model_state_dict"])
    return model.eval().requires_grad_(False)


@torch.enable_grad()
def render_heatmap(
    model: nn.Module,
    predictor: TorchScriptPredictor,
    source: BinaryIO,
    target_class: int,
    original_size: tuple[int, int],
) -> Image.Image:
    activations = []
    target = model.get_submodule(TARGET_LAYER)

    def capture(_module: nn.Module, _inputs: tuple, output: torch.Tensor) -> None:
        activations.append(output)

    tensor = predictor.preprocess(source).unsqueeze(0).requires_grad_(True)
    with target.register_forward_hook(capture):
        logit = model(tensor).reshape(())
    if not torch.isfinite(logit):
        raise FloatingPointError("Non-finite Grad-CAM target logit")

    activation, = activations
    target_logit = logit if target_class == 1 else -logit
    gradient, = torch.autograd.grad(target_logit, activation)
    weights = gradient.mean(dim=(2, 3), keepdim=True)
    heatmap = (weights * activation.detach()).sum(dim=1).relu().squeeze(0)
    if not torch.isfinite(heatmap).all():
        raise FloatingPointError("Non-finite Grad-CAM map")
    maximum = heatmap.max()
    if maximum > 0:
        heatmap = heatmap / maximum
    pixels = (heatmap * 255).round().to(torch.uint8).numpy()
    return Image.fromarray(pixels).resize(original_size, resample=Image.Resampling.BILINEAR)
