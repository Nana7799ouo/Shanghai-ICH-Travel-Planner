import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import {readFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
export default defineConfig({
  plugins: [vue(),{
    name:'inline-loading-guard',
    transformIndexHtml(){return [{tag:'script',children:readFileSync(new URL('./src/loadingGuard.js',import.meta.url),'utf8'),injectTo:'head'}]},
  }],
  server: {
    host: '0.0.0.0',
    fs: {allow: [fileURLToPath(new URL('./',import.meta.url)),fileURLToPath(new URL('../data/theme_venue_visits.json',import.meta.url))]},
    proxy: {'/api':`http://127.0.0.1:${process.env.ENT205_BACKEND_PORT||18780}`,'/map':`http://127.0.0.1:${process.env.ENT205_BACKEND_PORT||18780}`},
    // 允许这个域名访问
    allowedHosts: [
      'sets-flat-applications-ruled.trycloudflare.com'
    ]
  }
})
