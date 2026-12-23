import { Bot, Camera, CircleHelp, Cpu, Fingerprint, Gauge, Hand, Plug, Ruler, ScanSearch, Settings, Smartphone, Stethoscope, Video, Zap } from 'lucide-react'
import { CheckButton, Chip, Loading, NextStep, Panel, ProblemBox, Row, Tag } from '@/components/parts'
import { Button } from '@/components/ui/button'
import { ARM_NAME, useCheckArm, useConnectCamera, useDevices, type Arm, type Devices as Answer } from '@/lib/api'
import { when } from '@/lib/format'
import { useEffect, useRef, useState } from 'react'

export function Devices() {
  const { data, error } = useDevices()
  if (error) return <ProblemBox error={error} />
  if (!data) return <Loading />
  return (
    <div className="grid items-start gap-3 lg:grid-cols-2">
      {data.arms.map((arm) => <ArmBoard key={arm.role} arm={arm} />)}
      <Cameras cameras={data.cameras} />
      <Others others={data.others} />
      <CheckBoth arms={data.arms} />
    </div>
  )
}

function CheckBoth({ arms }: { arms: Arm[] }) {
  const check = useCheckArm()
  return (
    <div className="lg:col-span-2 flex justify-end">
      <Button variant="outline" disabled={arms.some((a) => a.checking)} onClick={() => arms.forEach((a) => check.mutate(a.role))}>
        <Stethoscope />Run all checks
      </Button>
    </div>
  )
}

export function ArmBoard({ arm }: { arm: Arm }) {
  const { adapter, state, last } = arm
  const { port, motors, calibration } = arm.layers
  const leader = arm.role === 'leader'
  return (
    <Panel icon={leader ? Hand : Bot} title={ARM_NAME[arm.role]} about={leader ? 'You move this one by hand' : 'Copies the leader, or runs a policy'}
      right={<Chip {...state} />}>
      <Row icon={Cpu} label="USB adapter" about="Board that links this arm to the laptop" value={adapter ? <>Plugged in <Tag>USB id {adapter.usb_id}</Tag></> : 'Not plugged in'} status={<Chip {...arm.board} />} />
      <Row icon={Fingerprint} label="Serial number" about="Belongs to this board, never changes" value={arm.usb_serial ?? 'None saved'} />
      <Row icon={Plug} label="Current port" about="Changes at every replug, so never saved" value={adapter?.tty ?? 'None'} status={<Chip {...port} />} />
      <Row icon={Settings} label="Motors" about="6 motors, one per joint" value="" status={<Chip {...motors} />} />
      <Row icon={Zap} label="Power" about="Voltage the motors report" value={motors.value || 'No reading'} />
      <Row icon={Ruler} label="Calibration" about="Do the motors and the file agree?" value="" status={<Chip {...calibration} />} />
      {state.next_step ? (
        <NextStep check={state}>{arm.usb_serial && <CheckButton role={arm.role} checking={arm.checking} first />}</NextStep>
      ) : (
        <div className="mt-2 flex items-center justify-between gap-3 border-t border-line pt-3 text-xs text-muted-foreground">
          <span>{last ? `Motors and calibration checked: ${when(last.at)}` : state.evidence}</span>
          <CheckButton role={arm.role} checking={arm.checking} />
        </div>
      )}
    </Panel>
  )
}

const SEES: Record<string, string> = { exterior: 'Sees the whole table', wrist: 'Close view of the gripper' }

const Cameras = ({ cameras }: Pick<Answer, 'cameras'>) => (
  <Panel icon={Camera} title="Cameras" about="What the policy will see">
    {cameras.map((camera) => {
      const { name, title, source, device, state } = camera
      const phone = source === 'phone'
      return (
        <div key={name}>
          <Row icon={phone ? Smartphone : Camera} label={title} about={device ? (SEES[name] ?? 'Sees the robot') : 'Optional. Its place is kept free'}
            value={device && <>{phone ? 'Your phone' : 'USB camera'} <Tag>{device}</Tag></>} status={<Chip {...state} />} />
          {state.value && <Row icon={Gauge} label="Picture" about="Size and speed" value={state.value} />}
          {camera.has_picture && <LivePicture name={name} title={title} />}
          {state.next_step ? <NextStep check={state}>{camera.can_connect && <ConnectButton name={name} />}</NextStep>
            : camera.can_connect && <div className="mt-2 flex justify-end"><ConnectButton name={name} connecting /></div>}
          {device && <p className="mt-2 text-xs text-muted-foreground">{state.evidence}. All checks, in the terminal: <code>{camera.command}</code></p>}
        </div>
      )
    })}
  </Panel>
)

/** Connects the phone again. There is no button while a picture arrives. */
function ConnectButton({ name, connecting = false }: { name: string; connecting?: boolean }) {
  const connect = useConnectCamera()
  const busy = connecting || connect.isPending
  return (
    <>
      {connect.error && <span role="alert" className="text-xs text-bad">Not connected: {connect.error.message}</span>}
      <Button size="sm" disabled={busy} onClick={() => connect.mutate(name)}><Video />{busy ? 'Connecting' : 'Connect'}</Button>
    </>
  )
}

/** Asks for the next picture as soon as the last one is shown. */
function LivePicture({ name, title }: { name: string; title: string }) {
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

const Others = ({ others }: Pick<Answer, 'others'>) => (
  <Panel icon={ScanSearch} title="Other things plugged in" about="Found on USB, not part of the robot">
    {others.length === 0 && <p className="border-t border-line py-2 text-muted-foreground">Nothing else with a serial port is plugged in.</p>}
    {others.map((other) => (
      <div key={other.tty}>
        <Row icon={CircleHelp} label={other.name} about="It has a serial port, like an arm" value={<><Tag>{other.tty}</Tag><Tag>USB id {other.usb_id}</Tag></>} status={<Chip {...other.state} />} />
        {other.state.next_step && <NextStep check={other.state} />}
      </div>
    ))}
  </Panel>
)
