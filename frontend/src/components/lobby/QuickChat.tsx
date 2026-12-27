export const QUICK_CHAT = ['🔥 Nice!', '😂', '🎉 GG!', '🤔', '👏', '👀', '😱', '💪 Let’s go!'] as const

export function QuickChatChips({ onSend, disabled }: { onSend: (message: string) => void; disabled?: boolean }) {
  return (
    <div className="flex flex-wrap gap-1.5 pb-2" aria-label="Quick chat">
      {QUICK_CHAT.map((emote) => (
        <button
          key={emote}
          type="button"
          disabled={disabled}
          onClick={() => onSend(emote)}
          className="rounded-full border px-2.5 py-1 text-xs hover:bg-accent disabled:opacity-50"
        >
          {emote}
        </button>
      ))}
    </div>
  )
}
