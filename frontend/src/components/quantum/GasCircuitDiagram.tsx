import type { ProblemConfiguration } from '@/types'
import { bitsPerCourse } from '@/lib/problemSize'
import type { GasRoundResult } from '@/types'

export type GasCircuitStep = 'initialize' | 'oracle' | 'diffusion' | 'repeat' | 'measure' | 'adaptive'

const ROW = 48
const TOP = 62
const LEFT = 214

/** Compact logical view of one GAS round; the backend does not return a decomposed circuit. */
export default function GasCircuitDiagram({ config, dataQubits, costQubits, round, active }: {
  config: ProblemConfiguration
  dataQubits: number
  costQubits: number | null
  round?: GasRoundResult
  active: GasCircuitStep | null
}) {
  if (dataQubits < 1) return <p className="text-sm text-muted">Define courses and time slots to draw the GAS circuit.</p>

  type Wire = { kind: 'data'; index: number } | { kind: 'gap' } | { kind: 'cost' }
  const dataRows: Wire[] = dataQubits <= 6
    ? Array.from({ length: dataQubits }, (_, index) => ({ kind: 'data' as const, index }))
    : [
        { kind: 'data', index: 0 }, { kind: 'data', index: 1 }, { kind: 'gap' },
        { kind: 'data', index: dataQubits - 2 }, { kind: 'data', index: dataQubits - 1 },
      ]
  const rows: Wire[] = [...dataRows, { kind: 'cost' }]
  const y = (row: number) => TOP + row * ROW
  const height = TOP + rows.length * ROW + 50
  const dataBottom = y(dataRows.length - 1)
  const bodyTop = y(0) - 22
  const bodyBottom = y(rows.length - 1) + 22
  const bodyHeight = bodyBottom - bodyTop
  const xH = LEFT + 46
  const xLoop = xH + 58
  const xOracle = xLoop + 16
  const xDiffusion = xOracle + 110
  const xMeasure = xDiffusion + 110
  const width = xMeasure + 80
  const hasIterations = round ? round.iterations > 0 : true
  const dim = (step: GasCircuitStep) => active && active !== step && active !== 'adaptive' ? 0.28 : 1
  const b = bitsPerCourse(config)
  const dataLabel = (index: number) => {
    const course = config.courses[Math.floor(index / b)]
    return `q${index}${course ? ` · ${course.id}[${b - 1 - (index % b)}]` : ''}`
  }
  const costLabel = `cost · ${costQubits ?? 'm'} qubits`
  const classicalLabel = `c[0..${dataQubits - 1}]`
  const labelWidth = (text: string) => text.length * 6.6
  const visibleLabels = [
    ...dataRows.flatMap((wire) => wire.kind === 'data' ? [dataLabel(wire.index)] : []),
    costLabel,
    classicalLabel,
  ]
  const contentLeft = Math.min(
    ...visibleLabels.map((label) => (label === classicalLabel ? xMeasure - 10 : LEFT - 14) - labelWidth(label)),
    LEFT + 6,
  )
  const contentRight = width - 14
  const viewBoxWidth = Math.max(width, contentRight - contentLeft + 48)
  const viewBoxOffset = (contentLeft + contentRight - viewBoxWidth) / 2
  const thresholdLabel = round ? `y = ${round.threshold}` : 'y = current threshold'
  const iterationsLabel = round ? `k = ${round.iterations}` : 'repeat k times'

  return (
    <div className="overflow-x-auto">
      <svg viewBox={`${viewBoxOffset} 0 ${viewBoxWidth} ${height}`} className="mx-auto block h-auto w-full min-w-[680px]" role="img"
        aria-label={`GAS circuit${round ? ` for round ${round.round}` : ''} with ${dataQubits} data qubits and ${costQubits ?? 'm'} cost qubits`}>
        {rows.map((wire, index) => wire.kind === 'gap' ? (
          <text key="data-gap" x={LEFT - 14} y={y(index) + 5} textAnchor="end" fontSize="16" fill="#64748B">⋮</text>
        ) : (
          <g key={wire.kind === 'data' ? `data-${wire.index}` : 'cost-register'}>
            <text x={LEFT - 14} y={y(index) + 4} textAnchor="end" fontSize="11" fill="#172033" fontFamily="ui-monospace, monospace">
              {wire.kind === 'data' ? dataLabel(wire.index) : costLabel}
            </text>
            <text x={LEFT + 6} y={y(index) + 4} fontSize="10" fill="#64748B" fontFamily="ui-monospace, monospace">|0⟩</text>
            <line x1={LEFT + 28} x2={width - 14} y1={y(index)} y2={y(index)} stroke="#C9D3E6" />
          </g>
        ))}
        <g opacity={dim('initialize')}>
          {dataRows.map((wire, index) => wire.kind === 'data' && (
            <g key={wire.index}>
              <rect x={xH} y={y(index) - 14} width="28" height="28" rx="5" fill="#315FE8" />
              <text x={xH + 14} y={y(index) + 5} textAnchor="middle" fontSize="13" fontWeight="600" fill="#fff">H</text>
            </g>
          ))}
          <text x={xH + 14} y={TOP - 28} textAnchor="middle" fontSize="10" fill="#64748B">Initialize</text>
        </g>
        {hasIterations ? (
          <>
            <g opacity={dim('repeat')}>
              <rect x={xLoop} y={bodyTop} width={xDiffusion + 94 - xLoop} height={bodyHeight} rx="8" fill="none" stroke="#8065E8" strokeDasharray="5 4" />
              <text x={xLoop + 6} y={bodyTop - 7} fontSize="11" fontWeight="600" fill="#7154C8">GAS amplification loop · {iterationsLabel}</text>
            </g>
            <g opacity={dim('oracle')}>
              <rect x={xOracle} y={bodyTop + 10} width="96" height={bodyHeight - 20} rx="6" fill="#8065E8" />
              <text x={xOracle + 48} y={bodyTop + bodyHeight / 2 - 7} textAnchor="middle" fontSize="12" fontWeight="600" fill="#fff">Threshold</text>
              <text x={xOracle + 48} y={bodyTop + bodyHeight / 2 + 9} textAnchor="middle" fontSize="10" fill="#E5DEFC">oracle Uᵧ</text>
            </g>
            <g opacity={dim('diffusion')}>
              <rect x={xDiffusion} y={y(0) - 18} width="94" height={dataBottom - y(0) + 36} rx="6" fill="#2F9BCF" />
              <text x={xDiffusion + 47} y={y(0) + (dataBottom - y(0)) / 2 - 4} textAnchor="middle" fontSize="12" fontWeight="600" fill="#fff">Diffusion</text>
              <text x={xDiffusion + 47} y={y(0) + (dataBottom - y(0)) / 2 + 12} textAnchor="middle" fontSize="10" fill="#DDF1FA">data register</text>
            </g>
          </>
        ) : (
          <text x={xLoop} y={y(0) - 20} fontSize="11" fill="#64748B">k = 0 · sample the initial superposition</text>
        )}
        <g opacity={dim('measure')}>
          {dataRows.map((wire, index) => wire.kind === 'data' && (
            <g key={wire.index}>
              <rect x={xMeasure} y={y(index) - 14} width="30" height="28" rx="5" fill="#fff" stroke="#172033" />
              <path d={`M ${xMeasure + 6} ${y(index) + 6} A 9 9 0 0 1 ${xMeasure + 24} ${y(index) + 6}`} fill="none" stroke="#172033" />
              <line x1={xMeasure + 15} y1={y(index) + 6} x2={xMeasure + 22} y2={y(index) - 6} stroke="#172033" />
            </g>
          ))}
          <line x1={xMeasure - 4} x2={width - 14} y1={height - 24} y2={height - 24} stroke="#172033" />
          <line x1={xMeasure - 4} x2={width - 14} y1={height - 20} y2={height - 20} stroke="#172033" />
          <text x={xMeasure - 10} y={height - 19} textAnchor="end" fontSize="11" fill="#172033" fontFamily="ui-monospace, monospace">{classicalLabel}</text>
        </g>
        <text x={xOracle + 48} y={bodyBottom + 18} textAnchor="middle" fontSize="10" fill="#64748B">{thresholdLabel}</text>
        <text x={xMeasure + 15} y={bodyBottom + 18} textAnchor="middle" fontSize="10" fill="#64748B">one shot</text>
      </svg>
    </div>
  )
}
