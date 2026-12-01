/** Five segments, each worth 0.2 of the 0–1 completeness score. The one distinctive element of the UI. */
export default function QualityMeter({ score }: { score: number }) {
  const filled = score * 5
  const tone = score >= 0.7 ? 'bg-ok' : score >= 0.4 ? 'bg-amber-signal' : 'bg-danger'
  return (
    <div className="flex items-center gap-2" title={`Data quality ${(score * 100).toFixed(0)}%`}>
      <div className="flex gap-0.5" role="img" aria-label={`Data quality ${(score * 100).toFixed(0)} percent`}>
        {[0, 1, 2, 3, 4].map((i) => {
          const part = Math.max(0, Math.min(1, filled - i))
          return (
            <span key={i} className="relative h-3.5 w-2 overflow-hidden rounded-sm bg-paper-line">
              <span className={`absolute inset-x-0 bottom-0 ${tone}`} style={{ height: `${part * 100}%` }} />
            </span>
          )
        })}
      </div>
      <span className="w-8 text-xs text-ink-soft">{(score * 100).toFixed(0)}%</span>
    </div>
  )
}
