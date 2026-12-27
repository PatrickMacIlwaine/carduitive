import { useCallback, useRef } from 'react'
import { useSettings } from '@/contexts/SettingsContext'

export interface UseSoundReturn {
  play: () => void
  success: () => void
  fail: () => void
  explosion: () => void
  trap: () => void
  flip: () => void
  chaos: () => void
}

interface ToneOptions {
  frequency: number
  durationMs?: number
  type?: OscillatorType
  delayMs?: number
  /** Sweep the oscillator frequency to this value by the end of the tone. */
  sweepTo?: number
  /** Detune in cents applied to this oscillator. */
  detune?: number
  /** Peak gain (0–1), scaled by settings.volume. Default 0.16. */
  gain?: number
  /** Also play a second, slightly detuned oscillator at reduced gain. */
  detunedSecond?: boolean
}

interface NoiseOptions {
  durationMs?: number
  delayMs?: number
  /** Peak gain (0–1), scaled by settings.volume. Default 0.16. */
  gain?: number
  /** Low-pass filter start frequency in Hz. */
  filterStartHz?: number
  /** Low-pass filter end frequency in Hz; omitted = no filter sweep. */
  filterSweepToHz?: number
}

const DEFAULT_GAIN = 0.16

/**
 * Loud, wild WebAudio beeps — no audio assets, lazy AudioContext on first
 * use. Every helper goes through `getContext`, which enforces the
 * `settings.sounds` gate and the `settings.volume === 0` mute and swallows
 * AudioContext errors, so new effects get the gate for free. `tone` and
 * `noise` scale every gain by `settings.volume`. The 100ms throttle lives
 * only on `play()`.
 */
export function useSound(): UseSoundReturn {
  const { settings } = useSettings()
  const ctxRef = useRef<AudioContext | null>(null)
  const lastPlayRef = useRef(0)
  const volume = Math.min(1, Math.max(0, settings.volume))

  const getContext = useCallback((): AudioContext | null => {
    if (!settings.sounds || volume <= 0) return null
    try {
      if (!ctxRef.current) {
        ctxRef.current = new (window.AudioContext ||
          (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)()
      }
      const ctx = ctxRef.current
      void ctx.resume()
      return ctx
    } catch {
      // Audio unavailable — stay silent.
      return null
    }
  }, [settings.sounds, volume])

  const tone = useCallback(
    (options: ToneOptions) => {
      const ctx = getContext()
      if (!ctx) return
      try {
        const {
          frequency,
          durationMs = 90,
          type = 'sine',
          delayMs = 0,
          sweepTo,
          detune = 0,
          gain = DEFAULT_GAIN,
          detunedSecond = false,
        } = options
        const scaledGain = gain * volume
        const start = ctx.currentTime + delayMs / 1000
        const end = start + durationMs / 1000

        const startOscillator = (cents: number, amplitude: number) => {
          const osc = ctx.createOscillator()
          const toneGain = ctx.createGain()
          osc.type = type
          osc.frequency.setValueAtTime(frequency, start)
          if (sweepTo !== undefined) {
            osc.frequency.exponentialRampToValueAtTime(Math.max(1, sweepTo), end)
          }
          osc.detune.value = cents
          toneGain.gain.setValueAtTime(amplitude, start)
          toneGain.gain.exponentialRampToValueAtTime(0.001, end)
          osc.connect(toneGain).connect(ctx.destination)
          osc.start(start)
          osc.stop(end)
        }

        startOscillator(detune, scaledGain)
        if (detunedSecond) {
          startOscillator(detune + 18, scaledGain * 0.6)
        }
      } catch {
        // Audio unavailable — stay silent.
      }
    },
    [getContext, volume],
  )

  const noise = useCallback(
    (options: NoiseOptions = {}) => {
      const ctx = getContext()
      if (!ctx) return
      try {
        const {
          durationMs = 200,
          delayMs = 0,
          gain = DEFAULT_GAIN,
          filterStartHz = 1200,
          filterSweepToHz,
        } = options
        const scaledGain = gain * volume
        const durationSec = durationMs / 1000
        const buffer = ctx.createBuffer(1, Math.max(1, Math.floor(ctx.sampleRate * durationSec)), ctx.sampleRate)
        const data = buffer.getChannelData(0)
        for (let i = 0; i < data.length; i += 1) {
          data[i] = Math.random() * 2 - 1
        }
        const start = ctx.currentTime + delayMs / 1000
        const source = ctx.createBufferSource()
        source.buffer = buffer
        const filter = ctx.createBiquadFilter()
        filter.type = 'lowpass'
        filter.frequency.setValueAtTime(filterStartHz, start)
        if (filterSweepToHz !== undefined) {
          filter.frequency.exponentialRampToValueAtTime(Math.max(20, filterSweepToHz), start + durationSec)
        }
        const noiseGain = ctx.createGain()
        noiseGain.gain.setValueAtTime(scaledGain, start)
        noiseGain.gain.exponentialRampToValueAtTime(0.001, start + durationSec)
        source.connect(filter).connect(noiseGain).connect(ctx.destination)
        source.start(start)
        source.stop(start + durationSec)
      } catch {
        // Audio unavailable — stay silent.
      }
    },
    [getContext, volume],
  )

  const play = useCallback(() => {
    const now = Date.now()
    if (now - lastPlayRef.current < 100) return
    lastPlayRef.current = now
    tone({ frequency: 660, durationMs: 80, type: 'triangle', detunedSecond: true })
  }, [tone])

  const success = useCallback(() => {
    // Longer, louder arpeggio than the original three-note version.
    const notes = [523, 659, 784, 1047, 1319]
    notes.forEach((frequency, index) => {
      tone({
        frequency,
        durationMs: index === notes.length - 1 ? 260 : 140,
        type: 'triangle',
        delayMs: index * 100,
        detunedSecond: index >= 2,
      })
    })
    tone({ frequency: 262, durationMs: 450, type: 'sine', gain: 0.1 })
  }, [tone])

  const fail = useCallback(() => {
    noise({ durationMs: 250, gain: 0.18, filterStartHz: 500, filterSweepToHz: 90 })
    tone({ frequency: 220, durationMs: 400, type: 'sawtooth', sweepTo: 55, detunedSecond: true })
    tone({ frequency: 165, durationMs: 450, type: 'sawtooth', delayMs: 100, sweepTo: 49 })
  }, [tone, noise])

  /** ~600ms explosion: generated-noise burst closing through a low-pass
   *  sweep, plus a descending sawtooth and a sub-bass drop. */
  const explosion = useCallback(() => {
    noise({
      durationMs: 600,
      gain: 0.22,
      filterStartHz: 1600,
      filterSweepToHz: 60,
    })
    tone({ frequency: 180, durationMs: 600, type: 'sawtooth', sweepTo: 30, gain: 0.18, detunedSecond: true })
    tone({ frequency: 90, durationMs: 600, type: 'sine', sweepTo: 25, gain: 0.16 })
  }, [tone, noise])

  /** Sharp descending square sweep for traps — buzzy and chaotic. */
  const trap = useCallback(() => {
    tone({ frequency: 880, durationMs: 280, type: 'square', sweepTo: 110, gain: 0.18, detunedSecond: true })
    tone({ frequency: 660, durationMs: 260, type: 'square', delayMs: 40, sweepTo: 80, gain: 0.12 })
  }, [tone])

  /** Quick two-tone sweep: up, then back down. */
  const flip = useCallback(() => {
    tone({ frequency: 440, durationMs: 90, type: 'triangle', sweepTo: 880, gain: 0.16, detunedSecond: true })
    tone({ frequency: 880, durationMs: 90, type: 'triangle', delayMs: 90, sweepTo: 440, gain: 0.16 })
  }, [tone])

  /** Rapid randomized arpeggio of 5–6 beeps. */
  const chaos = useCallback(() => {
    const pool = [392, 523, 659, 784, 988, 1175, 1319, 1568]
    const types: OscillatorType[] = ['square', 'triangle', 'sawtooth']
    const count = 5 + Math.floor(Math.random() * 2) // 5–6 beeps
    for (let i = 0; i < count; i += 1) {
      tone({
        frequency: pool[Math.floor(Math.random() * pool.length)],
        durationMs: 70,
        type: types[Math.floor(Math.random() * types.length)],
        delayMs: i * 60,
        gain: 0.14,
        detunedSecond: Math.random() < 0.4,
      })
    }
  }, [tone])

  return { play, success, fail, explosion, trap, flip, chaos }
}
