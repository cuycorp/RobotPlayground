import {
  AmbientLight, Box3, BufferGeometry, Cache, Color, ConeGeometry, CylinderGeometry, DirectionalLight, DoubleSide, Float32BufferAttribute, Group, MathUtils, Mesh, MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, Quaternion,
  Raycaster, Scene, Vector2, Vector3, WebGLRenderer,
} from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { STLLoader } from 'three/addons/loaders/STLLoader.js'
import type { Part, Role } from '@/lib/api'

Cache.enabled = true // the two arms and the pictures of the parts share most shapes

export const PRINTED: Record<Role, string> = { leader: '#2f80ed', follower: '#ff7a1a' }
export const MOTOR = '#2f353d'
// Magenta is only for the selected joint: its motor and the part it moves.
const SELECTED = '#8a0f52'
const MOVED = '#ec3d9a'
// The range of a joint: below 0 degrees, above 0 degrees, and the axes.
const NEGATIVE = '#6d28d9'
const POSITIVE = '#d6177f'
const AXES = '#2a2140'
const TILT = 0.5 // 0 looks straight at the circle of the movement; higher gives more depth
const GLIDE_MS = 700
const FASTEST = 90 // degrees per second, in the middle of a swing
const LOOK_FROM = new Vector3(1, -1.15, 0.55).normalize() // from the front left of the arm, a little above it

export interface Label { motor: string; x: number; y: number }

export interface ArmScene {
  /** 0 = together, 1 = apart */
  pull(apart: number): void
  select(motor: string): void
  /** Moves the joint of this motor between its two ends, until `stop`. */
  swing(motor: string, ends: [number, number]): void
  /** Back to the pose of the picture. */
  stop(): void
  reset(): void
  dispose(): void
}

/** One place where the arm turns. `motor` turns it; the base has none. */
interface Joint { group: Group; motor: string | undefined; rest: Quaternion; axis: Vector3; pose: number }
/** What the camera looks at, and from how far. */
interface View { center: Vector3; distance: number; direction: Vector3 }
interface Shape { mesh: Mesh<BufferGeometry, MeshStandardMaterial>; motor: string; isMotor: boolean; joint: Joint; apart: Vector3 }

/**
 * Draws one arm in `host`. It only draws when something changes, so an open tab costs nothing.
 * Throws if the browser has no WebGL, and rejects if a shape cannot be loaded.
 */
export async function drawArm(host: HTMLElement, parts: Part[], role: Role, folder: string, stopped: AbortSignal,
  on: { select: (motor: string) => void; labels: (labels: Label[]) => void }): Promise<ArmScene> {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true })
  const materials: MeshStandardMaterial[] = []
  let shapes: Shape[] = []
  let joints: Joint[] = []
  let arc: Arc | undefined
  const clear = () => {
    shapes.forEach((s) => s.mesh.geometry.dispose())
    materials.forEach((m) => m.dispose())
    arc?.dispose()
    renderer.dispose()
    renderer.forceContextLoss() // a browser allows only a few 3D drawings at a time
    renderer.domElement.remove()
  }
  try {
    ;({ shapes, joints } = await loadShapes(parts, PRINTED[role], folder, materials))
    stopped.throwIfAborted()
  } catch (error) {
    clear()
    throw error
  }

  const scene = new Scene()
  const camera = new PerspectiveCamera(32, 1, 0.01, 10)
  camera.up.set(0, 0, 1)
  const sun = new DirectionalLight('#ffffff', 2.4)
  camera.add(sun)
  sun.position.set(-0.4, 0.8, 0.6)
  scene.add(camera, new AmbientLight('#ffffff', 0.9), ...shapes.map((s) => s.mesh))
  host.prepend(renderer.domElement)
  renderer.domElement.style.display = 'block'

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enablePan = false

  let waiting = 0
  const draw = () => {
    waiting = 0
    const { clientWidth: width, clientHeight: height } = host
    renderer.render(scene, camera)
    on.labels(shapes.filter((s) => s.isMotor).map(({ mesh, motor }) => {
      const at = new Box3().setFromObject(mesh).getCenter(new Vector3()).project(camera)
      return { motor, x: ((at.x + 1) / 2) * width, y: ((1 - at.y) / 2) * height }
    }))
    arc?.label(camera, width, height)
  }
  const drawSoon = () => { waiting ||= requestAnimationFrame(draw) }
  controls.addEventListener('change', drawSoon)

  let apartNow = 0
  /** Puts every shape where its joint is now. */
  const place = () => {
    joints[0]?.group.updateMatrixWorld(true)
    shapes.forEach(({ mesh, joint, apart }) => {
      joint.group.getWorldPosition(mesh.position).addScaledVector(apart, apartNow)
      joint.group.getWorldQuaternion(mesh.quaternion)
    })
  }
  place()
  /** The corners of the box around each shape: what must stay inside the picture. */
  const corners = (of = shapes) => of.flatMap(({ mesh }) => {
    mesh.updateMatrixWorld()
    mesh.geometry.boundingBox ?? mesh.geometry.computeBoundingBox()
    const { min, max } = mesh.geometry.boundingBox!
    return [0, 1, 2, 3, 4, 5, 6, 7].map((n) => new Vector3(n & 1 ? max.x : min.x, n & 2 ? max.y : min.y, n & 4 ? max.z : min.z).applyMatrix4(mesh.matrixWorld))
  })
  /** Where to look, and from how far, so that all points fill the picture when seen from `direction`. */
  const fit = (points: Vector3[], direction: Vector3): View => {
    const right = new Vector3().crossVectors(camera.up, direction).normalize()
    const up = new Vector3().crossVectors(direction, right)
    const middle = (axis: Vector3) => { const at = points.map((p) => p.dot(axis)); return (Math.min(...at) + Math.max(...at)) / 2 }
    const center = new Vector3().addScaledVector(right, middle(right)).addScaledVector(up, middle(up)).addScaledVector(direction, middle(direction))
    const high = Math.tan(MathUtils.degToRad(camera.fov / 2)) * 0.9 // 10% of the picture stays free
    const distance = Math.max(...points.map((point) => {
      const p = point.clone().sub(center)
      return p.dot(direction) + Math.max(Math.abs(p.dot(up)) / high, Math.abs(p.dot(right)) / (high * camera.aspect))
    }))
    return { center, distance, direction }
  }
  const direction = () => camera.position.clone().sub(controls.target).normalize()

  let shown = corners() // the points that the picture has room for
  let seen = fit(shown, LOOK_FROM)
  /** The camera moves back as the arm needs more room, and keeps the direction and the zoom the user chose. */
  const follow = (next: View) => {
    const view = camera.position.clone().sub(controls.target).multiplyScalar(next.distance / seen.distance)
    controls.target.add(next.center.clone().sub(seen.center))
    camera.position.copy(controls.target).add(view)
    seen = next
    controls.update()
    drawSoon()
  }
  let gliding = 0
  let glideEnds: View | undefined
  const look = ({ center, distance, direction: from }: View) => {
    controls.target.copy(center)
    camera.position.copy(center).addScaledVector(from, distance)
    controls.update()
    drawSoon()
  }
  const endGlide = () => {
    cancelAnimationFrame(gliding)
    if (glideEnds) look(glideEnds)
    glideEnds = undefined
  }
  const nowSeen = (): View => ({ center: controls.target.clone(), distance: camera.position.distanceTo(controls.target), direction: direction() })
  /** Moves the camera to another view, so the user sees where it goes. */
  const glide = (to: View) => {
    cancelAnimationFrame(gliding)
    glideEnds = to
    const from = nowSeen()
    const begun = performance.now()
    const next = (now: number) => {
      const part = MathUtils.smoothstep(now - begun, 0, GLIDE_MS)
      if (part === 1) return endGlide()
      look({ center: from.center.clone().lerp(to.center, part), distance: MathUtils.lerp(from.distance, to.distance, part), direction: from.direction.clone().lerp(to.direction, part).normalize() })
      gliding = requestAnimationFrame(next)
    }
    gliding = requestAnimationFrame(next)
  }
  // The hand of the user wins from a camera that is still moving.
  controls.addEventListener('start', () => { cancelAnimationFrame(gliding); glideEnds = undefined })

  const showAll = () => {
    shown = corners()
    follow(fit(shown, direction()))
  }

  let frame = 0
  let swinging: Joint | undefined
  let before: View | undefined // the view the user had before the first swing
  const stop = () => {
    cancelAnimationFrame(frame)
    if (!swinging) return
    turn(swinging, swinging.pose)
    swinging = undefined
    arc?.dispose()
    arc = undefined
    place()
    shown = corners()
    if (!before) return
    seen = fit(shown, before.direction)
    glide(before)
  }
  const swing = (motor: string, [low, high]: [number, number]) => {
    stop()
    const at = joints.findIndex((j) => j.motor === motor)
    const joint = joints[at]
    const moved = shapes.find((s) => s.joint === joint && !s.isMotor)
    if (!joint || !moved) return
    swinging = joint
    before ??= nowSeen()
    // How far the moving end of the arm is from the line it turns around: a long arm gets a large circle.
    const reach = Math.max(...corners(shapes.filter((s) => joints.indexOf(s.joint) >= at)).map((p) => joint.group.worldToLocal(p).projectOnPlane(joint.axis).length()))
    const drawn = (arc = new Arc(joint, moved.mesh, low, high, reach, host))
    scene.add(drawn.group)
    // The picture has room for the whole movement. The last two joints are small, so the camera goes near them.
    const near = at < joints.length - 2 ? shapes : shapes.filter((s) => joints.indexOf(s.joint) >= at - 1)
    shown = drawn.edge()
    for (let step = 0; step <= 12; step++) {
      turn(joint, low + ((high - low) * step) / 12)
      place()
      shown.push(...corners(near))
    }
    turn(joint, joint.pose)
    place()
    seen = fit(shown, drawn.bestView())
    glide(seen)

    const middle = (low + high) / 2
    const half = (high - low) / 2
    const start = Math.asin(MathUtils.clamp((joint.pose - middle) / half, -1, 1))
    let begun: number | undefined
    const next = (now: number) => {
      begun ??= now
      const degrees = middle + half * Math.sin(start + ((now - begun) / 1000) * (FASTEST / half))
      turn(joint, degrees)
      place()
      drawn.point(degrees)
      drawSoon()
      frame = requestAnimationFrame(next)
    }
    frame = requestAnimationFrame(next)
  }
  const reset = () => {
    endGlide()
    before = undefined
    seen = fit(shown, swinging && arc ? arc.bestView() : LOOK_FROM)
    look(seen)
  }

  const resize = new ResizeObserver(() => {
    const { clientWidth: width, clientHeight: height } = host
    if (!width || !height) return
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    endGlide()
    follow(fit(shown, direction()))
  })
  camera.aspect = (host.clientWidth || 1) / (host.clientHeight || 1)
  resize.observe(host)
  reset()

  // A click selects; a drag only turns the arm.
  let pressed: Vector2 | undefined
  const down = (e: PointerEvent) => { pressed = e.button === 0 ? new Vector2(e.clientX, e.clientY) : undefined }
  const up = (e: PointerEvent) => {
    if (!pressed || pressed.distanceTo(new Vector2(e.clientX, e.clientY)) > 4) return
    const box = renderer.domElement.getBoundingClientRect()
    const ray = new Raycaster()
    ray.setFromCamera(new Vector2(((e.clientX - box.left) / box.width) * 2 - 1, 1 - ((e.clientY - box.top) / box.height) * 2), camera)
    const hit = ray.intersectObjects(shapes.map((s) => s.mesh))[0]
    const shape = shapes.find((s) => s.mesh === hit?.object)
    if (shape) on.select(shape.motor)
  }
  renderer.domElement.addEventListener('pointerdown', down)
  renderer.domElement.addEventListener('pointerup', up)

  return {
    pull(apart) {
      if (apart === apartNow) return
      endGlide()
      before = undefined
      apartNow = apart
      place()
      showAll()
    },
    select(motor) {
      shapes.forEach((s) => s.mesh.material.color.set(
        s.isMotor ? (s.motor === motor ? SELECTED : MOTOR) : (s.joint.motor === motor ? MOVED : PRINTED[role])))
      drawSoon()
    },
    swing,
    stop,
    reset,
    dispose() {
      cancelAnimationFrame(waiting)
      cancelAnimationFrame(frame)
      cancelAnimationFrame(gliding)
      resize.disconnect()
      controls.dispose()
      clear()
    },
  }
}

const turn = (joint: Joint, degrees: number) =>
  joint.group.quaternion.copy(joint.rest).multiply(new Quaternion().setFromAxisAngle(joint.axis, MathUtils.degToRad(degrees)))

const signed = (degrees: number) => `${degrees > 0 ? '+' : ''}${degrees}°`

/** The range of one joint: a slice of a circle below 0 and one above 0, the axes through the joint, and a hand at the angle of now. */
class Arc {
  readonly group = new Group()
  private readonly made: Mesh<BufferGeometry, MeshBasicMaterial>[] = []
  private readonly labels: { element: HTMLElement; at: Vector3 }[] = []
  private readonly hand: Mesh
  private readonly now: { element: HTMLElement; at: Vector3 }
  private readonly axis: Vector3
  private readonly zero: Vector3 // where the part points at 0 degrees, as long as the radius
  private readonly radius: number

  constructor(joint: Joint, moved: Mesh, low: number, high: number, reach: number, private readonly host: HTMLElement) {
    this.axis = joint.axis
    joint.group.getWorldPosition(this.group.position)
    joint.group.parent?.getWorldQuaternion(this.group.quaternion)
    this.group.quaternion.multiply(joint.rest)
    this.group.updateMatrixWorld()
    moved.geometry.computeBoundingBox()
    const box = moved.geometry.boundingBox!
    this.zero = box.getCenter(new Vector3()).projectOnPlane(joint.axis)
    if (this.zero.length() < 1e-4) this.zero.set(joint.axis.y, joint.axis.z, joint.axis.x)
    this.radius = MathUtils.clamp(reach * 0.5, 0.09, 0.2)
    this.zero.setLength(this.radius)

    if (low < 0) this.add(slice(this.zero, joint.axis, low, Math.min(high, 0)), NEGATIVE, 0.4, 1)
    if (high > 0) this.add(slice(this.zero, joint.axis, Math.max(low, 0), high), POSITIVE, 0.4, 1)
    for (const degrees of [0, 90, 180, -90]) {
      this.bar(this.at(degrees, 0), this.at(degrees, 1.45), degrees === 0 ? 0.0014 : 0.0007)
      this.write(degrees === 180 ? '180°' : signed(degrees), this.at(degrees, 1.6), 'text-xs font-semibold text-[#2a2140]')
    }
    // The line the joint turns around. Seen from its arrow, positive is against the clock.
    const tip = joint.axis.clone().setLength(this.radius * 1.1)
    this.bar(tip.clone().negate(), tip, 0.0007)
    const arrow = this.add(new ConeGeometry(0.004, 0.012, 16), AXES, 1, 2)
    arrow.position.copy(tip)
    arrow.quaternion.setFromUnitVectors(new Vector3(0, 1, 0), joint.axis.clone().normalize())

    for (const [degrees, colour] of [[low, low < 0 ? NEGATIVE : POSITIVE], [high, high < 0 ? NEGATIVE : POSITIVE]] as const) {
      this.write(signed(degrees), this.at(degrees, 1.2), 'rounded px-1.5 text-base font-bold text-white').style.background = colour
    }
    this.hand = this.add(slice(this.zero, joint.axis, -1.5, 1.5), AXES, 1, 3)
    this.write('', new Vector3(), 'rounded bg-white/90 px-1.5 text-sm font-bold tabular-nums text-[#2a2140]')
    this.now = this.labels.at(-1)!
    this.point(joint.pose)
  }

  point(degrees: number) {
    this.hand.quaternion.setFromAxisAngle(this.axis, MathUtils.degToRad(degrees))
    this.now.at.copy(this.at(degrees, 0.65))
    this.now.element.textContent = `${Math.round(degrees) || 0}°`
  }

  /** From the end of the turning line, so the circle looks round, and a little to the front and up for depth. */
  bestView(): Vector3 {
    const line = this.axis.clone().normalize().applyQuaternion(this.group.quaternion)
    if (line.z < -0.3 || (Math.abs(line.z) <= 0.3 && line.dot(LOOK_FROM) < 0)) line.negate() // never from below or behind
    const side = (Math.abs(line.z) > 0.7 ? new Vector3(0.25, -1, 0) : new Vector3(0, 0, 1).addScaledVector(LOOK_FROM, 0.6)).projectOnPlane(line).normalize()
    return line.addScaledVector(side, TILT).normalize()
  }

  /** Points around the labels, which must stay inside the picture. */
  edge(): Vector3[] {
    return [0, 45, 90, 135, 180, 225, 270, 315].map((degrees) => this.group.localToWorld(this.at(degrees, 1.7)))
  }

  label(camera: PerspectiveCamera, width: number, height: number) {
    for (const { element, at } of this.labels) {
      const { x, y } = this.group.localToWorld(at.clone()).project(camera)
      element.style.transform = `translate(${((x + 1) / 2) * width}px, ${((1 - y) / 2) * height}px) translate(-50%, -50%)`
    }
  }

  dispose() {
    this.group.removeFromParent()
    this.made.forEach(({ geometry, material }) => { geometry.dispose(); material.dispose() })
    this.labels.forEach(({ element }) => element.remove())
  }

  /** A place in the circle. `far` 1 is on its edge. */
  private at(degrees: number, far: number) {
    return this.zero.clone().multiplyScalar(far).applyAxisAngle(this.axis, MathUtils.degToRad(degrees))
  }

  /** Drawn over the arm, because the joint itself is inside the plastic. */
  private add(geometry: BufferGeometry, color: string, opacity: number, order: number) {
    const mesh = new Mesh(geometry, new MeshBasicMaterial({ color, transparent: true, opacity, side: DoubleSide, depthTest: false }))
    mesh.renderOrder = order
    this.made.push(mesh)
    this.group.add(mesh)
    return mesh
  }

  private bar(from: Vector3, to: Vector3, thick: number) {
    const along = to.clone().sub(from)
    const mesh = this.add(new CylinderGeometry(thick, thick, along.length(), 8), AXES, 0.9, 2)
    mesh.position.copy(from).addScaledVector(along, 0.5)
    mesh.quaternion.setFromUnitVectors(new Vector3(0, 1, 0), along.normalize())
  }

  private write(text: string, at: Vector3, look: string) {
    const element = document.createElement('span')
    element.className = `pointer-events-none absolute top-0 left-0 whitespace-nowrap ${look}`
    element.ariaHidden = 'true' // the range is also written below the picture
    element.textContent = text
    this.host.append(element)
    this.labels.push({ element, at })
    return element
  }
}

function slice(zero: Vector3, axis: Vector3, low: number, high: number) {
  const steps = Math.ceil((high - low) / 4)
  const edge = (step: number) => zero.clone().applyAxisAngle(axis, MathUtils.degToRad(low + ((high - low) * step) / steps)).toArray()
  const corners = Array.from({ length: steps }, (_, step) => [0, 0, 0, ...edge(step), ...edge(step + 1)]).flat()
  return new BufferGeometry().setAttribute('position', new Float32BufferAttribute(corners, 3))
}

/** Every shape with the joint that carries it. The motor of a part turns the next part in the list. */
async function loadShapes(parts: Part[], colour: string, folder: string, materials: MeshStandardMaterial[]): Promise<{ shapes: Shape[]; joints: Joint[] }> {
  const loader = new STLLoader()
  const material = (paint: string) => {
    const made = new MeshStandardMaterial({ color: new Color(paint), roughness: 0.65 })
    materials.push(made)
    return made
  }
  let parent = new Group()
  let motor: string | undefined
  const joints: Joint[] = []
  const wanted = parts.flatMap((part) => {
    const [w, x, y, z] = part.turn
    const joint: Joint = { group: new Group(), motor, rest: new Quaternion(x, y, z, w).normalize(), axis: new Vector3(...part.axis), pose: part.pose }
    joint.group.position.set(...part.at)
    turn(joint, joint.pose)
    parent.add(joint.group)
    parent = joint.group
    joints.push(joint)
    motor = part.motor ?? motor
    const apart = new Vector3(...part.apart)
    // A click on a part selects the motor inside it; the last part has none and belongs to the motor that moves it.
    const printed = { file: part.shape, joint, motor: motor ?? '', isMotor: false, apart }
    return part.motor_shape ? [printed, { ...printed, file: part.motor_shape, isMotor: true, apart: apart.clone().add(new Vector3(...part.motor_apart)) }] : [printed]
  })
  const shapes = await Promise.all(wanted.map(async ({ file, ...shape }) => ({
    ...shape, mesh: new Mesh(await loader.loadAsync(`${folder}/${file}.stl`), material(shape.isMotor ? MOTOR : colour)),
  })))
  return { shapes, joints }
}
