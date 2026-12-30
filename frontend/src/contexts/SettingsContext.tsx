import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export interface CarduitiveSettings {
  /** Easter egg: randomly show a fake React runtime error overlay. */
  fakeErrors: boolean
  /** Playback of in-game sound effects (WebAudio beeps). */
  sounds: boolean
  /** Screen shake / flash overlays fired by useScreenEffects. */
  effects: boolean
  /** Sound effect volume, 0 (muted) to 1 (full). */
  volume: number
}

export const DEFAULT_SETTINGS: CarduitiveSettings = {
  fakeErrors: false,
  sounds: true,
  effects: true,
  volume: 0.8,
}
const STORAGE_KEY = 'carduitive:settings'

function clampVolume(value: unknown): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) return DEFAULT_SETTINGS.volume
  return Math.min(1, Math.max(0, value))
}

function loadSettings(): CarduitiveSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return DEFAULT_SETTINGS
    const parsed = JSON.parse(raw) as Partial<CarduitiveSettings>
    return { ...DEFAULT_SETTINGS, ...parsed, volume: clampVolume(parsed.volume) }
  } catch {
    return DEFAULT_SETTINGS
  }
}

interface SettingsContextValue {
  settings: CarduitiveSettings
  updateSettings: (patch: Partial<CarduitiveSettings>) => void
  resetSettings: () => void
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
    setSettings((prev) => {
      const next = { ...prev, ...patch }
      if ('volume' in patch) next.volume = clampVolume(next.volume)
      return next
    })

  const resetSettings = () => setSettings({ ...DEFAULT_SETTINGS })

  return (
    <SettingsContext.Provider value={{ settings, updateSettings, resetSettings }}>
      {children}
    </SettingsContext.Provider>
  )
}

export function useSettings() {
  const ctx = useContext(SettingsContext)
  if (!ctx) throw new Error('useSettings must be used within SettingsProvider')
  return ctx
}
