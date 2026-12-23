import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from '@/App'
import type { Arm, Camera, Check, Colour, Role } from '@/lib/api'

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
    last: { id: 1, at: '2026-12-22T15:10:00+00:00', part: role, title: role, links, result: problem ?? check('Arm', 'green', 'Passed'), command: `make doctor ARM=${role}`, text: `terminal text of the ${role}` },
  }
}

const camera = (name: string, state: Check, device: string | null = '/dev/video20'): Camera =>
  ({ name, title: `${name === 'wrist' ? 'Wrist' : 'Exterior'} camera`, source: device && 'phone', device, command: `make doctor CAMERA=${name}`, state, has_picture: state.value !== '', can_connect: !!device && state.value === '' })
const LIVE = { ...check('Camera', 'green', 'Live'), value: '640 x 480 · 30 per second' }
const NO_WRIST = camera('wrist', check('Camera', 'grey', 'Not installed'), null)

let arms: Arm[]
let cameras: Camera[]
let answers: boolean
const posted: string[] = []

beforeEach(() => {
  arms = [arm('leader'), arm('follower')]
  cameras = [camera('exterior', LIVE), NO_WRIST]
  answers = true
  posted.length = 0
  vi.stubGlobal('fetch', async (address: string, init?: RequestInit) => {
    if (!answers) throw new TypeError('Failed to fetch')
    if (init?.method === 'POST') posted.push(address)
    const body = address === '/api/devices' ? { robot: 'so100-fc', arms, cameras, others: [] }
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

const LIVE_PICTURE = { name: 'Live picture of the exterior camera' }

test('the live picture is shown, and the empty wrist place is no problem', async () => {
  open('/devices')
  const panel = await board('Cameras')
  expectChip(panel, 'green', 'Live')
  expectChip(panel, 'grey', 'Not installed')
  expect(within(panel).getByText('640 x 480 · 30 per second')).toBeTruthy()
  const picture = within(panel).getByRole('img', LIVE_PICTURE)
  const first = picture.getAttribute('src')
  expect(first).toContain('/api/cameras/exterior/picture')
  fireEvent.load(picture)
  await vi.waitFor(() => expect(picture.getAttribute('src')).not.toBe(first))
})

test('an unplugged phone turns red by itself, without an old picture', async () => {
  open('/devices')
  const panel = await board('Cameras')
  within(panel).getByRole('img', LIVE_PICTURE)
  cameras = [camera('exterior', check('Phone', 'red', 'Not connected', 'Plug in the USB cable of the phone')), NO_WRIST]
  await within(panel).findByText('Plug in the USB cable of the phone', {}, { timeout: 2000 })
  expectChip(panel, 'red', 'Not connected')
  expect(within(panel).queryByRole('img', LIVE_PICTURE)).toBeNull()
})

test('a black picture stays visible beside its next step', async () => {
  cameras = [camera('exterior', { ...check('Picture', 'yellow', 'Black picture', 'Open DroidCam'), value: '640 x 480' })]
  open('/devices')
  const panel = await board('Cameras')
  expectChip(panel, 'yellow', 'Black picture')
  within(panel).getByRole('img', LIVE_PICTURE)
  within(panel).getByText('Open DroidCam')
})

test('the start screen names a camera problem after the arms and before a missing key', async () => {
  cameras = [camera('exterior', check('Phone', 'red', 'Not connected', 'Plug in the USB cable of the phone')), NO_WRIST]
  open('/')
  expect((await board('Your next step')).textContent).toContain('Exterior camera: not connected')
  expect((await board('Ready today')).textContent).toContain('Wrist camera')
})

test('Connect asks for the camera, and is only there without a picture', async () => {
  open('/devices')
  const panel = await board('Cameras')
  expect(within(panel).queryByRole('button')).toBeNull()
  cameras = [camera('exterior', check('Picture', 'red', 'No picture', 'Open DroidCam on the phone')), NO_WRIST]
  fireEvent.click(await within(panel).findByRole('button', { name: 'Connect' }, { timeout: 2000 }))
  await vi.waitFor(() => expect(posted).toEqual(['/api/cameras/exterior/connect']))
  cameras = [camera('exterior', check('Picture', 'grey', 'Connecting')), NO_WRIST]
  expect((await within(panel).findByRole('button', { name: 'Connecting' }, { timeout: 2000 })).hasAttribute('disabled')).toBe(true)
})
