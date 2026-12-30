import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, Wifi, WifiOff, Crown, Users, Copy, Check, Settings, AlertCircle, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useLobby } from '@/hooks/lobby/useLobby'
import { useClassicGame } from '@/hooks/game/useClassicGame'
import { useAuth } from '@/hooks/useAuth'
import { PlayerList } from '@/components/lobby/PlayerList'
import { LobbyChat } from '@/components/lobby/LobbyChat'
import { JoinLobbyForm } from '@/components/lobby/JoinLobbyForm'
import { CountdownOverlay } from '@/components/lobby/CountdownOverlay'
import { GameBoard } from '@/components/lobby/GameBoard'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { GameSettingsModal, PRESETS, configMatchesPreset } from '@/components/lobby/GameSettingsModal'
import { Alert, AlertDescription } from '@/components/ui/alert'
import type { GameConfig } from '@/types/lobby'

function LobbyHeader({
  code,
  wsConnected,
  playerCount
}: {
  code: string
  wsConnected: boolean
  playerCount: number
}) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    const lobbyUrl = `${window.location.origin}/lobby/${code}`
    await navigator.clipboard.writeText(lobbyUrl)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="text-center space-y-4">
      <button
        onClick={handleCopy}
        className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary/10 text-primary font-mono text-lg tracking-widest hover:bg-primary/20 transition-colors cursor-pointer"
      >
        {code}
        {copied ? (
          <Check className="w-4 h-4 text-green-500" />
        ) : (
          <Copy className="w-4 h-4" />
        )}
      </button>
      {copied && (
        <p className="text-sm text-green-500">Copied!</p>
      )}
      <div>
        <h1 className="text-3xl md:text-4xl font-bold">Lobby</h1>
        <p className="text-muted-foreground mt-2">
          {playerCount} {playerCount === 1 ? 'player' : 'players'} waiting
        </p>
      </div>
      <div className="flex items-center justify-center gap-2">
        {wsConnected ? (
          <span className="inline-flex items-center gap-1 text-green-500 text-sm">
            <Wifi className="w-4 h-4" />
            Connected
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-red-500 text-sm">
            <WifiOff className="w-4 h-4" />
            Disconnected
          </span>
        )}
      </div>
    </div>
  )
}

function getPresetName(config: GameConfig): string {
  const sorted = config.cards_sorted ?? true
  const timer = config.timer_seconds ?? null
  const direction = config.direction ?? 'ascending'
  const mistakes = config.mistakes_allowed ?? 0
  const flipEvery = config.flip_every ?? null
  const parityMode = config.parity_mode ?? false
  const traps = config.traps_per_level ?? 0
  const filterMode = config.filter_mode ?? 'all'
  const chaos = config.chaos ?? false
  const randomDirection = config.random_direction ?? false
  const zigzag = config.zigzag ?? false
  const medianMode = config.median_mode ?? false
  const chainGap = config.chain_gap ?? null
  const goldenCard = config.golden_card ?? false
  const snake = config.snake ?? false
  const runnerUp = config.runner_up ?? false
  const parityFlip = config.parity_flip ?? false
  const ghostMedian = config.ghost_median ?? false

  if (chaos) return 'Chaos'
  if (snake) return 'Snake'
  if (randomDirection) return 'Wild Direction'
  if (chainGap != null) return 'Chain Reaction'
  if (runnerUp) return 'Runner-Up'
  if (parityFlip) return 'Parity Flip'
  if (ghostMedian) return 'Ghost Median'
  if (zigzag) return 'Zigzag'
  if (medianMode) return 'Median Mindfuck'
  if (filterMode === 'odd') return 'Odd Hunt'
  if (filterMode === 'even') return 'Even Steven'
  if (filterMode === 'prime') return 'Prime Time'
  if (filterMode === 'fibonacci') return 'Golden'
  if (flipEvery != null) return 'Flip-Flop'
  if (parityMode) return 'Parity Patrol'
  if (traps > 0) return 'Traps'
  if (
    goldenCard &&
    sorted &&
    timer === null &&
    direction === 'ascending' &&
    mistakes === 0 &&
    flipEvery == null &&
    !parityMode &&
    traps === 0 &&
    filterMode === 'all' &&
    !chaos &&
    !randomDirection &&
    !zigzag &&
    !medianMode &&
    chainGap == null
  ) {
    return 'Golden'
  }
  if (direction === 'descending' && sorted && timer === null) return 'Reverse'
  if (mistakes > 0 && sorted && timer === null) return 'Second Chance'
  if (sorted && timer === 15) return 'Speed'
  if (sorted && timer === null) return 'Classic'
  return 'Custom'
}

function HostControls({
  isHost,
  playerCount,
  connectedCount,
  isStarting,
  onStartGame,
  onOpenSettings,
  gameConfig,
}: {
  isHost: boolean
  playerCount: number
  connectedCount: number
  isStarting: boolean
  onStartGame: () => void
  onOpenSettings: () => void
  gameConfig: GameConfig
}) {
  const presetName = getPresetName(gameConfig)
  const currentPreset = PRESETS.find((preset) => configMatchesPreset(gameConfig, preset.config))
  const presetDescription = currentPreset ? currentPreset.description : 'Custom setup'
  if (!isHost) {
    return (
      <Card>
        <CardContent className="py-8 text-center space-y-3">
          <Crown className="w-8 h-8 mx-auto mb-2 text-muted-foreground opacity-50" />
          <p className="text-muted-foreground">Waiting for host to start the game...</p>
          <p className="text-xs text-muted-foreground">{presetDescription}</p>
          <Button variant="outline" size="sm" onClick={onOpenSettings}>
            <Settings className="w-4 h-4 mr-2" />
            View Settings
          </Button>
        </CardContent>
      </Card>
    )
  }

  const allConnected = connectedCount === playerCount
  const canStart = allConnected && !isStarting

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Users className="w-5 h-5" />
          Host Controls
        </CardTitle>
        <CardDescription>
          {allConnected
            ? "All players connected. Ready to start!"
            : `Waiting for ${playerCount - connectedCount} more player${playerCount - connectedCount === 1 ? '' : 's'} to connect...`}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Button variant="outline" className="w-full" onClick={onOpenSettings}>
          <Settings className="w-4 h-4 mr-2" />
          Game Settings
          <span className="ml-auto text-xs text-muted-foreground">{presetName}</span>
        </Button>
        <p className="text-xs text-muted-foreground text-center">{presetDescription}</p>
        <Button
          className="w-full"
          size="lg"
          disabled={!canStart}
          onClick={onStartGame}
        >
          {isStarting ? 'Starting...' : 'Start Game'}
        </Button>
        {!allConnected && (
          <p className="text-sm text-muted-foreground mt-2 text-center">
            All players must be connected to start
          </p>
        )}
      </CardContent>
    </Card>
  )
}

function LobbyErrorBanner({
  error,
  onDismiss,
}: {
  error: string
  onDismiss: () => void
}) {
  return (
    <Alert variant="destructive">
      <AlertCircle className="h-4 w-4" />
      <AlertDescription className="pr-8">{error}</AlertDescription>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss error"
        className="absolute right-2 top-2 rounded-full p-1 hover:bg-destructive/10 transition-colors cursor-pointer"
      >
        <X className="h-4 w-4" />
      </button>
    </Alert>
  )
}

export function LobbyPage() {
  const { lobbyCode } = useParams<{ lobbyCode: string }>()
  const code = lobbyCode?.toUpperCase() || ''
  
  const { user } = useAuth()
  
  // Chat toggle state for game mode
  const [showGameChat, setShowGameChat] = useState(false)
  const [showSettings, setShowSettings] = useState(false)

  const handleConfigChange = (config: Partial<GameConfig>) => {
    updateConfig(config)
  }
  
  const {
    lobby,
    loading,
    error,
    clearError,
    wsConnected,
    isReconnecting,
    reconnectAttempt,
    messages,
    countdown,
    countdownLevel,
    isStarting,
    joinLobby,
    createLobby,
    leaveLobby,
    sendChatMessage,
    startGame: startLobbyGame,
    sendGameAction,
    timerRemaining,
    updateConfig,
  } = useLobby(code)

  // Classic game actions — add new game mode hooks here and dispatch by lobby.game_type
  const { startGame, playCard, advanceLevel, restartLevel, returnToLobby } = useClassicGame(sendGameAction, startLobbyGame)

  const isNewLobby = !loading && !lobby && !error

  // Show join form if not in lobby yet (no lobby or not a player in the lobby)
  if (!lobby || !lobby.you) {
    return (
      <div className="max-w-2xl mx-auto space-y-6">
        <Link to="/home">
          <Button variant="ghost" className="pl-0">
            <ArrowLeft className="mr-2 w-4 h-4" />
            Back to Home
          </Button>
        </Link>

        {error && (
          <LobbyErrorBanner error={error} onDismiss={clearError} />
        )}

        <JoinLobbyForm
          lobbyCode={code}
          isNewLobby={isNewLobby}
          onJoin={joinLobby}
          onCreate={createLobby}
          loading={loading}
          user={user}
        />
      </div>
    )
  }

  // Show lobby interface or game board
  const connectedCount = lobby.players.filter(p => p.is_connected).length
  const isPlaying = lobby.status === 'playing' && lobby.game_state
  
  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {isReconnecting && (
        <div
          role="status"
          aria-live="polite"
          className="flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-amber-100 text-amber-800 border border-amber-200 dark:bg-amber-900/40 dark:text-amber-200 dark:border-amber-800 text-sm"
        >
          <WifiOff className="w-4 h-4 shrink-0" />
          <span>Reconnecting… (attempt {reconnectAttempt})</span>
        </div>
      )}

      {error && (
        <LobbyErrorBanner error={error} onDismiss={clearError} />
      )}

      {/* Countdown Overlay */}
      <CountdownOverlay
        count={countdown}
        level={countdownLevel}
        onComplete={() => console.log('Countdown complete!')}
      />
      
      {/* Header - Different for lobby vs game */}
      {!isPlaying && (
        <div className="flex flex-wrap justify-between items-start gap-2">
          <Link to="/home">
            <Button variant="ghost" className="pl-0">
              <ArrowLeft className="mr-2 w-4 h-4" />
              Back to Home
            </Button>
          </Link>
          <Button variant="outline" onClick={leaveLobby}>
            Leave Lobby
          </Button>
        </div>
      )}

      {isPlaying ? (
        /* Game Mode - With Overlay Chat */
        <div className="relative flex min-h-0 flex-col">
          <div className="min-h-[28rem] min-w-0 md:min-h-0">
          <GameBoard
            gameState={lobby.game_state}
            currentPlayerId={lobby.you?.id || ''}
            players={lobby.players.map(p => ({ 
              id: p.id, 
              name: p.name,
              is_connected: p.is_connected,
              is_host: p.is_host
            }))}
            onPlayCard={playCard}
            onAdvance={advanceLevel}
            onRestart={restartLevel}
            onReturnToLobby={returnToLobby}
            timerRemaining={timerRemaining}
          />
          </div>
          
          <LobbyChat
            mode="overlay"
            messages={messages}
            onSendMessage={sendChatMessage}
            disabled={!wsConnected}
            isOpen={showGameChat}
            onToggle={() => setShowGameChat(!showGameChat)}
            currentPlayerId={lobby.you?.id}
          />
        </div>
      ) : (
        /* Lobby Interface */
        <>
          {/* Lobby Header */}
          <LobbyHeader 
            code={code} 
            wsConnected={wsConnected}
            playerCount={lobby.player_count}
          />

          {/* Main Content */}
          <div className="grid min-h-0 min-w-0 grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left Column - Player List */}
            <div className="min-h-0 min-w-0 lg:col-span-1 space-y-6">
              <PlayerList
                players={lobby.players}
                currentPlayer={lobby.you}
                playerCount={lobby.player_count}
                loading={loading}
              />

              <HostControls
                isHost={lobby.you?.is_host || false}
                playerCount={lobby.player_count}
                connectedCount={connectedCount}
                isStarting={isStarting}
                onStartGame={startGame}
                onOpenSettings={() => setShowSettings(true)}
                gameConfig={lobby.game_config ?? {}}
              />
            </div>

            {/* Right Column - Chat */}
            <div className="min-h-0 min-w-0 lg:col-span-2">
              <LobbyChat
                messages={messages}
                onSendMessage={sendChatMessage}
                disabled={!wsConnected}
                currentPlayerId={lobby.you?.id}
              />
            </div>
          </div>

          <GameSettingsModal
            isOpen={showSettings}
            onClose={() => setShowSettings(false)}
            config={lobby.game_config ?? {}}
            onConfigChange={handleConfigChange}
            isHost={lobby.you?.is_host || false}
          />
        </>
      )}
    </div>
  )
}
