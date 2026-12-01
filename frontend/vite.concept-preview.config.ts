import { mergeConfig, type ViteDevServer } from 'vite'
import base from './vite.config'

const backend = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8010'
const config = mergeConfig(base, {
  plugins: [
    {
      name: 'concept-preview-staff-media',
      configureServer(server: ViteDevServer) {
        server.middlewares.use('/media', (_request, response) => {
          response.writeHead(401, { 'Cache-Control': 'no-store' }).end('Use the staff preview')
        })
        server.middlewares.use('/api/concept-media', async (request, response, next) => {
          const cookie = request.headers.cookie
          try {
            if (cookie) {
              const session = await fetch(new URL('/api/v1/admin/auth/me', backend), {
                headers: { cookie },
                redirect: 'error',
                signal: AbortSignal.timeout(3000),
              })
              if (session.ok) {
                response.setHeader('Cache-Control', 'private, no-store')
                next()
                return
              }
            }
          } catch {
            response.writeHead(503, { 'Cache-Control': 'no-store' }).end('Preview unavailable')
            return
          }
          response.writeHead(401, { 'Cache-Control': 'no-store' }).end('Staff sign-in required')
        })
      },
    },
  ],
})

export default {
  ...config,
  server: {
    ...config.server,
    proxy: {
      '/api/concept-media/': {
        target: backend,
        rewrite: (url: string) => url.replace(/^\/api\/concept-media\//, '/media/'),
      },
      ...config.server?.proxy,
    },
  },
}
