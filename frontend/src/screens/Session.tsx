import { Camera, Check, Copy, Gauge, Hand, ListVideo, Play, Repeat, RotateCcw, ShieldCheck, Square, Terminal, Video, type LucideIcon } from 'lucide-react'
import { cn } from 'cn'
import { useState } from 'react'
import { Chip, KeyValue, LivePicture, Loading, NextStep, Panel, ProblemBox, Tag } from '@/components/parts'
import { Button } from '@/components/ui/button'
import { ARM_NAME, useDevices, usePressButton, useSession, useStartSession, type Check as CheckResult, type Devices, type Joint, type Kind, type Phase, type Running, type SessionNow, type Wish } from '@/lib/api'

const KINDS: { kind: Kind; icon: LucideIcon; name: string; about: string }[] = [
  { kind: 'teleop', icon: Hand, name: 'Teleoperate', about: 'move only' },
  { kind: 'record', icon: Video, name: 'Record', about: 'save demonstrations' },
  { kind: 'replay', icon: Repeat, name: 'Replay', about: 'repeat an episode' },
]
const TITLE: Record<Kind, string> = { teleop: 'Teleoperation', record: 'Recording session', replay: 'Replay' }
const PHASE: Record<Phase, string> = {
  checking: 'Checking', ready: 'Get ready', recording: 'Recording', saving: 'Saving', clearing: 'Clearing', moving: 'Copying the leader', replaying: 'Replaying',
}

export function Session() {
  const session = useSession()
  const devices = useDevices()
  const [chosen, choose] = useState<Kind>('record')
  if (session.error) return <ProblemBox error={session.error} />
  if (!session.data) return <Loading />
  const now = session.data
  const { running } = now
  const busy = now.starting || !!running
  const kind = running?.kind ?? chosen
  return (
    <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <div role="group" aria-label="What to do" className="flex flex-wrap gap-2 lg:col-span-2">
        {KINDS.map(({ kind: k, icon: Icon, name, about }) => (
          <Button key={k} variant={k === kind ? 'default' : 'outline'} aria-pressed={k === kind} disabled={busy} onClick={() => choose(k)}>
            <Icon />{name}{' '}<span className="font-normal opacity-80">{about}</span>
          </Button>
        ))}
      </div>
      <div className="grid gap-3">
        <Views devices={devices.data} recording={running?.kind === 'record'} />
        <Joints joints={running?.joints ?? []} replay={running?.kind === 'replay'} />
      </div>
      <div className="grid gap-3">
        {running ? <><Now running={running} dataset={now.dataset} /><Command text={running.command} /></>
          : now.starting ? <Panel icon={Play} title="Starting" right={<Chip colour="grey" word="Loading" />}><p>LeRobot needs about 15 seconds to load. Then every check runs, and only then the arm moves.</p></Panel>
          : <Form key={kind} kind={kind} now={now} devices={devices.error ? undefined : devices.data} />}
        {!busy && now.result && <Result result={now.result} />}
        {now.saved.length > 0 && <Saved saved={now.saved} />}
      </div>
    </div>
  )
}

function Views({ devices, recording }: { devices?: Devices; recording: boolean }) {
  return (
    <Panel icon={Camera} title="What the cameras see" about="Saved with the joint positions">
      <div className="grid gap-3 sm:grid-cols-2">
        {devices?.cameras.map(({ name, title, device, has_picture, state }) => (
          <figure key={name}>
            {device && (recording || has_picture) ? <LivePicture name={name} title={title} />
              : <p className="rounded-md bg-background p-4 text-muted-foreground">{device ? state.word : 'Not installed. Its picture will appear here.'}</p>}
            <figcaption className="text-xs text-muted-foreground">{title}</figcaption>
          </figure>
        ))}
      </div>
    </Panel>
  )
}

function Joints({ joints, replay }: { joints: Joint[]; replay: boolean }) {
  const leader = replay ? 'Recording' : 'Leader'
  return (
    <Panel icon={Gauge} title={replay ? 'Does the follower repeat the recording?' : 'Does the follower copy the leader?'} about="Live joint positions, 0 to 100% of range">
      {joints.length === 0 && <p className="border-t border-line py-2 text-muted-foreground">The positions appear here while the arms move.</p>}
      {joints.map((joint) => (
        <div key={joint.motor} className="grid grid-cols-[9rem_minmax(0,1fr)_3rem_auto] items-center gap-3 border-t border-line py-2">
          <div>
            <div className="font-semibold">{joint.name}</div>
            <div className="text-xs text-muted-foreground">motor {joint.number} · {joint.motor}</div>
          </div>
          <div role="img" aria-label={`Follower at ${Math.round(joint.follower)}%, ${leader.toLowerCase()} at ${Math.round(joint.leader)}%`} className="relative h-3 rounded-full bg-quiet-soft">
            <div className={cn('h-full rounded-full', joint.check.colour === 'red' ? 'bg-bad' : 'bg-good')} style={{ width: `${inside(joint.follower)}%` }} />
            <div className="absolute -top-1 h-5 w-1 -translate-x-1/2 rounded bg-foreground" style={{ left: `${inside(joint.leader)}%` }} />
          </div>
          <span className="text-right tabular-nums">{joint.check.value}</span>
          <Chip {...joint.check} />
        </div>
      ))}
      {joints.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Bar: follower. Black marker: {leader.toLowerCase()}. The number is the gap between them.</p>}
    </Panel>
  )
}

const inside = (percent: number) => Math.min(100, Math.max(0, percent))

/** The session that runs, also one that was started in the terminal. */
function Now({ running, dataset }: { running: Running; dataset: string }) {
  const press = usePressButton()
  const { kind, phase, seconds, limit } = running
  const live = phase === 'recording' || phase === 'moving' || phase === 'replaying'
  const button = (name: Parameters<typeof press.mutate>[0], label: string, Icon: LucideIcon, variant: 'default' | 'outline' = 'outline') => (
    <Button variant={variant} disabled={press.isPending} onClick={() => press.mutate(name)}><Icon />{label}</Button>
  )
  return (
    <Panel icon={Play} title={TITLE[kind]} right={<Chip colour={live ? 'green' : phase === 'ready' ? 'yellow' : 'grey'} word={PHASE[phase]} />}>
      {kind === 'record' && running.episode && <KeyValue name="Episode">{running.episode} <span className="text-muted-foreground">({(running.done ?? 0) + 1} of {running.episodes} in this session)</span></KeyValue>}
      {kind === 'replay' && <KeyValue name="Episode">{running.episode}</KeyValue>}
      {limit !== null && <KeyValue name={phase === 'ready' ? (kind === 'replay' ? 'Moves to the first pose' : 'Begins by itself in') : 'Time'}>
        <span className="tabular-nums">{phase === 'ready' ? `${Math.max(0, Math.ceil(limit - seconds))} s` : `${Math.floor(seconds)} of ${Math.round(limit)} s`}</span></KeyValue>}
      {running.task && <KeyValue name="Task">“{running.task}”</KeyValue>}
      {kind !== 'teleop' && <KeyValue name={kind === 'record' ? 'Saving to' : 'From'}><Tag>{dataset}</Tag></KeyValue>}
      {kind === 'record' && phase === 'ready' && <p className="border-t border-line py-2">Put the cube back. The follower copies you already, but nothing is recorded yet.</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        {kind === 'record' && phase === 'ready' && button('start', 'Start now', Play, 'default')}
        {phase === 'recording' && button('finish', 'Finish episode', Check, 'default')}
        {phase === 'recording' && button('redo', 'Redo', RotateCcw)}
        {phase !== 'checking' && button('stop', 'Stop', Square)}
      </div>
      {press.error && <p role="alert" className="mt-2 text-xs text-bad">{'detail' in press.error ? String(press.error.detail) : press.error.message}</p>}
      <p className="mt-2 text-xs text-muted-foreground">Stop makes the follower go limp, and it drops. Put it in a resting pose first.</p>
    </Panel>
  )
}

function Form({ kind, now, devices }: { kind: Kind; now: SessionNow; devices?: Devices }) {
  const start = useStartSession()
  const count = now.episodes?.length ?? 0
  const [episodes, setEpisodes] = useState(5)
  const [seconds, setSeconds] = useState(kind === 'teleop' ? 60 : now.defaults.episode_seconds)
  const [ready, setReady] = useState(now.defaults.ready_seconds)
  const [episode, setEpisode] = useState(count || 1)
  const [clear, setClear] = useState(false)
  const checks = readiness(kind, now, devices)
  const problem = checks.find((c) => c.colour !== 'green')
  const wish: Wish = kind === 'record' ? { kind, episodes, seconds, ready } : kind === 'teleop' ? { kind, seconds } : { kind, episode }
  const valid = [episodes, seconds, episode].every((n) => n >= 1) && ready >= 0 && (kind !== 'replay' || episode <= count)
  return (
    <>
      <Panel icon={ShieldCheck} title="Ready?" about="Checked again before every session">
        {!devices && <Loading />}
        {checks.map((c) => <div key={c.name} className="flex items-center justify-between gap-3 border-t border-line py-2"><span>{c.name}{c.value && <span className="text-xs text-muted-foreground"> {c.value}</span>}</span><Chip {...c} /></div>)}
        {problem?.next_step && <NextStep check={problem} title={`${problem.name}: ${problem.word.toLowerCase()}`} />}
      </Panel>
      <Panel icon={KINDS.find((k) => k.kind === kind)!.icon} title={TITLE[kind]}>
        {kind === 'record' && <>
          <KeyValue name="Task">“{now.task}”</KeyValue>
          <KeyValue name="Saving to"><Tag>{now.dataset}</Tag></KeyValue>
          <KeyValue name="Already recorded">{count}</KeyValue>
          <NumberField label="Demonstrations to add" value={episodes} set={setEpisodes} max={100} />
          <NumberField label="Longest time of one, in seconds" value={seconds} set={setSeconds} max={600} />
          <NumberField label="Time to put the cube back, in seconds" value={ready} set={setReady} min={0} max={300} />
        </>}
        {kind === 'teleop' && <NumberField label="Stops by itself after, in seconds" value={seconds} set={setSeconds} max={600} />}
        {kind === 'replay' && (count === 0 ? <p className="border-t border-line py-2 text-muted-foreground">No demonstration is recorded yet.</p> : <>
          <NumberField label={`Episode, 1 to ${count}`} value={episode} set={setEpisode} max={count} />
          <KeyValue name="Length">{now.episodes?.[episode - 1] ?? '…'} s</KeyValue>
          <label className="flex items-center gap-2 border-t border-line py-2">
            <input type="checkbox" checked={clear} onChange={(e) => setClear(e.target.checked)} />
            The table is clear, the cube is where it was, and my hand is near the power switch
          </label>
        </>)}
        {kind !== 'replay' && <p className="border-t border-line py-2">Clear the table around the follower, and keep one hand near its power switch.</p>}
        <Button className="mt-2" disabled={!devices || !!problem || !valid || (kind === 'replay' && !clear) || start.isPending} onClick={() => start.mutate(wish)}><Play />Start</Button>
        {start.error && <p role="alert" className="mt-2 text-xs text-bad">Not started: {'detail' in start.error ? String(start.error.detail) : start.error.message}</p>}
      </Panel>
      <Command text={command(wish)} />
    </>
  )
}

function NumberField({ label, value, set, min = 1, max }: { label: string; value: number; set: (n: number) => void; min?: number; max: number }) {
  return (
    <label className="flex items-center justify-between gap-4 border-t border-line py-2">
      <span className="text-muted-foreground">{label}</span>
      <input type="number" min={min} max={max} value={value} onChange={(e) => set(Math.min(max, Math.trunc(Number(e.target.value))))} className="w-20 rounded-md border bg-card px-2 py-1 text-right font-medium" />
    </label>
  )
}

/** Every screen teaches the terminal. */
const Command = ({ text }: { text: string }) => {
  const [copied, setCopied] = useState('')
  return (
    <Panel icon={Terminal} title="The same in the terminal"
      right={<Button size="sm" variant="outline" onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(text))}><Copy />{copied === text ? 'Copied' : 'Copy'}</Button>}>
      <code className="text-xs break-words">{text}</code>
    </Panel>
  )
}

/** Only what this kind of session needs. */
function readiness(kind: Kind, now: SessionNow, devices?: Devices): CheckResult[] {
  if (!devices) return []
  const arms = devices.arms.filter((a) => kind !== 'replay' || a.role === 'follower').map((a) => ({ ...a.state, name: ARM_NAME[a.role] }))
  const cameras = kind === 'record' ? devices.cameras.filter((c) => c.device).map((c) => ({ ...c.state, name: c.title })) : []
  return [...arms, ...cameras, ...(kind === 'record' ? [now.disk] : []), ...(kind !== 'teleop' && now.problem ? [now.problem] : [])]
}

export const command = ({ kind, episodes, seconds, ready, episode }: Wish) =>
  kind === 'record' ? `make record EPISODES=${episodes} SECONDS=${seconds} READY=${ready}` : kind === 'teleop' ? `make teleop SECONDS=${seconds}` : `make replay EPISODE=${episode}`

const Result = ({ result }: { result: CheckResult }) => (
  <Panel icon={ListVideo} title="How the last session ended" right={<Chip {...result} />}>
    <p className="border-t border-line py-2 break-words whitespace-pre-line"><b>{result.name}:</b> {result.evidence}</p>
    {result.next_step && <NextStep check={result} title="Next step" />}
  </Panel>
)

const Saved = ({ saved }: Pick<SessionNow, 'saved'>) => (
  <Panel icon={ListVideo} title="Saved in this session" about="One line per demonstration">
    {saved.map(({ number, check }) => (
      <div key={number} className="border-t border-line py-2">
        <div className="flex items-center justify-between gap-3"><span className="font-semibold">{check.name} <span className="font-normal text-muted-foreground">{check.value}</span></span><Chip {...check} /></div>
        <div className="text-xs text-muted-foreground">{check.evidence}</div>
        {check.next_step && <div className="text-xs">{check.next_step}</div>}
      </div>
    ))}
  </Panel>
)
