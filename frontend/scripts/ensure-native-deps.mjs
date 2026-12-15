import { execSync } from 'node:child_process'
import fs from 'node:fs'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)

function hasNativeBindings() {
  try {
    require('@tailwindcss/oxide')
    require('lightningcss')
    require('esbuild')
    return true
  } catch (err) {
    console.warn('Missing native build binding:', err?.message || err)
    return false
  }
}

if (!hasNativeBindings()) {
  console.log(
    'Reinstalling frontend packages to fetch Linux native bindings (@tailwindcss/oxide / lightningcss)...'
  )
  fs.rmSync('node_modules', { recursive: true, force: true })
  fs.rmSync('package-lock.json', { force: true })
  execSync('npm install --include=optional --no-audit --no-fund', {
    stdio: 'inherit',
  })
}
