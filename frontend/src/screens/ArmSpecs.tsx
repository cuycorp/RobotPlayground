import { cn } from 'cn'
import { Ruler, Settings } from 'lucide-react'
import { useCallback, useState } from 'react'
import { ArmView } from '@/components/ArmView'
import { PartsOverview } from '@/components/PartsOverview'
import { Chip, KeyValue, Loading, NextStep, Panel, ProblemBox, Tag } from '@/components/parts'
import { Button } from '@/components/ui/button'
import { useSpecs, type ArmSpecs as Arm, type Fact, type JointLimit, type Role } from '@/lib/api'

export function ArmSpecs() {
  const { data, error } = useSpecs()
  const [role, setRole] = useState<Role>('leader')
  const [motor, setMotor] = useState<string>()
  const [moving, setMoving] = useState(false)
  // Choosing a joint also shows its movement, unless the user asked the system for less movement.
  const choose = useCallback((chosen: string) => {
    setMotor(chosen)
    if (!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) setMoving(true)
  }, [])
  if (error) return <ProblemBox error={error} />
  if (!data) return <Loading />
  const arm = data.arms.find((a) => a.role === role)
  const selected = arm?.limits.find((l) => l.motor === motor) ?? arm?.limits[0]
  if (!arm || !selected) return null
  return (
    <div className="grid grid-cols-1 items-start gap-3 lg:grid-cols-2">
      <ArmView arm={arm} selected={selected.motor} moving={moving} onSelect={choose} onMoving={setMoving} />
      <div className="space-y-3">
        <Limits arm={arm} selected={selected} onSelect={choose} onRole={setRole} />
        <Motor arm={arm} limit={selected} />
      </div>
      <div className="lg:col-span-2"><PartsOverview arm={arm} /></div>
      <p className="text-xs text-muted-foreground lg:col-span-2">Sources: {Object.values(arm.spec.sources).join('; ')}.</p>
    </div>
  )
}

const FULL_WIDTH = 360 // degrees

function Limits({ arm, selected, onSelect, onRole }: { arm: Arm; selected: JointLimit; onSelect: (motor: string) => void; onRole: (role: Role) => void }) {
  return (
    <Panel icon={Ruler} title="How far each joint can turn" about="From its calibration"
      right={(['leader', 'follower'] as const).map((role) => (
        <Button key={role} size="sm" variant={role === arm.role ? 'default' : 'outline'} aria-pressed={role === arm.role} onClick={() => onRole(role)}>
          {role === 'leader' ? 'Leader' : 'Follower'}
        </Button>
      ))}>
      <p className="flex flex-wrap gap-x-4 pb-2 text-xs text-muted-foreground">
        <span><i className="mr-1.5 inline-block h-2 w-4 rounded-sm bg-primary" />This arm, measured</span>
        <span><i className="mr-1.5 inline-block h-2 w-4 rounded-sm bg-quiet/40" />3D model, approximate</span>
        <span>Full width: {FULL_WIDTH}°</span>
      </p>
      {arm.limits.map((limit) => (
        <button key={limit.motor} type="button" aria-pressed={limit === selected} onClick={() => onSelect(limit.motor)}
          className={cn('grid w-full grid-cols-[minmax(0,1fr)_4.5rem_8.5rem] sm:grid-cols-[8.5rem_minmax(0,1fr)_4.5rem_8.5rem] items-center gap-3 border-t border-line px-2 py-2 text-left hover:bg-background', limit === selected && 'bg-accent hover:bg-accent')}>
          <span>
            <span className="block font-semibold">{limit.number}. {limit.name}</span>
            <span className="block text-xs text-muted-foreground">{limit.motor}</span>
          </span>
          <span className="hidden space-y-1 sm:block" aria-hidden>
            <span className="block h-2 rounded-sm bg-primary" style={{ width: `${((limit.measured ?? 0) / FULL_WIDTH) * 100}%` }} />
            <span className="block h-2 rounded-sm bg-quiet/40" style={{ width: `${(limit.model / FULL_WIDTH) * 100}%` }} />
          </span>
          <span className="text-right font-semibold">{limit.measured === null ? '–' : `${limit.measured}°`}<span className="block text-xs font-normal text-muted-foreground">model {limit.model}°</span></span>
          <span className="text-right"><Chip {...limit.check} /></span>
        </button>
      ))}
      {arm.calibration.next_step && <><p className="mt-3 text-muted-foreground">{arm.calibration.evidence}</p><NextStep check={arm.calibration} /></>}
      <p className="mt-2 border-t border-line pt-3 text-xs text-muted-foreground">No limit knows about the table: every joint can be inside its limits while the gripper hits it.</p>
    </Panel>
  )
}

function Motor({ arm, limit }: { arm: Arm; limit: JointLimit }) {
  const sitsIn = arm.spec.parts.find((p) => p.motor === limit.motor)?.name
  return (
    <Panel icon={Settings} title={`Selected: servomotor ${limit.number}, ${limit.name.toLowerCase()}`} about={limit.moves} right={<Tag>{limit.motor}</Tag>}>
      <p className="pb-2">{limit.check.evidence}</p>
      {limit.check.next_step && <div className="mb-3"><NextStep check={limit.check} /></div>}
      <div className="grid gap-x-6 sm:grid-cols-2">
        <div>
          {sitsIn && <KeyValue name="Sits in">{sitsIn}</KeyValue>}
          <Facts facts={arm.spec.facts} />
        </div>
        <div><Facts facts={arm.spec.sensors} /></div>
      </div>
    </Panel>
  )
}

const Facts = ({ facts }: { facts: Fact[] }) => facts.map(({ name, value, about }) => (
  <KeyValue key={name} name={name}>{value}<span className="block text-xs font-normal text-muted-foreground">{about}</span></KeyValue>
))
