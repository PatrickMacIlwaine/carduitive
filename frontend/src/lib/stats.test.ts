import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import {
  STATS_STORAGE_KEY,
  defaultStats,
  readStats,
  recordResult,
  type StatsStorage,
} from './stats.ts'

class FakeStorage implements StatsStorage {
  private store = new Map<string, string>()

  getItem(key: string): string | null {
    return this.store.get(key) ?? null
  }

  setItem(key: string, value: string): void {
    this.store.set(key, value)
  }
}

class ThrowingStorage implements StatsStorage {
  getItem(): string | null {
    throw new Error('storage blocked')
  }

  setItem(): void {
    throw new Error('storage blocked')
  }
}

describe('readStats', () => {
  it('returns defaults when storage is empty', () => {
    assert.deepEqual(readStats(new FakeStorage()), defaultStats())
    assert.deepEqual(readStats(new FakeStorage()), {
      gamesPlayed: 0,
      bestLevel: 0,
      levelsCompleted: 0,
    })
  })

  it('returns defaults when no storage is available (SSR / no window)', () => {
    assert.deepEqual(readStats(), defaultStats())
  })

  it('returns defaults for corrupt JSON', () => {
    const storage = new FakeStorage()
    storage.setItem(STATS_STORAGE_KEY, '{not json')
    assert.deepEqual(readStats(storage), defaultStats())
  })

  it('returns defaults for non-object JSON', () => {
    const storage = new FakeStorage()
    storage.setItem(STATS_STORAGE_KEY, '[1, 2, 3]')
    assert.deepEqual(readStats(storage), defaultStats())
    storage.setItem(STATS_STORAGE_KEY, '"hello"')
    assert.deepEqual(readStats(storage), defaultStats())
  })

  it('swallows storage read errors and returns defaults', () => {
    assert.deepEqual(readStats(new ThrowingStorage()), defaultStats())
  })

  it('reads previously persisted stats', () => {
    const storage = new FakeStorage()
    storage.setItem(
      STATS_STORAGE_KEY,
      JSON.stringify({ gamesPlayed: 3, bestLevel: 4, levelsCompleted: 2 }),
    )
    assert.deepEqual(readStats(storage), {
      gamesPlayed: 3,
      bestLevel: 4,
      levelsCompleted: 2,
    })
  })
})

describe('recordResult', () => {
  it('a win increments gamesPlayed and levelsCompleted and sets bestLevel', () => {
    const storage = new FakeStorage()
    const result = recordResult({ level: 3, won: true }, storage)
    assert.deepEqual(result, { gamesPlayed: 1, bestLevel: 3, levelsCompleted: 1 })
    assert.deepEqual(readStats(storage), result)
  })

  it('a failure increments gamesPlayed only', () => {
    const storage = new FakeStorage()
    const result = recordResult({ level: 2, won: false }, storage)
    assert.deepEqual(result, { gamesPlayed: 1, bestLevel: 0, levelsCompleted: 0 })
    assert.deepEqual(readStats(storage), result)
  })

  it('bestLevel never decreases on a lower win', () => {
    const storage = new FakeStorage()
    recordResult({ level: 5, won: true }, storage)
    const result = recordResult({ level: 2, won: true }, storage)
    assert.deepEqual(result, { gamesPlayed: 2, bestLevel: 5, levelsCompleted: 2 })
  })

  it('bestLevel rises on a higher win and failures do not change it', () => {
    const storage = new FakeStorage()
    recordResult({ level: 2, won: true }, storage)
    recordResult({ level: 4, won: false }, storage)
    const result = recordResult({ level: 6, won: true }, storage)
    assert.deepEqual(result, { gamesPlayed: 3, bestLevel: 6, levelsCompleted: 2 })
  })

  it('recovers from corrupt stored JSON instead of throwing', () => {
    const storage = new FakeStorage()
    storage.setItem(STATS_STORAGE_KEY, 'corrupt')
    const result = recordResult({ level: 1, won: true }, storage)
    assert.deepEqual(result, { gamesPlayed: 1, bestLevel: 1, levelsCompleted: 1 })
    assert.deepEqual(readStats(storage), result)
  })

  it('swallows storage errors and still returns the updated stats', () => {
    const result = recordResult({ level: 2, won: true }, new ThrowingStorage())
    assert.deepEqual(result, { gamesPlayed: 1, bestLevel: 2, levelsCompleted: 1 })
  })
})
