import { useEffect, useRef } from 'react'
import { motion } from 'framer-motion'
import { ConfettiBurst } from '@/components/ConfettiBurst'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import { playerColor } from '@/lib/playerColor'
import { recordResult } from '@/lib/stats'

interface PlayHistoryEntry {
  player_id: string
  player_name: string
  card: number
}

interface FailureInfo {
  player_id: string
  player_name: string
  card_played: number
  card_expected: number
}

interface GameResultsProps {
  gameState: {
    status: 'success' | 'failed'
    level: number
    player_hands: {
      [playerId: string]: {
        card_count: number
        cards_played: number[]
        cards?: number[]
      }
    }
    my_hand?: {
      cards: number[]
      cards_played: number[]
    }
    progression?: {
      available_actions: string[]
      message: string
      restart_level?: number
      next_level?: number
      max_level?: number
      play_history?: PlayHistoryEntry[]
      failure?: FailureInfo
      is_timeout?: boolean
    }
  }
  players: Array<{
    id: string
    name: string
    is_host?: boolean
  }>
  currentPlayerId: string
  onAdvance: () => void
  onRestart: () => void
  onReturnToLobby: () => void
}

function TimelineCard({ value, playerName, playerId, isYou, variant = 'default', delay = 0 }: {
  value: number
  playerName: string
  playerId?: string
  isYou: boolean
  variant?: 'default' | 'error' | 'expected'
  delay?: number
}) {
  const color = playerId ? playerColor(playerId) : undefined
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.8 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ delay }}
      className="flex flex-col items-center gap-1"
    >
      <div
        className={cn(
          "w-11 h-16 rounded-lg border-2 flex items-center justify-center text-base font-bold shadow-sm",
          variant === 'default' && "bg-slate-200 dark:bg-slate-700 border-slate-300 dark:border-slate-600 text-slate-700 dark:text-slate-200",
          variant === 'error' && "bg-red-100 dark:bg-red-950 border-red-400 dark:border-red-700 text-red-700 dark:text-red-400",
          variant === 'expected' && "bg-green-100 dark:bg-green-950 border-green-400 dark:border-green-700 text-green-700 dark:text-green-400"
        )}
      >
        {value}
      </div>
      <span
        className={cn(
          "inline-flex items-center gap-1 text-[10px] truncate max-w-[3.5rem] text-center",
          !color && (isYou ? "text-primary font-medium" : "text-muted-foreground")
        )}
        style={color ? { color } : undefined}
      >
        {color && (
          <span
            aria-hidden="true"
            className="h-2 w-2 shrink-0 rounded-full"
            style={{ backgroundColor: color }}
          />
        )}
        <span className="truncate">{isYou ? 'You' : playerName}</span>
      </span>
    </motion.div>
  )
}

function TimelineArrow({ delay = 0 }: { delay?: number }) {
  return (
    <motion.span
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay }}
      className="text-muted-foreground text-xs self-start mt-5"
    >
      →
    </motion.span>
  )
}

export function GameResults({
  gameState,
  players,
  currentPlayerId,
  onAdvance,
  onRestart,
  onReturnToLobby
}: GameResultsProps) {
  const { status, level, player_hands, my_hand, progression } = gameState
  const isWin = status === 'success'
  const isHost = players.some((player) => player.id === currentPlayerId && player.is_host)
  const availableActions = progression?.available_actions ?? []
  const canAdvance = availableActions.includes('advance')
  const canRestart = availableActions.includes('restart')
  const isDeckConquered = isWin && canRestart && !canAdvance

  // Record the result exactly once per (level, status). This component only
  // renders on 'success'/'failed' (see GameBoard), so every render here is a
  // level that ended. The ref key resets itself when a new level/status
  // arrives, and dies with the component on unmount.
  const recordedResultKeyRef = useRef<string | null>(null)
  useEffect(() => {
    const key = `${level}-${status}`
    if (recordedResultKeyRef.current === key) return
    recordedResultKeyRef.current = key
    recordResult({ level, won: status === 'success' })
  }, [level, status])
  const isTimeout = progression?.is_timeout ?? false
  const failure = progression?.failure
  const playHistory = progression?.play_history ?? []
  const restartLevel = progression?.restart_level ?? level
  const maxLevel = progression?.max_level

  // Who held the card that should have been played (failure reveal only).
  let expectedHolder: string | undefined
  if (failure) {
    for (const player of players) {
      if (player_hands[player.id]?.cards?.includes(failure.card_expected)) {
        expectedHolder = player.id === currentPlayerId ? 'you' : player.name
        break
      }
    }
  }

  // On failure: collect remaining cards per player for display after the timeline
  const remainingByPlayer: { playerId: string; name: string; isYou: boolean; cards: number[] }[] = []
  if (!isWin) {
    for (const player of players) {
      const handInfo = player_hands[player.id]
      if (!handInfo) continue
      const isYou = player.id === currentPlayerId
      const cards = isYou && my_hand ? my_hand.cards : (handInfo.cards ?? [])
      if (cards.length > 0) {
        remainingByPlayer.push({ playerId: player.id, name: player.name, isYou, cards })
      }
    }
  }

  // End-of-level sounds (success / explosion) are played by GameBoard on
  // the status transition, so they fire exactly once. This overlay only
  // visualises the result (confetti included).

  return (
    <>
      {isWin && <ConfettiBurst />}
      <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="absolute inset-0 bg-background/95 flex items-center justify-center z-20 p-4"
    >
      <Card className="w-full max-w-2xl max-h-[80vh] overflow-auto">
        <CardHeader className="text-center pb-3">
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ type: "spring", bounce: 0.5 }}
          >
            {isDeckConquered && (
              <h2 className="text-3xl md:text-4xl font-extrabold tracking-tight mb-2 text-amber-500">
                🏆 Deck Conquered!
              </h2>
            )}
            <CardTitle className={cn(
              "text-4xl md:text-5xl font-extrabold tracking-tight mb-2",
              isWin ? "text-green-500" : isTimeout ? "text-amber-500" : "text-red-500"
            )}>
              {isWin ? '🎉 Level Complete!' : isTimeout ? '⏰ Time\'s up' : '💥 Level Failed'}
            </CardTitle>
            <p className="text-base md:text-lg font-semibold text-foreground">
              Level {level}{maxLevel != null ? ` of ${maxLevel}` : ''}
            </p>
          </motion.div>
        </CardHeader>

        <CardContent className="space-y-5">
          {/* Deck conquered message */}
          {isDeckConquered && progression?.message && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="rounded-lg bg-green-50 dark:bg-green-950/30 border border-green-200 dark:border-green-900 p-4 text-center"
              role="status"
            >
              <p className="text-base md:text-lg font-semibold text-green-700 dark:text-green-400">
                {progression.message}
              </p>
            </motion.div>
          )}

          {/* Timeout message */}
          {!isWin && isTimeout && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="rounded-lg bg-orange-50 dark:bg-orange-950/30 border border-orange-200 dark:border-orange-900 p-4"
            >
              <p className="font-medium text-orange-700 dark:text-orange-400">
                Ran out of time on Level {level}
              </p>
            </motion.div>
          )}

          {/* What went wrong (failed only) */}
          {!isWin && failure && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="rounded-lg bg-red-600 text-white border border-red-700 shadow-lg p-4"
              role="alert"
            >
              <p className="text-base md:text-lg font-bold">
                {failure.player_id === currentPlayerId ? 'You' : failure.player_name} played{' '}
                <span className="font-extrabold">{failure.card_played}</span> — expected{' '}
                <span className="font-extrabold">{failure.card_expected}</span>
              </p>
              <p className="mt-1 text-sm text-white/90">
                {failure.card_expected} was held by {expectedHolder ?? 'another player'}
              </p>
            </motion.div>
          )}

          {/* Timeline */}
          {playHistory.length > 0 && (
            <div>
              <p className="text-sm font-medium text-muted-foreground mb-3">
                {isWin ? 'Play order' : 'Play history'}
              </p>
              <div className="flex flex-wrap items-start gap-1.5">
                {playHistory.map((play, idx) => (
                  <div key={idx} className="flex items-start gap-1.5">
                    {idx > 0 && <TimelineArrow delay={idx * 0.04} />}
                    <TimelineCard
                      value={play.card}
                      playerName={play.player_name}
                      playerId={play.player_id}
                      isYou={play.player_id === currentPlayerId}
                      delay={idx * 0.04}
                    />
                  </div>
                ))}
                {/* Failed card at the end */}
                {failure && (
                  <div className="flex items-start gap-1.5">
                    {playHistory.length > 0 && <TimelineArrow delay={playHistory.length * 0.04} />}
                    <TimelineCard
                      value={failure.card_played}
                      playerName={failure.player_name}
                      playerId={failure.player_id}
                      isYou={failure.player_id === currentPlayerId}
                      variant="error"
                      delay={playHistory.length * 0.04}
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Remaining cards on failure */}
          {!isWin && remainingByPlayer.length > 0 && (
            <div>
              <p className="text-sm font-medium text-muted-foreground mb-2">Cards remaining</p>
              <div className="flex flex-wrap gap-4">
                {remainingByPlayer.map((entry, idx) => (
                  <div key={idx} className="flex items-center gap-2">
                    <span
                      className="inline-flex items-center gap-1.5 text-sm font-medium"
                      style={{ color: playerColor(entry.playerId) }}
                    >
                      <span
                        aria-hidden="true"
                        className="h-2 w-2 shrink-0 rounded-full"
                        style={{ backgroundColor: playerColor(entry.playerId) }}
                      />
                      {entry.isYou ? 'You' : entry.name}:
                    </span>
                    <div className="flex gap-1">
                      {entry.cards.map((card, ci) => (
                        <div
                          key={ci}
                          className="w-9 h-13 rounded border-2 bg-white dark:bg-slate-800 border-primary/30 flex items-center justify-center text-sm font-bold text-primary"
                        >
                          {card}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Actions */}
          <div className="flex flex-wrap justify-center gap-4 pt-4 border-t">
            {canAdvance && (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={onAdvance}
                className="inline-flex min-h-12 items-center justify-center px-8 py-3 bg-green-500 hover:bg-green-600 text-white rounded-lg text-base font-semibold shadow-lg"
              >
                Advance to Level {level + 1}
              </motion.button>
            )}
            {canRestart && (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={onRestart}
                className="inline-flex min-h-12 items-center justify-center px-8 py-3 bg-red-500 hover:bg-red-600 text-white rounded-lg text-base font-semibold shadow-lg"
              >
                {isDeckConquered
                  ? 'Play Again'
                  : restartLevel === level
                    ? `Try Level ${level} Again`
                    : `Back to Level ${restartLevel}`}
              </motion.button>
            )}
            {isHost ? (
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={onReturnToLobby}
                className="inline-flex min-h-12 items-center justify-center px-8 py-3 bg-slate-600 hover:bg-slate-700 text-white rounded-lg text-base font-semibold shadow-lg"
              >
                Back to Lobby
              </motion.button>
            ) : (
              <p className="w-full text-center text-xs text-muted-foreground">
                Host can return everyone to the lobby to change the game mode.
              </p>
            )}
          </div>
        </CardContent>
      </Card>
      </motion.div>
    </>
  )
}
