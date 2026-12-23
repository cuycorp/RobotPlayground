import { Bot, Camera, CircleHelp, Cpu, Fingerprint, Hand, Plug, Ruler, ScanSearch, Settings, Smartphone, Stethoscope, Zap } from 'lucide-react'
import { CheckButton, Chip, Loading, NextStep, Panel, ProblemBox, Row, Tag } from '@/components/parts'
import { Button } from '@/components/ui/button'
import { ARM_NAME, useCheckArm, useDevices, type Arm, type Devices as Answer } from '@/lib/api'
import { when } from '@/lib/format'

export function Devices() {
  const { data, error } = useDevices()
  if (error) return <ProblemBox error={error} />
  if (!data) return <Loading />
  return (
    <div className="grid items-start gap-3 lg:grid-cols-2">
      {data.arms.map((arm) => <ArmBoard key={arm.role} arm={arm} />)}
      <Cameras />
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

const Cameras = () => (
  <Panel icon={Camera} title="Cameras" about="What the policy will see">
    <Row icon={Smartphone} label="Exterior camera" about="Your phone, sees the whole table" value="" status={<Chip colour="grey" word="Comes in slice 5" />} />
    <Row icon={Camera} label="Wrist camera" about="Optional. Its place is kept free" value="" status={<Chip colour="grey" word="Not installed" />} />
  </Panel>
)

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
