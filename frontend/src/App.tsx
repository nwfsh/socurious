// the page: the question box (CardBox, ported from the socurious-box.html reference) with the tagline beside it while
// it opens, and light controls next to the wordmark that fade in once the box is open (stacked below it on phones)
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import CardBox from './components/CardBox'
import { Slider } from './components/ui/slider'

const MAROON = '#53131E'
const CATEGORIES = [
  'relationships', 'family and childhood', 'career',
  'fears and insecurities', 'random everyday questions',
  'hypothetical scenarios', 'sexual', 'controversial debate', 'advice',
]

const TAGLINE = 'Curated questions to grow closer to one another.'
const GOODBYE = 'Hope to see you around again.'

// the tagline, at the largest font size where the whole sentence still fits its box (so on desktop its lines run from
// the top of the cards to the bottom). measured with an invisible copy. it slides in from the left as it fades in,
// starting ~1.3s after the box starts opening (as the box finishes turning upright)
// (sized from the tagline, so the goodbye message shows at the same size)
function FitTagline({ text = TAGLINE, delay = 1300, duration = 1800, className = '' }: {
  text?: string; delay?: number; duration?: number; className?: string
}) {
  const box = useRef<HTMLDivElement>(null)
  const probe = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState(0)
  const [leading, setLeading] = useState(1.08)
  useLayoutEffect(() => {
    const b = box.current!, pr = probe.current!
    const fit = () => {
      let best = 16
      for (let px = 16; px <= 160; px += 2) {
        pr.style.fontSize = `${px}px`
        if (pr.scrollHeight > b.clientHeight || pr.scrollWidth > b.clientWidth) break
        best = px
      }
      // if the width capped the size, spread the lines so the block still reaches the bottom (within reason)
      pr.style.fontSize = `${best}px`
      const lines = Math.max(1, Math.round(pr.scrollHeight / (best * 1.08)))
      setLeading(Math.min(1.45, Math.max(1.08, b.clientHeight / (lines * best))))
      setSize(best)
    }
    fit()
    const ro = new ResizeObserver(fit)
    ro.observe(b)
    return () => ro.disconnect()
  }, [])
  const style = { fontFamily: "'Fraunces', serif", lineHeight: leading, fontSize: size }
  const probeStyle = { ...style, lineHeight: 1.08 }
  return (
    <div ref={box} className={`relative w-full h-full overflow-hidden text-zinc-700 ${className}`}>
      <div ref={probe} aria-hidden="true" className="absolute inset-x-0 top-0 invisible" style={probeStyle}>{TAGLINE}</div>
      <style>{`@keyframes tagline-in { from { opacity: 0; transform: translateX(-32px) } to { opacity: 1; transform: none } }`}</style>
      {size > 0 && (
        <div style={{ ...style, animation: `tagline-in ${duration}ms cubic-bezier(0.22, 1, 0.36, 1) ${delay}ms both` }}>{text}</div>
      )}
    </div>
  )
}

type Question = {
    id: number;
    text: string;
    intimacy_score: number;
};

function drawDither() {
  const canvas = document.getElementById('dither') as HTMLCanvasElement
  if (!canvas) return
  const ctx = canvas.getContext('2d')!
  canvas.width = window.innerWidth
  canvas.height = window.innerHeight
  const w = canvas.width, h = canvas.height
  const img = ctx.createImageData(w, h)
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4
      const threshold = ((x % 4) + (y % 4) * 4) / 16 * 255
      const noise = Math.random() * 255
      const v = noise > threshold ? 0 : 255
      img.data[i] = v; img.data[i + 1] = v; img.data[i + 2] = v; img.data[i + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
}

function App() {

const [questions, setQuestions] = useState<Question[]>([])
const [loading, setLoading] = useState(false)
const [rateLimited, setRateLimited] = useState(false)
const [error, setError] = useState(false)
const [intimacy, setIntimacy] = useState<[number, number]>([-25, 60])
const [isWide, setIsWide] = useState(() => window.innerWidth >= 1024)
const [selectedCats, setSelectedCats] = useState<Set<string>>(new Set())
// controls only show while the box is open: they fade in with the title at the end of the intro, out when it closes
const [opened, setOpened] = useState(false)
// the tagline types out beside the box from the moment it starts opening
const [opening, setOpening] = useState(false)
// puts the cards back in the box (set by CardBox)
const closeBox = useRef<(() => void) | null>(null)
// goodbye message when the cards are put back: slides in, then fades before the box turns and slides back to the middle
const [bye, setBye] = useState<'off' | 'on' | 'leaving'>('off')
const byeTimers = useRef<number[]>([])
const wasOpening = useRef(false)
function onOpening(o: boolean) {
  byeTimers.current.forEach(clearTimeout)
  if (wasOpening.current && !o) {
    setBye('on')
    byeTimers.current = [window.setTimeout(() => setBye('leaving'), 1800), window.setTimeout(() => setBye('off'), 2400)]
  } else if (o) setBye('off')
  wasOpening.current = o
  setOpening(o)
}
const fadeIn = { opacity: opened ? 1 : 0, transition: 'opacity 500ms ease', pointerEvents: opened ? undefined : 'none' } as const
const texts = useMemo(() => questions.map(q => q.text), [questions])

function toggleCat(cat: string) {
  const next = new Set(selectedCats)
  next.has(cat) ? next.delete(cat) : next.add(cat)
  setSelectedCats(next)
  loadQuestions(intimacy[0], intimacy[1], next)
}

async function loadQuestions(min = intimacy[0], max = intimacy[1], cats = selectedCats) {
  setLoading(true)
  setRateLimited(false)
  setError(false)
  const p = new URLSearchParams({ limit: '16', min_intimacy: (min / 100).toFixed(2), max_intimacy: (max / 100).toFixed(2) })
  cats.forEach(cat => p.append('topic', cat))
  try {
    const res = await fetch(`${import.meta.env.VITE_API_URL}/questions/random/batch?${p}`)
    if (res.status === 429) setRateLimited(true)
    else if (!res.ok) throw new Error()
    else setQuestions(await res.json())
  } catch {
    setError(true)
  }
  setLoading(false)
}

useEffect(() => {
  drawDither()
  const handleResize = () => {
    drawDither()
    setIsWide(window.innerWidth >= 1024)
  }
  window.addEventListener('resize', handleResize)
  return () => window.removeEventListener('resize', handleResize)
}, [])

useEffect(() => {
  loadQuestions()
}, [])

const box = (side?: ReactNode, beside?: ReactNode) => (
    <div className="relative w-full h-full">
        {texts.length > 0 && <CardBox questions={texts} side={side} beside={beside} onOpenChange={setOpened} onOpeningChange={onOpening} onDeckEnd={() => loadQuestions()} closeRef={closeBox} />}
        {texts.length === 0 && (
            <p className="absolute inset-0 flex items-center justify-center text-sm text-zinc-500 text-center px-6">
                {loading ? 'loading...' : error ? 'the server is waking up, give it a few seconds and refresh' : ''}
            </p>
        )}
    </div>
)

// sidebar text in the site's own style (Cantarell, small gray lowercase), as in the old layout
const label = "text-xs text-zinc-400 mb-2"

// shown right beside the cards while the box opens (slides in from ~1.3s, as the box finishes turning upright), then it fades away as the box
// finishes opening and the topics and controls fade in where it was
const showTagline = opening && !opened
const fadeOut = { opacity: showTagline ? 1 : 0, transition: 'opacity 500ms ease', pointerEvents: 'none' } as const
const byeFade = { opacity: bye === 'on' ? 1 : 0, transition: 'opacity 500ms ease', pointerEvents: 'none' } as const
const beside = (className = '') => (
    <div className="relative h-full">
        <div className="absolute inset-0" style={fadeOut}>{opening && <FitTagline className={className} />}</div>
        <div className="absolute inset-0" style={byeFade}>{bye !== 'off' && <FitTagline text={GOODBYE} delay={0} duration={900} className={className} />}</div>
    </div>
)

const controls = (
    <div className="flex flex-col justify-between gap-5 h-full w-full max-w-xs" style={fadeIn}>
        <section>
            <h2 className={label}>topics</h2>
            <div className="flex flex-wrap gap-1.5">
                {CATEGORIES.map(cat => {
                    const on = selectedCats.has(cat)
                    return (
                        <button
                            key={cat}
                            onClick={() => toggleCat(cat)}
                            className="px-2 py-0.5 rounded-full text-xs border transition-colors"
                            style={on
                                ? { backgroundColor: MAROON, borderColor: MAROON, color: 'white' }
                                : { borderColor: '#d4d4d8', color: '#52525b' }}
                        >
                            {cat}
                        </button>
                    )
                })}
            </div>
        </section>

        <section>
            <h2 className={label}>intimacy</h2>
            <Slider
                light
                min={-25}
                max={60}
                step={1}
                value={intimacy}
                onValueChange={(v) => setIntimacy(v as [number, number])}
                onValueCommitted={(v) => loadQuestions((v as number[])[0], (v as number[])[1])}
            />
            <div className="flex justify-between text-xs text-zinc-500 mt-1.5"><span>low</span><span>high</span></div>
        </section>

        <div className="flex items-center gap-5 text-sm">
            <button onClick={() => loadQuestions()} className="underline underline-offset-4 hover:opacity-70" style={{ color: MAROON }}>
                shuffle a new deck
            </button>
            <button onClick={() => closeBox.current?.()} className="text-zinc-500 underline underline-offset-4 hover:text-zinc-700">
                put them back
            </button>
        </div>

    </div>
)

return (
    <>
        {rateLimited && (
            <div className="fixed inset-0 flex items-center justify-center z-[100] pointer-events-none">
                <div className="pointer-events-auto bg-zinc-900 border border-white/10 rounded-none px-6 py-4 flex items-center gap-4 shadow-xl">
                    <span className="text-sm text-zinc-200">
                        you're going too fast {":("}, take your time to read
                    </span>
                    <button onClick={() => setRateLimited(false)} className="text-xs text-zinc-500 hover:text-white transition-colors">
                        close
                    </button>
                </div>
            </div>
        )}

        <footer className="fixed bottom-0 left-0 w-full text-center text-xs text-zinc-500 pb-3 pointer-events-none z-10">
            questions sourced from{" "}
            <a href="https://reddit.com" target="_blank" rel="noopener noreferrer" className="underline hover:text-zinc-300 pointer-events-auto">
                reddit
            </a>{" "}and{" "}
            <a href="https://lemmy.world/c/asklemmy" target="_blank" rel="noopener noreferrer" className="underline hover:text-zinc-300 pointer-events-auto">
                lemmy
            </a>
        </footer>

        {isWide ? (
            <div className="h-svh overflow-hidden pt-6">
                {box(
                    <div className="h-full w-[300px] flex flex-col justify-between">{controls}</div>,
                    beside(),
                )}
            </div>
        ) : (
            <div className="flex flex-col items-center">
                <div className="w-full px-6 pt-8 h-28">{beside('text-center')}</div>
                <div className="w-full" style={{ height: '80svh' }}>{box()}</div>
                <div className="w-full flex justify-center px-6 pt-6 pb-16">{controls}</div>
            </div>
        )}
    </>
);

}

export default App
