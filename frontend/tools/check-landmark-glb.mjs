#!/usr/bin/env node
// Acceptance check for a delivered landmark model (for example the Hadum Mosque flagship), before any reviewer enables it:
//   node tools/check-landmark-glb.mjs <model.glb> [--max-mb 8] [--min-side 8] [--max-side 40] [--max-height 45]
// It reads the GLB without third-party code and checks: binary glTF 2.0; file size; compression extensions; texture
// formats; real-world size of the geometry in metres (Y up); and a sidecar <model>.provenance.json that records who
// captured it, how, when, the rights holder, the licence and the approval. It never modifies the file.
// Exit code 0 = acceptable, 1 = rejected (reasons printed). Dimensions use accessor bounds with node scale applied.
import fs from 'node:fs'
import path from 'node:path'

const args = process.argv.slice(2)
const file = args.find((a) => !a.startsWith('--'))
const option = (name, fallback) => {
  const i = args.indexOf(`--${name}`)
  return i >= 0 ? Number(args[i + 1]) : fallback
}
if (!file) {
  console.error(
    'Usage: node tools/check-landmark-glb.mjs <model.glb> [--max-mb 8] [--min-side 8] [--max-side 40] [--max-height 45]',
  )
  process.exit(2)
}
const limits = {
  maxBytes: option('max-mb', 8) * 1024 * 1024,
  minSide: option('min-side', 8),
  maxSide: option('max-side', 40),
  maxHeight: option('max-height', 45),
}
const problems = []
const notes = []

const buffer = fs.readFileSync(file)
if (buffer.length < 20 || buffer.toString('ascii', 0, 4) !== 'glTF') {
  console.error('REJECTED: not a binary glTF (.glb) file')
  process.exit(1)
}
const version = buffer.readUInt32LE(4)
if (version !== 2) problems.push(`glTF version ${version}, expected 2`)
const jsonLength = buffer.readUInt32LE(12)
if (buffer.toString('ascii', 16, 20) !== 'JSON') {
  console.error('REJECTED: first chunk is not JSON')
  process.exit(1)
}
const gltf = JSON.parse(buffer.toString('utf8', 20, 20 + jsonLength))

// Size and compression.
notes.push(
  `size ${(buffer.length / 1024 / 1024).toFixed(2)} MB (limit ${(limits.maxBytes / 1024 / 1024).toFixed(0)} MB)`,
)
if (buffer.length > limits.maxBytes)
  problems.push('file is larger than the phone budget; compress geometry and textures')
const used = gltf.extensionsUsed ?? []
const compressed = used.filter((e) => ['KHR_draco_mesh_compression', 'EXT_meshopt_compression'].includes(e))
notes.push(`geometry compression: ${compressed.join(', ') || 'none'}`)
if (used.includes('KHR_texture_basisu')) notes.push('textures: KTX2 / Basis')
const images = gltf.images ?? []
const mimes = [...new Set(images.map((i) => i.mimeType ?? path.extname(i.uri ?? '').slice(1)))]
notes.push(`${images.length} texture image(s): ${mimes.join(', ') || 'none'}`)
if (images.some((i) => i.uri && !i.uri.startsWith('data:')))
  problems.push('textures must be embedded in the GLB, not external files')

// Real-world size: accessor bounds of POSITION attributes, scaled by each mesh node's scale.
const min = [Infinity, Infinity, Infinity]
const max = [-Infinity, -Infinity, -Infinity]
const meshScale = new Map()
for (const node of gltf.nodes ?? []) {
  if (node.mesh === undefined) continue
  const s =
    node.scale ??
    (node.matrix
      ? [
          Math.hypot(...node.matrix.slice(0, 3)),
          Math.hypot(...node.matrix.slice(4, 7)),
          Math.hypot(...node.matrix.slice(8, 11)),
        ]
      : [1, 1, 1])
  meshScale.set(node.mesh, s)
}
for (const [index, mesh] of (gltf.meshes ?? []).entries()) {
  const scale = meshScale.get(index) ?? [1, 1, 1]
  for (const primitive of mesh.primitives ?? []) {
    const accessor = gltf.accessors?.[primitive.attributes?.POSITION]
    if (!accessor?.min || !accessor?.max) continue
    for (let k = 0; k < 3; k++) {
      min[k] = Math.min(min[k], accessor.min[k] * scale[k])
      max[k] = Math.max(max[k], accessor.max[k] * scale[k])
    }
  }
}
if (!Number.isFinite(min[0])) problems.push('no POSITION bounds found; cannot verify real-world size')
else {
  const [x, y, z] = [max[0] - min[0], max[1] - min[1], max[2] - min[2]]
  notes.push(`bounding box ${x.toFixed(2)} × ${z.toFixed(2)} m footprint, ${y.toFixed(2)} m high (Y up)`)
  const side = Math.max(x, z)
  if (side < limits.minSide || side > limits.maxSide)
    problems.push(
      `footprint ${side.toFixed(1)} m is outside ${limits.minSide}–${limits.maxSide} m: check units (metres) and scale`,
    )
  if (y > limits.maxHeight)
    problems.push(`height ${y.toFixed(1)} m exceeds ${limits.maxHeight} m: check units and up axis`)
}

// Provenance and rights sidecar.
const sidecar = file.replace(/\.glb$/i, '.provenance.json')
const required = ['method', 'capturedBy', 'capturedAt', 'rightsHolder', 'licence', 'approvedBy', 'approvedAt']
if (!fs.existsSync(sidecar))
  problems.push(`missing ${path.basename(sidecar)} (provenance and written rights)`)
else {
  const meta = JSON.parse(fs.readFileSync(sidecar, 'utf8'))
  const missing = required.filter((k) => !String(meta[k] ?? '').trim())
  if (missing.length) problems.push(`provenance is missing: ${missing.join(', ')}`)
  if (!['measured-scan', 'conceptual-reconstruction'].includes(meta.method))
    problems.push('provenance.method must be "measured-scan" or "conceptual-reconstruction"')
  else
    notes.push(
      `provenance: ${meta.method} by ${meta.capturedBy} (${meta.capturedAt}); rights ${meta.rightsHolder}, ${meta.licence}`,
    )
}

for (const n of notes) console.log(`  · ${n}`)
if (problems.length) {
  console.log('REJECTED:')
  for (const p of problems) console.log(`  ✗ ${p}`)
  process.exit(1)
}
console.log(
  'ACCEPTABLE for review (a reviewer still confirms placement, orientation and the rights document).',
)
