import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from '@/App'
import type { Arm, ArmSpecs, Camera, Check, Colour, Role, SessionNow } from '@/lib/api'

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

/** Two joints are enough: one that was measured, and one that never is. */
const specsOf = (role: Role, degrees: number): ArmSpecs => ({
  role, type: 'so100', calibration: check('Calibration', 'green', 'Found'),
  limits: [
    { number: 1, motor: 'shoulder_pan', name: 'Base turn', moves: 'Turns the whole arm', model: 220, ends: [-110, 110], measured: degrees, check: check('Base turn', 'green', 'Measured') },
    { number: 5, motor: 'wrist_roll', name: 'Wrist turn', moves: 'Turns the gripper', model: 320, ends: [-160, 160], measured: null, check: check('Wrist turn', 'grey', 'Not measured') },
  ],
  spec: {
    name: 'SO-100', facts: [{ name: 'Motor', value: 'Feetech STS3215', about: 'A servo', source: 'maker' }], sensors: [{ name: 'Smallest step', value: '0.09°', about: '4096 steps', source: 'maker' }],
    parts: [{ name: 'Base', shape: 'Base', motor: 'shoulder_pan', motor_shape: 'Base_Motor', at: [0, 0, 0], turn: [1, 0, 0, 0], axis: [0, 0, 1], pose: 0, apart: [0, 0, 0], motor_apart: [0.1, 0, 0] }],
    extras: [{ name: 'Adapter board', icon: 'board', count: 1, size: [42, 33], about: 'Joins the cables', source: 'maker' }, { name: 'Table clamp', icon: 'clamp', count: 2, size: null, about: 'Holds the base', source: 'maker' }],
    sources: { maker: 'the specification of the maker' },
  },
})

let arms: Arm[]
let cameras: Camera[]
let answers: boolean
let session: SessionNow
let specs: ArmSpecs[]
let wishes: unknown[]
const posted: string[] = []

beforeEach(() => {
  arms = [arm('leader'), arm('follower')]
  cameras = [camera('exterior', LIVE), NO_WRIST]
  answers = true
  wishes = []
  session = {
    task: 'Put the cube in the box', dataset: 'cuycorp/so100_cube_in_box', starting: false, running: null, result: null, saved: [], episodes: [], problem: null,
    disk: check('Disk', 'green', 'Enough'), defaults: { episode_seconds: 30, ready_seconds: 10 },
  }
  specs = [specsOf('leader', 182), specsOf('follower', 258)]
  posted.length = 0
  vi.stubGlobal('fetch', async (address: string, init?: RequestInit) => {
    if (!answers) throw new TypeError('Failed to fetch')
    if (init?.method === 'POST') posted.push(address)
    if (init?.body) wishes.push(JSON.parse(String(init.body)))
    const body = address === '/api/devices' ? { robot: 'so100-fc', arms, cameras, others: [] }
      : address === '/api/session' && !init?.method ? session
      : address === '/api/specs' ? { arms: specs }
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

// The Session screen

const RECORDING: SessionNow['running'] = {
  id: 'a', kind: 'record', phase: 'recording', seconds: 17.2, limit: 30, episode: 3, episodes: 5, done: 2, task: 'Put the cube in the box', command: 'make record EPISODES=5 SECONDS=30 READY=10',
  joints: [
    { motor: 'elbow_flex', number: 3, name: 'Elbow', leader: 61, follower: 60, check: { ...check('Elbow', 'green', 'Follows'), value: '1%' } },
    { motor: 'gripper', number: 6, name: 'Gripper', leader: 48, follower: 40, check: { ...check('Gripper', 'red', 'Lagging'), value: '8%' } },
  ],
}
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const startButton = () => screen.getByRole<HTMLButtonElement>('button', { name: 'Start' })

test('recording starts with the numbers on the screen and shows the command', async () => {
  open('/session')
  await board('Ready?')
  fireEvent.change(screen.getByLabelText('Demonstrations to add'), { target: { value: '3' } })
  screen.getByText('make record EPISODES=3 SECONDS=30 READY=10')
  await vi.waitFor(() => expect(startButton().disabled).toBe(false))
  press('Start')
  await vi.waitFor(() => expect(wishes).toEqual([{ kind: 'record', episodes: 3, seconds: 30, ready: 10 }]))
})

test('nothing can start while something is not ready', async () => {
  cameras = [camera('exterior', { ...check('Speed', 'yellow', 'Not steady', 'Put the phone and the laptop closer together'), value: '640 x 480' }), NO_WRIST]
  open('/session')
  const panel = await board('Ready?')
  await within(panel).findByText('Put the phone and the laptop closer together')
  expectChip(panel, 'yellow', 'Not steady')
  expect(startButton().disabled).toBe(true)
  press('Teleoperate move only') // moving needs no camera
  expect(startButton().disabled).toBe(false)
})

test('a recording shows the time, the joints and its buttons', async () => {
  session = { ...session, running: RECORDING, episodes: null }
  open('/session')
  const now = await board('Recording session')
  expectChip(now, 'green', 'Recording')
  within(now).getByText('17 of 30 s')
  screen.getByText('make record EPISODES=5 SECONDS=30 READY=10')
  within(now).getByText('(3 of 5 in this session)')
  const joints = await board('Does the follower copy the leader?')
  expectChip(joints, 'green', 'Follows')
  expectChip(joints, 'red', 'Lagging')
  within(joints).getByRole('img', { name: 'Follower at 40%, leader at 48%' })
  await screen.findByRole('img', LIVE_PICTURE)
  press('Finish episode')
  await vi.waitFor(() => expect(posted).toEqual(['/api/session/finish']))
})

test('a replay needs a recording and a clear table', async () => {
  open('/session')
  await board('Ready?')
  press('Replay repeat an episode')
  expect(startButton().disabled).toBe(true)
  cleanup()
  session = { ...session, episodes: [12.3, 14.1] }
  open('/session')
  await board('Ready?')
  press('Replay repeat an episode')
  screen.getByText('14.1 s')
  expect(startButton().disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'))
  await vi.waitFor(() => expect(startButton().disabled).toBe(false))
  press('Start')
  await vi.waitFor(() => expect(wishes).toEqual([{ kind: 'replay', episode: 2 }]))
})

test('the last session says how it ended', async () => {
  session = { ...session, result: check('Recording', 'red', 'Connection lost', 'switch off its power'), saved: [{ number: 1, check: check('Episode 1', 'yellow', 'Look at it') }] }
  open('/session')
  const result = await board('How the last session ended')
  expectChip(result, 'red', 'Connection lost')
  within(result).getByText('switch off its power')
  expectChip(await board('Saved in this session'), 'yellow', 'Look at it')
})

// The Arm specs screen

test('the arm specs show the limits of the chosen arm', async () => {
  open('/specs')
  const limits = await board('How far each joint can turn')
  within(limits).getByText('182°')
  expectChip(limits, 'green', 'Measured')
  expectChip(limits, 'grey', 'Not measured')
  press('Follower')
  within(limits).getByText('258°')
  expect(within(limits).queryByText('182°')).toBeNull()
})

test('a click on a joint shows its motor, also after switching the arm', async () => {
  open('/specs')
  const limits = await board('How far each joint can turn')
  fireEvent.click(within(limits).getByRole('button', { name: /Wrist turn/ }))
  const chosen = await board('Selected: servomotor 5, wrist turn')
  within(chosen).getByText('Feetech STS3215')
  within(chosen).getByText('evidence of Wrist turn')
  press('Follower')
  await board('Selected: servomotor 5, wrist turn')
})

test('an arm without a calibration shows the next step', async () => {
  specs = [{ ...specsOf('leader', 0), calibration: check('Calibration', 'yellow', 'Calibrate now', 'make calibrate ROLE=leader') }, specsOf('follower', 258)]
  open('/specs')
  within(await board('How far each joint can turn')).getByText('make calibrate ROLE=leader')
})

test('without 3D drawing the screen says so and the limits still work', async () => {
  open('/specs') // this test browser has no WebGL
  await within(await board('SO-100 leader, 3D view')).findByText(/chrome:\/\/gpu/, {}, { timeout: 5000 })
  within(await board('How far each joint can turn')).getByText('182°')
})

test('a chosen joint moves until Stop, and pulling the parts apart also stops it', async () => {
  open('/specs')
  const view = await board('SO-100 leader, 3D view')
  within(view).getByRole('button', { name: 'Move this joint' }) // nothing moves before a click
  fireEvent.click(within(await board('How far each joint can turn')).getByRole('button', { name: /Wrist turn/ }))
  within(view).getByRole('button', { name: 'Stop' })
  within(view).getByText('Range of motion: [-160°, 160°]')
  fireEvent.change(within(view).getByLabelText('Pull the parts apart'), { target: { value: '0.5' } })
  within(view).getByRole('button', { name: 'Move this joint' })
})

test('all parts of the chosen arm are listed, also without 3D drawing', async () => {
  open('/specs')
  const parts = await board('All parts of the leader, seen from above')
  within(parts).getByText('Servomotor')
  within(parts).getByText('Holds servomotor 1, base turn')
  within(parts).getByText('Joins the cables. 42 x 33 mm')
  within(parts).getByText('2 x Table clamp')
  press('Follower')
  await board('All parts of the follower, seen from above')
})
