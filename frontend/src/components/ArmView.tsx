import { Box, Play, Rotate3d, Square } from 'lucide-react'
import { cn } from 'cn'
import { useEffect, useRef, useState } from 'react'
import { Panel } from '@/components/parts'
import { Button } from '@/components/ui/button'
import type { ArmSpecs } from '@/lib/api'
import type { ArmScene } from '@/lib/armScene'

/** The arm in 3D. Without it the rest of the screen still works, because some browsers cannot draw it. */
export function ArmView({ arm, selected, moving, onSelect, onMoving }: {
  arm: ArmSpecs; selected: string; moving: boolean; onSelect: (motor: string) => void; onMoving: (moving: boolean) => void
}) {
  const { type, spec, limits } = arm
  const host = useRef<HTMLDivElement>(null)
  const labels = useRef(new Map<string, HTMLButtonElement>())
  const [scene, setScene] = useState<ArmScene>()
  const [problem, setProblem] = useState<string>()
  const [apart, setApart] = useState(0)
  const joint = limits.find((l) => l.motor === selected)

  useEffect(() => {
    const stop = new AbortController()
    let drawn: ArmScene | undefined
    const start = async () => {
      const { drawArm } = await import('@/lib/armScene') // the 3D library is large, so only this screen loads it
      if (stop.signal.aborted) return
      drawn = await drawArm(host.current!, spec.parts, arm.role, `${import.meta.env.BASE_URL}assets/arms/${type}`, stop.signal, {
        select: onSelect,
        labels: (places) => places.forEach(({ motor, x, y }) => {
          const label = labels.current.get(motor)
          if (label) label.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`
        }),
      })
      setScene(drawn)
    }
    start().catch((error: unknown) => {
      if (stop.signal.aborted) return
      const noWebGL = error instanceof Error && /webgl/i.test(error.message)
      setProblem(noWebGL ? 'This browser has no 3D drawing (WebGL). Look at chrome://gpu for the reason.' : 'The 3D shapes could not be loaded. Reload the page; if it stays empty, run: make build')
    })
    return () => {
      stop.abort()
      drawn?.dispose()
      setScene(undefined)
      setProblem(undefined)
    }
  }, [type, arm.role]) // the parts belong to the arm, and onSelect never changes

  useEffect(() => scene?.pull(apart), [scene, apart])
  useEffect(() => scene?.select(selected), [scene, selected])
  const [low, high] = joint?.ends ?? [0, 0]
  useEffect(() => {
    if (!scene || !moving) return
    setApart(0) // the parts must be together to move
    scene.pull(0)
    scene.swing(selected, [low, high])
    return () => scene.stop()
  }, [scene, moving, selected, low, high])

  return (
    <Panel icon={Box} title={`${spec.name} ${arm.role}, 3D view`} about="Click a joint to see it move. Drag to turn the view"
      right={<Button size="sm" variant="outline" disabled={!scene} onClick={() => scene?.reset()}><Rotate3d />Reset view</Button>}>
      <div ref={host} className="relative h-[26rem] overflow-hidden rounded-md bg-linear-160 from-[#c3b1ff] via-[#ffd0e6] to-[#a8ece2]">
        {!scene && <p className="absolute inset-0 grid place-content-center p-6 text-center text-muted-foreground">{problem ? `${problem} The joint limits still work.` : 'Loading the 3D shapes…'}</p>}
        {limits.map(({ motor, number, name }) => (
          <button key={motor} ref={(button) => { if (button) labels.current.set(motor, button) }} type="button" hidden={!scene} onClick={() => onSelect(motor)}
            aria-label={`Motor ${number}, ${name.toLowerCase()}`} aria-pressed={motor === selected}
            className={cn('absolute top-0 left-0 size-5 rounded-full border bg-card text-[11px] font-bold text-foreground', moving && motor !== selected && 'invisible', motor === selected && 'border-[#8a0f52] bg-[#8a0f52] text-white')}>
            {number}
          </button>
        ))}
      </div>
      {joint && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <Button size="sm" disabled={!scene} onClick={() => onMoving(!moving)}>{moving ? <><Square />Stop</> : <><Play />Move this joint</>}</Button>
          <span className="text-2xl font-bold tabular-nums">Range of motion: [{low}°, {high}°]</span>
        </div>
      )}
      <label className="mt-3 flex items-center gap-3 font-semibold">
        Together
        <input type="range" min={0} max={1} step={0.01} value={apart} disabled={!scene} onChange={(e) => { onMoving(false); setApart(Number(e.target.value)) }}
          aria-label="Pull the parts apart" className="flex-1 accent-primary" />
        Apart
      </label>
    </Panel>
  )
}
