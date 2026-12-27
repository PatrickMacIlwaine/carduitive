import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export interface CarduitiveSettings {
  /** Easter egg: randomly show a fake React runtime error overlay. */
  fakeErrors: boolean
  /** Playback of in-game sound effects (WebAudio beeps). */
  sounds: boolean
  /** Screen shake / flash overlays fired by useScreenEffects. */
  effects: boolean
}

const DEFAULTS: CarduitiveSettings = { fakeErrors: true, sounds: true, effects: true }
const STORAGE_KEY = 'carduitive:settings'

function loadSettings(): CarduitiveSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return DEFAULTS
    const parsed = JSON.parse(raw) as Partial<CarduitiveSettings>
    return { ...DEFAULTS, ...parsed }
  } catch {
    return DEFAULTS
  }
}

interface SettingsContextValue {
  settings: CarduitiveSettings
  updateSettings: (patch: Partial<CarduitiveSettings>) => void
}

const SettingsContext = createContext<SettingsContextValue | null>(null)

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<CarduitiveSettings>(loadSettings)

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings))
    } catch {
      // Storage full/blocked — settings just won't persist.
    }
  }, [settings])

  const updateSettings = (patch: Partial<CarduitiveSettings>) =>
    setSettings((prev) => ({ ...prev, ...patch }))

  return (
    <SettingsContext.Provider value={{ settings, updateSettings }}>
      {children}
    </SettingsContext.Provider>
  )
}

export function useSettings() {
  const ctx = useContext(SettingsContext)
  if (!ctx) throw new Error('useSettings must be used within SettingsProvider')
  return ctx
}
