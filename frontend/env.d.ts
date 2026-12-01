/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the API as seen by the browser. Default `/api` (same origin; proxied in dev, nginx in prod). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
