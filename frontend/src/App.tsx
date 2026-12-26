// the page: the question box (CardBox, ported from the socurious-box.html reference) with the tagline beside it while
// it opens, and light controls next to the wordmark that fade in once the box is open (stacked below it on phones)
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import CardBox from './components/CardBox'
import FlowingMenu from './components/FlowingMenu'

const MAROON = '#53131E'

// intimacy levels: our own depth model now (ADR 016, 2026-12-24), the api's ?depth= (0 / 1 / 2, the level's index).
// min / max are the old cut-offs on the pretrained intimacy score (x100 like the old slider), not used anymore.
// to go back to them: swap the depth line in fetchDeck for the commented min_intimacy / max_intimacy one
// bg: the page gets a little darker (neutral grey) the deeper the level. surface stays white like the start
const LEVELS = [
  // marquee: what's inside, scrolling big (two lines) across the row's band while it's hovered
  { text: 'Surface Level', marquee: 'the stuff you\'d say to someone you just met', min: -25, max: 10, bg: '#ffffff' },
  { text: 'Diving Deeper', marquee: 'memories, lessons, feelings, how you see things', min: 10, max: 38, bg: '#e7e7e9' },
  { text: 'Abyss', marquee: 'secrets, desires, regrets and how you really see yourself', min: 38, max: 100, bg: '#d7d7da' },
]
// no level picked (the start, a deselect, or after putting the cards back): every question, plain page
const ANY_LEVEL = { min: -25, max: 100, bg: '#ffffff' }
const levelOf = (l: number | null) => (l === null ? ANY_LEVEL : LEVELS[l])

// special decks: questions aimed at one group, which the main feed hides (picked by the api, DECKS in question_repo).
// switched off for now (2026-12-22): intimacy levels make more sense, and the group split isn't reliable enough yet.
// to bring back: uncomment this, pickDeck, and the Special Decks menu in `controls`, and add DECKS to COVER_TITLES
// const DECKS = [
//   { id: 'girls', text: 'Girls Night', marquee: 'just the girls' },
//   { id: 'guys', text: 'Guys Night', marquee: 'just the guys' },
//   { id: 'debate', text: 'Debate', marquee: 'coming soon', soon: true },
// ]
// every cover title, so they all print at the size of the longest
const COVER_TITLES = [...LEVELS.map(x => x.text), 'Slow Burn']

// slow burn: a deck from all three levels, easy to deep (this many from each), in its own box
const SLOW_BURN = [5, 6, 5]
// const levelIndexOf = (score: number) => LEVELS.findIndex(l => score * 100 >= l.min && score * 100 < l.max)

const TAGLINE = 'Curated questions to grow closer to one another.'
const GOODBYE = 'Hope to see you around again.'

// the tagline, at the largest font size where the whole sentence still fits its box (so on desktop its lines run from
// the top of the cards to the bottom). measured with an invisible copy. it slides in from the left as it fades in,
// starting ~1.3s after the box starts opening (as the box finishes turning upright)
// (sized from the tagline, so the goodbye message shows at the same size)
function FitTagline({ text = TAGLINE, delay = 1300, duration = 1800, className = '' }: {
  text?: ReactNode; delay?: number; duration?: number; className?: string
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

const DEFAULT_PLAYERS = ['You', 'Them']

// the wordmark's ink and grain: the same dark maroon and fine light specks CardBox stamps the SoCurious wordmark with
const INK = '#4a181d'
const GRAIN = (() => {
  let seed = 11
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  let d = ''
  for (let i = 0; i < 900; i++) {
    const r = 0.3 + rnd() * 0.7
    d += `M${(rnd() * 300).toFixed(1)} ${(rnd() * 360).toFixed(1)}h${r.toFixed(2)}v${(r * 0.8).toFixed(2)}h-${r.toFixed(2)}z`
  }
  return d
})()

// who's playing: a small square maroon pop-up with a white dotted outline. type names (any number of players), or
// just play the default two-person game
function PlayersPopup({ initial, onDone }: { initial: string[], onDone: (names: string[]) => void }) {
  const custom = initial.join() !== DEFAULT_PLAYERS.join()
  const [names, setNames] = useState(custom ? initial : ['', ''])
  const set = (i: number, v: string) => setNames(n => n.map((x, j) => (j === i ? v.slice(0, 14) : x)))
  const start = () => {
    const filled = names.map(n => n.trim()).filter(Boolean)
    onDone(filled.length >= 2 ? filled : filled.length === 1 ? [filled[0], 'Them'] : DEFAULT_PLAYERS)
  }
  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-black/10" onClick={() => onDone(initial)}>
      <form
        onClick={e => e.stopPropagation()}
        onSubmit={e => { e.preventDefault(); start() }}
        className="relative w-[300px] p-7 text-white flex flex-col gap-4"
        style={{ backgroundColor: INK, outline: '2px dotted rgba(255,255,255,0.85)', outlineOffset: '-10px', animation: 'tagline-in 500ms cubic-bezier(0.22, 1, 0.36, 1) both' }}
      >
        <style>{`@keyframes tagline-in { from { opacity: 0; transform: translateY(8px) } to { opacity: 1; transform: none } }`}</style>
        <svg className="absolute inset-0 w-full h-full pointer-events-none" viewBox="0 0 300 360" preserveAspectRatio="none" aria-hidden="true">
          <path d={GRAIN} fill="#fafafa" opacity={0.45} />
        </svg>
        <h2 className="relative text-3xl leading-none" style={{ fontFamily: "'Fraunces', serif" }}>Who's playing?</h2>
        <div className="relative flex flex-col gap-2">
          {names.map((n, i) => (
            <div key={i} className="flex items-center gap-2">
              <input
                autoFocus={i === 0}
                value={n}
                onChange={e => set(i, e.target.value)}
                placeholder={`player ${i + 1}`}
                aria-label={`player ${i + 1} name`}
                className="flex-1 bg-transparent border-b border-white/50 focus:border-white outline-none py-1 text-base placeholder:text-white/40"
              />
              {names.length > 2 && (
                <button type="button" onClick={() => setNames(x => x.filter((_, j) => j !== i))} aria-label={`remove player ${i + 1}`} className="text-white/60 hover:text-white text-lg leading-none">×</button>
              )}
            </div>
          ))}
          {names.length < 8 && (
            <button type="button" onClick={() => setNames(x => [...x, ''])} className="self-start text-sm text-white/70 hover:text-white">+ add someone</button>
          )}
        </div>
        <div className="relative flex items-center justify-between pt-1 text-sm">
          <button type="button" onClick={() => onDone(DEFAULT_PLAYERS)} className="text-white/70 underline underline-offset-4 hover:text-white">default</button>
          <button type="submit" className="px-4 py-1.5 bg-white font-medium" style={{ color: INK }}>let's play</button>
        </div>
      </form>
    </div>
  )
}

// first load: just "shuffling the deck..." in maroon, the dots blinking while the deck loads.
// the api naps when no one's around (render free tier), so after a few seconds it says so. if the load fails it turns into "try again"
function LoadingButton({ failed, rateLimited, onRetry }: { failed: boolean, rateLimited: boolean, onRetry: () => void }) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), 5000)
    return () => clearTimeout(timer)
  }, [])
  const note = rateLimited ? 'too many shuffles, give it a sec' : failed ? "couldn't reach the deck" : slow ? "the server naps when no one's around, waking it up" : ''
  return (
    <div className="flex flex-col items-center gap-3">
      <style>{`
        @keyframes load-dot { 0%, 20% { opacity: 0 } 40%, 100% { opacity: 1 } }
      `}</style>
      <button
        type="button"
        disabled={!failed}
        onClick={onRetry}
        aria-busy={!failed}
        className={`text-lg ${failed ? 'underline underline-offset-4 decoration-1' : ''}`}
        style={{ color: INK, fontFamily: "'Fraunces', serif", cursor: failed ? 'pointer' : 'default', animation: 'tagline-in 500ms cubic-bezier(0.22, 1, 0.36, 1) both' }}
      >
        <style>{`@keyframes tagline-in { from { opacity: 0; transform: translateY(8px) } to { opacity: 1; transform: none } }`}</style>
        {failed ? 'try again' : 'shuffling the deck'}
        {!failed && [0, 1, 2].map(i => <span key={i} style={{ animation: `load-dot 1.2s ${i * 0.2}s infinite both` }}>.</span>)}
      </button>
      <p className="h-4 text-xs text-zinc-500" aria-live="polite">{note}</p>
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
const [level, setLevel] = useState<number | null>(null)
const [deck, setDeck] = useState<string | null>(null)  // a special deck instead of a level
// "Your" / "Their" for the default names, "Sam's" for real ones
const possessive = (name: string) => {
  const n = name.trim()
  if (!n || n.toLowerCase() === 'you') return 'Your'
  if (n.toLowerCase() === 'them') return 'Their'
  return `${n}'s`
}
// whose turn: two players, one card each; flips on every card gone through (and back on going back one)
const [players, setPlayers] = useState(DEFAULT_PLAYERS)
const [turn, setTurn] = useState(0)
// who's playing pop-up: asked once the box first opens each session (and on clicking the big name)
const [askPlayers, setAskPlayers] = useState(false)
const asked = useRef(false)
const playerCount = useRef(players.length)
playerCount.current = players.length
const lastSeen = useRef(0)
// turns go round everyone: on to the next player per card, back one on going back (0 = a new deck, no change)
function onProgress(seen: number, total = 0) {
  if (total && seen >= total - PREFETCH_AT) prefetchDeck()
  const step = seen - lastSeen.current
  if (seen !== 0 && Math.abs(step) === 1) setTurn(t => (t + step + playerCount.current) % playerCount.current)
  lastSeen.current = seen
}
const [isWide, setIsWide] = useState(() => window.innerWidth >= 1024)
// controls only show while the box is open: they fade in with the title at the end of the intro, out when it closes
const [opened, setOpened] = useState(false)
// the tagline types out beside the box from the moment it starts opening
const [opening, setOpening] = useState(false)
// puts the cards back in the box (set by CardBox)
const closeBox = useRef<(() => void) | null>(null)
// swaps the deck when the level changes: cards go back in, the box slides down, the new level's box slides up and opens
const swapBox = useRef<((load: (reopen: () => void) => void, open?: boolean, slow?: boolean) => void) | null>(null)
// mid-swap: no goodbye or tagline, and the controls stay put
const [swapping, setSwapping] = useState(false)
// phones, ending a session: stay up while the cards go back in and the words show; once they're gone, the shut box
// glides down to the middle, then slides off to the left (CardBox waits for it), and the new box comes in there
const [holdUp, setHoldUp] = useState(false)
// once a level or special deck is picked, decks come in a dark grey box with its name on the cover
const [boxTitle, setBoxTitle] = useState<string | null>(null)
const swappingRef = useRef(false)
// goodbye message when the cards are put back: slides in, then fades before the box turns and slides back to the middle
// 'summary' is the end-of-session count, shown before the goodbye; 'between' is the count fading out before the
// goodbye comes in, so the two never overlap
const [bye, setBye] = useState<'off' | 'summary' | 'between' | 'on' | 'leaving'>('off')
const [summary, setSummary] = useState(0)
// questions seen this session
const seen = useRef(new Set<string>())
const ending = useRef(false)
const byeTimers = useRef<number[]>([])
const wasOpening = useRef(false)
function onOpening(o: boolean) {
  // a new deck mounting repeats the current state; ignore it, or it would cancel the goodbye's timers
  if (o === wasOpening.current) return
  if (swappingRef.current || ending.current) {
    wasOpening.current = o
    setOpening(o)
    return
  }
  byeTimers.current.forEach(clearTimeout)
  if (wasOpening.current && !o) {
    setBye('on')
    byeTimers.current = [window.setTimeout(() => setBye('leaving'), 1800), window.setTimeout(() => setBye('off'), 2400)]
  } else if (o) setBye('off')
  wasOpening.current = o
  setOpening(o)
}
const showControls = opened || swapping
const fadeIn = { opacity: showControls ? 1 : 0, transition: 'opacity 500ms ease', pointerEvents: showControls ? undefined : 'none' } as const
const texts = useMemo(() => questions.map(q => q.text), [questions])

// switch to a level or special deck: cards go back, the box slides down, the new one slides up and opens.
// the next deck is fetched while the old one slides away
// phones: the options are below the box, so after tapping one, scroll back up to watch the box
function toTop() {
  if (!isWide) window.scrollTo({ top: 0, behavior: 'smooth' })
}

function swapTo(lvl: number | null, dk: string | null, title: string | null) {
  toTop()
  setLevel(lvl)
  setDeck(dk)
  setBoxTitle(title)
  if (!swapBox.current) return void loadQuestions(lvl, dk)
  swappingRef.current = true
  setSwapping(true)
  const next = fetchDeck(lvl, dk)
  swapBox.current(async reopen => {
    const q = await next
    if (q) setQuestions(q)
    else reopen()
  })
}

// clicking the selected one again deselects it (back to every question, in the SoCurious box)
// slow burn switch, off for now (2026-12-22): to bring back, uncomment this and the switch under the intimacy menu
// function toggleSlowBurn() {
//   if (deck === 'slow') swapTo(null, null, null)
//   else swapTo(null, 'slow', 'Slow Burn')
// }

function pickLevel(i: number) {
  const next = i === level ? null : i
  swapTo(next, null, next === null ? null : LEVELS[i].text)
}

// function pickDeck(i: number) {
//   const d = DECKS[i]
//   if (d.soon) return
//   const next = d.id === deck ? null : d.id
//   swapTo(null, next, next === null ? null : d.text)
// }

// the card on top right now, for the copy button
const [current, setCurrent] = useState<string | null>(null)
function onShow(q: string) {
  seen.current.add(q)
  setCurrent(q)
}

// copy the card on top. the clipboard api needs https (or localhost), so older phones / plain http fall back to
// selecting a hidden textarea. shows "copied" for a bit
const [copied, setCopied] = useState(false)
const copiedTimer = useRef(0)
async function copyQuestion() {
  if (!current) return
  try {
    await navigator.clipboard.writeText(current)
  } catch {
    const t = document.createElement('textarea')
    t.value = current
    t.setAttribute('readonly', '')
    t.style.position = 'fixed'
    t.style.opacity = '0'
    document.body.appendChild(t)
    t.select()
    document.execCommand('copy')
    t.remove()
  }
  setCopied(true)
  clearTimeout(copiedTimer.current)
  copiedTimer.current = window.setTimeout(() => setCopied(false), 1500)
}

// admin hide button (only me): hides the card on top from the site for good (POST /questions/{id}/hide, migration 011).
// the key is NEVER in the site's env (VITE_ vars end up in the public js): click the little grey dot in the bottom left
// corner, type the key once, and it's kept in this browser only (?admin works too). "forget key" (or ?admin=off)
// removes it. the api checks it against ADMIN_KEY in its own env
const ADMIN_STORE = 'socurious-admin-key'
const [adminKey, setAdminKey] = useState<string | null>(() => {
  try { return localStorage.getItem(ADMIN_STORE) } catch { return null }
})
useEffect(() => {
  const url = new URL(window.location.href)
  const flag = url.searchParams.get('admin')
  if (flag === null) return
  try {
    if (flag === 'off') { localStorage.removeItem(ADMIN_STORE); setAdminKey(null) }
    else {
      const key = window.prompt('admin key')?.trim()
      if (key) { localStorage.setItem(ADMIN_STORE, key); setAdminKey(key) }
    }
  } catch { /* storage blocked: nothing saved */ }
  url.searchParams.delete('admin')
  window.history.replaceState(null, '', url)
}, [])
// the last one hidden, for undo; and a short note ("hidden", "wrong key", ...)
const [lastHidden, setLastHidden] = useState<{ id: number, text: string } | null>(null)
const [adminNote, setAdminNote] = useState('')
const [adminOpen, setAdminOpen] = useState(false)
// the grey dot: no key yet -> ask for it; key saved -> open / close the hide controls
function adminDot() {
  if (adminKey) return setAdminOpen(o => !o)
  const key = window.prompt('admin key')?.trim()
  if (!key) return
  try { localStorage.setItem(ADMIN_STORE, key) } catch { /* storage blocked: works until the tab closes */ }
  setAdminKey(key)
  setAdminNote('')
  setAdminOpen(true)
}
function forgetKey() {
  try { localStorage.removeItem(ADMIN_STORE) } catch { /* nothing to forget */ }
  setAdminKey(null)
  setAdminOpen(false)
  setLastHidden(null)
  setAdminNote('')
}
async function setHidden(id: number, hide: boolean) {
  if (!adminKey) return false
  const res = await fetch(`${import.meta.env.VITE_API_URL}/questions/${id}/hide`, {
    method: hide ? 'POST' : 'DELETE', headers: { 'X-Admin-Key': adminKey },
  }).catch(() => null)
  if (res?.status === 401) {
    try { localStorage.removeItem(ADMIN_STORE) } catch { /* nothing to forget */ }
    setAdminKey(null)
    setAdminNote('wrong key, click the dot to type it again')
    return false
  }
  if (!res?.ok) { setAdminNote("couldn't reach the api"); return false }
  return true
}
// the admin "x" on the top card (CardBox onHide): hides that question, the card flips on by itself
async function hideText(text: string) {
  const q = [...questions, ...extra.current].find(x => x.text === text)
  if (!q || !(await setHidden(q.id, true))) return
  setLastHidden({ id: q.id, text: q.text })
  setAdminNote('hidden for good')
}
// for the commented-out "hide this question" link below (the card's "x" does this now)
// async function hideCurrent() {
//   const q = questions.find(x => x.text === current)
//   if (!q || !(await setHidden(q.id, true))) return
//   setLastHidden({ id: q.id, text: q.text })
//   setAdminNote('hidden for good')
// }
async function undoHide() {
  if (!lastHidden || !(await setHidden(lastHidden.id, false))) return
  setAdminNote('back in the deck')
  setLastHidden(null)
}

// "end session": the cards go back and the box slides down; in the empty space, how many questions you went through,
// then the goodbye, then the original SoCurious box comes back up closed. the count starts over
// both messages play while the cards go back in (~5.2s, SLOW_SPEED in CardBox): the count, a fade, then the goodbye,
// and the text is gone before the box sinks away
const SUMMARY_MS = 2200, GAP_MS = 750, BYE_MS = 2150, FADE_MS = 700
function endSession() {
  toTop()
  setHoldUp(true)
  setSummary(seen.current.size)
  seen.current = new Set()
  asked.current = false  // the next session asks who's playing again
  setTurn(0)
  ending.current = true
  byeTimers.current.forEach(clearTimeout)
  setBye('summary')
  byeTimers.current = [
    window.setTimeout(() => setBye('between'), SUMMARY_MS),
    window.setTimeout(() => setBye('on'), SUMMARY_MS + GAP_MS),
    window.setTimeout(() => setBye('leaving'), SUMMARY_MS + GAP_MS + BYE_MS - FADE_MS),
    window.setTimeout(() => setBye('off'), SUMMARY_MS + GAP_MS + BYE_MS),
    window.setTimeout(() => setHoldUp(false), SUMMARY_MS + GAP_MS + BYE_MS),
  ]
  setLevel(null)
  setDeck(null)
  setBoxTitle(null)
  const next = fetchDeck(null, null)
  const finish = () => { ending.current = false }
  if (!swapBox.current) return void next.then(q => { setHoldUp(false); if (q) setQuestions(q); finish() })
  swapBox.current(async reopen => {
    const q = await next
    if (q) setQuestions(q)
    else reopen()
    finish()
  }, false, true)
}

// the swap is over once the new deck is open
function onOpened(o: boolean) {
  setOpened(o)
  if (o && swappingRef.current) {
    swappingRef.current = false
    setSwapping(false)
  }
}

async function loadQuestions(lvl: number | null = level, dk: string | null = deck) {
  const q = await fetchDeck(lvl, dk)
  if (q) setQuestions(q)
}

// the deck never swaps mid-play: a few cards before the end (see onProgress) more questions are fetched quietly and
// added under the cards not seen yet (CardBox addRef), so it just keeps going with no glitch. keyed by level + deck,
// so a level change in between doesn't add the wrong questions. extra: the added ones, for finding ids (hide button)
const PREFETCH_AT = 4  // cards from the end
const addCards = useRef<((q: string[]) => void) | null>(null)
const extra = useRef<Question[]>([])
const nextDeck = useRef<string | null>(null)  // the key of the fetch in flight
const deckKey = () => `${level}|${deck}`
useEffect(() => { extra.current = []; nextDeck.current = null }, [questions])  // a new deck mounted (level change etc.)
function prefetchDeck() {
  const key = deckKey()
  if (nextDeck.current === key) return
  nextDeck.current = key
  fetchDeck(level, deck, true).then(q => {
    if (nextDeck.current !== key) return  // level changed meanwhile
    nextDeck.current = null
    if (!q) return loadQuestions()  // couldn't fetch quietly: a normal load shows the retry
    // minus questions already seen this session or already in the deck (unless that leaves too few, like a small level)
    const inDeck = new Set([...questions, ...extra.current].map(x => x.text))
    const fresh = q.filter(x => !seen.current.has(x.text) && !inDeck.has(x.text))
    const add = fresh.length >= 6 ? fresh : q.filter(x => !inDeck.has(x.text))
    if (!add.length) return loadQuestions()  // nothing new left in this level: start a fresh deck
    extra.current.push(...add)
    addCards.current?.(add.map(x => x.text))
  })
}
// the last card's gone before the extra cards arrived (slow network): CardBox locks the cards, they come up on top
// as soon as the fetch lands
function onDeckEnd() { prefetchDeck() }

// slow burn: some questions from each level, each level's easiest first, surface to abyss
async function fetchSlowBurn(quiet = false): Promise<Question[] | null> {
  const parts = await Promise.all(LEVELS.map((_, i) => fetchDeck(i, null, quiet)))
  if (parts.some(p => !p)) return null
  const seenIds = new Set<number>()
  return parts.flatMap((p, i) => p!
    .filter(q => !seenIds.has(q.id) && seenIds.add(q.id))
    .slice(0, SLOW_BURN[i])
    .sort((a, b) => a.intimacy_score - b.intimacy_score))
}

// a deck for this level or special deck, or null (rate limited / server error, flags set for the page)
// quiet: a prefetch in the background, so no loading / error flags (the deck end falls back to a loud load if it failed)
async function fetchDeck(lvl: number | null, dk: string | null, quiet = false): Promise<Question[] | null> {
  if (dk === 'slow') return fetchSlowBurn(quiet)
  // const { min, max } = levelOf(lvl)  // old pretrained-score levels, see LEVELS
  if (!quiet) {
    setLoading(true)
    setRateLimited(false)
    setError(false)
  }
  const p = new URLSearchParams(dk
    ? { limit: '16', deck: dk }
    : lvl === null ? { limit: '16' } : { limit: '16', depth: String(lvl) })
    // : { limit: '16', min_intimacy: (min / 100).toFixed(2), max_intimacy: (max / 100).toFixed(2) })
  try {
    const res = await fetch(`${import.meta.env.VITE_API_URL}/questions/random/batch?${p}`)
    if (res.status === 429) { if (!quiet) setRateLimited(true) }
    else if (!res.ok) throw new Error()
    else {
      const q = await res.json()
      if (!quiet) setLoading(false)
      return q
    }
  } catch {
    if (!quiet) setError(true)
  }
  if (!quiet) setLoading(false)
  return null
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

// the who's playing pop-up only opens from the edit button now (2026-12-22). it used to pop up by itself the first
// time the box opened each session; to bring that back, uncomment this
// // ask who's playing the first time the box opens in a session, once the intimacy menu's intro sweep (the band gliding
// // down the rows, ~1.5s plus settling) has finished
// const PLAYERS_DELAY_MS = 2100
// useEffect(() => {
//   if (!opened || asked.current) return
//   const timer = window.setTimeout(() => {
//     asked.current = true
//     setAskPlayers(true)
//   }, PLAYERS_DELAY_MS)
//   return () => clearTimeout(timer)
// }, [opened])

// darken the page with the level, eased so it feels like sinking
useEffect(() => {
  document.body.style.transition = 'background-color 900ms ease'
  document.body.style.backgroundColor = levelOf(level).bg
}, [level])

const box = (side?: ReactNode, beside?: ReactNode) => (
    <div className="relative w-full h-full">
        {texts.length > 0 && <CardBox questions={texts} mobile={!isWide} side={side} beside={beside} onOpenChange={onOpened} onOpeningChange={onOpening} onDeckEnd={onDeckEnd} addRef={addCards} onShow={onShow} onProgress={onProgress} onCopy={copyQuestion} copied={copied} onHide={hideText} canHide={!!adminKey} closeRef={closeBox} swapRef={swapBox} showTitle={showControls} cover={boxTitle === null ? undefined : { title: boxTitle, sub: 'SoCurious', grey: true, sizeWith: COVER_TITLES }} />}
        {texts.length === 0 && (
            <div className="absolute inset-0 flex items-center justify-center px-6">
                <LoadingButton failed={!loading && (error || rateLimited)} rateLimited={rateLimited} onRetry={() => loadQuestions()} />
            </div>
        )}
    </div>
)


// shown right beside the cards while the box opens (slides in from ~1.3s, as the box finishes turning upright), then it fades away as the box
// finishes opening and the topics and controls fade in where it was
const showTagline = opening && !opened && !swapping
const fadeOut = { opacity: showTagline ? 1 : 0, transition: 'opacity 500ms ease', pointerEvents: 'none' } as const
const byeFade = { opacity: bye === 'on' ? 1 : 0, transition: `opacity ${FADE_MS}ms ease`, pointerEvents: 'none' } as const
const summaryFade = { opacity: bye === 'summary' ? 1 : 0, transition: `opacity ${FADE_MS}ms ease`, pointerEvents: 'none' } as const
const beside = (className = '') => (
    <div className="relative h-full">
        <div className="absolute inset-0" style={fadeOut}>{opening && <FitTagline className={className} />}</div>
        <div className="absolute inset-0" style={summaryFade}>
            {/* same size as the tagline and goodbye (FitTagline sizes every message from the tagline) */}
            {(bye === 'summary' || bye === 'between') && (
                <FitTagline
                    text={summary === 0 ? 'No questions this time.' : isWide
                        ? <>You went through <span style={{ color: MAROON }}>{summary}</span> question{summary === 1 ? '' : 's'}.</>
                        : <>You went<br />through<br /><span style={{ color: MAROON }}>{summary}</span><br />question{summary === 1 ? '' : 's'}.</>}
                    delay={0} duration={1100} className={className}
                />
            )}
        </div>
        <div className="absolute inset-0" style={byeFade}>{(bye === 'on' || bye === 'leaving') && <FitTagline text={isWide ? GOODBYE : <>Hope to<br />see you<br />around<br />again.</>} delay={0} duration={1100} className={className} />}</div>
    </div>
)

// a "——— Title ———" section header
const heading = (title: string) => (
    <h2 className="flex items-center gap-3 text-base text-zinc-700 mb-2">
        <span className="h-0.5 flex-1 bg-zinc-700" aria-hidden="true" />
        {title}
        <span className="h-0.5 flex-1 bg-zinc-700" aria-hidden="true" />
    </h2>
)

// a header and a flowing menu, for the intimacy levels and the special decks
// (mounted once the box is open, so its intro plays where u can see it)
const menu = (title: string, items: { text: string, marquee: string }[], active: number | undefined, onPick: (i: number) => void) => (
    <section>
        {heading(title)}
        <div style={{ height: 276 }}>
            {showControls && (
                <FlowingMenu
                    items={items.map(x => ({ text: x.text, marquee: x.marquee }))}
                    activeIndex={active}
                    onItemClick={(_: unknown, i: number) => onPick(i)}
                    ariaLabel={title}
                    wrapBand
                    speed={40}
                    textColor="#3f3f46"
                    bgColor="transparent"
                    marqueeBgColor={MAROON}
                    marqueeTextColor="#ffffff"
                    borderColor="#e4e4e7"
                    style={{ fontFamily: "'Fraunces', serif", '--flowing-menu-row': '92px', '--flowing-menu-label': '26px', '--flowing-menu-active-bg': MAROON, '--flowing-menu-active-text': '#ffffff' }}
                />
            )}
        </div>
    </section>
)

// how to play, switched off for now (2026-12-22). to bring back: uncomment this and its section in `controls`
// const HOW_TO_PLAY = [
//     'One card per person. Take turns reading yours out loud.',
//     'Skip anything, no explanation owed.',
//     'Sink a level deeper if you\'re ready.',
//     'Hit end session to see how far you got.',
// ]

// phones: how far the top part (tagline + box) sits down while the box is shut, and how far up once it's open
const PHONE_SHUT_DROP = 'calc(18svh + 16px)', PHONE_OPEN_LIFT = '0px'
const phoneShut = !(opening || opened || swapping || holdUp)

// whose turn (on phones it sits above the box instead of in the controls)
const turnHeader = (
    <section>
        {/* whose turn: the name big and "turn" small, and a small "+" to add players */}
        <p className="text-zinc-800 leading-none" style={{ fontFamily: "'Fraunces', serif" }}>
            <span className="text-5xl">{possessive(players[turn] ?? '')}</span>
            <span className="text-base text-zinc-500 ml-2">turn</span>
            {/* a small thin "+" that opens the who's playing pop-up (reads as "add people") */}
            <button onClick={() => setAskPlayers(true)} aria-label="add players" title="add players" className="add-players ml-2 align-middle">
                <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M8 2.5v11M2.5 8h11" /></svg>
            </button>
            <style>{`
                .add-players svg { display: block; fill: none; stroke: ${MAROON}; stroke-width: 1.6; stroke-linecap: round; transition: transform 200ms ease }
                .add-players:hover svg { transform: rotate(90deg) scale(1.15) }
                .add-players:focus-visible { outline: 1px solid ${MAROON}; outline-offset: 2px; border-radius: 4px }
            `}</style>
            {/* pencil edit icon, off for now (2026-12-22): a maroon pencil tilted on a diagonal, its point aimed down-left at
                "turn", with white details (graphite point, wavy wood edge, a line along the body, bands on the metal end).
                to bring back, uncomment it and drop the "+" above
            <button onClick={() => setAskPlayers(true)} aria-label="edit who's playing" title="edit who's playing" className="edit-names ml-1 align-middle">
                <svg viewBox="0 0 40 14" width="21" height="7.5" aria-hidden="true">
                    <path className="body" d="M1 7L10 2h21v10H10z" />
                    <rect className="body" x="31" y="2" width="4" height="10" />
                    <path className="body" d="M35 2h2.5a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5H35z" />
                    <path className="tip" d="M1 7l3.2-1.8v3.6z" />
                    <path className="lines" d="M10 2q-1.1 1.25 0 2.5q-1.1 1.25 0 2.5q-1.1 1.25 0 2.5q-1.1 1.25 0 2.5 M10.6 7H30.4 M31 2v10 M32.6 2.4v9.2 M34 2.4v9.2 M35 2v10" />
                </svg>
            </button>
            <style>{`
                .edit-names svg { display: block; transform: rotate(-40deg); transition: transform 200ms ease }
                .edit-names .body { fill: ${MAROON}; stroke: ${MAROON}; stroke-width: 1; stroke-linejoin: round; transition: fill 200ms ease, stroke 200ms ease }
                .edit-names .lines { fill: none; stroke: #fff; stroke-width: 0.8; stroke-linecap: round; stroke-linejoin: round }
                .edit-names .tip { fill: #fff }
                .edit-names:hover svg { transform: translate(-1px, 1px) rotate(-34deg) }
                .edit-names:hover .body { fill: #3d0d16; stroke: #3d0d16 }
                .edit-names:focus-visible { outline: 1px solid ${MAROON}; outline-offset: 2px; border-radius: 4px }
            `}</style>
            */}
        </p>
        {/* text "edit" link under the turn, off for now (the "+" does this). to bring back, uncomment
        <button onClick={() => setAskPlayers(true)} className="block mt-1.5 text-sm underline-offset-4 hover:underline" style={{ color: MAROON }}>
            edit
        </button>
        */}
    </section>
)

// withTurn: false on phones, where whose turn sits above the box
// on wide screens it's fixed to the bottom; on phones it comes last on the page, so it never covers the controls
const footer = (
    <footer className={`${isWide ? 'fixed bottom-0 left-0' : 'relative mt-6'} w-full text-center text-xs text-zinc-500 pb-3 pointer-events-none z-10`}>
        questions sourced from{" "}
        <a href="https://reddit.com" target="_blank" rel="noopener noreferrer" className="underline hover:text-zinc-300 pointer-events-auto">
            reddit
        </a>{" "}and{" "}
        <a href="https://lemmy.world/c/asklemmy" target="_blank" rel="noopener noreferrer" className="underline hover:text-zinc-300 pointer-events-auto">
            lemmy
        </a>
    </footer>
)

const controls = (withTurn = true) => (
    <div className="flex flex-col gap-8 h-full w-full max-w-xs" style={fadeIn}>
        <div className="flex flex-col gap-6">
        {/* how to play, off for now (see HOW_TO_PLAY)
        <section>
            {heading('How to Play')}
            <ol className="mt-2 space-y-1.5 text-sm text-zinc-600 leading-snug">
                {HOW_TO_PLAY.map((step, i) => (
                    <li key={i} className="flex gap-3">
                        <span className="text-zinc-400 tabular-nums" style={{ fontFamily: "'Fraunces', serif" }}>{i + 1}</span>
                        <span>{step}</span>
                    </li>
                ))}
            </ol>
        </section>
        */}

        {/* the deck's progress: a book goes on the shelf for every card gone through */}
        {withTurn && turnHeader}

        <div>
        {menu('Intimacy Level', LEVELS, level ?? undefined, pickLevel)}
        {/* slow burn switch, off for now (see toggleSlowBurn) */}
        </div>
        </div>

        <div className="flex flex-col gap-3">
        {/* special decks, off for now (see DECKS) */}
        {/* {menu('Special Decks', DECKS, deckIndex < 0 ? undefined : deckIndex, pickDeck)} */}

        <div className="flex items-center gap-5 text-sm">
            <button onClick={endSession} className="text-zinc-500 underline underline-offset-4 hover:text-zinc-700">
                end session
            </button>
            {/* copy question, moved onto the card's bottom right (2026-12-24, see onCopy in CardBox). to bring it back
                here, uncomment this
            <button onClick={copyQuestion} disabled={!current} aria-live="polite" className="text-zinc-500 underline underline-offset-4 hover:text-zinc-700 disabled:opacity-50">
                {copied ? 'copied' : 'copy question'}
            </button>
            */}
        </div>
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

        {askPlayers && <PlayersPopup initial={players} onDone={names => { setPlayers(names); setTurn(t => (t < names.length ? t : 0)); setAskPlayers(false) }} />}

        {isWide && footer}

        {/* admin: a little grey dot in the bottom left corner (see ADMIN_STORE). open, it shows the hide controls */}
        <div className="fixed bottom-3 left-3 z-20 flex items-center gap-4 text-xs text-zinc-500">
            <button onClick={adminDot} aria-label="admin" title="admin" className="w-4 h-4 flex items-center justify-center opacity-60 hover:opacity-100">
                <span className="block w-1.5 h-1.5 rounded-full" style={{ backgroundColor: adminKey ? '#a1a1aa' : '#d4d4d8' }} />
            </button>
            {adminKey && adminOpen && (
                <>
                    {/* "hide this question" link, replaced by the "x" on the card (2026-12-25). to bring it back, uncomment
                    <button onClick={hideCurrent} disabled={!current || lastHidden?.text === current} className="underline underline-offset-4 hover:text-zinc-800 disabled:opacity-40" style={{ color: MAROON }}>
                        hide this question
                    </button>
                    */}
                    {lastHidden && <button onClick={undoHide} className="underline underline-offset-4 hover:text-zinc-800">undo</button>}
                    <button onClick={forgetKey} className="underline underline-offset-4 hover:text-zinc-800">forget key</button>
                </>
            )}
            {adminNote && (adminOpen || !adminKey) && <span aria-live="polite">{adminNote}</span>}
        </div>

        {isWide ? (
            <div className="h-svh overflow-hidden pt-6">
                {box(
                    <div className="h-full w-[300px] flex flex-col justify-between">{controls()}</div>,
                    beside(),
                )}
            </div>
        ) : (
            // phones: everything centred in one column. the tagline, goodbye and session count at the top, the box and
            // cards in the middle with the wordmark under them, then the levels and end session (no whose turn on phones)
            <div className="flex flex-col items-center pb-10">
                {/* closed: the box sits in the middle of the screen. opening, it all glides up so the open cards sit high and
                    the settings come up under them (and back down when the box closes) */}
                <div className="w-full pt-6" style={{ marginTop: phoneShut ? PHONE_SHUT_DROP : PHONE_OPEN_LIFT, transition: 'margin-top 1.1s cubic-bezier(0.22, 1, 0.36, 1)' }}>
                    {/* whose turn, off on phones for now (too much clutter on a small screen). to bring back, put this back
                        above the box: <div className="flex justify-center" style={fadeIn}>{turnHeader}</div> */}
                    <div className="relative w-full" style={{ height: '64svh' }}>
                        {box()}
                        {/* tagline, goodbye and session count: under the box, where the wordmark sits once it's open (they never
                            show at the same time), left aligned. they slide in and fade out there just like on wide screens */}
                        <div className="absolute inset-x-0 h-56 px-12 pointer-events-none" style={{ bottom: '-22.3svh' }}>{beside('text-left')}</div>
                    </div>
                </div>
                <div className="w-full flex justify-center px-6 pt-2">{controls(false)}</div>
                {footer}
            </div>
        )}
    </>
);

}

export default App
