from math import inf, nextafter
from unittest.mock import Mock

import pytest
import torch

from app.ml.predictor import MODEL_CONTRACT, TorchScriptPredictor


def test_exact_threshold_and_output_order_across_minibatches(monkeypatch):
    predictor = TorchScriptPredictor.__new__(TorchScriptPredictor)
    predictor.config = MODEL_CONTRACT
    predictor.threshold = MODEL_CONTRACT["threshold"]
    predictor.batch_size = 2
    boundary = predictor.threshold
    expected = [nextafter(boundary, -inf), boundary, nextafter(boundary, inf)]
    scores = torch.tensor(expected, dtype=torch.float64)
    sigmoid = Mock(side_effect=[scores[:2, None], scores[2:, None]])
    monkeypatch.setattr(torch.Tensor, "sigmoid", sigmoid)
    predictor.model = Mock(side_effect=[torch.zeros((2, 1)), torch.zeros((1, 1))])
    predictor.preprocess = Mock(return_value=torch.zeros((3, 2, 2)))

    results = predictor.predict_batch(iter(["below.png", "equal.png", "above.png"]))

    assert [result.predicted_class for result in results] == [0, 1, 1]
    assert [result.label for result in results] == ["Non-defective", "Defective", "Defective"]
    assert [result.defect_probability for result in results] == expected
    assert sigmoid.call_count == 2
    assert [call.args[0].shape[0] for call in predictor.model.call_args_list] == [2, 1]
    assert [call.args[0] for call in predictor.preprocess.call_args_list] == ["below.png", "equal.png", "above.png"]


def test_zero_logit_maps_to_half_probability():
    predictor = TorchScriptPredictor.__new__(TorchScriptPredictor)
    predictor.config = MODEL_CONTRACT
    predictor.threshold = MODEL_CONTRACT["threshold"]
    predictor.batch_size = 1
    predictor.model = Mock(return_value=torch.zeros((1, 1)))
    predictor.preprocess = Mock(return_value=torch.zeros((3, 2, 2)))

    result = predictor.predict("synthetic.png")

    assert result.defect_probability == 0.5
    assert result.predicted_class == 1


@pytest.mark.parametrize("logits", [torch.tensor([[float("nan")]]), torch.tensor([1.0])])
def test_rejects_invalid_logit_output(logits):
    predictor = TorchScriptPredictor.__new__(TorchScriptPredictor)
    predictor.batch_size = 1
    predictor.model = Mock(return_value=logits)
    predictor.preprocess = Mock(return_value=torch.zeros((3, 2, 2)))

    with pytest.raises(FloatingPointError, match="Invalid model output"):
        predictor.predict("synthetic.png")
