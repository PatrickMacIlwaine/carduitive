import type { GameConfig } from '@/types/lobby'

export interface RuleDescriptionInput {
  config?: GameConfig
  currentDirection?: 'ascending' | 'descending'
  nextParity?: 'even' | 'odd'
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
 * precedence in `_required_card`: chaos > parity_mode > filter_mode > plain
 * extreme. Direction, flip and trap modifiers are orthogonal, so they are
 * appended for every mode except chaos, where a random target makes the
 * extreme/parity/filter wording meaningless.
 *
 * Never includes `next_expected` — callers only show the target in chaos,
 * where the backend picks it randomly and it cannot be deduced.
 */
export function buildRuleDescription({
  config,
  currentDirection,
  nextParity,
}: RuleDescriptionInput): string {
  const direction = currentDirection ?? config?.direction ?? 'ascending'
  const extreme = direction === 'descending' ? 'highest' : 'lowest'
  const parts: string[] = []

  if (config?.chaos) {
    parts.push('🎲 CHAOS — play the target card shown below')
    if ((config.traps_per_level ?? 0) > 0) {
      parts.push('⚠️ Trap cards hide in the deck')
    }
    return parts.join(' • ')
  }

  if (config?.parity_mode) {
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

  return parts.join(' • ')
}
