/** An entry is enabled only after a municipal reviewer confirms the public place slug,
 * approved model URL, origin, orientation and units against the footprint. */
interface PlacementTransform {
  slug: string
  altitude: number
  heading: number
  metresPerUnit: number
}

/** How the geometry was made. Shown to visitors: a reconstruction is never presented as a survey. */
export type ModelProvenance = 'measured-scan' | 'conceptual-reconstruction'

export type LandmarkPlacement = PlacementTransform &
  (
    | { placeholder: true; modelUrl: null; anchor?: [number, number] }
    | {
        placeholder: false
        modelUrl: string
        anchor: [number, number]
        provenance: ModelProvenance
        /** Who captured or authored it, and the date; shown with the model. */
        credit: string
      }
  )

export function provenanceOf(slug: string): ModelProvenance | null {
  const entry = placements.find((p) => p.slug === slug)
  return entry && !entry.placeholder ? entry.provenance : null
}

/**
 * The Hadum Mosque flagship slot. Nothing is enabled until an authentic, measured GLB and its written rights exist;
 * `tools/check-landmark-glb.mjs` checks a delivered file against these limits, and docs/HADUM_FLAGSHIP_ASSET.md lists
 * what the Municipality and the Islamic Community need to supply. When accepted, a reviewer adds a normal entry to
 * `placements` with `provenance: 'measured-scan'`, the measured anchor and heading.
 */
export const HADUM_FLAGSHIP = {
  slug: 'xhamia-e-hadumit',
  status: 'awaiting-authentic-asset',
  maxBytes: 8 * 1024 * 1024,
  units: 'metres',
  upAxis: 'Y',
  origin: 'centre of the prayer hall floor at entrance level',
  /** Plausibility range for the measured footprint (secondary sources give a dome of about 13.5 m; to be measured). */
  expectedSizeMetres: { minSide: 8, maxSide: 40, maxHeight: 45 },
} as const

export const placements: readonly LandmarkPlacement[] = [
  {
    slug: 'demo-heritage-site-1',
    modelUrl: null,
    placeholder: true,
    altitude: 0,
    heading: 0,
    metresPerUnit: 1,
  },
]
