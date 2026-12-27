export const STATS_STORAGE_KEY = 'carduitive:stats'

export interface PlayerStats {
  gamesPlayed: number
  bestLevel: number
  levelsCompleted: number
}

export interface RecordResultInput {
  level: number
  won: boolean
}

/** Minimal storage surface used by the stats store. */
export interface StatsStorage {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
}

export function defaultStats(): PlayerStats {
  return { gamesPlayed: 0, bestLevel: 0, levelsCompleted: 0 }
}

function resolveStorage(storage?: StatsStorage): StatsStorage | undefined {
  if (storage) return storage
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      return window.localStorage
    }
    if (typeof localStorage !== 'undefined') {
      return localStorage
    }
  } catch {
    // Storage access itself can throw (e.g. blocked cookies); treat as absent.
    return undefined
  }
  return undefined
}

function sanitizeCount(value: unknown): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) return 0
  return Math.floor(value)
}

export function readStats(storage?: StatsStorage): PlayerStats {
  const resolved = resolveStorage(storage)
  if (!resolved) return defaultStats()
  try {
    const raw = resolved.getItem(STATS_STORAGE_KEY)
    if (!raw) return defaultStats()
    const parsed: unknown = JSON.parse(raw)
    if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
      return defaultStats()
    }
    const record = parsed as Record<string, unknown>
    return {
      gamesPlayed: sanitizeCount(record.gamesPlayed),
      bestLevel: sanitizeCount(record.bestLevel),
      levelsCompleted: sanitizeCount(record.levelsCompleted),
    }
  } catch {
    // Corrupt JSON or a throwing storage: fall back to defaults.
    return defaultStats()
  }
}

export function recordResult(
  result: RecordResultInput,
  storage?: StatsStorage,
): PlayerStats {
  const current = readStats(storage)
  const next: PlayerStats = {
    gamesPlayed: current.gamesPlayed + 1,
    bestLevel: current.bestLevel,
    levelsCompleted: current.levelsCompleted,
  }
  if (result.won) {
    next.levelsCompleted = current.levelsCompleted + 1
    if (Number.isFinite(result.level)) {
      next.bestLevel = Math.max(current.bestLevel, result.level)
    }
  }
  try {
    const resolved = resolveStorage(storage)
    resolved?.setItem(STATS_STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Storage full/blocked — stats just won't persist; still return next.
  }
  return next
}
