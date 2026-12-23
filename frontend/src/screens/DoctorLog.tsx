import { Cable, Clock, Copy, Cpu, Fingerprint, Lock, Plug, Route, Ruler, Settings, Stethoscope, Terminal, type LucideIcon } from 'lucide-react'
import { cn } from 'cn'
import { useState } from 'react'
import { CheckButton, Chip, Loading, NextStep, Panel, ProblemBox } from '@/components/parts'
import { Button } from '@/components/ui/button'
import { ARM_NAME, partName, useDevices, useHistory, type Arm, type Entry, type Role } from '@/lib/api'
import { when } from '@/lib/format'

const QUESTIONS: Record<string, [LucideIcon, string]> = {
  'Cable and USB': [Cable, 'Does Linux see the adapter?'],
  Driver: [Cpu, 'Did Linux load its driver?'],
  Permission: [Lock, 'May we open the port?'],
  Identity: [Fingerprint, 'Which arm is this?'],
  'Port free': [Plug, 'Is another program using it?'],
  'Motors and power': [Settings, 'Do all 6 motors answer?'],
  Calibration: [Ruler, 'Is it the right one for this arm?'],
}

export function DoctorLog() {
  const { data, error } = useDevices()
  if (error) return <ProblemBox error={error} />
  if (!data) return <Loading />
  return <Log arms={data.arms} />
}

function Log({ arms }: { arms: Arm[] }) {
  // It opens at the arm with a problem. After that only the user changes the arm, so the page never jumps.
  const [chosen, setChosen] = useState<Role | undefined>(() => (arms.find((a) => a.state.next_step) ?? arms[0])?.role)
  const arm = arms.find((a) => a.role === chosen)
  if (!arm) return null
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Which arm">
        {arms.map((a) => (
          <button key={a.role} type="button" aria-pressed={a === arm} onClick={() => setChosen(a.role)}
            className={cn('flex items-center gap-3 rounded-lg border bg-card px-3 py-2 font-semibold', a === arm && 'border-primary bg-accent')}>
            {ARM_NAME[a.role]} <Chip {...a.state} />
          </button>
        ))}
      </div>
      <Chain key={arm.role} arm={arm} />
      <Earlier />
    </div>
  )
}

export function Chain({ arm }: { arm: Arm }) {
  const [picked, setPicked] = useState<string>()
  const links = arm.last?.links ?? []
  const shown = links.find((l) => l.name === (picked ?? arm.last?.result.name)) ?? links.at(-1)
  return (
    <div className="grid items-start gap-3 lg:grid-cols-[1fr_1.65fr]">
      <Panel icon={Route} title="Connection chain" about="We stop at the first problem" right={<CheckButton role={arm.role} checking={arm.checking} first />}>
        {links.length === 0 && <p className="border-t border-line py-2 text-muted-foreground">{arm.state.evidence}</p>}
        <ol>
          {links.map((link, i) => {
            const [Icon, question] = QUESTIONS[link.name] ?? [Stethoscope, '']
            return (
              <li key={link.name} className="border-t border-line">
                <button type="button" aria-pressed={link === shown} onClick={() => setPicked(link.name)}
                  className={cn('flex w-full items-center gap-3 rounded-md px-2 py-2 text-left hover:bg-background', link === shown && 'bg-accent hover:bg-accent')}>
                  <span className="w-3 font-semibold text-primary">{i + 1}</span>
                  <Icon className="size-4 text-quiet" aria-hidden />
                  <span className="flex-1">
                    <span className="block font-semibold">{link.name}</span>
                    <span className="block text-xs text-muted-foreground">{question}</span>
                  </span>
                  <Chip {...link} />
                </button>
              </li>
            )
          })}
        </ol>
      </Panel>
      {arm.last && shown && (
        <div className="min-w-0 space-y-3">
          <Panel icon={Stethoscope} title={`Check ${links.indexOf(shown) + 1}: ${shown.name}`} about={ARM_NAME[arm.role]} right={<Chip {...shown} />}>
            <h3 className="font-semibold">What we did and saw</h3>
            <p className="break-words">{shown.evidence}</p>
            {shown.next_step && <NextStep check={shown}>{arm.usb_serial && <CheckButton role={arm.role} checking={arm.checking} />}</NextStep>}
          </Panel>
          <Evidence entry={arm.last} />
        </div>
      )}
    </div>
  )
}

function Evidence({ entry }: { entry: Entry }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(`$ ${entry.command}\n${entry.text}`)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <Panel icon={Terminal} title="Evidence" about={`The same text as in the terminal, ${when(entry.at)}`}
      right={<Button size="sm" variant="outline" onClick={copy}><Copy />{copied ? 'Copied' : 'Copy report'}</Button>}>
      <Output entry={entry} />
    </Panel>
  )
}

const Output = ({ entry }: { entry: Entry }) => (
  <pre className="overflow-x-auto rounded-md bg-background p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap">
    <b>$ {entry.command}</b>{'\n'}{entry.text}
  </pre>
)

function Earlier() {
  const { data, error } = useHistory()
  return (
    <Panel icon={Clock} title="Earlier" about="Every check is kept, so you can compare">
      {error && <ProblemBox error={error} />}
      {data?.length === 0 && <p className="text-muted-foreground">No checks yet.</p>}
      {data?.map((entry) => (
        <details key={entry.id} className="border-t border-line py-2">
          <summary className="cursor-pointer">
            <span className="inline-flex flex-wrap items-center gap-3 align-middle">
              <span className="w-24 text-muted-foreground">{when(entry.at)}</span>
              <Chip {...entry.result} />
              <span>{partName(entry)}, {entry.result.colour === 'green' ? entry.result.evidence : `stopped at ${entry.result.name}`}</span>
            </span>
          </summary>
          <div className="mt-2"><Output entry={entry} /></div>
        </details>
      ))}
    </Panel>
  )
}
