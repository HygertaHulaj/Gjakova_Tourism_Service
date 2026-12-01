/**
 * Loads the <model-viewer> web component on demand (it bundles three.js, ~0.9 MB raw), only when a visitor asks
 * to see a 3D model. Decoder locations point at our own origin: models are validated on upload so they never need
 * Draco/Basis/meshopt decoders, and if one ever did, the browser would ask our server, never a CDN (ADR-38).
 */

let loading: Promise<void> | null = null

export function loadModelViewer(): Promise<void> {
  loading ??= import('@google/model-viewer').then(({ ModelViewerElement }) => {
    const element = ModelViewerElement as unknown as Record<string, string>
    // Draco / KTX2 / Lottie locations are only used if a model needs them (validated uploads never do). Their
    // defaults are CDN URLs (gstatic, jsdelivr), so they are pointed at our own origin as a safety net.
    element.dracoDecoderLocation = '/vendor/draco/'
    element.ktx2TranscoderLocation = '/vendor/basis/'
    element.lottieLoaderLocation = '/vendor/lottie/LottieLoader.js'
    // meshoptDecoderLocation is deliberately NOT set: setting it makes model-viewer fetch that script eagerly
    // for every model (found in testing: a 404 here broke loading). Unset, nothing is fetched.
  })
  return loading
}

/** WebGL is required to draw 3D; older or locked-down devices fall back to the photo and the text. */
export function supportsWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return Boolean(canvas.getContext('webgl2') ?? canvas.getContext('webgl'))
  } catch {
    return false
  }
}

export function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

/** "48 KB", "2.4 MB": shown before download so visitors on mobile data can decide. */
export function formatBytes(bytes: number, locale: string): string {
  const format = (n: number, digits: number) =>
    new Intl.NumberFormat(locale === 'sq' ? 'sq-AL' : 'en-GB', { maximumFractionDigits: digits }).format(n)
  if (bytes < 1024 * 1024) return `${format(Math.max(1, Math.round(bytes / 1024)), 0)} KB`
  return `${format(bytes / (1024 * 1024), 1)} MB`
}
