import modelConfig from '../../../artifacts/config.json'

export const model = {
  name: modelConfig.model_name,
  version: modelConfig.model_version,
  threshold: modelConfig.threshold,
  dimensions: `${modelConfig.input_height} × ${modelConfig.input_width}`,
  testSamples: modelConfig.test_metrics.samples,
}

const formatPercent = new Intl.NumberFormat('en', {
  style: 'percent',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export const evaluationMetrics = [
  ['Accuracy', formatPercent.format(modelConfig.test_metrics.accuracy)],
  ['Precision', formatPercent.format(modelConfig.test_metrics.precision)],
  ['Recall', formatPercent.format(modelConfig.test_metrics.recall)],
  ['ROC-AUC', modelConfig.test_metrics.roc_auc.toFixed(4)],
]
