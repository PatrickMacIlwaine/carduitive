import type { GameConfig } from '@/types/lobby'

export interface RuleDescriptionInput {
  config?: GameConfig
  currentDirection?: 'ascending' | 'descending'
  nextParity?: 'even' | 'odd'
  zigzagNext?: 'highest' | 'lowest'
  playedCardsCount?: number
}

const FILTER_LABELS: Record<'odd' | 'even' | 'prime' | 'fibonacci', string> = {
  odd: 'Odd cards only',
  even: 'Even cards only',
  prime: 'Prime cards only',
  fibonacci: 'Fibonacci cards only',
}

const FILTER_NEXT_WORDS: Record<'odd' | 'even' | 'prime' | 'fibonacci', string> = {
  odd: 'odd',
  even: 'even',
  prime: 'prime',
  fibonacci: 'Fibonacci',
}

/**
 * One-line summary of what must be played next, mirroring the backend's
 * precedence in `_required_card`: chaos > snake (only after the first
 * play) > chain (only after the first play) > runner_up > parity_flip >
 * ghost_median > median_mode > zigzag > parity_mode > filter_mode >
 * plain extreme. Direction, flip and trap
 * modifiers are orthogonal, so they
 * are appended for every mode except chaos, where a random target makes
 * the extreme/parity/filter wording meaningless. The golden_card
 * modifier is appended for every mode.
 *
 * Never includes `next_expected` — callers only show the target in chaos,
 * where the backend picks it randomly and it cannot be deduced.
 */
export function buildRuleDescription({
  config,
  currentDirection,
  nextParity,
  zigzagNext,
  playedCardsCount = 0,
}: RuleDescriptionInput): string {
  const direction = currentDirection ?? config?.direction ?? 'ascending'
  const extreme = direction === 'descending' ? 'highest' : 'lowest'
  const parts: string[] = []

  if (config?.chaos) {
    parts.push('🎲 CHAOS — play the target card shown below')
    if ((config.traps_per_level ?? 0) > 0) {
      parts.push('⚠️ Trap cards hide in the deck')
    }
    if (config.golden_card) {
      parts.push('Playing the 100 grants a strike')
    }
    return parts.join(' • ')
  }

  if (config?.snake && playedCardsCount > 0) {
    parts.push('Snake: play the next higher card (wraps to lowest)')
  } else if (config?.chain_gap != null && playedCardsCount > 0) {
    parts.push(`Chain: stay within ${config.chain_gap} of the last card`)
  } else if (config?.runner_up) {
    parts.push('Play the second-lowest card left')
  } else if (config?.parity_flip) {
    parts.push('Parity Flip: even last → highest, odd last → lowest')
  } else if (config?.ghost_median) {
    parts.push('Ghost Median: closest card to the median of played cards')
  } else if (config?.median_mode) {
    parts.push('Play the middle card of all remaining cards')
  } else if (config?.zigzag) {
    parts.push(zigzagNext === 'lowest' ? 'Lowest next' : 'Highest next')
  } else if (config?.parity_mode) {
    if (nextParity === 'even' || nextParity === 'odd') {
      const parity = nextParity === 'even' ? 'Even' : 'Odd'
      parts.push(`${parity} next — play the ${extreme} ${nextParity} card`)
    } else {
      parts.push(`Alternate even and odd — play the ${extreme} card`)
    }
  } else {
    const filterMode = config?.filter_mode
    if (filterMode && filterMode !== 'all') {
      parts.push(
        `${FILTER_LABELS[filterMode]} — ${extreme} ${FILTER_NEXT_WORDS[filterMode]} next`,
      )
    } else {
      parts.push(`${extreme === 'lowest' ? 'Lowest' : 'Highest'} next`)
    }
  }

  if (config?.random_direction) {
    parts.push('Direction re-rolls every play — watch it flip')
  }
  if (config?.flip_every != null) {
    parts.push(
      `Direction flips every ${config.flip_every} ${config.flip_every === 1 ? 'play' : 'plays'}`,
    )
  }
  if ((config?.traps_per_level ?? 0) > 0) {
    parts.push('⚠️ Trap cards hide in the deck')
  }
  if (config?.golden_card) {
    parts.push('Playing the 100 grants a strike')
  }

  return parts.join(' • ')
}
