import { useCallback, useRef } from 'react'
import { useSettings } from '@/contexts/SettingsContext'

/** Tiny WebAudio beeps — no audio assets, lazy AudioContext on first use. */
export function useSound() {
  const { settings } = useSettings()
  const ctxRef = useRef<AudioContext | null>(null)
  const lastPlayRef = useRef(0)

  const beep = useCallback(
    (frequency: number, durationMs = 90, type: OscillatorType = 'sine', delayMs = 0) => {
      if (!settings.sounds) return
      try {
        if (!ctxRef.current) {
          ctxRef.current = new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)()
        }
        const ctx = ctxRef.current
        void ctx.resume()
        const start = ctx.currentTime + delayMs / 1000
        const osc = ctx.createOscillator()
        const gain = ctx.createGain()
        osc.type = type
        osc.frequency.value = frequency
        gain.gain.setValueAtTime(0.08, start)
        gain.gain.exponentialRampToValueAtTime(0.001, start + durationMs / 1000)
        osc.connect(gain).connect(ctx.destination)
        osc.start(start)
        osc.stop(start + durationMs / 1000)
      } catch {
        // Audio unavailable — stay silent.
      }
    },
    [settings.sounds],
  )

  const play = useCallback(() => {
    const now = Date.now()
    if (now - lastPlayRef.current < 100) return
    lastPlayRef.current = now
    beep(660, 80, 'triangle')
  }, [beep])

  const success = useCallback(() => {
    beep(523, 120, 'triangle')
    beep(659, 120, 'triangle', 110)
    beep(784, 160, 'triangle', 220)
  }, [beep])

  const fail = useCallback(() => {
    beep(220, 160, 'sawtooth')
    beep(165, 200, 'sawtooth', 130)
  }, [beep])

  return { play, success, fail }
}
