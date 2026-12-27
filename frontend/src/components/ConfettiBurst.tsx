import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'

const COLORS = ['#088395', '#f59e0b', '#22c55e', '#ec4899', '#8b5cf6', '#06b6d4', '#f97316']

/** Short confetti burst for level wins. Pointer-transparent, self-removes. */
export function ConfettiBurst() {
  const [visible, setVisible] = useState(true)
  useEffect(() => {
    const t = window.setTimeout(() => setVisible(false), 2200)
    return () => window.clearTimeout(t)
  }, [])
  if (!visible) return null

  return (
    <div className="pointer-events-none fixed inset-0 z-[80] overflow-hidden" aria-hidden="true">
      {Array.from({ length: 28 }).map((_, i) => {
        const left = (i * 37) % 100
        const delay = (i % 7) * 0.05
        const color = COLORS[i % COLORS.length]
        return (
          <motion.span
            key={i}
            initial={{ y: '-5vh', x: 0, rotate: 0, opacity: 1 }}
            animate={{ y: '105vh', x: (i % 5 - 2) * 30, rotate: 360 + i * 30, opacity: 0.9 }}
            transition={{ duration: 1.9, delay, ease: 'easeIn' }}
            className="absolute top-0 block h-2.5 w-2 rounded-sm"
            style={{ left: `${left}%`, backgroundColor: color }}
          />
        )
      })}
    </div>
  )
}
