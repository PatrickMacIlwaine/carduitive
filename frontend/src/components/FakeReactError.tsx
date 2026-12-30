import { useCallback, useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import { useSettings } from '@/contexts/SettingsContext'

const ERRORS = [
  {
    title: 'TypeError: Cannot read properties of undefined (reading \'cards\')',
    frame: 'GameBoard.tsx:142  const first = hand.cards[0] // hand is undefined',
  },
  {
    title: "ReferenceError: lobby is not defined",
    frame: 'useLobby.ts:88  if (lobby.status === \'playing\')',
  },
  {
    title: 'Maximum update depth exceeded. This is likely caused by a call to setState during render.',
    frame: 'LobbyPage.tsx:203  useEffect(() => setLobby(...))',
  },
  {
    title: "TypeError: Failed to fetch",
    frame: 'useLobby.ts:52  fetch(`${API_URL}/lobbies/${code}`)',
  },
  {
    title: 'RangeError: Maximum call stack size exceeded',
    frame: 'GameResults.tsx:97  renderTimeline() -> renderTimeline()',
  },
  {
    title: 'Hydration failed because the initial UI does not match the server-rendered HTML.',
    frame: 'App.tsx:42  <LobbyPage /> // server: "waiting", client: "playing"',
  },
  {
    title: "TypeError: Cannot read properties of undefined (reading 'map')",
    frame: 'GameBoard.tsx:88  {myCards.map((card) => ...)} // myCards is undefined',
  },
  {
    title: 'TypeError: useState is not a function',
    frame: 'useSound.ts:12  const [ctx, setCtx] = useState(null) // hooks called outside a component',
  },
  {
    title: 'WebSocket closed: code 1006 (abnormal closure) — no close frame received',
    frame: 'useLobby.ts:301  ws.onclose() // server vanished mid-hand',
  },
]

const COOLDOWN_MS = 30 * 1000
const COOLDOWN_KEY = 'carduitive:lastFakeError'

function lastShownMs(): number {
  try {
    return Number(localStorage.getItem(COOLDOWN_KEY) || 0)
  } catch {
    return 0
  }
}

export function FakeReactErrorOverlay() {
  const { settings } = useSettings()
  const [error, setError] = useState<(typeof ERRORS)[number] | null>(null)
  const timerRef = useRef<number | null>(null)

  const dismiss = useCallback(() => {
    setError(null)
    try {
      localStorage.setItem(COOLDOWN_KEY, String(Date.now()))
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    if (timerRef.current) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
    setError(null)
    if (!settings.fakeErrors) return
    if (Date.now() - lastShownMs() < COOLDOWN_MS) return

    // Only mounted inside GameBoard (while a game is playing) — dismissible
    // with the X or Esc, so it should not interrupt a hand for long.
    const delay = 8_000 + Math.random() * 12_000 // 8–20s
    timerRef.current = window.setTimeout(() => {
      setError(ERRORS[Math.floor(Math.random() * ERRORS.length)])
    }, delay)
    return () => {
      if (timerRef.current) window.clearTimeout(timerRef.current)
    }
  }, [settings.fakeErrors])

  useEffect(() => {
    if (!error) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') dismiss()
    }
    const onVis = () => {
      if (document.hidden) dismiss()
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('visibilitychange', onVis)
    return () => {
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('visibilitychange', onVis)
    }
  }, [error, dismiss])

  if (!error) return null

  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-label="Runtime error"
      className="fixed inset-0 z-[100] flex items-start justify-center bg-black/60 p-4 pt-[10vh] font-mono"
    >
      <div className="w-full max-w-2xl overflow-hidden rounded-lg bg-[#1e1e2e] text-white shadow-2xl">
        <div className="flex items-center justify-between bg-red-600 px-4 py-2.5">
          <span className="text-sm font-semibold">Runtime Error</span>
          <button
            type="button"
            onClick={dismiss}
            aria-label="Close error"
            className="rounded p-1 text-white/90 hover:bg-white/20 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-5 py-4">
          <p className="text-base font-bold text-red-400">{error.title}</p>
          <pre className="mt-3 overflow-x-auto rounded bg-black/40 px-3 py-2 text-xs leading-relaxed text-slate-300">
            {`    at ${error.frame}\n    at renderWithHooks (react-dom-client.development.js:1234:10)\n    at mountIndeterminateComponent (react-dom-client.development.js:4567:18)`}
          </pre>
          <p className="mt-3 text-xs text-slate-400">
            This is a fake error — an easter egg. Nothing is broken. Press the X to continue.
          </p>
          <button
            type="button"
            onClick={dismiss}
            className="mt-4 rounded bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-500"
          >
            Close error
          </button>
        </div>
      </div>
    </div>
  )
}
