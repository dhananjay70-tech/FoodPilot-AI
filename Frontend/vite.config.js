import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { copyFileSync, createReadStream, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// Self-host the Silero VAD model and ONNX runtime (no CDN). Copied from
// node_modules into public/vad on every dev start and build.
function copyVadAssets() {
  const at = (path) => fileURLToPath(new URL(path, import.meta.url))
  const vad = './node_modules/@ricky0123/vad-web/dist/'
  const ort = './node_modules/onnxruntime-web/dist/'
  const files = [
    vad + 'vad.worklet.bundle.min.js',
    vad + 'silero_vad_v5.onnx',
    ort + 'ort-wasm-simd-threaded.mjs',
    ort + 'ort-wasm-simd-threaded.wasm',
  ]
  return {
    name: 'copy-vad-assets',
    // The dev server refuses to `import()` a module out of public/, and ONNX
    // Runtime loads its .mjs that way, so serve that one file directly.
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url.split('?')[0] !== '/vad/ort-wasm-simd-threaded.mjs') return next()
        res.setHeader('Content-Type', 'text/javascript')
        createReadStream(at(ort + 'ort-wasm-simd-threaded.mjs')).pipe(res)
      })
    },
    buildStart() {
      mkdirSync(at('./public/vad'), { recursive: true })
      for (const file of files) copyFileSync(at(file), at(`./public/vad/${file.split('/').pop()}`))
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), copyVadAssets()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
})
