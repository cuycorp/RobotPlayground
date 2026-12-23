import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from '@/App'
import type { Arm, Check, Colour, Role } from '@/lib/api'

const check = (name: string, colour: Colour, word: string, next_step = ''): Check => ({ name, colour, word, next_step, evidence: `evidence of ${name}`, value: '' })
const CHAIN = ['Cable and USB', 'Driver', 'Permission', 'Identity', 'Port free', 'Motors and power', 'Calibration']

const unknown = (name: string) => check(name, 'grey', 'Not checked yet')
const LAYERS_UNKNOWN = { port: unknown('Port free'), motors: unknown('Motors and power'), calibration: unknown('Calibration') }

function arm(role: Role, problem?: Check): Arm {
  const at = problem ? CHAIN.indexOf(problem.name) : CHAIN.length
  const links = CHAIN.map((name, i) => (i === at ? problem! : i < at ? check(name, 'green', 'Passed') : check(name, 'grey', 'Waiting')))
  const board = at === 0 ? problem! : check('Board', 'green', 'Found')
  return {
    role, board, usb_serial: `serial-${role}`, checking: false, state: problem ?? check('Arm', 'green', 'Ready'),
    adapter: at === 0 ? null : { usb_id: '1a86:55d3', serial: `serial-${role}`, port: '/dev/serial/by-id/x', tty: `/dev/tty-${role}`, driver: 'cdc_acm' },
    layers: at === 0 ? LAYERS_UNKNOWN : { port: links[4]!, motors: links[5]!, calibration: links[6]! },
    last: { id: 1, at: '2026-12-22T15:10:00+00:00', role, links, result: problem ?? check('Arm', 'green', 'Passed'), command: `make doctor ARM=${role}`, text: `terminal text of the ${role}` },
  }
}

let arms: Arm[]
let answers: boolean
const posted: string[] = []

beforeEach(() => {
  arms = [arm('leader'), arm('follower')]
  answers = true
  posted.length = 0
  vi.stubGlobal('fetch', async (address: string, init?: RequestInit) => {
    if (!answers) throw new TypeError('Failed to fetch')
    if (init?.method === 'POST') posted.push(address)
    const body = address === '/api/devices' ? { robot: 'so100-fc', arms, others: [] }
      : address === '/api/history' ? arms.map((a) => a.last)
      : address === '/api/status' ? { robot: 'so100-fc', task: 'Put the cube in the box', checks: [check('Hugging Face', 'yellow', 'Add token', 'Put HF_TOKEN in .env')], balance: null, costs: null }
      : null
    return Response.json(body)
  })
})
afterEach(cleanup)

function open(address: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[address]}><App /></MemoryRouter></QueryClientProvider>)
}
const board = (name: string) => screen.findByRole('region', { name })
const NOT_FOUND = check('Cable and USB', 'red', 'Not found', 'Try another cable, then another port')
const NO_POWER = check('Motors and power', 'yellow', 'Switch on power', 'Switch on the power supply of this arm')

/** A status is only correct with its colour, its icon and its word. */
function expectChip(place: HTMLElement, colour: Colour, word: string) {
  const chip = within(place).getAllByText(word).find((e) => e.dataset.colour)
  expect(chip?.dataset.colour).toBe(colour)
  expect(chip?.querySelector('svg')).toBeTruthy()
}

test('two ready arms are green', async () => {
  open('/devices')
  expectChip(await board('Leader arm'), 'green', 'Ready')
  expectChip(await board('Follower arm'), 'green', 'Ready')
  expectChip(screen.getByRole('banner'), 'green', '2 of 2 ready')
})

test('an unplugged arm is red, says what to do, and claims nothing about its motors', async () => {
  arms = [arm('leader'), arm('follower', NOT_FOUND)]
  open('/devices')
  const follower = await board('Follower arm')
  expectChip(follower, 'red', 'Not found')
  expect(within(follower).getByText('Try another cable, then another port')).toBeTruthy()
  expect(within(follower).getAllByText('Not checked yet')).toHaveLength(3)
  expectChip(screen.getByRole('banner'), 'red', '1 of 2 ready')
})

test('a board turns red by itself after the cable is pulled', async () => {
  open('/devices')
  expectChip(await board('Follower arm'), 'green', 'Ready')
  arms = [arm('leader'), arm('follower', NOT_FOUND)]
  expect((await screen.findAllByText('Not found', {}, { timeout: 2000 })).length).toBeGreaterThan(0)
})

test('Check again asks for a new check of that arm', async () => {
  arms = [arm('leader'), arm('follower', NO_POWER)]
  open('/devices')
  const follower = await board('Follower arm')
  expectChip(follower, 'yellow', 'Switch on power')
  fireEvent.click(within(follower).getByRole('button', { name: 'Check again' }))
  await vi.waitFor(() => expect(posted).toEqual(['/api/check/follower']))
})

test('old green results disappear when the app stops', async () => {
  open('/devices')
  await board('Leader arm')
  answers = false
  expect((await screen.findByRole('alert', {}, { timeout: 2500 })).textContent).toContain('make app')
  expect(screen.queryByText('Ready')).toBeNull()
  expect(screen.queryByText('2 of 2 ready')).toBeNull()
})

test('the doctor log opens at the arm and the check with the problem', async () => {
  arms = [arm('leader'), arm('follower', NO_POWER)]
  open('/doctor')
  const shown = await board('Check 6: Motors and power')
  expectChip(shown, 'yellow', 'Switch on power')
  expect(within(await board('Evidence')).getByText(/terminal text of the follower/)).toBeTruthy()
  expect(within(await board('Connection chain')).getAllByText('Passed')).toHaveLength(5)
})

test('the start screen puts an arm problem before a missing key', async () => {
  arms = [arm('leader'), arm('follower', NO_POWER)]
  open('/')
  expect((await board('Your next step')).textContent).toContain('Follower arm: switch on power')
  cleanup()
  arms = [arm('leader'), arm('follower')]
  open('/')
  expect((await board('Your next step')).textContent).toContain('Hugging Face: add token')
})

test('the doctor log stays at the same arm while it is checked again', async () => {
  arms = [arm('leader'), arm('follower', NO_POWER)]
  open('/doctor')
  await board('Check 6: Motors and power')
  arms = [arm('leader'), { ...arm('follower'), checking: true, state: check('Arm', 'grey', 'Checking') }]
  await screen.findByText('Checking', { selector: '[data-colour]' }, { timeout: 2000 })
  expect(screen.getByRole('button', { name: /Follower arm/ }).getAttribute('aria-pressed')).toBe('true')
})
