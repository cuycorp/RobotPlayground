import { CircleCheck, CircleX, Hand, Info, RefreshCw, type LucideIcon } from 'lucide-react'
import { cn } from 'cn'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { useCheckArm, type Check, type Colour, type Role } from '@/lib/api'

const LOOK: Record<Colour, { icon: LucideIcon; chip: string; box: string }> = {
  green: { icon: CircleCheck, chip: 'bg-good-soft text-good', box: 'bg-good-soft' },
  red: { icon: CircleX, chip: 'bg-bad-soft text-bad', box: 'bg-bad-soft' },
  yellow: { icon: Hand, chip: 'bg-step-soft text-step', box: 'bg-step-soft' },
  grey: { icon: Info, chip: 'bg-quiet-soft text-quiet', box: 'bg-quiet-soft' },
}

/** A status: always a colour, an icon and a word together. */
export function Chip({ colour, word }: Pick<Check, 'colour' | 'word'>) {
  const { icon: Icon, chip } = LOOK[colour]
  return (
    <span data-colour={colour} className={cn('inline-flex shrink-0 items-center gap-1 rounded-full py-0.5 pr-2.5 pl-1.5 text-xs font-semibold whitespace-nowrap', chip)}>
      <Icon className="size-3.5" strokeWidth={2.4} aria-hidden />
      {word}
    </span>
  )
}

/** Technical ids come last, as a small tag. */
export const Tag = ({ children }: { children: ReactNode }) => (
  <span className="rounded border bg-card px-1.5 py-px text-xs text-quiet">{children}</span>
)

export function Panel({ icon: Icon, title, about, right, children, className }: {
  icon: LucideIcon; title: string; about?: string; right?: ReactNode; children: ReactNode; className?: string
}) {
  return (
    <section aria-label={title} className={cn('rounded-lg border bg-card px-4 pt-3 pb-4', className)}>
      <div className="mb-2 flex min-h-8 flex-wrap items-center gap-x-2 gap-y-1">
        <Icon className="size-4 text-primary" aria-hidden />
        <h2 className="text-[15px] font-semibold">{title}</h2>
        {about && <span className="text-xs text-muted-foreground">{about}</span>}
        <span className="ml-auto flex items-center gap-2">{right}</span>
      </div>
      {children}
    </section>
  )
}

/** One line of a board: what it is, what it is for, its value, its status. */
export function Row({ icon: Icon, label, about, value, status }: { icon: LucideIcon; label: string; about: string; value: ReactNode; status?: ReactNode }) {
  return (
    <div className="grid grid-cols-[1.25rem_min(14.5rem,40%)_minmax(0,1fr)_auto] items-center gap-3 border-t border-line py-2">
      <Icon className="size-4 text-quiet" aria-hidden />
      <div>
        <div className="font-semibold">{label}</div>
        <div className="text-xs text-muted-foreground">{about}</div>
      </div>
      <div className="flex flex-wrap items-center gap-1.5 font-medium break-words">{value}</div>
      <div>{status}</div>
    </div>
  )
}

export const KeyValue = ({ name, children }: { name: string; children: ReactNode }) => (
  <div className="flex justify-between gap-4 border-t border-line py-2">
    <span className="text-muted-foreground">{name}</span>
    <span className="text-right font-medium">{children}</span>
  </div>
)

/** What the user must do now. The words come from the check, so the terminal says the same. */
export function NextStep({ check, title, children }: { check: Check; title?: string; children?: ReactNode }) {
  const { icon: Icon, chip, box } = LOOK[check.colour]
  return (
    <div className={cn('mt-3 flex flex-wrap items-center gap-3 rounded-md px-3 py-2.5', box)}>
      <Icon className={cn('size-5 shrink-0 bg-transparent', chip, 'bg-transparent')} aria-hidden />
      <div className="min-w-48 flex-1">
        <div className="font-semibold">{title ?? `${check.colour === 'yellow' ? 'Your step' : 'What to do'}: ${check.word.toLowerCase()}`}</div>
        <div>{check.next_step}</div>
      </div>
      {children}
    </div>
  )
}

export function CheckButton({ role, checking, first = false }: { role: Role; checking: boolean; first?: boolean }) {
  const check = useCheckArm()
  const busy = checking || check.isPending
  return (
    <>
    {check.error && <span role="alert" className="text-xs text-bad">Not started: {check.error.message}</span>}
    <Button size="sm" variant={first ? 'default' : 'outline'} disabled={busy} onClick={() => check.mutate(role)}>
      <RefreshCw className={cn(busy && 'motion-safe:animate-spin')} />
      {busy ? 'Checking' : 'Check again'}
    </Button>
    </>
  )
}

/** Asks for the next picture as soon as the last one is shown. */
export function LivePicture({ name, title }: { name: string; title: string }) {
  const [count, setCount] = useState(0)
  const timer = useRef<number>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])
  const next = (wait: number) => {
    clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setCount((n) => n + 1), wait)
  }
  return (
    <img src={`/api/cameras/${name}/picture?n=${count}`} alt={`Live picture of the ${title.toLowerCase()}`} width={640} height={480}
      onLoad={() => next(10)} onError={() => next(500)} className="my-2 h-auto w-full rounded-md bg-background" />
  )
}

export function ProblemBox({ error }: { error: Error }) {
  const detail = 'detail' in error ? String(error.detail) : ''
  return (
    <div role="alert" className="flex gap-3 rounded-lg bg-bad-soft px-4 py-3">
      <CircleX className="size-5 shrink-0 text-bad" aria-hidden />
      <div>
        <div className="font-semibold">{error.message}</div>
        <div className="whitespace-pre-line">{detail}</div>
      </div>
    </div>
  )
}

export const Loading = () => <p className="p-4 text-muted-foreground">Looking…</p>
