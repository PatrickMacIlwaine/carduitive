const PALETTE = [
  '#088395', '#f59e0b', '#22c55e', '#ec4899', '#8b5cf6', '#06b6d4', '#f97316', '#84cc16',
]

/** Deterministic accent color per player id — same player, same color everywhere. */
export function playerColor(playerId: string): string {
  let hash = 0
  for (let i = 0; i < playerId.length; i++) {
    hash = (hash * 31 + playerId.charCodeAt(i)) >>> 0
  }
  return PALETTE[hash % PALETTE.length]
}
