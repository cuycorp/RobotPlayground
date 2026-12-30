import { Box, Rotate3d } from 'lucide-react'
import { cn } from 'cn'
import { useEffect, useRef, useState } from 'react'
import { Panel } from '@/components/parts'
import { Button } from '@/components/ui/button'
import type { ArmSpecs } from '@/lib/api'
import type { ArmScene } from '@/lib/armScene'

/** The arm in 3D. Without it the rest of the screen still works, because some browsers cannot draw it. */
export function ArmView({ arm, selected, onSelect }: { arm: ArmSpecs; selected: string; onSelect: (motor: string) => void }) {
  const { type, spec, limits } = arm
  const host = useRef<HTMLDivElement>(null)
  const labels = useRef(new Map<string, HTMLButtonElement>())
  const [scene, setScene] = useState<ArmScene>()
  const [problem, setProblem] = useState<string>()
  const [apart, setApart] = useState(0)

  // Leader and follower are the same type, so switching between them does not load the shapes again.
  useEffect(() => {
    const stop = new AbortController()
    let drawn: ArmScene | undefined
    const start = async () => {
      const { drawArm } = await import('@/lib/armScene') // the 3D library is large, so only this screen loads it
      if (stop.signal.aborted) return
      drawn = await drawArm(host.current!, spec.parts, `${import.meta.env.BASE_URL}assets/arms/${type}`, stop.signal, {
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
  }, [type]) // the parts belong to the type, and onSelect never changes

  useEffect(() => scene?.pull(apart), [scene, apart])
  useEffect(() => scene?.select(selected), [scene, selected])

  return (
    <Panel icon={Box} title={`${spec.name}, 3D view`} about="Drag to turn it. Click a part to select its motor"
      right={<Button size="sm" variant="outline" disabled={!scene} onClick={() => scene?.reset()}><Rotate3d />Reset view</Button>}>
      <div ref={host} className="relative h-[26rem] overflow-hidden rounded-md bg-line">
        {!scene && <p className="absolute inset-0 grid place-content-center p-6 text-center text-muted-foreground">{problem ? `${problem} The joint limits still work.` : 'Loading the 3D shapes…'}</p>}
        {limits.map(({ motor, number, name }) => (
          <button key={motor} ref={(button) => { if (button) labels.current.set(motor, button) }} type="button" hidden={!scene} onClick={() => onSelect(motor)}
            aria-label={`Motor ${number}, ${name.toLowerCase()}`} aria-pressed={motor === selected}
            className={cn('absolute top-0 left-0 size-5 rounded-full border bg-card text-[11px] font-bold text-foreground', motor === selected && 'border-primary bg-primary text-primary-foreground')}>
            {number}
          </button>
        ))}
      </div>
      <label className="mt-3 flex items-center gap-3 font-semibold">
        Together
        <input type="range" min={0} max={1} step={0.01} value={apart} disabled={!scene} onChange={(e) => setApart(Number(e.target.value))}
          aria-label="Pull the parts apart" className="flex-1 accent-primary" />
        Apart
      </label>
      {arm.role === 'leader' && <p className="mt-2 text-xs text-muted-foreground">The 3D model has the gripper of a follower. Your leader has a handle and a trigger there.</p>}
    </Panel>
  )
}
