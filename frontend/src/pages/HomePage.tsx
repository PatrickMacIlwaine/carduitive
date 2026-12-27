import { useNavigate } from 'react-router-dom'
import { Users, Zap, Plus, ArrowRight } from 'lucide-react'
import { LobbyCodeInput } from '@/components/lobby/LobbyCodeInput'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

function generateLobbyCode(): string {
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  let code = ''
  for (let i = 0; i < 5; i++) {
    code += letters.charAt(Math.floor(Math.random() * letters.length))
  }
  return code
}

export function HomePage() {
  const navigate = useNavigate()

  const handleNewGame = () => {
    navigate(`/lobby/${generateLobbyCode()}`)
  }

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      {/* Entry point — sign-in lives in the navbar only */}
      <div className="space-y-4">
        <h1 className="text-5xl md:text-6xl font-bold tracking-tight">Carduitive</h1>
        <p className="text-xl text-muted-foreground max-w-lg">
          Play the lowest card, together. Start a lobby or jump into one with a code.
        </p>
      </div>

      {/* Game Options */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Card className="relative overflow-hidden group cursor-pointer transition-shadow hover:shadow-md" onClick={handleNewGame}>
          <CardContent className="pt-6 space-y-4">
            <div className="w-11 h-11 rounded-lg bg-primary/10 flex items-center justify-center group-hover:scale-105 transition-transform">
              <Plus className="w-6 h-6 text-primary" />
            </div>
            <div>
              <h2 className="font-semibold text-xl">New game</h2>
              <p className="text-sm text-muted-foreground">Create a lobby and invite friends.</p>
            </div>
            <Button className="w-full min-h-12 px-8 py-3 text-base" size="lg">
              Create lobby <ArrowRight className="ml-2 w-4 h-4" />
            </Button>
          </CardContent>
        </Card>

        <div className="flex flex-col justify-center">
          <LobbyCodeInput />
        </div>
      </div>

      {/* How it feels, in one quiet strip */}
      <div className="flex flex-wrap gap-x-8 gap-y-3 pt-2 text-sm text-muted-foreground">
        <span className="inline-flex items-center gap-2">
          <Users className="w-4 h-4 text-primary" /> Real-time lobbies, 2+ players
        </span>
        <span className="inline-flex items-center gap-2">
          <Zap className="w-4 h-4 text-primary" /> Quick rounds, instant updates
        </span>
      </div>
    </div>
  )
}
