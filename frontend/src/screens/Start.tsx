import { CirclePlay, Coins, Database, DollarSign, Flag, GraduationCap, ListChecks, Target } from 'lucide-react'
import { CheckButton, Chip, KeyValue, Loading, NextStep, Panel, ProblemBox } from '@/components/parts'
import { ARM_NAME, useDevices, useStatus, type Status } from '@/lib/api'
import type { ReactNode } from 'react'
import { day, usd } from '@/lib/format'

const STEPS = [
  { icon: CirclePlay, name: 'Record', what: '50 demonstrations', slice: 6 },
  { icon: Database, name: 'Share', what: 'A public dataset', slice: 7 },
  { icon: GraduationCap, name: 'Train', what: 'An ACT policy', slice: 8 },
  { icon: Target, name: 'Run', what: '10 tries on the arm', slice: 9 },
]

export function Start() {
  const devices = useDevices()
  const status = useStatus()
  const error = devices.error ?? status.error
  if (error) return <ProblemBox error={error} />
  if (!devices.data || !status.data) return <Loading />
  const { arms, cameras } = devices.data
  const { checks, task, costs, balance } = status.data
  const credits = checks.find((c) => c.name === 'Credits')

  const waiting = arms.find((a) => a.state.next_step) ?? arms.find((a) => a.checking)
  const camera = cameras.find((c) => c.state.next_step)
  const other = checks.find((c) => c.colour === 'red') ?? checks.find((c) => c.next_step)
  return (
    <div className="space-y-3">
      <h1 className="flex items-center gap-2 text-lg font-semibold"><Target className="size-5 text-primary" aria-hidden />Task: {task}</h1>
      <ol className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {STEPS.map(({ icon: Icon, name, what, slice }) => (
          <li key={name} className="flex items-center gap-3 rounded-lg border bg-card px-4 py-3">
            <Icon className="size-5 text-quiet" aria-hidden />
            <div className="flex-1"><div className="font-semibold">{name}</div><div className="text-xs text-muted-foreground">{what}</div></div>
            <Chip colour="grey" word={`Comes in slice ${slice}`} />
          </li>
        ))}
      </ol>

      <Panel icon={Flag} title="Your next step">
        {waiting ? (
          <NextStep check={waiting.state} title={`${ARM_NAME[waiting.role]}: ${waiting.state.word.toLowerCase()}`}>
            {waiting.usb_serial && <CheckButton role={waiting.role} checking={waiting.checking} first />}
          </NextStep>
        ) : camera ? (
          <NextStep check={camera.state} title={`${camera.title}: ${camera.state.word.toLowerCase()}`} />
        ) : other ? (
          <NextStep check={other} title={`${other.name}: ${other.word.toLowerCase()}`} />
        ) : (
          <p>Nothing is waiting for you.</p>
        )}
      </Panel>

      <div className="grid items-start gap-3 lg:grid-cols-2">
        <Panel icon={Coins} title="Your credits" about="Your money at the GPU provider" right={credits && <Chip {...credits} />}>
          <div className="mb-2 text-2xl font-semibold tabular-nums">{balance ? usd(balance.usd) : 'Not typed yet'}</div>
          {balance && <KeyValue name="You typed this balance on">{day(balance.typed_on)}</KeyValue>}
          <KeyValue name="To change it, in the terminal"><code>make balance USD=50</code></KeyValue>
        </Panel>
        <Costs costs={costs} />
      </div>

      <Panel icon={ListChecks} title="Ready today">
        {arms.map((arm) => <CheckLine key={arm.role} name={ARM_NAME[arm.role]} chip={<Chip {...arm.state} />} evidence={arm.state.evidence} />)}
        {cameras.map((c) => <CheckLine key={c.name} name={c.title} chip={<Chip {...c.state} />} evidence={c.state.evidence} />)}
        {checks.map((c) => <CheckLine key={c.name} name={c.name} chip={<Chip {...c} />} evidence={c.evidence} />)}
      </Panel>
    </div>
  )
}

const CheckLine = ({ name, chip, evidence }: { name: string; chip: ReactNode; evidence: string }) => (
  <div className="grid items-center gap-x-4 gap-y-1 border-t border-line py-2 sm:grid-cols-[8rem_13rem_1fr]">
    <span className="font-semibold">{name}</span>
    <span>{chip}</span>
    <span className="break-words text-muted-foreground">{evidence}</span>
  </div>
)

function Costs({ costs }: Pick<Status, 'costs'>) {
  return (
    <Panel icon={DollarSign} title="What this task will cost" about="An estimate, before anything is rented">
      {costs ? (
        <>
          {costs.steps.map((s) => <KeyValue key={s.name} name={s.name}><Range {...s} /></KeyValue>)}
          <KeyValue name="Whole task"><b className="text-base"><Range {...costs} /></b></KeyValue>
          <p className="text-xs text-muted-foreground">
            {costs.gpu} from {costs.provider}, {usd(costs.usd_per_hour)} per hour before tax. The amounts include {costs.tax_percent}% tax.
          </p>
        </>
      ) : (
        <p>The GPU price is not known yet. In the terminal: <code>make prices</code></p>
      )}
    </Panel>
  )
}

const Range = ({ low, high }: { low: number; high: number }) => <span className="tabular-nums">{low === high ? usd(low) : `${usd(low)} to ${usd(high)}`}</span>
