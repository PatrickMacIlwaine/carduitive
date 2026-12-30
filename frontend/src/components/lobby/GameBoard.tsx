import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { HelpCircle, Wifi, WifiOff, Crown } from 'lucide-react'
import { cn } from '@/lib/utils'
import { buildRuleDescription } from '@/lib/ruleDescription'
import type { GameConfig } from '@/types/lobby'
import { GameResults } from './GameResults'
import { FakeReactErrorOverlay } from '@/components/FakeReactError'
import { useSound } from '@/hooks/useSound'
import { useScreenEffects } from '@/components/ScreenEffects'

interface GameBoardProps {
  gameState: {
    game_type: string
    status: 'playing' | 'success' | 'failed'
    level: number
    played_cards: number[]
    next_expected: number
    mistakes_remaining?: number
    traps_triggered?: number
    current_direction?: 'ascending' | 'descending'
    next_parity?: 'even' | 'odd'
    zigzag_next?: 'highest' | 'lowest'
    config?: GameConfig
    player_hands: {
      [playerId: string]: {
        card_count: number
        cards_played: number[]
      }
    }
    my_hand?: {
      cards: number[]
      cards_played: number[]
    }
    progression?: {
      available_actions: string[]
      message: string
    }
  }
  currentPlayerId: string
  players: Array<{
    id: string
    name: string
    is_connected?: boolean
    is_host?: boolean
  }>
  onPlayCard: (card: number) => void
  onAdvance: () => void
  onRestart: () => void
  onReturnToLobby: () => void
  timerRemaining?: number | null
}

export function GameBoard({
  gameState,
  currentPlayerId,
  players,
  onPlayCard,
  onAdvance,
  onRestart,
  onReturnToLobby,
  timerRemaining
}: GameBoardProps) {
  const [hoveredCard, setHoveredCard] = useState<number | null>(null)
  const [selectedCardIndex, setSelectedCardIndex] = useState<number | null>(null)
  const sound = useSound()
  const { trigger: triggerScreenEffect, render: renderScreenEffect } = useScreenEffects()
  const { play: playSound, success: playSuccess, explosion: playExplosion, trap: playTrap, flip: playFlip, chaos: playChaos } = sound

  const {
    level,
    played_cards,
    player_hands,
    my_hand,
    status,
    progression
  } = gameState

  const displayDirection = gameState.current_direction ?? gameState.config?.direction
  const trapsTriggered = gameState.traps_triggered ?? 0
  // Memoized so effects depending on myCards do not re-run on every render
  // just because a fresh fallback array was allocated.
  const myCards = useMemo(() => my_hand?.cards ?? [], [my_hand])
  const minHandCard = myCards.length > 0 ? Math.min(...myCards) : null
  const maxHandCard = myCards.length > 0 ? Math.max(...myCards) : null
  const timerTotal = gameState.config?.timer_seconds ?? null
  const isChaos = gameState.config?.chaos === true
  const ruleDescription = buildRuleDescription({
    config: gameState.config,
    currentDirection: displayDirection,
    nextParity: gameState.next_parity,
    zigzagNext: gameState.zigzag_next,
  })
  const otherPlayers = players.filter(p => p.id !== currentPlayerId)

  // Fire screen/sound effects only on transitions, never on first render
  // (e.g. rejoining a level that is already failed).
  const prevStatusRef = useRef(status)
  const prevTrapsRef = useRef(trapsTriggered)
  const prevDirectionRef = useRef(displayDirection)
  const hasMountedRef = useRef(false)
  const prevPlayedLengthRef = useRef(played_cards.length)
  const localPlayRef = useRef(false)
  const hasMountedPlayedCardsRef = useRef(false)

  useEffect(() => {
    if (!hasMountedRef.current) {
      hasMountedRef.current = true
      prevStatusRef.current = status
      prevTrapsRef.current = trapsTriggered
      prevDirectionRef.current = displayDirection
      return
    }

    if (status !== prevStatusRef.current) {
      if (status === 'failed') {
        triggerScreenEffect('fail')
        playExplosion()
      } else if (status === 'success') {
        triggerScreenEffect('success')
        playSuccess()
      }
      prevStatusRef.current = status
    }

    if (trapsTriggered > prevTrapsRef.current) {
      triggerScreenEffect('trap')
      playTrap()
    }
    prevTrapsRef.current = trapsTriggered

    if (
      status === 'playing' &&
      displayDirection !== undefined &&
      prevDirectionRef.current !== undefined &&
      displayDirection !== prevDirectionRef.current
    ) {
      triggerScreenEffect('flip')
      playFlip()
    }
    prevDirectionRef.current = displayDirection
  }, [status, trapsTriggered, displayDirection, triggerScreenEffect, playSuccess, playExplosion, playTrap, playFlip])

  // Opponent plays grow played_cards without a local handlePlayCard call.
  // Play the same quiet beep handlePlayCard uses, with no screen effect;
  // local plays are already sounded there and are suppressed via
  // localPlayRef, which is cleared shortly after each local play.
  useEffect(() => {
    if (!hasMountedPlayedCardsRef.current) {
      hasMountedPlayedCardsRef.current = true
      prevPlayedLengthRef.current = played_cards.length
      return
    }
    if (played_cards.length > prevPlayedLengthRef.current && !localPlayRef.current) {
      playSound()
    }
    prevPlayedLengthRef.current = played_cards.length
  }, [played_cards.length, playSound])

  // Pulse an opponent's fan when their hand shrinks (they played a card).
  // Track previous card_count per opponent; the first player_hands seen
  // only initializes the ref so joining mid-level does not pulse.
  const prevOpponentCardCountsRef = useRef<Map<string, number> | null>(null)
  const pulseTimeoutsRef = useRef<Map<string, number>>(new Map())
  const [pulseCounts, setPulseCounts] = useState<Record<string, number>>({})
  const [pulsingPlayerIds, setPulsingPlayerIds] = useState<ReadonlySet<string>>(new Set())

  useEffect(() => {
    if (prevOpponentCardCountsRef.current === null) {
      const initial = new Map<string, number>()
      for (const [playerId, handInfo] of Object.entries(player_hands)) {
        if (playerId !== currentPlayerId) {
          initial.set(playerId, handInfo.card_count)
        }
      }
      prevOpponentCardCountsRef.current = initial
      return
    }

    const previous = prevOpponentCardCountsRef.current
    const next = new Map<string, number>()
    const justPlayed: string[] = []
    for (const [playerId, handInfo] of Object.entries(player_hands)) {
      if (playerId === currentPlayerId) continue
      next.set(playerId, handInfo.card_count)
      const previousCount = previous.get(playerId)
      if (previousCount !== undefined && handInfo.card_count < previousCount) {
        justPlayed.push(playerId)
      }
    }
    prevOpponentCardCountsRef.current = next

    if (justPlayed.length === 0) return

    setPulseCounts((prevCounts) => {
      const updated = { ...prevCounts }
      for (const playerId of justPlayed) {
        updated[playerId] = (updated[playerId] ?? 0) + 1
      }
      return updated
    })
    setPulsingPlayerIds((prevIds) => {
      const updated = new Set(prevIds)
      for (const playerId of justPlayed) {
        updated.add(playerId)
      }
      return updated
    })
    for (const playerId of justPlayed) {
      const existingTimeout = pulseTimeoutsRef.current.get(playerId)
      if (existingTimeout !== undefined) {
        window.clearTimeout(existingTimeout)
      }
      const timeoutId = window.setTimeout(() => {
        pulseTimeoutsRef.current.delete(playerId)
        setPulsingPlayerIds((prevIds) => {
          if (!prevIds.has(playerId)) return prevIds
          const updated = new Set(prevIds)
          updated.delete(playerId)
          return updated
        })
      }, 600)
      pulseTimeoutsRef.current.set(playerId, timeoutId)
    }
  }, [player_hands, currentPlayerId])

  useEffect(() => {
    const timeouts = pulseTimeoutsRef.current
    return () => {
      for (const timeoutId of timeouts.values()) {
        window.clearTimeout(timeoutId)
      }
      timeouts.clear()
    }
  }, [])

  const lastPlayedCard = played_cards.length > 0
    ? played_cards[played_cards.length - 1]
    : null

  const recentPlays = played_cards.slice(-5)
  const earlierCount = played_cards.length - recentPlays.length

  const handlePlayCard = useCallback((card: number) => {
    if (status === 'playing') {
      localPlayRef.current = true
      window.setTimeout(() => {
        localPlayRef.current = false
      }, 150)
      playSound()
      if (gameState.config?.chaos) {
        playChaos()
      }
      onPlayCard(card)
    }
  }, [status, gameState.config?.chaos, playSound, playChaos, onPlayCard])

  // Keyboard play: ←/→ move the selection, Enter/Space plays it. No card
  // is selected by default (pointer hover only lifts); reset to no
  // selection on a new level and when the hand shrinks past the selection.
  const prevLevelRef = useRef(level)
  useEffect(() => {
    if (level !== prevLevelRef.current) {
      prevLevelRef.current = level
      setSelectedCardIndex(null)
    }
  }, [level])

  useEffect(() => {
    if (selectedCardIndex !== null && selectedCardIndex >= myCards.length) {
      setSelectedCardIndex(null)
    }
  }, [myCards, selectedCardIndex])

  useEffect(() => {
    if (status !== 'playing') return

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return
      const target = event.target as HTMLElement | null
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT' || target.isContentEditable)) return

      if (event.key === 'ArrowLeft') {
        event.preventDefault()
        setSelectedCardIndex((prev) => (prev === null ? 0 : Math.max(0, prev - 1)))
      } else if (event.key === 'ArrowRight') {
        event.preventDefault()
        setSelectedCardIndex((prev) => (prev === null ? 0 : Math.min(myCards.length - 1, prev + 1)))
      } else if (event.key === 'Enter' || event.key === ' ') {
        // Let a focused button use its native Enter/Space activation
        // instead of also playing the keyboard-selected card.
        if (target?.tagName === 'BUTTON') return
        if (selectedCardIndex === null) return
        const card = myCards[selectedCardIndex]
        if (card !== undefined) {
          event.preventDefault()
          handlePlayCard(card)
        }
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [status, myCards, selectedCardIndex, handlePlayCard])

  return (
    <div className="w-full h-full flex flex-col relative">
      {renderScreenEffect()}
      {/* In-game-only easter egg: GameBoard only renders while playing. */}
      <FakeReactErrorOverlay />
      {/* Top: Level Info */}
      <div className="flex-shrink-0 py-1.5 md:py-2 px-4">
        <div className="mx-auto flex w-fit max-w-full flex-wrap justify-center items-center gap-2 sm:gap-3 rounded-full border border-border bg-background/85 px-3 py-1.5 md:px-4 shadow-sm backdrop-blur">
          <div className="inline-flex items-center gap-2 px-3 py-1 md:px-4 md:py-1.5 rounded-full bg-primary/15 text-primary">
            <span className="font-extrabold text-base md:text-lg">Level {level}</span>
          </div>
          {displayDirection === 'descending' && (
            <div className="inline-flex items-center px-2.5 py-1 md:px-3 md:py-1.5 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/40 font-bold text-sm md:text-base">
              Highest next ↓
            </div>
          )}
          {gameState.mistakes_remaining != null && gameState.mistakes_remaining > 0 && (
            <div className="inline-flex items-center px-2.5 py-1 md:px-3 md:py-1.5 rounded-full bg-muted/60 border border-muted font-bold text-sm md:text-base text-foreground">
              {gameState.mistakes_remaining} strike{gameState.mistakes_remaining === 1 ? '' : 's'} left
            </div>
          )}
          {timerRemaining != null && status === 'playing' && (
            <div className={cn(
              "inline-flex items-center px-2.5 py-1 md:px-3 md:py-1.5 rounded-lg font-mono font-extrabold text-base md:text-lg tabular-nums border",
              timerRemaining <= 5
                ? "bg-red-500/10 border-red-500/30 text-red-500 animate-pulse"
                : "bg-muted/50 border-muted text-foreground"
            )}>
              {Math.ceil(timerRemaining)}s
            </div>
          )}
        </div>
        {timerRemaining != null && status === 'playing' && timerTotal != null && timerTotal > 0 && (
          <div className="mx-auto mt-1.5 h-1 w-full max-w-md overflow-hidden rounded-full bg-muted">
            <div
              className={cn(
                'h-full rounded-full transition-[width] duration-300',
                timerRemaining <= 5 ? 'bg-red-500' : 'bg-primary',
              )}
              style={{
                width: `${Math.min(100, Math.max(0, (timerRemaining / timerTotal) * 100))}%`,
              }}
            />
          </div>
        )}
      </div>

      {/* Rule Banner: what must be played next. next_expected is only
          shown in chaos mode, where the backend picks the target randomly
          and the player cannot deduce it; in every other mode deducing
          the extreme across all hands is the game. */}
      {status === 'playing' && (
        <div className="flex-shrink-0 px-4 -mt-1" aria-live="polite">
          <div className="mx-auto flex w-fit max-w-full flex-wrap justify-center items-center gap-2 sm:gap-3 rounded-full border border-border bg-background/85 px-3 py-1.5 md:px-4 shadow-sm backdrop-blur">
            <p role="status" className="text-center text-sm md:text-base font-semibold text-foreground">
              {ruleDescription}
            </p>
            {isChaos && gameState.next_expected != null && (
              <span className="inline-flex items-center px-2.5 py-1 md:px-3 md:py-1.5 rounded-full bg-primary text-primary-foreground font-extrabold text-base md:text-xl">
                TARGET: {gameState.next_expected}
              </span>
            )}
          </div>
        </div>
      )}

      {/* Opponent Cards - Fanned */}
      <div className="flex-shrink-0 py-2 md:py-2.5 px-4">
        <div className="flex justify-center items-end gap-8" style={{ perspective: '1000px' }}>
          {otherPlayers.map((player, index) => {
            const handInfo = player_hands[player.id] || { card_count: 0 }
            const cardCount = handInfo.card_count
            const totalPlayers = otherPlayers.length
            const rotation = (index - (totalPlayers - 1) / 2) * 10
            const isConnected = player.is_connected ?? true
            const isPulsing = pulsingPlayerIds.has(player.id)
            const pulseCount = pulseCounts[player.id] ?? 0
            
            return (
              <motion.div
                key={player.id}
                initial={{ y: 20, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ delay: index * 0.1 }}
                className={cn(
                  "relative flex flex-col items-center",
                  !isConnected && "opacity-50 grayscale"
                )}
                style={{
                  transform: `rotate(${rotation}deg)`,
                  zIndex: index
                }}
              >
                {/* Connection Status Indicator */}
                <div className={cn(
                  "absolute -top-2 -right-1 z-20 w-5 h-5 rounded-full flex items-center justify-center border-2",
                  isConnected 
                    ? "bg-green-500 border-green-600" 
                    : "bg-red-500 border-red-600"
                )}>
                  {isConnected ? (
                    <Wifi className="w-3 h-3 text-white" />
                  ) : (
                    <WifiOff className="w-3 h-3 text-white" />
                  )}
                </div>
                
                {/* Fanned Card Backs */}
                <motion.div
                  key={`${player.id}-${pulseCount}`}
                  initial={{ scale: 1 }}
                  animate={{ scale: isPulsing ? 1.08 : 1 }}
                  transition={{ duration: 0.25, ease: 'easeOut' }}
                  className={cn("relative h-14 md:h-[5rem] w-10 md:w-12 min-w-10 md:min-w-12 pt-1", isPulsing && "ring-2 ring-primary rounded-lg")}
                >
                  {Array.from({ length: Math.min(cardCount, 5) }).map((_, i) => (
                    <div
                      key={i}
                      className={cn(
                        "absolute w-10 h-14 md:w-12 md:h-[4.5rem] rounded-lg border-2 shadow-md",
                        isConnected
                          ? "bg-slate-700 border-slate-600"
                          : "bg-slate-500 border-slate-400"
                      )}
                      style={{
                        transform: `translateX(${i * 6}px) translateY(${i * -1}px) rotate(${i * 2}deg)`,
                        zIndex: i
                      }}
                    >
                      {i === Math.min(cardCount, 5) - 1 && (
                        <HelpCircle className="w-5 h-5 md:w-8 md:h-8 text-slate-400 absolute inset-0 m-auto" />
                      )}
                    </div>
                  ))}
                  {cardCount > 5 && (
                    <div className="absolute bottom-2 right-4 w-6 h-6 rounded-full bg-primary text-primary-foreground text-xs font-bold flex items-center justify-center z-30">
                      +{cardCount - 5}
                    </div>
                  )}
                </motion.div>

                {/* Player Info */}
                <div className="mt-2 md:mt-3 text-center">
                  <p className="text-sm md:text-base font-semibold text-foreground truncate max-w-[96px] md:max-w-[128px]">{player.name}</p>
                  <p className="text-xs md:text-sm font-medium text-foreground">
                    {cardCount} card{cardCount !== 1 ? 's' : ''}
                  </p>
                  {!isConnected && (
                    <span className="text-xs md:text-sm text-red-500 font-semibold">Offline</span>
                  )}
                  {player.is_host && (
                    <div className="flex items-center justify-center gap-1 text-yellow-600 dark:text-yellow-400 font-semibold">
                      <Crown className="w-4 h-4" />
                      <span className="text-xs md:text-sm">Host</span>
                    </div>
                  )}
                </div>
              </motion.div>
            )
          })}
        </div>
      </div>

      {/* Center: Game Status and Last Played */}
      <div className="flex-1 flex flex-col items-center justify-center px-4 py-1 min-h-0 overflow-hidden">
        {/* Status Message */}
        {(status === 'success' || status === 'failed') && progression?.message && (
          <p className="text-base md:text-lg font-semibold text-foreground text-center mb-2 md:mb-3 rounded-full border border-border bg-background/85 px-4 py-2 shadow-sm backdrop-blur">
            {progression.message}
          </p>
        )}

        {/* Last Played Card */}
        <div className="mb-2 md:mb-3">
          <p className="text-sm md:text-base font-semibold text-foreground text-center mb-1 md:mb-2">Last Played</p>
          {lastPlayedCard != null ? (
            <motion.div
              key={lastPlayedCard}
              initial={{ scale: 0.8, rotate: -10 }}
              animate={{ scale: 1, rotate: 0 }}
              className="w-20 h-28 md:w-24 md:h-32 rounded-xl bg-white border-2 border-slate-200 shadow-2xl flex items-center justify-center relative overflow-hidden"
            >
              <div className="absolute inset-0 opacity-5 bg-[radial-gradient(circle_at_center,_var(--tw-gradient-stops))] from-slate-400 to-transparent" />
              <span className="text-5xl md:text-6xl font-extrabold text-slate-900">
                {lastPlayedCard}
              </span>
              <span className="absolute top-2 left-2 md:top-3 md:left-3 text-base md:text-xl font-extrabold text-slate-700">
                {lastPlayedCard}
              </span>
              <span className="absolute bottom-2 right-2 md:bottom-3 md:right-3 text-base md:text-xl font-extrabold text-slate-700 rotate-180">
                {lastPlayedCard}
              </span>
            </motion.div>
          ) : (
            <div className="w-20 h-28 md:w-24 md:h-32 rounded-xl border-2 border-dashed border-slate-300 flex items-center justify-center bg-slate-50/50">
              <span className="text-foreground font-medium text-sm md:text-base">Waiting...</span>
            </div>
          )}
        </div>

        {/* Recent Plays Ticker */}
        {played_cards.length > 0 && (
          <div className="flex flex-col items-center">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground mb-1">Recent plays</p>
            <div className="flex items-center justify-center gap-1.5 md:gap-2">
              {earlierCount > 0 && (
                <span className="text-xs font-medium text-muted-foreground whitespace-nowrap">+{earlierCount} earlier</span>
              )}
              {recentPlays.map((card, index) => {
                const isNewest = index === recentPlays.length - 1
                return (
                  <motion.div
                    key={`${played_cards.length - recentPlays.length + index}-${card}`}
                    layout
                    initial={isNewest ? { scale: 0.8, opacity: 0 } : false}
                    animate={{ scale: isNewest ? 1.1 : 1, opacity: 1 }}
                    className={cn(
                      'w-10 h-14 md:w-10 md:h-12 rounded-md bg-white border border-slate-200 shadow-sm flex items-center justify-center',
                      isNewest && 'ring-2 ring-primary border-primary'
                    )}
                  >
                    <span className="text-lg md:text-lg font-bold text-slate-900">{card}</span>
                  </motion.div>
                )
              })}
            </div>
          </div>
        )}
      </div>

      {/* Bottom: Your Hand (Larger and Fanned) */}
      <div className="flex-shrink-0 py-2 md:py-2.5 px-4 bg-gradient-to-t from-background to-transparent">
        <h3 className="text-center text-base md:text-lg font-bold text-foreground mb-1.5 md:mb-2">
          Your Hand
        </h3>

        {status === 'playing' && myCards.length === 0 ? (
          <div className="text-center py-4">
            <p className="text-base font-medium text-muted-foreground">All your cards are played — waiting on the others…</p>
          </div>
        ) : status === 'playing' ? (
          <div className="flex justify-center items-end pt-6 md:pt-6" style={{ perspective: '1000px' }}>
            {myCards.map((card, index) => {
              const isHovered = hoveredCard === card
              const isSelected = index === selectedCardIndex
              const isLifted = isHovered || isSelected
              const totalCards = myCards.length
              const rotation = (index - (totalCards - 1) / 2) * 6
              const horizontalOffset = (index - (totalCards - 1) / 2) * 15
              // Rank within my own hand only — never compare against other
              // players' cards, which are not exposed to this client.
              const rankHint =
                card === minHandCard
                  ? 'Lowest in your hand'
                  : card === maxHandCard
                    ? 'Highest in your hand'
                    : 'Middle card'

              return (
                <motion.button
                  key={card}
                  onClick={() => { setSelectedCardIndex(index); handlePlayCard(card) }}
                  onMouseEnter={() => setHoveredCard(card)}
                  onMouseLeave={() => setHoveredCard(null)}
                  aria-label={`Play card ${card}`}
                  whileHover={{
                    y: -20,
                    scale: 1.12,
                    zIndex: 20,
                    transition: { duration: 0.2 }
                  }}
                  whileTap={{ scale: 0.95 }}
                  initial={{ y: 0, rotate: rotation, x: horizontalOffset }}
                  animate={{
                    y: isLifted ? -20 : 0,
                    rotate: isLifted ? 0 : rotation,
                    x: isLifted ? horizontalOffset * 1.2 : horizontalOffset,
                    zIndex: isLifted ? 20 : index
                  }}
                  className={`
                    relative w-24 h-36 md:w-28 md:h-32
                    rounded-xl bg-white border-2 border-slate-300 shadow-xl
                    flex items-center justify-center
                    cursor-pointer
                    hover:border-primary hover:shadow-2xl
                    transition-shadow
                    ${isSelected ? 'ring-4 ring-primary border-primary shadow-2xl' : ''}
                  `}
                  style={{
                    marginLeft: index > 0 ? '-40px' : '0',
                    zIndex: index
                  }}
                >
                  <span className="text-5xl md:text-5xl font-extrabold text-slate-900">
                    {card}
                  </span>

                  <span className="absolute top-2 left-3 text-base md:text-lg font-extrabold text-slate-700">
                    {card}
                  </span>
                  <span className="absolute bottom-2 right-3 text-base md:text-lg font-extrabold text-slate-700 rotate-180">
                    {card}
                  </span>

                  {isLifted && (
                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className="absolute inset-0 bg-primary/10 rounded-xl flex items-center justify-center"
                    >
                      <span className="text-primary font-bold text-lg md:text-xl bg-white/95 px-4 py-2 rounded-lg shadow-lg">
                        Play
                      </span>
                    </motion.div>
                  )}
                  {isLifted && (
                    <span className="absolute -top-7 left-1/2 z-30 -translate-x-1/2 whitespace-nowrap rounded-full border border-border bg-background px-2.5 py-1 text-xs font-semibold text-foreground shadow-sm">
                      {rankHint}
                    </span>
                  )}
                </motion.button>
              )
            })}
          </div>
        ) : (
          <div className="text-center py-4">
            <p className="text-foreground font-bold text-lg md:text-xl">
              {status === 'success' ? '🎉 Level Complete!' : '💥 Level Failed'}
            </p>
          </div>
        )}

        <p className="text-center text-sm md:text-sm font-medium text-foreground mt-1.5 md:mt-2">
          {myCards.length} card{myCards.length !== 1 ? 's' : ''} in hand • {played_cards.length} played
        </p>
      </div>

      {/* Game Results Overlay */}
      {(status === 'success' || status === 'failed') && (
        <GameResults
          gameState={{
            status,
            level,
            player_hands,
            my_hand,
            progression
          }}
          players={players}
          currentPlayerId={currentPlayerId}
          onAdvance={onAdvance}
          onRestart={onRestart}
          onReturnToLobby={onReturnToLobby}
        />
      )}
    </div>
  )
}
