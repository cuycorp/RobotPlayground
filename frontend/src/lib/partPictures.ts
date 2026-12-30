import { AmbientLight, Box3, DirectionalLight, Group, Mesh, MeshStandardMaterial, OrthographicCamera, Scene, Vector3, WebGLRenderer } from 'three'
import { STLLoader } from 'three/addons/loaders/STLLoader.js'
import type { Role } from '@/lib/api'
import { MOTOR, PRINTED } from '@/lib/armScene'

/** The side of every picture, in millimetres. One size for all, so a small part looks small. */
export const PICTURE_MM = 160

export interface Wanted { shape: string; count: number; isMotor: boolean }

/** A picture of each part, lying flat and seen from above. The same order as `wanted`. */
export async function drawPictures(wanted: Wanted[], role: Role, folder: string, stopped: AbortSignal): Promise<string[]> {
  const loader = new STLLoader()
  const shapes = await Promise.all(wanted.map(({ shape }) => loader.loadAsync(`${folder}/${shape}.stl`)))
  if (stopped.aborted) return []
  const renderer = new WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true })
  renderer.setSize(360, 360, false)
  const half = PICTURE_MM / 2000
  const camera = new OrthographicCamera(-half, half, half, -half, 0.01, 2)
  camera.position.z = 1 // straight above, looking down
  const sun = new DirectionalLight('#ffffff', 2.4)
  sun.position.set(-0.5, 0.7, 0.9)
  try {
    return wanted.map(({ count, isMotor }, at) => {
      const material = new MeshStandardMaterial({ color: isMotor ? MOTOR : PRINTED[role], roughness: 0.65 })
      const scene = new Scene().add(sun, new AmbientLight('#ffffff', 0.9))
      const columns = Math.ceil(Math.sqrt(count))
      const rows = Math.ceil(count / columns)
      for (let n = 0; n < count; n++) {
        const { lying, size } = lay(new Mesh(shapes[at], material))
        lying.position.x += ((n % columns) - (columns - 1) / 2) * (size.x + 0.003)
        lying.position.y += ((rows - 1) / 2 - Math.floor(n / columns)) * (size.y + 0.006)
        scene.add(lying)
      }
      renderer.render(scene, camera)
      material.dispose()
      return renderer.domElement.toDataURL()
    })
  } finally {
    shapes.forEach((shape) => shape.dispose())
    renderer.dispose()
    renderer.forceContextLoss()
  }
}

/** Turns a part so that its thinnest side points up, and puts its middle at zero. */
function lay(mesh: Mesh): { lying: Group; size: Vector3 } {
  const size = new Box3().setFromObject(mesh).getSize(new Vector3())
  if (size.x <= size.y && size.x <= size.z) mesh.rotation.y = Math.PI / 2
  else if (size.y <= size.z) mesh.rotation.x = Math.PI / 2
  const box = new Box3().setFromObject(mesh)
  mesh.position.sub(box.getCenter(new Vector3()))
  return { lying: new Group().add(mesh), size: box.getSize(new Vector3()) }
}
