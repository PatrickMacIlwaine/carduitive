import { useState } from 'react'
import { Settings, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useSettings, DEFAULT_SETTINGS, type CarduitiveSettings } from '@/contexts/SettingsContext'

function Toggle({
  label,
  description,
  value,
  onChange,
}: {
  label: string
  description: string
  value: boolean
  onChange: (next: boolean) => void
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <div>
        <p className="text-sm font-medium">{label}</p>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      <Button
        type="button"
        role="switch"
        aria-checked={value}
        aria-label={label}
        onClick={() => onChange(!value)}
        className={`relative h-6 w-11 shrink-0 rounded-full p-0 transition-colors ${value ? 'bg-primary' : 'bg-muted'}`}
      >
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${value ? 'left-[22px]' : 'left-0.5'}`}
        />
      </Button>
    </div>
  )
}

export function SettingsMenu() {
  const [open, setOpen] = useState(false)
  const { settings, updateSettings, resetSettings } = useSettings()
  const set = (key: keyof CarduitiveSettings) => (next: boolean) => updateSettings({ [key]: next })
  const setVolume = (next: number) => updateSettings({ volume: Math.min(1, Math.max(0, next / 100)) })
  const volumePercent = Math.round(settings.volume * 100)
  const isDefault =
    settings.fakeErrors === DEFAULT_SETTINGS.fakeErrors &&
    settings.sounds === DEFAULT_SETTINGS.sounds &&
    settings.effects === DEFAULT_SETTINGS.effects &&
    settings.volume === DEFAULT_SETTINGS.volume

  return (
    <>
      <Button variant="ghost" size="icon" onClick={() => setOpen(true)} className="ml-2" aria-label="Settings">
        <Settings className="w-5 h-5" />
      </Button>

      {open && (
        <div aria-label="Settings" className="fixed inset-0 z-[90] flex items-center justify-center">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
          <Card className="relative z-10 w-full max-w-sm mx-4">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  <Settings className="w-5 h-5" /> Settings
                </CardTitle>
                <Button variant="ghost" size="sm" onClick={() => setOpen(false)} aria-label="Close settings">
                  <X className="w-4 h-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="divide-y">
              <Toggle
                label="Fake React errors"
                description="In-game-only easter egg: random fake React error popups appear while a game is playing"
                value={settings.fakeErrors}
                onChange={set('fakeErrors')}
              />
              <Toggle
                label="Sound effects"
                description="Sound effects"
                value={settings.sounds}
                onChange={set('sounds')}
              />
              <div className="py-2">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-sm font-medium" id="settings-volume-label">
                      Volume
                    </p>
                    <p className="text-xs text-muted-foreground">Sound effect volume</p>
                  </div>
                  <span className="shrink-0 text-sm font-medium tabular-nums" aria-live="polite">
                    {volumePercent}%
                  </span>
                </div>
                <input
                  id="settings-volume"
                  type="range"
                  aria-label="Volume"
                  aria-labelledby="settings-volume-label"
                  aria-valuetext={`${volumePercent}%`}
                  min={0}
                  max={100}
                  step={5}
                  value={volumePercent}
                  onChange={(e) => setVolume(Number(e.target.value))}
                  className="mt-2 w-full accent-primary"
                />
              </div>
              <Toggle
                label="Screen effects"
                description="Screen effects — shake & flash"
                value={settings.effects}
                onChange={set('effects')}
              />
              {!isDefault && (
                <div className="pt-4">
                  <Button type="button" variant="ghost" onClick={resetSettings} className="w-full">
                    Reset to defaults
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </>
  )
}
