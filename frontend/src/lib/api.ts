import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

export type Colour = 'green' | 'red' | 'yellow' | 'grey'
export type Role = 'leader' | 'follower'

export interface Check {
  name: string
  colour: Colour
  word: string
  evidence: string
  next_step: string
  value: string
}

export interface Entry {
  id: number
  at: string
  part: string // an arm, or the name of a camera
  title: string
  links: Check[]
  result: Check
  command: string
  text: string
}

export interface Arm {
  role: Role
  usb_serial: string | null
  adapter: { usb_id: string; serial: string; port: string | null; tty: string; driver: string } | null
  board: Check
  state: Check
  checking: boolean
  last: Entry | null
  layers: { port: Check; motors: Check; calibration: Check }
}

export interface Camera {
  name: string
  title: string
  source: string | null
  device: string | null // null: an empty place, ready for a camera
  command: string
  state: Check
  has_picture: boolean
  can_connect: boolean
}

export interface Devices {
  robot: string
  arms: Arm[]
  cameras: Camera[]
  others: { name: string; tty: string; usb_id: string; state: Check }[]
}

export interface Status {
  robot: string
  task: string
  checks: Check[]
  balance: { usd: number; typed_on: string } | null
  costs: {
    steps: { name: string; low: number; high: number }[]
    low: number
    high: number
    gpu: string
    provider: string
    usd_per_hour: number
    tax_percent: number
  } | null
}

export interface Joint {
  motor: string
  number: number
  name: string
  leader: number // percent of the follower's range
  follower: number
  check: Check
}

export type Kind = 'teleop' | 'record' | 'replay'
export type Phase = 'checking' | 'ready' | 'recording' | 'saving' | 'clearing' | 'moving' | 'replaying'
export type SessionButton = 'start' | 'finish' | 'redo' | 'stop'

export interface Running {
  id: string
  kind: Kind
  phase: Phase
  seconds: number
  limit: number | null
  joints: Joint[]
  command: string
  episode?: number | null
  episodes?: number
  done?: number
  task?: string
}

export interface SessionNow {
  task: string
  dataset: string
  starting: boolean
  running: Running | null
  result: Check | null
  saved: { number: number; check: Check }[] // in the running session, or in the last one
  episodes: number[] | null // seconds of each one on disk; null while they are recorded
  problem: Check | null
  disk: Check
  defaults: { episode_seconds: number; ready_seconds: number }
}

export interface Wish {
  kind: Kind
  seconds?: number
  ready?: number
  episodes?: number
  episode?: number
}

/** One line of the spec file. `source` is a key of the list of sources. */
export interface Fact { name: string; value: string; about: string; source: string }

/** One printed part, and the motor that sits in it. Lengths in metres; `src/rp/arms/so100.yaml` explains each value. */
export interface Part {
  name: string
  shape: string
  motor: string | null
  motor_shape: string | null
  at: [number, number, number]
  turn: [number, number, number, number]
  axis: [number, number, number]
  pose: number
  apart: [number, number, number]
  motor_apart: [number, number, number]
}

/** Something an arm needs that has no 3D shape. `size` in millimetres. */
export interface Extra { name: string; icon: 'board' | 'power' | 'cable' | 'clamp'; count: number; size: [number, number] | null; about: string; source: string }

export interface JointLimit {
  number: number
  motor: string
  name: string
  moves: string
  model: number // degrees from one end to the other, like `measured`
  ends: [number, number] // the two ends in the 3D model, in degrees
  measured: number | null
  check: Check
}

export interface ArmSpecs {
  role: Role
  type: string
  spec: { name: string; facts: Fact[]; sensors: Fact[]; parts: Part[]; extras: Extra[]; sources: Record<string, string> }
  calibration: Check
  limits: JointLimit[]
}

export const ARM_NAME: Record<Role, string> = { leader: 'Leader arm', follower: 'Follower arm' }

/** A short name for a line in the history. */
export const partName = (entry: Entry) => ARM_NAME[entry.part as Role] ?? entry.title

export class Problem extends Error {
  constructor(title: string, readonly detail: string) {
    super(title)
  }
}

async function ask<T>(address: string, init?: RequestInit): Promise<T> {
  let answer: Response
  try {
    answer = await fetch(address, { signal: AbortSignal.timeout(20_000), ...init })
  } catch {
    throw new Problem('The app does not answer', 'What you saw before may be old, so it is hidden. In the terminal: make app')
  }
  const body = await answer.json().catch(() => null)
  if (!answer.ok) throw new Problem(body?.problem ?? `The app answered with error ${answer.status}`, body?.detail ?? 'The terminal of make app shows the reason')
  return body
}

/** The arms, looked at every second. An unplugged cable must show within 2 seconds. */
export const useDevices = () =>
  useQuery({ queryKey: ['devices'], queryFn: () => ask<Devices>('/api/devices', { signal: AbortSignal.timeout(3000) }), refetchInterval: 1000 })

/** Asks Hugging Face over the internet, so not every second. */
export const useStatus = () => useQuery({ queryKey: ['status'], queryFn: () => ask<Status>('/api/status'), refetchInterval: 60_000 })

/** Only files, so it is read when the screen opens and when you come back to it, for example after a calibration. */
export const useSpecs = () => useQuery({ queryKey: ['specs'], queryFn: () => ask<{ arms: ArmSpecs[] }>('/api/specs') })

export const useHistory = () => useQuery({ queryKey: ['history'], queryFn: () => ask<Entry[]>('/api/history'), refetchInterval: 2000 })

export const useSession = () =>
  useQuery({ queryKey: ['session'], queryFn: () => ask<SessionNow>('/api/session', { signal: AbortSignal.timeout(3000) }), refetchInterval: (query) => (query.state.data?.running ? 250 : 1000) })

export function useStartSession() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (wish: Wish) => ask<null>('/api/session', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(wish) }),
    onSettled: () => client.invalidateQueries({ queryKey: ['session'] }),
  })
}

export function usePressButton() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (button: SessionButton) => ask<null>(`/api/session/${button}`, { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: ['session'] }),
  })
}

export function useConnectCamera() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (name: string) => ask<null>(`/api/cameras/${name}/connect`, { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: ['devices'] }),
  })
}

export function useCheckArm() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (role: Role) => ask<null>(`/api/check/${role}`, { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: ['devices'] }),
  })
}
