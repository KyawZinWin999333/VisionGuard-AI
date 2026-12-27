
import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import {
  Image as ImageIcon,
  UploadCloud,
  ScanLine,
  RotateCcw,
  TriangleAlert,
  LoaderCircle,
} from 'lucide-react'
import { api } from '../api'
import './ImageAnalysis.css'

type Detection = {
  class_id: number
  class_name: string
  confidence: number
  bbox: [number, number, number, number]
}

type DetectionResponse = {
  model_file: string
  inference_size: number
  confidence_threshold: number
  width: number
  height: number
  detection_count: number
  detections: Detection[]
  timings: {
    preprocess_ms: number | null
    inference_ms: number | null
    postprocess_ms: number | null
    service_ms: number
  }
  temporal_incident_created?: boolean
  note: string
}

type Preview = {
  file: File
  url: string
}

const MAX_FILE_SIZE = 8 * 1024 * 1024
const MAX_DIMENSION = 4096

function classLabel(name: string) {
  const labels: Record<string, string> = {
    Person: 'Person',
    helmet: 'Helmet',
    vest: 'Safety vest',
    no_helmet: 'Missing helmet',
    no_vest: 'Missing vest',
  }

  return labels[name] ?? name
}

function classColor(name: string) {
  if (name === 'no_helmet' || name === 'no_vest') return '#EF4444'
  if (name === 'helmet') return '#22C55E'
  if (name === 'vest') return '#2DD4BF'
  return '#3B82F6'
}

function DetectionOverlay({ result }: { result: DetectionResponse }) {
  const fontSize = Math.max(13, Math.round(result.width / 55))
  const labelHeight = fontSize * 1.5
  const placedLabels: { left: number; top: number; right: number; bottom: number }[] = []

  return (
    <svg
      className="detection-overlay"
      viewBox={`0 0 ${result.width} ${result.height}`}
      preserveAspectRatio="none"
      aria-label="AI detection bounding boxes"
    >
      {result.detections.map((detection, index) => {
        const [rawX1, rawY1, rawX2, rawY2] = detection.bbox

        const x1 = Math.max(0, Math.min(result.width, rawX1))
        const y1 = Math.max(0, Math.min(result.height, rawY1))
        const x2 = Math.max(0, Math.min(result.width, rawX2))
        const y2 = Math.max(0, Math.min(result.height, rawY2))

        if (x2 <= x1 || y2 <= y1) return null

        const color = classColor(detection.class_name)

        const label = `${classLabel(detection.class_name)} ${(detection.confidence * 100).toFixed(1)}%`

        const labelWidth = Math.min(
          result.width,
          label.length * fontSize * 0.63 + 12,
        )

        // Prefer the original anchor. Try the other box edges when a label is occupied.
        const startX = Math.min(x1, result.width - labelWidth)
        const endX = Math.max(0, x2 - labelWidth)
        const lastY = Math.max(0, result.height - labelHeight)
        let labelX = startX
        let labelY = Math.max(0, y1 - labelHeight)
        let bestOverlap = Infinity

        const rows = [y1 - labelHeight, y1, y2, y2 - labelHeight]
        for (let n = 1; n <= 3; n++) {
          const offset = n * (labelHeight + 2)
          if (y1 + offset + labelHeight <= y2) rows.push(y1 + offset)
          if (y2 - offset - labelHeight >= y1) rows.push(y2 - offset - labelHeight)
        }
        for (const row of rows) {
          const y = Math.max(0, Math.min(lastY, row))
          for (const x of [startX, endX]) {
            let overlap = 0
            for (const box of placedLabels) {
              const dx = Math.min(x + labelWidth, box.right) - Math.max(x, box.left)
              const dy = Math.min(y + labelHeight, box.bottom) - Math.max(y, box.top)
              if (dx > 0 && dy > 0) overlap += dx * dy
              if (overlap >= bestOverlap) break
            }
            if (overlap < bestOverlap) {
              labelX = x
              labelY = y
              bestOverlap = overlap
            }
            if (bestOverlap === 0) break
          }
          if (bestOverlap === 0) break
        }
        placedLabels.push({
          left: labelX, top: labelY,
          right: labelX + labelWidth, bottom: labelY + labelHeight,
        })

        return (
          <g key={index}>
            <rect
              x={x1}
              y={y1}
              width={x2 - x1}
              height={y2 - y1}
              fill="none"
              stroke={color}
              strokeWidth={2}
              vectorEffect="non-scaling-stroke"
            />

            <rect
              x={labelX}
              y={labelY}
              width={labelWidth}
              height={labelHeight}
              fill={color}
              rx={3}
            />

            <text
              x={labelX + 6}
              y={labelY + fontSize * 1.08}
              fill="#08111F"
              fontSize={fontSize}
              fontWeight={700}
            >
              {label}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

export default function ImageAnalysis() {
  const [preview, setPreview] = useState<Preview | null>(null)
  const [imageSize, setImageSize] = useState<{
    width: number
    height: number
  } | null>(null)

  const [inferenceSize, setInferenceSize] = useState(960)
  const [confidence, setConfidence] = useState(0.25)
  const [result, setResult] = useState<DetectionResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)

  const fileInput = useRef<HTMLInputElement>(null)

  const resources = useRef<{
    url: string | null
    controller: AbortController | null
  }>({
    url: null,
    controller: null,
  })

  useEffect(() => {
    const current = resources.current

    return () => {
      current.controller?.abort()

      if (current.url) {
        URL.revokeObjectURL(current.url)
      }

      current.url = null
    }
  }, [])

  function reset() {
    const current = resources.current

    current.controller?.abort()
    current.controller = null

    if (current.url) {
      URL.revokeObjectURL(current.url)
    }

    current.url = null

    setPreview(null)
    setImageSize(null)
    setResult(null)
    setError('')
    setLoading(false)
    setDragging(false)

    if (fileInput.current) {
      fileInput.current.value = ''
    }
  }

  function selectFile(file: File) {
    reset()

    if (!['image/jpeg', 'image/png'].includes(file.type)) {
      setError('Please select a valid JPEG or PNG image.')
      return
    }

    if (file.size === 0) {
      setError('The selected image is empty.')
      return
    }

    if (file.size > MAX_FILE_SIZE) {
      setError('The image exceeds the 8 MiB upload limit.')
      return
    }

    const url = URL.createObjectURL(file)

    resources.current.url = url

    setPreview({ file, url })
  }

  const dimensionsValid =
    imageSize !== null &&
    imageSize.width <= MAX_DIMENSION &&
    imageSize.height <= MAX_DIMENSION

  async function analyze() {
    if (!preview || !dimensionsValid || loading) return

    const controller = new AbortController()

    resources.current.controller = controller

    setLoading(true)
    setResult(null)
    setError('')

    const formData = new FormData()

    formData.append('file', preview.file)

    try {
      const response = await api.post<DetectionResponse>(
        '/detection/image',
        formData,
        {
          params: {
            inference_size: inferenceSize,
            confidence,
          },
          signal: controller.signal,
          timeout: 120000,
        },
      )

      if (!controller.signal.aborted) {
        setResult(response.data)
      }
    } catch (caughtError) {
      if (controller.signal.aborted) return

      if (axios.isAxiosError(caughtError)) {
        const detail = caughtError.response?.data?.detail

        setError(
          typeof detail === 'string'
            ? detail
            : 'Image analysis failed. Check the backend server and try again.',
        )
      } else {
        setError('An unexpected error occurred during image analysis.')
      }
    } finally {
      if (resources.current.controller === controller) {
        resources.current.controller = null
        setLoading(false)
      }
    }
  }

  const overlayValid =
    result !== null &&
    imageSize !== null &&
    result.width === imageSize.width &&
    result.height === imageSize.height

  const categories = result?.detections.reduce<Record<string, number>>(
    (counts, item) => {
      counts[item.class_name] = (counts[item.class_name] ?? 0) + 1
      return counts
    },
    {},
  )

  return (
    <div className="page">
      <div className="page-heading">
        <div>
          <h1>AI Image Analysis</h1>
          <p>Analyze workplace images for personal protective equipment.</p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={reset}
        >
          <RotateCcw size={16} />
          Reset analysis
        </button>
      </div>

      {error && (
        <div className="panel error-panel" role="alert">
          <TriangleAlert size={22} />
          <div>
            <strong>Image analysis notice</strong>
            <p>{error}</p>
          </div>
        </div>
      )}

      <div className="analysis-grid">
        <section className="panel">
          <div className="section-heading">
            <h2>Image Workspace</h2>
            <p>Upload an image for PPE object detection.</p>
          </div>

          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png"
            className="sr-only"
            aria-label="Select workplace image"
            onChange={event => {
              const file = event.currentTarget.files?.[0]

              if (file) {
                selectFile(file)
              }
            }}
          />

          {preview ? (
            <>
              <div className="image-stage">
                <img
                  key={preview.url}
                  src={preview.url}
                  alt="Selected workplace inspection image"
                  onLoad={event => {
                    const image = event.currentTarget

                    const dimensions = {
                      width: image.naturalWidth,
                      height: image.naturalHeight,
                    }

                    setImageSize(dimensions)

                    if (
                      dimensions.width > MAX_DIMENSION ||
                      dimensions.height > MAX_DIMENSION
                    ) {
                      setError(
                        'Maximum image dimensions are 4096 × 4096 pixels.',
                      )
                    }
                  }}
                  onError={() => {
                    setImageSize(null)
                    setError('This image could not be decoded.')
                  }}
                />

                {result && overlayValid && (
                  <DetectionOverlay result={result} />
                )}
              </div>

              <div className="image-file-information">
                <div>
                  <strong>{preview.file.name}</strong>
                  <p className="muted">
                    {(preview.file.size / 1024 / 1024).toFixed(2)} MiB
                    {imageSize &&
                      ` · ${imageSize.width} × ${imageSize.height} px`}
                  </p>
                </div>

                <button
                  type="button"
                  className="secondary-button"
                  onClick={() => fileInput.current?.click()}
                  disabled={loading}
                >
                  Change image
                </button>
              </div>

              {result && !overlayValid && (
                <p className="panel-note">
                  The displayed image dimensions differ from the API result.
                  Bounding boxes are hidden to prevent incorrect positioning.
                </p>
              )}
            </>
          ) : (
            <div
              className={`upload-zone ${dragging ? 'drag-active' : ''}`}
              onDragOver={event => {
                event.preventDefault()
                setDragging(true)
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={event => {
                event.preventDefault()
                setDragging(false)

                const file = event.dataTransfer.files[0]

                if (file) selectFile(file)
              }}
            >
              <div className="upload-icon">
                <UploadCloud size={34} />
              </div>

              <h3>Drag and drop an image here</h3>
              <p>JPEG or PNG · Maximum 8 MiB · Up to 4096 × 4096</p>

              <button
                type="button"
                className="primary-button"
                onClick={() => fileInput.current?.click()}
              >
                <ImageIcon size={17} />
                Browse files
              </button>
            </div>
          )}
        </section>

        <section className="panel">
          <div className="section-heading">
            <h2>Analysis Configuration</h2>
            <p>Configure the detection request.</p>
          </div>

          <label className="analysis-label" htmlFor="inference-size">
            Inference resolution
          </label>

          <select
            id="inference-size"
            className="analysis-select"
            value={inferenceSize}
            disabled={loading}
            onChange={event => setInferenceSize(Number(event.target.value))}
          >
            <option value={960}>960 px — Default</option>
            <option value={640}>640 px</option>
          </select>

          <div className="confidence-heading">
            <label className="analysis-label" htmlFor="confidence">
              Confidence threshold
            </label>
            <strong>{confidence.toFixed(2)}</strong>
          </div>

          <input
            id="confidence"
            type="range"
            min={0.1}
            max={1}
            step={0.05}
            value={confidence}
            disabled={loading}
            onChange={event => setConfidence(Number(event.target.value))}
          />

          <div className="range-labels">
            <span>0.10</span>
            <span>1.00</span>
          </div>

          <button
            type="button"
            className="primary-button analyze-button"
            disabled={!preview || !dimensionsValid || loading}
            onClick={() => void analyze()}
          >
            {loading ? (
              <LoaderCircle size={19} className="animate-spin" />
            ) : (
              <ScanLine size={19} />
            )}

            {loading ? 'Analyzing image...' : 'Analyze image'}
          </button>

          {loading && (
            <p role="status" className="muted">
              Waiting for the backend detection result.
            </p>
          )}

          <p className="panel-note">
            Single-image detection identifies visual PPE evidence.
            It does not determine sustained temporal violations.
          </p>
        </section>
      </div>

      {result && (
        <section className="panel">
          <div className="section-heading">
            <h2>Detection Results</h2>
            <p>
              {result.model_file} · {result.inference_size} px ·
              Threshold {result.confidence_threshold.toFixed(2)}
            </p>
          </div>

          <div className="analysis-metrics">
            <div>
              <span>Detected objects</span>
              <strong>{result.detection_count}</strong>
            </div>

            <div>
              <span>Model inference</span>
              <strong>
                {result.timings.inference_ms == null
                  ? '—'
                  : `${result.timings.inference_ms.toFixed(2)} ms`}
              </strong>
            </div>

            <div>
              <span>Total service time</span>
              <strong>
                {(result.timings.service_ms / 1000).toFixed(3)} s
              </strong>
            </div>

            <div>
              <span>Temporal incident created</span>
              <strong>
                {result.temporal_incident_created === undefined
                  ? 'Not reported'
                  : result.temporal_incident_created
                    ? 'Yes'
                    : 'No'}
              </strong>
            </div>
          </div>

          <div className="detection-categories">
            {Object.entries(categories ?? {}).map(([name, count]) => (
              <div className="category-chip" key={name}>
                <i style={{ backgroundColor: classColor(name) }} />
                {classLabel(name)}
                <strong>{count}</strong>
              </div>
            ))}
          </div>

          {result.detections.length === 0 ? (
            <p className="panel-note">
              No objects were detected at the selected threshold.
            </p>
          ) : (
            <div className="detection-table-wrapper">
              <table className="detection-table">
                <thead>
                  <tr>
                    <th>Detection</th>
                    <th>Class ID</th>
                    <th>Confidence</th>
                    <th>Bounding box (xyxy)</th>
                  </tr>
                </thead>

                <tbody>
                  {result.detections.map((detection, index) => (
                    <tr key={index}>
                      <td>
                        <span className="detection-name">
                          <i style={{ backgroundColor: classColor(detection.class_name) }} />
                          {classLabel(detection.class_name)}
                        </span>
                      </td>

                      <td>{detection.class_id}</td>

                      <td>
                        {(detection.confidence * 100).toFixed(2)}%
                      </td>

                      <td>
                        {detection.bbox.map(value => value.toFixed(1)).join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <p className="panel-note">{result.note}</p>
        </section>
      )}
    </div>
  )
}
