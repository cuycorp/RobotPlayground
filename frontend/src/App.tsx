import { Bot, Box, ClipboardList, Database, GraduationCap, House, PencilRuler, Play, Stethoscope, Usb, type LucideIcon } from 'lucide-react'
import { cn } from 'cn'
import { NavLink, Route, Routes } from 'react-router'
import { Chip } from '@/components/parts'
import { useDevices, useStatus, type Arm, type Colour } from '@/lib/api'
import { usd } from '@/lib/format'
import { ArmSpecs } from '@/screens/ArmSpecs'
import { Devices } from '@/screens/Devices'
import { DoctorLog } from '@/screens/DoctorLog'
import { Session } from '@/screens/Session'
import { Start } from '@/screens/Start'

const TABS: { icon: LucideIcon; name: string; to?: string; slice?: number }[] = [
  { icon: House, name: 'Start', to: '/' },
  { icon: Usb, name: 'Devices', to: '/devices' },
  { icon: PencilRuler, name: 'Arm specs', to: '/specs' },
  { icon: Play, name: 'Session', to: '/session' },
  { icon: Database, name: 'Data', slice: 7 },
  { icon: ClipboardList, name: 'Training plan', slice: 8 },
  { icon: GraduationCap, name: 'Train', slice: 8 },
  { icon: Box, name: 'Sim', slice: 10 },
  { icon: Stethoscope, name: 'Doctor log', to: '/doctor' },
]

export function App() {
  return (
    <>
      <header className="border-b bg-card">
        <TopBar />
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-3">
          {TABS.map(({ icon: Icon, name, to, slice }) =>
            to ? (
              <NavLink key={name} to={to} end className={({ isActive }) => cn(
                'flex items-center gap-2 border-b-[3px] border-transparent px-3 py-2 font-medium whitespace-nowrap text-muted-foreground hover:text-foreground',
                isActive && 'border-primary font-semibold text-foreground')}>
                <Icon className="size-4" aria-hidden />{name}
              </NavLink>
            ) : (
              <span key={name} aria-disabled title={`Comes in slice ${slice}`} className="flex cursor-not-allowed items-center gap-2 border-b-[3px] border-transparent px-3 py-2 whitespace-nowrap text-muted-foreground/70">
                <Icon className="size-4" aria-hidden />{name}
              </span>
            ),
          )}
        </nav>
      </header>
      <main className="mx-auto max-w-7xl p-4">
        <Routes>
          <Route path="/" element={<Start />} />
          <Route path="/devices" element={<Devices />} />
          <Route path="/specs" element={<ArmSpecs />} />
          <Route path="/session" element={<Session />} />
          <Route path="/doctor" element={<DoctorLog />} />
          <Route path="*" element={<p>There is no such page. Choose a tab above.</p>} />
        </Routes>
      </main>
    </>
  )
}

/** The worst arm decides the colour; the number says how many are ready. */
export function armsChip(arms: Arm[]): { colour: Colour; word: string } {
  const ready = arms.filter((a) => a.state.colour === 'green').length
  const colour = (['red', 'yellow', 'grey'] as const).find((c) => arms.some((a) => a.state.colour === c)) ?? 'green'
  return { colour, word: `${ready} of ${arms.length} ready` }
}

function TopBar() {
  const devices = useDevices()
  const status = useStatus()
  const arms = devices.error ? undefined : devices.data?.arms
  const now = status.error || devices.error ? undefined : status.data
  const find = (name: string) => now?.checks.find((c) => c.name === name)
  const [huggingFace, gpu, credits] = [find('Hugging Face'), find('GPU key'), find('Credits')]
  return (
    <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-5 gap-y-2 px-4 pt-3 pb-1">
      <span className="flex items-center gap-2 text-base font-bold"><Bot className="size-5 text-primary" aria-hidden />RobotPlayground</span>
      <span className="rounded-md border px-2.5 py-1"><span className="text-muted-foreground">Robot</span> <b>{devices.data?.robot ?? '…'}</b></span>
      <span className="ml-auto flex flex-wrap gap-x-5 gap-y-1">
        {arms && <System name="Arms" {...armsChip(arms)} />}
        {huggingFace && <System {...huggingFace} />}
        {gpu && <System {...gpu} />}
        {credits && <System name="Credits" colour={credits.colour} word={now?.balance ? `${usd(now.balance.usd)}, ${credits.word.toLowerCase()}` : credits.word} />}
      </span>
    </div>
  )
}

const System = ({ name, colour, word }: { name: string; colour: Colour; word: string }) => (
  <span className="flex items-center gap-2"><span className="text-xs text-muted-foreground">{name}</span><Chip colour={colour} word={word} /></span>
)
