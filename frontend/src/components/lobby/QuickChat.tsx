export const QUICK_CHAT = ['🔥 Nice!', '😂', '🎉 GG!', '🤔', '👏', '👀', '😱', '💪 Let’s go!'] as const

export const QUICK_CHAT_RULES = [
  'Lowest next!',
  'Highest next!',
  'Even next',
  'Odd next',
  'Trap!',
  'Flip!',
  'Prime only!',
  'Median!',
] as const

function ChipRow({ phrases, ariaLabel, onSend, disabled }: {
  phrases: readonly string[]
  ariaLabel: string
  onSend: (message: string) => void
  disabled?: boolean
}) {
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label={ariaLabel}>
      {phrases.map((phrase) => (
        <button
          key={phrase}
          type="button"
          disabled={disabled}
          onClick={() => onSend(phrase)}
          className="rounded-full border px-2.5 py-1 text-sm hover:bg-accent disabled:opacity-50"
        >
          {phrase}
        </button>
      ))}
    </div>
  )
}

export function QuickChatChips({ onSend, disabled }: { onSend: (message: string) => void; disabled?: boolean }) {
  return (
    <div className="space-y-2 pb-2">
      <ChipRow phrases={QUICK_CHAT} ariaLabel="Quick chat emotes" onSend={onSend} disabled={disabled} />
      <ChipRow phrases={QUICK_CHAT_RULES} ariaLabel="Rule callout quick chat" onSend={onSend} disabled={disabled} />
    </div>
  )
}
