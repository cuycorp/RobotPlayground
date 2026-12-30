import {
  AmbientLight, Box3, Color, DirectionalLight, Group, MathUtils, Mesh, MeshStandardMaterial, PerspectiveCamera, Quaternion, Raycaster, Scene, Sphere, Vector2, Vector3, WebGLRenderer,
  type BufferGeometry,
} from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { STLLoader } from 'three/addons/loaders/STLLoader.js'
import type { Part } from '@/lib/api'

const PRINTED = '#f4f5f7'
const MOTOR = '#6ea8e6'
const SELECTED = '#0f4c96'
const LOOK_FROM = new Vector3(1, -1.15, 0.55).normalize() // from the front left of the arm, a little above it

export interface Label { motor: string; x: number; y: number }

export interface ArmScene {
  /** 0 = together, 1 = apart */
  pull(apart: number): void
  select(motor: string): void
  reset(): void
  dispose(): void
}

interface Shape { mesh: Mesh<BufferGeometry, MeshStandardMaterial>; motor: string; isMotor: boolean; home: Vector3; apart: Vector3 }

/**
 * Draws one arm in `host`. It only draws when something changes, so an open tab costs nothing.
 * Throws if the browser has no WebGL, and rejects if a shape cannot be loaded.
 */
export async function drawArm(host: HTMLElement, parts: Part[], folder: string, stopped: AbortSignal,
  on: { select: (motor: string) => void; labels: (labels: Label[]) => void }): Promise<ArmScene> {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true })
  const materials: MeshStandardMaterial[] = []
  let shapes: Shape[] = []
  const clear = () => {
    shapes.forEach((s) => s.mesh.geometry.dispose())
    materials.forEach((m) => m.dispose())
    renderer.dispose()
    renderer.forceContextLoss() // a browser allows only a few 3D drawings at a time
    renderer.domElement.remove()
  }
  try {
    shapes = await loadShapes(parts, folder, materials)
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
  }
  const drawSoon = () => { waiting ||= requestAnimationFrame(draw) }
  controls.addEventListener('change', drawSoon)

  const place = (apart: number) => shapes.forEach((s) => s.mesh.position.copy(s.home).addScaledVector(s.apart, apart))
  const around = () => {
    const box = new Box3()
    shapes.forEach((s) => box.expandByObject(s.mesh))
    return box.getBoundingSphere(new Sphere())
  }
  let seen = around()

  /** Below 1 if the drawing is not much wider than it is high: the camera must then stand further back. */
  const narrow = () => Math.min(1, camera.aspect * 0.88)

  const reset = () => {
    const distance = seen.radius / Math.sin(MathUtils.degToRad(camera.fov / 2)) / narrow()
    controls.target.copy(seen.center)
    camera.position.copy(seen.center).addScaledVector(LOOK_FROM, distance * 0.66)
    controls.update()
    drawSoon()
  }

  const resize = new ResizeObserver(() => {
    const { clientWidth: width, clientHeight: height } = host
    if (!width || !height) return
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    renderer.setSize(width, height)
    const before = narrow()
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    camera.position.sub(controls.target).multiplyScalar(before / narrow()).add(controls.target)
    drawSoon()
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
      place(apart)
      // The camera moves back as the arm grows, and keeps the direction the user chose.
      const next = around()
      const view = camera.position.clone().sub(controls.target).multiplyScalar(next.radius / seen.radius)
      controls.target.add(next.center.clone().sub(seen.center))
      camera.position.copy(controls.target).add(view)
      seen = next
      controls.update()
      drawSoon()
    },
    select(motor) {
      shapes.filter((s) => s.isMotor).forEach((s) => s.mesh.material.color.set(s.motor === motor ? SELECTED : MOTOR))
      drawSoon()
    },
    reset,
    dispose() {
      cancelAnimationFrame(waiting)
      resize.disconnect()
      controls.dispose()
      clear()
    },
  }
}

/** Every shape at its place in the arm. A part without a motor belongs to the motor before it, which moves it. */
async function loadShapes(parts: Part[], folder: string, materials: MeshStandardMaterial[]): Promise<Shape[]> {
  const loader = new STLLoader()
  const material = (colour: string) => {
    const made = new MeshStandardMaterial({ color: new Color(colour), roughness: 0.65 })
    materials.push(made)
    return made
  }
  let parent = new Group()
  let motor = ''
  const wanted = parts.flatMap((part) => {
    motor = part.motor ?? motor
    const joint = new Group()
    const [w, x, y, z] = part.turn
    joint.position.set(...part.at)
    joint.quaternion.set(x, y, z, w).normalize().multiply(new Quaternion().setFromAxisAngle(new Vector3(...part.axis), MathUtils.degToRad(part.pose)))
    parent.add(joint)
    parent = joint
    const apart = new Vector3(...part.apart)
    const printed = { file: part.shape, joint, motor, isMotor: false, apart }
    return part.motor_shape ? [printed, { file: part.motor_shape, joint, motor, isMotor: true, apart: apart.clone().add(new Vector3(...part.motor_apart)) }] : [printed]
  })
  return Promise.all(wanted.map(async ({ file, joint, motor, isMotor, apart }) => {
    const mesh = new Mesh(await loader.loadAsync(`${folder}/${file}.stl`), material(isMotor ? MOTOR : PRINTED))
    const home = joint.getWorldPosition(new Vector3())
    mesh.position.copy(home)
    joint.getWorldQuaternion(mesh.quaternion)
    return { mesh, motor, isMotor, home, apart }
  }))
}
