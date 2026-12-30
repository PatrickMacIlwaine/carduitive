import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { buildRuleDescription } from './ruleDescription.ts'

describe('buildRuleDescription', () => {
  it('shows the chaos target instruction, ignoring direction/parity/filter', () => {
    assert.equal(
      buildRuleDescription({
        config: { chaos: true, direction: 'descending', parity_mode: true, filter_mode: 'odd' },
        currentDirection: 'descending',
        nextParity: 'odd',
      }),
      '🎲 CHAOS — play the target card shown below',
    )
  })

  it('still warns about traps in chaos mode', () => {
    assert.equal(
      buildRuleDescription({ config: { chaos: true, traps_per_level: 2 } }),
      '🎲 CHAOS — play the target card shown below • ⚠️ Trap cards hide in the deck',
    )
  })

  it('describes parity by next_parity and current direction', () => {
    assert.equal(
      buildRuleDescription({
        config: { parity_mode: true },
        currentDirection: 'ascending',
        nextParity: 'even',
      }),
      'Even next — play the lowest even card',
    )
    assert.equal(
      buildRuleDescription({
        config: { parity_mode: true },
        currentDirection: 'descending',
        nextParity: 'odd',
      }),
      'Odd next — play the highest odd card',
    )
  })

  it('falls back when next_parity is missing in parity mode', () => {
    assert.equal(
      buildRuleDescription({ config: { parity_mode: true } }),
      'Alternate even and odd — play the lowest card',
    )
  })

  it('describes each filter mode with the current extreme', () => {
    const cases: Array<[Parameters<typeof buildRuleDescription>[0]['config'], string]> = [
      [{ filter_mode: 'odd' }, 'Odd cards only — lowest odd next'],
      [{ filter_mode: 'even' }, 'Even cards only — lowest even next'],
      [{ filter_mode: 'prime' }, 'Prime cards only — lowest prime next'],
      [{ filter_mode: 'fibonacci' }, 'Fibonacci cards only — lowest Fibonacci next'],
      [{ filter_mode: 'prime', direction: 'descending' }, 'Prime cards only — highest prime next'],
    ]
    for (const [config, expected] of cases) {
      assert.equal(buildRuleDescription({ config }), expected)
    }
  })

  it('gives parity precedence over filter_mode, like the backend', () => {
    assert.equal(
      buildRuleDescription({
        config: { parity_mode: true, filter_mode: 'odd' },
        nextParity: 'even',
      }),
      'Even next — play the lowest even card',
    )
  })

  it('describes zigzag from zigzag_next', () => {
    assert.equal(
      buildRuleDescription({ config: { zigzag: true }, zigzagNext: 'highest' }),
      'Highest next',
    )
    assert.equal(
      buildRuleDescription({ config: { zigzag: true }, zigzagNext: 'lowest' }),
      'Lowest next',
    )
  })

  it('falls back to Highest next when zigzag_next is absent', () => {
    assert.equal(buildRuleDescription({ config: { zigzag: true } }), 'Highest next')
  })

  it('describes median mode', () => {
    assert.equal(
      buildRuleDescription({ config: { median_mode: true } }),
      'Play the middle card of all remaining cards',
    )
  })

  it('gives median_mode precedence over zigzag, like the backend', () => {
    assert.equal(
      buildRuleDescription({
        config: { median_mode: true, zigzag: true },
        zigzagNext: 'lowest',
      }),
      'Play the middle card of all remaining cards',
    )
  })

  it('uses the normal rule for the first play in chain mode', () => {
    assert.equal(buildRuleDescription({ config: { chain_gap: 10 } }), 'Lowest next')
    assert.equal(
      buildRuleDescription({ config: { chain_gap: 10 }, playedCardsCount: 0 }),
      'Lowest next',
    )
    assert.equal(
      buildRuleDescription({
        config: { chain_gap: 10, direction: 'descending' },
        currentDirection: 'descending',
      }),
      'Highest next',
    )
  })

  it('describes chain mode after the first play', () => {
    assert.equal(
      buildRuleDescription({ config: { chain_gap: 10 }, playedCardsCount: 1 }),
      'Chain: stay within 10 of the last card',
    )
    assert.equal(
      buildRuleDescription({ config: { chain_gap: 10 }, playedCardsCount: 5 }),
      'Chain: stay within 10 of the last card',
    )
  })

  it('uses the configured chain gap value in chain wording', () => {
    assert.equal(
      buildRuleDescription({ config: { chain_gap: 5 }, playedCardsCount: 2 }),
      'Chain: stay within 5 of the last card',
    )
  })

  it('gives chain precedence over median, zigzag, parity and filter after the first play', () => {
    assert.equal(
      buildRuleDescription({
        config: {
          chain_gap: 10,
          median_mode: true,
          zigzag: true,
          parity_mode: true,
          filter_mode: 'odd',
        },
        playedCardsCount: 1,
        nextParity: 'even',
        zigzagNext: 'lowest',
      }),
      'Chain: stay within 10 of the last card',
    )
  })

  it('falls back to the normal rule in chain mode before any play, including median', () => {
    assert.equal(
      buildRuleDescription({ config: { chain_gap: 10, median_mode: true } }),
      'Play the middle card of all remaining cards',
    )
  })

  it('describes runner_up mode', () => {
    assert.equal(
      buildRuleDescription({ config: { runner_up: true } }),
      'Play the second-lowest card left',
    )
  })

  it('gives runner_up precedence over parity_flip, ghost_median, median and filter, like the backend', () => {
    assert.equal(
      buildRuleDescription({
        config: {
          runner_up: true,
          parity_flip: true,
          ghost_median: true,
          median_mode: true,
          zigzag: true,
          parity_mode: true,
          filter_mode: 'odd',
        },
      }),
      'Play the second-lowest card left',
    )
  })

  it('describes parity_flip mode', () => {
    assert.equal(
      buildRuleDescription({ config: { parity_flip: true } }),
      'Parity Flip: even last → highest, odd last → lowest',
    )
  })

  it('gives parity_flip precedence over ghost_median and median, like the backend', () => {
    assert.equal(
      buildRuleDescription({
        config: { parity_flip: true, ghost_median: true, median_mode: true },
      }),
      'Parity Flip: even last → highest, odd last → lowest',
    )
  })

  it('describes ghost_median mode', () => {
    assert.equal(
      buildRuleDescription({ config: { ghost_median: true } }),
      'Ghost Median: closest card to the median of played cards',
    )
  })

  it('gives ghost_median precedence over median, like the backend', () => {
    assert.equal(
      buildRuleDescription({ config: { ghost_median: true, median_mode: true } }),
      'Ghost Median: closest card to the median of played cards',
    )
  })

  it('describes snake mode after the first play', () => {
    assert.equal(
      buildRuleDescription({ config: { snake: true }, playedCardsCount: 1 }),
      'Snake: play the next higher card (wraps to lowest)',
    )
    assert.equal(
      buildRuleDescription({ config: { snake: true }, playedCardsCount: 5 }),
      'Snake: play the next higher card (wraps to lowest)',
    )
  })

  it('uses the normal rule for the first play in snake mode', () => {
    assert.equal(buildRuleDescription({ config: { snake: true } }), 'Lowest next')
    assert.equal(
      buildRuleDescription({ config: { snake: true }, playedCardsCount: 0 }),
      'Lowest next',
    )
  })

  it('gives snake precedence over parity after the first play', () => {
    assert.equal(
      buildRuleDescription({
        config: { snake: true, parity_mode: true },
        playedCardsCount: 1,
        nextParity: 'even',
      }),
      'Snake: play the next higher card (wraps to lowest)',
    )
  })

  it('appends the golden card modifier', () => {
    assert.equal(
      buildRuleDescription({ config: { golden_card: true } }),
      'Lowest next • Playing the 100 grants a strike',
    )
  })

  it('appends the golden card modifier alongside parity wording', () => {
    assert.equal(
      buildRuleDescription({
        config: { parity_mode: true, golden_card: true },
        currentDirection: 'ascending',
        nextParity: 'even',
      }),
      'Even next — play the lowest even card • Playing the 100 grants a strike',
    )
  })

  it('describes the plain extreme for classic play', () => {
    assert.equal(buildRuleDescription({}), 'Lowest next')
    assert.equal(buildRuleDescription({ currentDirection: 'descending' }), 'Highest next')
  })

  it('appends random_direction, flip_every and traps modifiers', () => {
    assert.equal(
      buildRuleDescription({ config: { random_direction: true } }),
      'Lowest next • Direction re-rolls every play — watch it flip',
    )
    assert.equal(
      buildRuleDescription({ config: { flip_every: 4 } }),
      'Lowest next • Direction flips every 4 plays',
    )
    assert.equal(
      buildRuleDescription({ config: { flip_every: 1 } }),
      'Lowest next • Direction flips every 1 play',
    )
    assert.equal(
      buildRuleDescription({ config: { traps_per_level: 1 } }),
      'Lowest next • ⚠️ Trap cards hide in the deck',
    )
    assert.equal(
      buildRuleDescription({
        config: { filter_mode: 'odd', flip_every: 3, traps_per_level: 2 },
      }),
      'Odd cards only — lowest odd next • Direction flips every 3 plays • ⚠️ Trap cards hide in the deck',
    )
  })
})
