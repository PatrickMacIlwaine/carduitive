import { useEffect, useRef, useState } from 'react'
import { X, Settings, Heart, Skull, ArrowUpAZ, ArrowDownZA, Shuffle, Zap, Timer, LifeBuoy, RefreshCcw, Scale, Bomb, Hash, CircleDot, Sigma, Sparkles, Dices, Compass, ArrowDownUp, Crosshair, Link, Crown, Worm, Medal, ArrowLeftRight, Ghost, Bug } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import type { GameConfig } from '@/types/lobby'
import { useSettings } from '@/contexts/SettingsContext'

interface GameSettingsModalProps {
  isOpen: boolean
  onClose: () => void
  config: GameConfig
  onConfigChange: (config: Partial<GameConfig>) => void
  isHost: boolean
}

export const PRESETS: { label: string; description: string; icon: typeof Heart; config: Omit<GameConfig, 'failure_mode'> }[] = [
  {
    label: 'Classic',
    description: 'Sorted, no timer',
    icon: Heart,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Speed',
    description: '15s timer per level',
    icon: Zap,
    config: { cards_sorted: true, timer_seconds: 15, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Reverse',
    description: 'Play the highest card',
    icon: ArrowDownZA,
    config: { cards_sorted: true, timer_seconds: null, direction: 'descending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Second Chance',
    description: 'One wrong play per level, no fail',
    icon: LifeBuoy,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 1, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Flip-Flop',
    description: 'Direction flips every 4 plays',
    icon: RefreshCcw,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: 4, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Parity Patrol',
    description: 'Alternate even, odd, even, odd',
    icon: Scale,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: true, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Traps',
    description: 'Hidden trap cards flip the direction',
    icon: Bomb,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 2, filter_mode: 'all', chaos: false, random_direction: false },
  },
  {
    label: 'Odd Hunt',
    description: 'Only odd cards count',
    icon: Hash,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'odd', chaos: false, random_direction: false },
  },
  {
    label: 'Even Steven',
    description: 'Only even cards count',
    icon: CircleDot,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'even', chaos: false, random_direction: false },
  },
  {
    label: 'Prime Time',
    description: 'Only prime numbers count',
    icon: Sigma,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'prime', chaos: false, random_direction: false },
  },
  {
    label: 'Golden',
    description: 'Only Fibonacci numbers count',
    icon: Sparkles,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'fibonacci', chaos: false, random_direction: false },
  },
  {
    label: 'Chaos',
    description: 'Random card every play — good luck',
    icon: Dices,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: true, random_direction: false },
  },
  {
    label: 'Wild Direction',
    description: 'Direction re-rolls every play',
    icon: Compass,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: true },
  },
  {
    label: 'Zigzag',
    description: 'Highest, lowest, highest, lowest',
    icon: ArrowDownUp,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: true, median_mode: false },
  },
  {
    label: 'Median Mindfuck',
    description: 'Play the middle card of everything left',
    icon: Crosshair,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: true },
  },
  {
    label: 'Chain Reaction',
    description: 'Stay within 10 of the last card',
    icon: Link,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: 10, golden_card: false },
  },
  {
    label: 'Golden',
    description: 'Playing the 100 grants a free strike',
    icon: Crown,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: null, golden_card: true },
  },
  {
    label: 'Snake',
    description: 'Next higher card, wraps to the lowest',
    icon: Worm,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: null, golden_card: false, snake: true },
  },
  {
    label: 'Runner-Up',
    description: 'Play the second-lowest card left',
    icon: Medal,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: null, golden_card: false, snake: false, runner_up: true, parity_flip: false, ghost_median: false },
  },
  {
    label: 'Parity Flip',
    description: 'Even last → highest, odd last → lowest',
    icon: ArrowLeftRight,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: null, golden_card: false, snake: false, runner_up: false, parity_flip: true, ghost_median: false },
  },
  {
    label: 'Ghost Median',
    description: 'Closest card to the median of played cards',
    icon: Ghost,
    config: { cards_sorted: true, timer_seconds: null, direction: 'ascending', mistakes_allowed: 0, flip_every: null, parity_mode: false, traps_per_level: 0, filter_mode: 'all', chaos: false, random_direction: false, zigzag: false, median_mode: false, chain_gap: null, golden_card: false, snake: false, runner_up: false, parity_flip: false, ghost_median: true },
  },
]

export function configMatchesPreset(config: GameConfig, preset: Omit<GameConfig, 'failure_mode'>): boolean {
  return (
    (config.cards_sorted ?? true) === (preset.cards_sorted ?? true) &&
    (config.timer_seconds ?? null) === (preset.timer_seconds ?? null) &&
    (config.direction ?? 'ascending') === (preset.direction ?? 'ascending') &&
    (config.mistakes_allowed ?? 0) === (preset.mistakes_allowed ?? 0) &&
    (config.flip_every ?? null) === (preset.flip_every ?? null) &&
    (config.parity_mode ?? false) === (preset.parity_mode ?? false) &&
    (config.traps_per_level ?? 0) === (preset.traps_per_level ?? 0) &&
    (config.filter_mode ?? 'all') === (preset.filter_mode ?? 'all') &&
    (config.chaos ?? false) === (preset.chaos ?? false) &&
    (config.random_direction ?? false) === (preset.random_direction ?? false) &&
    (config.zigzag ?? false) === (preset.zigzag ?? false) &&
    (config.median_mode ?? false) === (preset.median_mode ?? false) &&
    (config.chain_gap ?? null) === (preset.chain_gap ?? null) &&
    (config.golden_card ?? false) === (preset.golden_card ?? false) &&
    (config.snake ?? false) === (preset.snake ?? false) &&
    (config.runner_up ?? false) === (preset.runner_up ?? false) &&
    (config.parity_flip ?? false) === (preset.parity_flip ?? false) &&
    (config.ghost_median ?? false) === (preset.ghost_median ?? false)
  )
}

export function GameSettingsModal({ isOpen, onClose, config, onConfigChange, isHost }: GameSettingsModalProps) {
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const { settings, updateSettings } = useSettings()

  useEffect(() => {
    if (!isOpen) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  useEffect(() => {
    if (isOpen) {
      closeButtonRef.current?.focus()
    }
  }, [isOpen])

  useEffect(() => {
    if (!isOpen) {
      setSearchQuery('')
    }
  }, [isOpen])

  const failureMode = config.failure_mode ?? 'forgiving'
  const cardsSorted = config.cards_sorted ?? true
  const timerSeconds = config.timer_seconds ?? null

  const trimmedQuery = searchQuery.trim()
  const normalizedQuery = trimmedQuery.toLowerCase()
  const filteredPresets =
    normalizedQuery === ''
      ? PRESETS
      : PRESETS.filter(
          (preset) =>
            preset.label.toLowerCase().includes(normalizedQuery) ||
            preset.description.toLowerCase().includes(normalizedQuery),
        )

  if (!isOpen) return null

  return (
    <div role="dialog" aria-modal="true" aria-label="Game Settings" className="fixed inset-0 z-[110] flex items-center justify-center">
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />
      <Card className="relative z-10 w-full max-w-md mx-4 max-h-[90vh] overflow-auto">
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <Settings className="w-5 h-5" />
              Game Settings
            </CardTitle>
            <Button ref={closeButtonRef} variant="ghost" size="sm" onClick={onClose} aria-label="Close" className="focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2">
              <X className="w-4 h-4" />
            </Button>
          </div>
          <CardDescription>
            {isHost ? 'Configure the rules before starting' : 'Game rules set by host'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Presets */}
          <div>
            <label className="text-sm font-medium mb-2 block">Game Mode</label>
            <Input
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search modes…"
              aria-label="Search game modes"
              className="mb-2"
            />
            {filteredPresets.length === 0 ? (
              <p className="text-sm text-muted-foreground">No modes match “{trimmedQuery}”.</p>
            ) : (
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
                {filteredPresets.map((preset) => {
                  const Icon = preset.icon
                  const isActive = configMatchesPreset(config, preset.config)
                  return (
                    <button
                      key={preset.label}
                      disabled={!isHost}
                      onClick={() => onConfigChange({ ...preset.config, failure_mode: config.failure_mode ?? 'forgiving' })}
                      className={`flex flex-col items-center gap-1.5 p-3 rounded-lg border-2 transition-colors ${
                        isActive
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-muted hover:border-muted-foreground/30'
                      } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
                    >
                      <Icon className="w-5 h-5" />
                      <span className="font-medium text-xs">{preset.label}</span>
                      <span className="text-[10px] text-muted-foreground text-center leading-tight">{preset.description}</span>
                    </button>
                  )
                })}
              </div>
            )}
          </div>

          {/* Timer */}
          <div>
            <label className="text-sm font-medium mb-2 block">Timer</label>
            <div className="grid grid-cols-4 gap-2">
              {([null, 5, 10, 15] as const).map((value) => (
                <button
                  key={String(value)}
                  disabled={!isHost}
                  onClick={() => onConfigChange({ timer_seconds: value })}
                  className={`flex flex-col items-center gap-1 p-3 rounded-lg border-2 transition-colors ${
                    timerSeconds === value
                      ? 'border-primary bg-primary/10 text-primary'
                      : 'border-muted hover:border-muted-foreground/30'
                  } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
                >
                  <Timer className="w-5 h-5" />
                  <span className="font-medium text-xs">{value === null ? 'Off' : `${value}s`}</span>
                </button>
              ))}
            </div>
          </div>

          {/* On Failure */}
          <div>
            <label className="text-sm font-medium mb-2 block">On Failure</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                disabled={!isHost}
                onClick={() => onConfigChange({ failure_mode: 'forgiving' })}
                className={`flex flex-col items-center gap-2 p-4 rounded-lg border-2 transition-colors ${
                  failureMode === 'forgiving'
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-muted hover:border-muted-foreground/30'
                } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
              >
                <Heart className="w-6 h-6" />
                <span className="font-medium text-sm">Forgiving</span>
                <span className="text-xs text-muted-foreground text-center">Restart from the level you failed</span>
              </button>
              <button
                disabled={!isHost}
                onClick={() => onConfigChange({ failure_mode: 'hardcore' })}
                className={`flex flex-col items-center gap-2 p-4 rounded-lg border-2 transition-colors ${
                  failureMode === 'hardcore'
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-muted hover:border-muted-foreground/30'
                } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
              >
                <Skull className="w-6 h-6" />
                <span className="font-medium text-sm">Hardcore</span>
                <span className="text-xs text-muted-foreground text-center">Back to Level 1 on any failure</span>
              </button>
            </div>
          </div>

          {/* Easter eggs (local setting, not part of the game config) */}
          <div>
            <label className="text-sm font-medium mb-2 block">Easter Eggs</label>
            <button
              type="button"
              role="switch"
              aria-checked={settings.fakeErrors}
              aria-label="Fake runtime errors"
              onClick={() => updateSettings({ fakeErrors: !settings.fakeErrors })}
              className={`flex w-full items-center justify-between gap-3 p-3 rounded-lg border-2 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 ${
                settings.fakeErrors
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-muted hover:border-muted-foreground/30'
              }`}
            >
              <span className="flex items-center gap-2 text-left">
                <Bug className="w-5 h-5 shrink-0" />
                <span>
                  <span className="block font-medium text-sm">Fake runtime errors</span>
                  <span className="block text-xs text-muted-foreground">In-game-only easter egg — a fake error popup may appear while a game is playing</span>
                </span>
              </span>
              <span
                aria-hidden="true"
                className={`relative h-6 w-11 shrink-0 rounded-full p-0 transition-colors ${settings.fakeErrors ? 'bg-primary' : 'bg-muted'}`}
              >
                <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${settings.fakeErrors ? 'left-[22px]' : 'left-0.5'}`} />
              </span>
            </button>
          </div>

          {/* Card Order */}
          <div>
            <label className="text-sm font-medium mb-2 block">Card Order</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                disabled={!isHost}
                onClick={() => onConfigChange({ cards_sorted: true })}
                className={`flex flex-col items-center gap-2 p-4 rounded-lg border-2 transition-colors ${
                  cardsSorted
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-muted hover:border-muted-foreground/30'
                } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
              >
                <ArrowUpAZ className="w-6 h-6" />
                <span className="font-medium text-sm">Sorted</span>
                <span className="text-xs text-muted-foreground text-center">Cards in your hand are sorted low to high</span>
              </button>
              <button
                disabled={!isHost}
                onClick={() => onConfigChange({ cards_sorted: false })}
                className={`flex flex-col items-center gap-2 p-4 rounded-lg border-2 transition-colors ${
                  !cardsSorted
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-muted hover:border-muted-foreground/30'
                } ${!isHost ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2`}
              >
                <Shuffle className="w-6 h-6" />
                <span className="font-medium text-sm">Shuffled</span>
                <span className="text-xs text-muted-foreground text-center">Cards in your hand are in random order</span>
              </button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
