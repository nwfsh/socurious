import { StrictMode, useState } from 'react'
import { createRoot } from 'react-dom/client'
// import { Analytics } from '@vercel/analytics/react'  // vercel analytics, off since moving to cloudflare (2026-12-26)
import './index.css'
import App from './App.tsx'
import OldApp from './OldApp.tsx'

// entry point, mounts React into #root in index.html

// a secret: the barely visible dot in the bottom-right corner swapped to the old ui from before the box redesign and
// back. a full page reload in between, so the two never share leftover state (the background, timers)
// dot off for now (2026-12-26), ?old in the url still opens the old ui. to bring the dot back, uncomment swap + the button
function Root() {
  const [old] = useState(() => new URLSearchParams(location.search).has('old'))
  // const swap = () => {
  //   const url = new URL(location.href)
  //   if (old) url.searchParams.delete('old')
  //   else url.searchParams.set('old', '')
  //   location.href = url.toString()
  // }
  return (
    <>
      {old ? <OldApp /> : <App />}
      {/* old ui dot, off for now
      <button
        onClick={swap}
        aria-label={old ? 'back to the new ui' : 'see the old ui'}
        title=""
        className="fixed bottom-2 right-2 z-[200] w-2.5 h-2.5 rounded-full bg-zinc-400 opacity-20 hover:opacity-70 transition-opacity"
      />
      */}
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Root />
    {/* <Analytics />  vercel only. cloudflare web analytics is switched on in the dashboard instead, no code */}
  </StrictMode>,
)
