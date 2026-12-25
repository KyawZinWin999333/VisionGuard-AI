import { useEffect, useState } from 'react'
import {
  Activity, ArrowRight, ChartColumn, Cpu, Database, RefreshCw,
  ShieldCheck, TriangleAlert,
} from 'lucide-react'
import { NavLink } from 'react-router'
import { api } from '../api'
import { modelPerformance as report } from '../data/modelPerformance'
import './ModelPerformance.css'

type ModelMetadata = {
  architecture: string
  model_file: string
  weights_available: boolean
  inference_size: number
  supported_inference_sizes: number[]
  classes: Record<string, string>
  disclaimer: string
}

type HistorySummary = {
  sessions_total: number
  frames_processed: number
  timed_sessions: number
  aggregate_pipeline_fps: number | null
  worker_frame_observations: number
}

type RemoteData = {
  model: ModelMetadata | null
  history: HistorySummary | null
}

function format(value: number | null | undefined, digits?: number) {
  if (value == null || !Number.isFinite(value)) return '—'
  return digits === undefined ? value.toLocaleString('en-US') : value.toFixed(digits)
}

function pct(value: number) { return value.toFixed(1) + '%' }
function pp(value: number) { return (value > 0 ? '+' : '') + value.toFixed(1) + ' pp' }

function Notice({ children }: { children: string }) {
  return <div className="model-notice" role="status"><TriangleAlert size={17} /><span>{children}</span></div>
}

function PairBars({ baseline, selected, label }: { baseline: number; selected: number; label: string }) {
  return (
    <div className="model-pair" aria-label={`${label}: V1 ${pct(baseline)}, V2-A ${pct(selected)}`}>
      <div className="model-bar-row">
        <span>V1</span><div className="model-bar-track"><i className="model-bar-baseline" style={{ width: pct(baseline) }} /></div><strong>{pct(baseline)}</strong>
      </div>
      <div className="model-bar-row">
        <span>V2-A</span><div className="model-bar-track"><i className="model-bar-selected" style={{ width: pct(selected) }} /></div><strong>{pct(selected)}</strong>
      </div>
    </div>
  )
}

export default function ModelPerformance() {
  const [remote, setRemote] = useState<RemoteData | null>(null)
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const config = { signal: controller.signal, timeout: 7000 }
    void Promise.allSettled([
      api.get<ModelMetadata>('/model', config),
      api.get<HistorySummary>('/analytics/summary', config),
    ]).then(([model, history]) => {
      if (controller.signal.aborted) return
      setRemote({
        model: model.status === 'fulfilled' ? model.value.data : null,
        history: history.status === 'fulfilled' ? history.value.data : null,
      })
    })
    return () => controller.abort()
  }, [revision])

  function refresh() {
    setRemote(null)
    setRevision(previous => previous + 1)
  }

  const model = remote?.model
  const history = remote?.history
  const mismatch = !!model && model.model_file !== report.modelFile
  const benchmarkMaximum = Math.max(...report.benchmarks.map(item => item.pipeline_fps))
  const aggregateMetrics = report.pairedMetrics.slice(0, 4)
  const violationRecall = report.pairedMetrics.filter(item => item.label === 'No helmet recall' || item.label === 'No vest recall')
  const historyCards = [
    { label: 'Aggregate pipeline FPS', value: format(history?.aggregate_pipeline_fps, 2), icon: Activity },
    { label: 'Timed sessions', value: format(history?.timed_sessions), icon: ChartColumn },
    { label: 'Processed frames', value: format(history?.frames_processed), icon: Database },
    { label: 'Recorded sessions', value: format(history?.sessions_total), icon: Database },
  ]
  const timingRows = [
    { label: 'Mean inference (ms)', values: report.benchmarks.map(b => format(b.inference_ms.mean, 3)) },
    { label: 'P95 inference (ms)', values: report.benchmarks.map(b => format(b.inference_ms.p95, 3)) },
    { label: 'Mean service (ms)', values: report.benchmarks.map(b => format(b.service_ms.mean, 3)) },
    { label: 'P95 service (ms)', values: report.benchmarks.map(b => format(b.service_ms.p95, 3)) },
    { label: 'Mean pipeline (ms)', values: report.benchmarks.map(b => format(b.pipeline_ms.mean, 3)) },
    { label: 'P95 pipeline (ms)', values: report.benchmarks.map(b => format(b.pipeline_ms.p95, 3)) },
    { label: 'Peak allocated CUDA memory (MiB)', values: report.benchmarks.map(b => format(b.gpu_memory_mib.peak_allocated, 3)) },
    { label: 'Peak reserved CUDA memory (MiB)', values: report.benchmarks.map(b => format(b.gpu_memory_mib.peak_reserved, 1)) },
    { label: 'Measured frames', values: report.benchmarks.map(b => format(b.total_measured_frames)) },
  ]

  return (
    <div className="page model-page">
      <div className="page-heading">
        <div><h1>AI Model Performance</h1><p>Detector evaluation, model selection and observed runtime performance.</p></div>
        <button type="button" onClick={refresh} className="secondary-button" disabled={remote === null}><RefreshCw size={16} />{remote === null ? 'Loading…' : 'Refresh backend data'}</button>
      </div>

      <section className="panel model-identity">
        <div className="model-identity-head">
          <div className="model-identity-icon"><Cpu size={26} /></div>
          <div>
            <h2>{model?.architecture ?? report.evaluatedModel}</h2>
            <p>{model ? 'Backend-reported model configuration' : 'Evaluated checkpoint (historical snapshot)'}</p>
          </div>
          <span className={`model-pill ${model?.weights_available ? 'model-pill-green' : model ? 'model-pill-red' : 'model-pill-neutral'}`}>
            {model ? model.weights_available ? 'Weights available' : 'Weights unavailable' : remote === null ? 'Checking model' : 'Backend metadata unavailable'}
          </span>
        </div>
        <div className="model-identity-grid">
          <div><span>Model file</span><strong className="model-file">{model?.model_file ?? report.modelFile}</strong></div>
          <div><span>Default inference</span><strong>{model ? model.inference_size + ' px' : 'Not verified'}</strong></div>
          <div><span>Supported resolutions</span><strong>{model?.supported_inference_sizes.map(size => size + ' px').join(' / ') ?? 'Not verified'}</strong></div>
          <div><span>Detection classes</span><strong>{model ? Object.keys(model.classes).length : 'Not verified'}</strong></div>
        </div>
        {model && <div className="model-class-list">{Object.entries(model.classes).map(([id, name]) => <span key={id}><small>{id}</small>{name.replaceAll('_', ' ')}</span>)}</div>}
        {mismatch && <Notice>The backend reports a different model file. The historical evaluation below applies only to the documented V2-A checkpoint.</Notice>}
        {remote && !model && <Notice>Could not retrieve current model metadata. Historical measurements below remain available.</Notice>}
        {model && !model.weights_available && <Notice>The backend reports that its weights file is unavailable. Performance records below describe earlier tests, not current inference readiness.</Notice>}
      </section>

      <section className="model-section">
        <div className="model-heading">
          <div><h2>Detector Accuracy</h2><p>Day 2 paired test comparison · V2-A at 960 px vs V1 at 640 px</p></div>
          <span className="model-tag">{report.testImages} test images · {format(report.testInstances)} instances · batch {report.testBatch}</span>
        </div>
        <div className="model-metrics">
          {aggregateMetrics.map(metric => (
            <article className="panel model-metric" key={metric.label}>
              <div className="model-metric-top"><span>{metric.label}</span><ChartColumn size={17} /></div>
              <strong>{pct(metric.selected)}</strong>
              <div className="model-metric-bottom"><span className={metric.delta >= 0 ? 'model-positive' : 'model-negative'}>{pp(metric.delta)}</span><small>vs V1 {pct(metric.baseline)}</small></div>
            </article>
          ))}
        </div>
        <div className="model-two-col">
          <article className="panel">
            <div className="section-heading"><h2>Overall Test Comparison</h2><p>Metrics on the same reported original test split.</p></div>
            <div className="model-bar-legend"><span><i className="model-bar-baseline" />V1 · 640 px</span><span><i className="model-bar-selected" />V2-A · 960 px</span></div>
            <div className="model-chart">
              {aggregateMetrics.map(metric => <div className="model-chart-group" key={metric.label}><h3>{metric.label}</h3><PairBars label={metric.label} baseline={metric.baseline} selected={metric.selected} /></div>)}
            </div>
          </article>
          <article className="panel">
            <div className="section-heading"><h2>Missing PPE Recall</h2><p>Detection of absent equipment in annotated test images.</p></div>
            <div className="model-chart">
              {violationRecall.map(metric => (
                <div className="model-recall-block" key={metric.label}>
                  <div className="model-recall-head"><h3>{metric.label}</h3><strong>{pct(metric.selected)}</strong><span className="model-positive">{pp(metric.delta)}</span></div>
                  <PairBars label={metric.label} baseline={metric.baseline} selected={metric.selected} />
                  <p>V2-A missed a share of annotated examples; this model cannot independently establish compliance.</p>
                </div>
              ))}
            </div>
            <div className="model-inline-note"><ShieldCheck size={17} />Missing-PPE recall is a detector metric, not an incident detection rate.</div>
          </article>
        </div>
        <article className="panel">
          <div className="section-heading"><h2>Per-class Test mAP50</h2><p>Class-level performance from the paired Day 2 test comparison.</p></div>
          <div className="model-table-scroll">
            <table className="model-table">
              <thead><tr><th>Class</th><th>Test instances</th><th>V1 at 640</th><th>V2-A at 960</th><th>Change</th></tr></thead>
              <tbody>{report.classMetrics.map(item => <tr key={item.label}><td>{item.label}</td><td>{format(item.instances)}</td><td>{pct(item.baseline)}</td><td className="model-highlight">{pct(item.selected)}</td><td className="model-positive">{pp(item.selected - item.baseline)}</td></tr>)}</tbody>
            </table>
          </div>
          <p className="model-note">mAP50 measures average precision at an intersection-over-union threshold of 0.50. mAP50–95 averages multiple stricter IoU thresholds. Values are rounded as in the checkpoint.</p>
        </article>
      </section>

      <section className="panel">
        <div className="section-heading"><h2>Model Selection Experiments</h2><p>Day 2 validation split · {report.validationImages} original validation images</p></div>
        <div className="model-table-scroll">
          <table className="model-table model-validation-table">
            <thead><tr><th>Metric</th>{report.validationModels.map(name => <th key={name} className={name === 'V2-A' ? 'model-selected-column' : undefined}>{name}{name === 'V2-A' && <small>Selected</small>}</th>)}</tr></thead>
            <tbody>{report.validationMetrics.map(metric => <tr key={metric.label}><td>{metric.label}</td>{metric.values.map((value, index) => <td key={report.validationModels[index]} className={report.validationModels[index] === 'V2-A' ? 'model-selected-column' : undefined}>{pct(value)}</td>)}</tr>)}</tbody>
          </table>
        </div>
        <p className="model-note">V2-A was selected based on validation recall, especially missing-vest recall. V2-B used training-only oversampling; V2-C added selected external training examples. Dataset sizes and training iteration counts differ, so this is not a controlled single-factor ablation.</p>
      </section>

      <section className="model-section">
        <div className="model-heading"><div><h2>Resolution Benchmark</h2><p>Day 3 detection-only video pipeline · same selected V2-A weights</p></div><span className="model-tag">Historical measurements</span></div>
        <div className="model-two-col">
          {report.benchmarks.map(benchmark => (
            <article className="panel model-benchmark-card" key={benchmark.imgsz}>
              <div className="model-benchmark-head"><div><span>Inference resolution</span><h3>{benchmark.imgsz} px</h3></div>{benchmark.imgsz === 960 && <span className="model-pill model-pill-green">Default</span>}</div>
              <div className="model-benchmark-fps"><strong>{format(benchmark.pipeline_fps, 2)}</strong><span>FPS · detection pipeline</span></div>
              <div className="model-bar-track model-benchmark-track"><i className={benchmark.imgsz === 960 ? 'model-bar-selected' : 'model-bar-baseline'} style={{ width: (benchmark.pipeline_fps / benchmarkMaximum * 100) + '%' }} /></div>
              <div className="model-bench-mini">
                <div><span>Mean inference</span><strong>{format(benchmark.inference_ms.mean, 2)} ms</strong></div>
                <div><span>P95 pipeline</span><strong>{format(benchmark.pipeline_ms.p95, 2)} ms</strong></div>
                <div><span>Peak allocated</span><strong>{format(benchmark.gpu_memory_mib.peak_allocated, 2)} MiB</strong></div>
              </div>
              <div className="model-run-line"><span>Runs (FPS)</span>{benchmark.runs.map(run => <strong key={run.run}>{format(run.pipeline_fps, 2)}</strong>)}</div>
            </article>
          ))}
        </div>
        <article className="panel">
          <div className="section-heading"><h2>Latency and Memory</h2><p>Same source checksum, detection confidence 0.25, 20 warm-up frames, 3 repeated runs per resolution.</p></div>
          <div className="model-table-scroll">
            <table className="model-table">
              <thead><tr><th>Measurement</th>{report.benchmarks.map(benchmark => <th key={benchmark.imgsz}>{benchmark.imgsz} px</th>)}</tr></thead>
              <tbody>{timingRows.map(row => <tr key={row.label}><td>{row.label}</td>{row.values.map((value, index) => <td key={report.benchmarks[index].imgsz}>{value}</td>)}</tr>)}</tbody>
            </table>
          </div>
          <p className="model-note">The benchmark covers video capture, PPE detection and detection visualization; it excludes tracking, temporal compliance, database persistence and MJPEG streaming. P95 is the 95th-percentile latency. Allocated/reserved memory is PyTorch CUDA memory, not total GPU memory usage. The observed FPS difference is small relative to run-to-run variability; it does not establish that 960 is faster.</p>
          <div className="model-environment">
            {report.benchmarks.slice(0,1).map(benchmark => <div key={benchmark.model}><span>Benchmark environment</span><strong>{benchmark.gpu}</strong><small>PyTorch {benchmark.pytorch} · Ultralytics {benchmark.ultralytics} · OpenCV {benchmark.opencv} · {benchmark.source}</small></div>)}
          </div>
        </article>
      </section>

      <section className="model-section">
        <div className="model-heading"><div><h2>Recorded Monitoring Performance</h2><p>All persisted session statistics returned by the backend, across configurations.</p></div><NavLink to="/history" className="model-text-link">Session history <ArrowRight size={15} /></NavLink></div>
        {remote && !history && <Notice>Historical monitoring statistics are unavailable. Refresh backend data to retry.</Notice>}
        <div className="model-metrics">
          {historyCards.map(({ label, value, icon: Icon }) => <article className="panel model-metric" key={label}><div className="model-metric-top"><span>{label}</span><Icon size={17} /></div><strong>{value}</strong><small>{history ? 'From database' : 'Not loaded'}</small></article>)}
        </div>
        <div className="model-inline-note"><Activity size={18} />Aggregate pipeline FPS is total frames from timed sessions divided by their total processing time. Historical sessions can include different source types, inference settings and pipeline stages; these results are not controlled benchmark comparisons.</div>
      </section>

      <section className="panel model-methodology">
        <div className="section-heading"><h2>Evaluation Methodology &amp; Limitations</h2><p>Interpret these results within the scope of the current prototype.</p></div>
        <ul>
          <li>The paired test comparison uses the reported 202-image original test split, batch 2 and different inference resolutions. The improvement cannot be attributed to fine-tuning alone.</li>
          <li>The test split was examined during development; an untouched independent real-world holdout is required for an unbiased final assessment.</li>
          <li>Batch-2 inference timings were {report.testBatchInferenceMs.baseline.toFixed(1)} ms/image for V1 and {report.testBatchInferenceMs.selected.toFixed(1)} ms/image for V2-A; these are not live pipeline FPS.</li>
          <li>Model weights availability means the server reports the file exists, not that CUDA inference or deployment readiness has been independently established.</li>
          <li>Missing-PPE recall remains limited. Detection outputs cannot establish complete PPE compliance or replace a human safety professional.</li>
        </ul>
        <details className="model-source-details">
          <summary>Report sources and baseline reconciliation</summary>
          <ul>
            <li><code>reports/day2_checkpoint.md</code> — selected model, paired rounded validation and test results.</li>
            <li><code>reports/day3_benchmark_640.json</code> and <code>reports/day3_benchmark_960.json</code> — detection benchmarks.</li>
            <li><code>reports/test_evaluation.json</code> — separate standalone V1 baseline test artifact. Its values differ slightly from the paired checkpoint, so they are not substituted into the paired comparison.</li>
          </ul>
          <div className="model-baseline-artifact">
            <div><span>Standalone V1 precision</span><strong>{(report.baselineArtifact.metrics.precision * 100).toFixed(2)}%</strong></div>
            <div><span>Standalone V1 recall</span><strong>{(report.baselineArtifact.metrics.recall * 100).toFixed(2)}%</strong></div>
            <div><span>Standalone V1 mAP50</span><strong>{(report.baselineArtifact.metrics.mAP50 * 100).toFixed(2)}%</strong></div>
            <div><span>Standalone V1 mAP50–95</span><strong>{(report.baselineArtifact.metrics.mAP50_95 * 100).toFixed(2)}%</strong></div>
          </div>
          <p className="model-note">Evaluation and benchmark data are a bundled, historical snapshot. Refresh updates only model metadata and database session statistics.</p>
        </details>
      </section>
      <div className="panel model-disclaimer"><ShieldCheck size={20} /><span>{model?.disclaimer ?? 'Safety decision-support prototype. Human review is required.'}</span></div>
    </div>
  )
}
