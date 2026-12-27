import { useEffect, useState } from 'react'
import { motion, AnimatePresence, useReducedMotion } from 'framer-motion'

interface CountdownOverlayProps {
  count: number | null
  level?: number | null
  onComplete?: () => void
}

export function CountdownOverlay({ count, level, onComplete }: CountdownOverlayProps) {
  const prefersReducedMotion = useReducedMotion()
  const [displayCount, setDisplayCount] = useState<number | null>(null)
  const [showGo, setShowGo] = useState(false)

  const numeralInitial = prefersReducedMotion
    ? { opacity: 0 }
    : { scale: 1.4, opacity: 0 }
  const numeralAnimate = prefersReducedMotion
    ? { opacity: 1 }
    : { scale: 1, opacity: 1 }
  const countExit = prefersReducedMotion
    ? { opacity: 0 }
    : { scale: 0.5, opacity: 0 }
  const goExit = prefersReducedMotion ? { opacity: 0 } : { scale: 1.5, opacity: 0 }
  const subtitleInitial = prefersReducedMotion
    ? { opacity: 0 }
    : { opacity: 0, y: 20 }
  const subtitleAnimate = prefersReducedMotion
    ? { opacity: 1 }
    : { opacity: 1, y: 0 }

  const levelLabel = level != null ? (
    <div className="mb-4 text-lg font-semibold text-muted-foreground">
      Level {level}
    </div>
  ) : null

  useEffect(() => {
    if (count === null) {
      setDisplayCount(null)
      setShowGo(false)
      return
    }

    setDisplayCount(count)
    
    if (count === 0) {
      setShowGo(true)
      const timer = setTimeout(() => {
        setShowGo(false)
        onComplete?.()
      }, 1000)
      return () => clearTimeout(timer)
    }
  }, [count, onComplete])

  if (displayCount === null && !showGo) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/90 backdrop-blur-sm">
      <AnimatePresence mode="wait">
        {showGo ? (
          <motion.div
            key="go"
            initial={numeralInitial}
            animate={numeralAnimate}
            exit={goExit}
            transition={{ duration: 0.3 }}
            className="text-center"
          >
            {levelLabel}
            <div className="text-8xl md:text-9xl font-extrabold text-primary">
              GO!
            </div>
            <motion.div
              initial={subtitleInitial}
              animate={subtitleAnimate}
              transition={{ delay: prefersReducedMotion ? 0 : 0.2 }}
              className="mt-4 text-2xl text-muted-foreground"
            >
              Game Starting...
            </motion.div>
          </motion.div>
        ) : (
          <motion.div
            key={displayCount}
            initial={numeralInitial}
            animate={numeralAnimate}
            exit={countExit}
            transition={{ duration: 0.3 }}
            className="text-center"
          >
            {levelLabel}
            <div className="text-8xl md:text-9xl font-extrabold text-primary">
              {displayCount}
            </div>
            <motion.div
              initial={subtitleInitial}
              animate={subtitleAnimate}
              transition={{ delay: prefersReducedMotion ? 0 : 0.2 }}
              className="mt-4 text-2xl text-muted-foreground"
            >
              Get Ready...
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
