import { Cable, CircuitBoard, createLucideIcon, LayoutGrid, Plug, type LucideIcon } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Panel } from '@/components/parts'
import type { ArmSpecs, Extra } from '@/lib/api'

const Clamp = createLucideIcon('clamp', [
  ['path', { d: 'M15 6V3H5v15h10', key: 'frame' }], ['path', { d: 'M12 7h6M12 12h6', key: 'pads' }], ['path', { d: 'M15 12v10M12 22h6', key: 'screw' }],
])
const ICON: Record<Extra['icon'], LucideIcon> = { board: CircuitBoard, power: Plug, cable: Cable, clamp: Clamp }

/** Everything one arm is made of, laid on a table and seen from above. */
export function PartsOverview({ arm }: { arm: ArmSpecs }) {
  const { type, role, spec, limits } = arm
  const [pictures, setPictures] = useState<{ role: string; images: string[]; mm: number }>()
  const motors = spec.parts.filter((p) => p.motor_shape)
  const motorShape = motors[0]?.motor_shape

  useEffect(() => {
    const stop = new AbortController()
    const draw = async () => {
      const { drawPictures, PICTURE_MM } = await import('@/lib/partPictures')
      const wanted = [
        ...(motorShape ? [{ shape: motorShape, count: motors.length, isMotor: true }] : []),
        ...spec.parts.map((p) => ({ shape: p.shape, count: 1, isMotor: false })),
      ]
      const images = await drawPictures(wanted, role, `${import.meta.env.BASE_URL}assets/arms/${type}`, stop.signal)
      if (!stop.signal.aborted) setPictures({ role, images, mm: PICTURE_MM })
    }
    draw().catch(() => {}) // the 3D view already says why; names and numbers stay
    return () => stop.abort()
  }, [type, role]) // the parts belong to the arm

  const images = pictures?.role === role ? pictures.images : []
  const image = (at: number) => images[at] && <img src={images[at]} alt="" className="size-full" />
  const first = motorShape ? 1 : 0
  const nameOf = (motor: string | null) => limits.find((l) => l.motor === motor)
  return (
    <Panel icon={LayoutGrid} title={`All parts of the ${role}, seen from above`} about="The pictures all have the same scale">
      <h3 className="pt-1 pb-2 font-semibold">Servomotors and electronics</h3>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {motorShape && <Tile name="Servomotor" count={motors.length} about="The same type in every joint. It turns to an angle and holds it" picture={image(0)} />}
        {spec.extras.map((extra) => {
          const Icon = ICON[extra.icon]
          const share = (mm: number) => `${(mm / (pictures?.mm ?? 160)) * 100}%`
          return (
            <Tile key={extra.name} name={extra.name} count={extra.count} about={`${extra.about}${extra.size ? `. ${extra.size.join(' x ')} mm` : ''}`}
              picture={extra.size
                ? <span className="grid place-content-center rounded-sm bg-[#59636e] text-white" style={{ width: share(extra.size[0]), height: share(extra.size[1]) }}><Icon className="size-5" aria-hidden /></span>
                : <Icon className="size-10 text-quiet" strokeWidth={1.5} aria-hidden />} />
          )
        })}
      </ul>
      <h3 className="pt-4 pb-2 font-semibold">Printed parts</h3>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {spec.parts.map((part, at) => {
          const inside = nameOf(part.motor)
          return <Tile key={part.name} name={part.name} count={1} about={inside ? `Holds servomotor ${inside.number}, ${inside.name.toLowerCase()}` : 'Holds no servomotor'} picture={image(first + at)} />
        })}
      </ul>
      <p className="mt-3 text-xs text-muted-foreground">An icon means that there is no 3D shape of that part. The adapter board is a plain rectangle in its real size. Screws and motor cables are not shown.</p>
    </Panel>
  )
}

function Tile({ name, count, about, picture }: { name: string; count: number; about: string; picture: ReactNode }) {
  return (
    <li>
      <div className="grid aspect-square place-items-center overflow-hidden rounded-md bg-border">{picture}</div>
      <div className="mt-1.5 font-semibold">{count > 1 && `${count} x `}{name}</div>
      <div className="text-xs text-muted-foreground">{about}</div>
    </li>
  )
}
