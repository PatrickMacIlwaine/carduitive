import { useState, useRef, useEffect } from 'react'
import { Send, MessageSquare } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { ChatMessage } from '@/types/lobby'
import { QuickChatChips } from './QuickChat'

interface LobbyChatProps {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  disabled?: boolean
  mode?: 'default' | 'overlay'
  isOpen?: boolean
  onToggle?: () => void
  currentPlayerId?: string
}

const SCROLL_BOTTOM_THRESHOLD_PX = 80

function isNearBottom(container: HTMLDivElement): boolean {
  return (
    container.scrollHeight - container.scrollTop - container.clientHeight <=
    SCROLL_BOTTOM_THRESHOLD_PX
  )
}

function isContinuation(messages: ChatMessage[], index: number): boolean {
  if (index === 0) return false
  const current = messages[index]
  const previous = messages[index - 1]
  return (
    current.type !== 'system' &&
    previous.type !== 'system' &&
    current.player_id !== 'system' &&
    previous.player_id === current.player_id
  )
}

function ChatMessageItem({
  message,
  isContinuation: isGroupedContinuation = false,
  currentPlayerId,
}: {
  message: ChatMessage
  isContinuation?: boolean
  currentPlayerId?: string
}) {
  const isSystem = message.type === 'system'
  const isOwnMessage =
    !isSystem && Boolean(currentPlayerId) && message.player_id === currentPlayerId

  if (isSystem) {
    return (
      <div className="flex justify-center py-2">
        <span className="text-xs text-muted-foreground bg-muted px-3 py-1 rounded-full">
          {message.message}
        </span>
      </div>
    )
  }

  return (
    <div
      className={`flex gap-2 ${isGroupedContinuation ? 'py-0.5' : 'py-1'} ${
        isOwnMessage ? 'flex-row-reverse' : ''
      }`}
    >
      <div className="flex-1 min-w-0">
        <div
          className={`flex flex-col ${isOwnMessage ? 'items-end' : 'items-start'} ${
            isGroupedContinuation ? (isOwnMessage ? 'mr-4' : 'ml-4') : ''
          }`}
        >
          {!isGroupedContinuation && (
            <span className="text-xs text-muted-foreground mb-1">
              {message.player_name}
            </span>
          )}
          <div
            className={`px-3 py-2 rounded-lg max-w-[85%] break-words ${
              isOwnMessage
                ? 'bg-primary/10 text-foreground'
                : 'bg-muted text-foreground'
            }`}
          >
            <p className="text-sm md:text-base">{message.message}</p>
          </div>
          {!isGroupedContinuation && (
            <span className="text-[10px] text-muted-foreground mt-1">
              {new Date(message.timestamp).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

function DefaultChat({
  messages,
  onSendMessage,
  disabled,
  currentPlayerId
}: {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  disabled?: boolean
  currentPlayerId?: string
}) {
  const [input, setInput] = useState('')
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const messagesContainerRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const ownMessagePendingRef = useRef(false)

  const sendOwnMessage = (message: string) => {
    ownMessagePendingRef.current = true
    window.setTimeout(() => {
      ownMessagePendingRef.current = false
    }, 3000)
    onSendMessage(message)
  }

  useEffect(() => {
    const container = messagesContainerRef.current
    if (!container) return
    if (!ownMessagePendingRef.current && !isNearBottom(container)) return
    ownMessagePendingRef.current = false
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || disabled) return
    sendOwnMessage(input.trim())
    setInput('')
    setTimeout(() => inputRef.current?.focus(), 0)
  }

  return (
    <Card className="flex flex-col h-[400px]">
      <CardHeader className="flex-shrink-0">
        <CardTitle className="flex items-center gap-2">
          <MessageSquare className="w-5 h-5" />
          Lobby Chat
        </CardTitle>
        <CardDescription>
          Chat with other players in the lobby
        </CardDescription>
      </CardHeader>
      
      <CardContent className="flex-1 flex flex-col min-h-0">
        <div
          ref={messagesContainerRef}
          aria-live="polite"
          className="flex-1 overflow-y-auto space-y-1 pr-2 -mr-2 mb-4"
        >
          {messages.length === 0 ? (
            <div className="text-center text-muted-foreground py-8">
              <MessageSquare className="w-8 h-8 mx-auto mb-2 opacity-50" />
              <p className="text-sm">No messages yet.</p>
              <p className="text-xs">Start the conversation!</p>
            </div>
          ) : (
            messages.map((message, index) => (
              <ChatMessageItem
                key={message.id}
                message={message}
                isContinuation={isContinuation(messages, index)}
                currentPlayerId={currentPlayerId}
              />
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        <QuickChatChips onSend={sendOwnMessage} disabled={disabled} />
        <form onSubmit={handleSubmit} className="flex gap-2 flex-shrink-0">
          <Input
            ref={inputRef}
            aria-label="Chat message"
            placeholder={disabled ? "Connecting..." : "Type a message..."}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={disabled}
            className="flex-1"
            maxLength={200}
          />
          <Button 
            type="submit" 
            size="icon"
            disabled={disabled || !input.trim()}
          >
            <Send className="w-4 h-4" />
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function OverlayChat({
  messages,
  onSendMessage,
  disabled,
  isOpen,
  onToggle,
  currentPlayerId
}: {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  disabled?: boolean
  isOpen?: boolean
  onToggle?: () => void
  currentPlayerId?: string
}) {
  const [input, setInput] = useState('')
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const messagesContainerRef = useRef<HTMLDivElement>(null)
  const ownMessagePendingRef = useRef(false)

  const sendOwnMessage = (message: string) => {
    ownMessagePendingRef.current = true
    window.setTimeout(() => {
      ownMessagePendingRef.current = false
    }, 3000)
    onSendMessage(message)
  }

  useEffect(() => {
    const container = messagesContainerRef.current
    if (!container) return
    if (!ownMessagePendingRef.current && !isNearBottom(container)) return
    ownMessagePendingRef.current = false
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || disabled) return
    sendOwnMessage(input.trim())
    setInput('')
    setTimeout(() => inputRef.current?.focus(), 0)
  }

  if (!isOpen) {
    return (
      <Button
        variant="outline"
        size="icon"
        className="fixed right-4 bottom-4 z-50 h-12 w-12 rounded-full shadow-lg bg-background/90 backdrop-blur"
        onClick={onToggle}
      >
        <MessageSquare className="w-5 h-5" />
      </Button>
    )
  }

  return (
    <div className="fixed right-4 bottom-4 z-50 w-80 max-h-[300px] flex flex-col rounded-lg shadow-xl border bg-background/95 backdrop-blur">
      <div className="flex items-center justify-between px-3 py-2 border-b">
        <span className="text-sm font-medium flex items-center gap-2">
          <MessageSquare className="w-4 h-4" />
          Game Chat
        </span>
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onToggle}>
          <span className="text-lg">×</span>
        </Button>
      </div>
      
      <div
        ref={messagesContainerRef}
        aria-live="polite"
        className="flex-1 overflow-y-auto p-2 space-y-1 max-h-[180px]"
        style={{ 
          maskImage: 'linear-gradient(to bottom, transparent, black 10%, black 90%, transparent)',
          WebkitMaskImage: 'linear-gradient(to bottom, transparent, black 10%, black 90%, transparent)'
        }}
      >
        {messages.length === 0 ? (
          <div className="text-center text-muted-foreground py-4 text-sm">
            No messages yet
          </div>
        ) : (
          messages.map((message, index) => (
            <ChatMessageItem
              key={message.id}
              message={message}
              isContinuation={isContinuation(messages, index)}
              currentPlayerId={currentPlayerId}
            />
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-2 pb-0"><QuickChatChips onSend={sendOwnMessage} disabled={disabled} /></div>
      <form onSubmit={handleSubmit} className="flex gap-1 p-2 border-t">
        <Input
          ref={inputRef}
          aria-label="Chat message"
          placeholder={disabled ? "..." : "Type..."}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={disabled}
          className="flex-1 h-8 text-sm"
          maxLength={200}
        />
        <Button 
          type="submit" 
          size="icon"
          className="h-8 w-8"
          disabled={disabled || !input.trim()}
        >
          <Send className="w-3 h-3" />
        </Button>
      </form>
    </div>
  )
}

export function LobbyChat({
  messages,
  onSendMessage,
  disabled,
  mode = 'default',
  isOpen,
  onToggle,
  currentPlayerId
}: LobbyChatProps) {
  if (mode === 'overlay') {
    return (
      <OverlayChat
        messages={messages}
        onSendMessage={onSendMessage}
        disabled={disabled}
        isOpen={isOpen}
        onToggle={onToggle}
        currentPlayerId={currentPlayerId}
      />
    )
  }

  return (
    <DefaultChat
      messages={messages}
      onSendMessage={onSendMessage}
      disabled={disabled}
      currentPlayerId={currentPlayerId}
    />
  )
}
