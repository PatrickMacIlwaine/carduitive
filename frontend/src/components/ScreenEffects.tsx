import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSettings } from '@/contexts/SettingsContext'

export type ScreenEffectType = 'fail' | 'success' | 'trap' | 'flip'

export interface UseScreenEffectsReturn {
  /** Fire an overlay effect. A newer trigger replaces any running one. */
  trigger: (type: ScreenEffectType) => void
  /** Render the active overlay (or null). Mount once in the board. */
  render: () => ReactNode
}

interface ActiveEffect {
  id: number
  type: ScreenEffectType
}

const EFFECT_CLASS: Record<ScreenEffectType, string> = {
  fail: 'screen-effect-fail bg-red-500/40',
  success: 'screen-effect-success bg-amber-400/30',
  trap: 'screen-effect-trap bg-red-500/30',
  flip: 'screen-effect-flip bg-amber-300/20',
}

const EFFECT_DURATION_MS: Record<ScreenEffectType, number> = {
  fail: 600,
  success: 500,
  trap: 400,
  flip: 300,
}

/**
 * CSS-animated screen shake / flash overlays (keyframes live in index.css;
 * `prefers-reduced-motion` drops the shake, keeping only the flash).
 * Pointer-transparent and self-unmounting, so it never blocks play.
 */
export function useScreenEffects(): UseScreenEffectsReturn {
  const { settings } = useSettings()
  const [effect, setEffect] = useState<ActiveEffect | null>(null)
  const timeoutRef = useRef<number | null>(null)
  const counterRef = useRef(0)

  const clearPendingTimeout = useCallback(() => {
    if (timeoutRef.current !== null) {
      window.clearTimeout(timeoutRef.current)
      timeoutRef.current = null
    }
  }, [])

  useEffect(() => clearPendingTimeout, [clearPendingTimeout])

  const trigger = useCallback(
    (type: ScreenEffectType) => {
      if (!settings.effects) return
      clearPendingTimeout()
      counterRef.current += 1
      setEffect({ id: counterRef.current, type })
      timeoutRef.current = window.setTimeout(() => {
        setEffect(null)
        timeoutRef.current = null
      }, EFFECT_DURATION_MS[type])
    },
    [clearPendingTimeout, settings.effects],
  )

  const render = useCallback((): ReactNode => {
    if (!effect) return null
    return (
      <div
        key={effect.id}
        aria-hidden="true"
        className={`pointer-events-none fixed inset-0 z-[90] ${EFFECT_CLASS[effect.type]}`}
      />
    )
  }, [effect])

  return { trigger, render }
}
