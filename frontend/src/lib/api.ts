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

export const useHistory = () => useQuery({ queryKey: ['history'], queryFn: () => ask<Entry[]>('/api/history'), refetchInterval: 2000 })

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
