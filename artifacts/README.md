# Severstal Steel Defect Detection

## Model
- Architecture: ResNet18
- Input: RGB, 128 x 800
- Classification: Binary
- Threshold: 0.16132855415344238

## Independent Test Performance
- Accuracy: 96.45%
- Precision: 95.34%
- Recall: 98.10%
- F1-score: 96.70%
- ROC-AUC: 0.991915

## Installation
pip install -r requirements.txt

## Files
- predictor.py: Standalone inference engine
- config.json: Model and preprocessing configuration
- steel_defect_resnet18.pth: Trained weights
- steel_defect_resnet18.pt: TorchScript model

## Limitations
- Binary classification only.
- Small defects remain more difficult to detect.
- Probability scores are not explicitly calibrated.
- External industrial validation is required before production use.
