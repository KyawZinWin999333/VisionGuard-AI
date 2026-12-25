// Read-only browser smoke check: no monitoring starts or database mutations.
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const base = process.argv[2] || 'http://127.0.0.1:5173'
const paths = ['/', '/monitoring', '/image-analysis', '/incidents', '/history', '/analytics', '/model', '/settings']
const sizes = [[390, 844], [768, 1024], [1440, 900]]
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
const candidates = [
  process.env.VG_BROWSER,
  ...[process.env['ProgramFiles(x86)'], process.env.ProgramFiles, process.env.LOCALAPPDATA]
    .filter(Boolean).flatMap(root => [
      join(root, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
      join(root, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    ]),
  '/usr/bin/chromium', '/usr/bin/google-chrome',
].filter(Boolean)
const executable = candidates.find(path => existsSync(path))
if (!executable) {
  console.error('Edge/Chrome not found. Use manual mobile checks or set VG_BROWSER to its executable path.')
  process.exit(1)
}

async function until(fn, timeout = 12000) {
  const end = Date.now() + timeout
  while (Date.now() < end) {
    const value = await fn()
    if (value) return value
    await sleep(100)
  }
  throw new Error('Browser check timed out')
}

let browser, socket
const profile = mkdtempSync(join(tmpdir(), 'vg-responsive-'))
try {
  const args = ['--headless=new', '--disable-gpu', '--no-first-run', '--remote-debugging-port=0',
    '--user-data-dir=' + profile, 'about:blank']
  if (process.platform === 'linux' && process.env.VG_BROWSER_NO_SANDBOX === '1') args.unshift('--no-sandbox')
  const health = await fetch(new URL('/api/v1/health', base), { signal: AbortSignal.timeout(5000) }).catch(() => null)
  if (!health?.ok || (await health.json().catch(() => null))?.status !== 'ok') {
    throw new Error('Backend is not responding through Vite. Start both local servers first.')
  }
  browser = spawn(executable, args, { stdio: 'ignore', windowsHide: true })
  let launchError
  browser.once('error', error => { launchError = error })
  const portFile = join(profile, 'DevToolsActivePort')
  await until(() => {
    if (launchError) throw launchError
    if (browser.exitCode !== null) throw new Error('Headless browser exited during startup. Use the manual checks if necessary.')
    return existsSync(portFile)
  })
  const port = readFileSync(portFile, 'utf8').split(/\r?\n/)[0]
  const targets = await (await fetch('http://127.0.0.1:' + port + '/json/list')).json()
  const target = targets.find(item => item.type === 'page')
  if (!target) throw new Error('No browser page found')
  socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true })
    socket.addEventListener('error', reject, { once: true })
  })
  let serial = 0
  const pending = new Map()
  socket.addEventListener('message', event => {
    const message = JSON.parse(event.data)
    const call = pending.get(message.id)
    if (!call) return
    pending.delete(message.id)
    clearTimeout(call.timer)
    if (message.error) call.reject(new Error(message.error.message))
    else call.resolve(message.result)
  })
  function cdp(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++serial
      const timer = setTimeout(() => { pending.delete(id); reject(new Error(method + ' timed out')) }, 15000)
      pending.set(id, { resolve, reject, timer })
      socket.send(JSON.stringify({ id, method, params }))
    })
  }
  async function run(expression) {
    const reply = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
    if (reply.exceptionDetails) throw new Error('Browser error evaluating ' + expression)
    return reply.result.value
  }
  await cdp('Page.enable')
  let failures = 0
  for (const [width, height] of sizes) {
    await cdp('Emulation.setDeviceMetricsOverride', {
      width, height, deviceScaleFactor: 1, mobile: width <= 1024,
    })
    for (const route of paths) {
      try {
        const url = new URL(route, base)
        const navigation = await cdp('Page.navigate', { url: url.href })
        if (navigation.errorText) throw new Error(navigation.errorText)
        await until(async () => {
          try {
            return await run(`location.pathname === ${JSON.stringify(route)}
              && !!document.querySelector('main h1') && !document.querySelector('.pending-page')`)
          } catch { return false }
        })
        await sleep(650)
        const result = await run(`(() => {
          const root = document.documentElement
          const sidebar = document.querySelector('.sidebar')
          const menu = document.querySelector('.menu-button')
          const logo = document.querySelector('.brand-icon img')
          const favicon = document.querySelector('link[rel="icon"]')
          const header = document.querySelector('main h1')
          const actual = root.scrollWidth
          const viewport = root.clientWidth
          const mobile = ${width <= 1024}
          const sidebarStyle = sidebar && getComputedStyle(sidebar)
          const menuStyle = menu && getComputedStyle(menu)
          const drawerOK = mobile
            ? sidebarStyle?.visibility === 'hidden' && menuStyle?.display !== 'none'
            : sidebarStyle?.visibility === 'visible' && menuStyle?.display === 'none'
          return { title: header?.textContent?.trim(), actual, viewport,
            fit: actual <= viewport + 2 && Math.abs(window.innerWidth - ${width}) <= 2,
            drawerOK, singleTitle: !document.querySelector('.header-title > span'), branding: !!logo?.complete && logo.naturalWidth > 0
              && favicon?.href.includes('visionguard-logo.svg') }
        })()`)
        const expected = ['overview', 'live monitoring', 'image analysis', 'incident', 'monitoring history', 'safety analytics', 'ai model performance', 'system settings'][paths.indexOf(route)]
        if (!result.title?.toLowerCase().includes(expected) || !result.fit || !result.drawerOK || !result.singleTitle || !result.branding) throw new Error(JSON.stringify(result))
        if (width <= 1024 && route === '/') {
          await run("document.querySelector('.menu-button').click()")
          await until(() => run("document.querySelector('.menu-button').getAttribute('aria-expanded') === 'true' && getComputedStyle(document.querySelector('.sidebar')).visibility === 'visible'"))
          await until(() => run("document.activeElement.classList.contains('vg-close-navigation')"))
          await run("window.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', bubbles:true, cancelable:true}))")
          await until(() => run("document.querySelector('.menu-button').getAttribute('aria-expanded') === 'false' && document.activeElement.classList.contains('menu-button')"))
          await sleep(250)
        }
        if (width > 1024 && route === '/') {
          const collapse = "document.querySelector('.vg-brand-sidebar-toggle')"
          const reopen = "document.querySelector('.vg-desktop-sidebar-toggle')"
          const diagnostic = async () => {
            try {
              return await run(`(() => {
                const el = document.querySelector('.vg-sidebar-resizer')
                const sidebar = document.querySelector('.sidebar')
                const rect = el?.getBoundingClientRect()
                const box = sidebar?.getBoundingClientRect()
                return {
                  value: el?.getAttribute('aria-valuenow'),
                  sidebarWidth: box?.width,
                  sidebarRight: box?.right,
                  divider: rect && { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
                  hit: rect && document.elementFromPoint(rect.x + rect.width / 2, rect.y + Math.min(180, rect.height / 2))?.className,
                  sidebarDisplay: sidebar && getComputedStyle(sidebar).display,
                  collapseDisplay: document.querySelector('.vg-brand-sidebar-toggle') && getComputedStyle(document.querySelector('.vg-brand-sidebar-toggle')).display,
                  reopenDisplay: document.querySelector('.vg-desktop-sidebar-toggle') && getComputedStyle(document.querySelector('.vg-desktop-sidebar-toggle')).display,
                  viewport: document.documentElement.clientWidth,
                  scrollWidth: document.documentElement.scrollWidth
                }
              })()`)
            } catch { return null }
          }
          async function step(label, expression) {
            try { await until(() => run(expression), 5000) }
            catch { throw new Error(label + ' failed: ' + JSON.stringify(await diagnostic())) }
          }
          await step('Expanded sidebar control', `!!${collapse} && getComputedStyle(${collapse}).display !== 'none'
            && !!${collapse}.closest('.brand') && getComputedStyle(${reopen}).display === 'none'`)

          const before = await run("Number(document.querySelector('.vg-sidebar-resizer').getAttribute('aria-valuenow'))")
          const direction = before <= 408 ? 12 : -12
          const key = direction > 0 ? 'ArrowRight' : 'ArrowLeft'

          await run(`(() => {
            const el = document.querySelector('.vg-sidebar-resizer')
            el.focus()
            el.dispatchEvent(new KeyboardEvent('keydown', {
              key: ${JSON.stringify(key)},
              bubbles: true,
              cancelable: true
            }))
          })()`)

          await step('Keyboard sidebar resize', `(() => {
            const value = Number(document.querySelector('.vg-sidebar-resizer').getAttribute('aria-valuenow'))
            return value === ${before + direction}
              && Math.abs(document.querySelector('.sidebar').getBoundingClientRect().width - value) <= 2
          })()`)
          await run("document.querySelector('.vg-sidebar-resizer').dispatchEvent(new MouseEvent('dblclick', { bubbles: true }))")
          await step('Reset sidebar width', "document.querySelector('.vg-sidebar-resizer').getAttribute('aria-valuenow') === '264'")
          await run(`${collapse}.click()`)
          await step('Collapse sidebar', `getComputedStyle(${reopen}).display !== 'none'
            && getComputedStyle(document.querySelector('.sidebar')).display === 'none'
            && ${reopen}.getBoundingClientRect().width > 0 && ${reopen}.getBoundingClientRect().height > 0
            && document.documentElement.scrollWidth <= document.documentElement.clientWidth + 2`)
          await run(`${reopen}.click()`)
          await step('Reopen sidebar', `${collapse}.getAttribute('aria-expanded') === 'true'
            && getComputedStyle(document.querySelector('.sidebar')).display !== 'none'
            && getComputedStyle(${reopen}).display === 'none'`)
        }
        console.log(`PASS ${width}x${height} ${route} â€“ ${result.title}`)
      } catch (error) {
        failures++
        console.error(`FAIL ${width}x${height} ${route} â€“ ${error.message}`)
      }
    }
  }
  console.log(`\nResponsive smoke checks: ${sizes.length * paths.length - failures}/${sizes.length * paths.length} passed.`)
  console.log('Checks cover route rendering, viewport overflow, responsive navigation, draggable sidebar, single page title, and branding. Manually verify forms, charts, overlays, and streaming.')
  if (failures) process.exitCode = 1
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
} finally {
  socket?.close()
  if (browser && browser.exitCode === null) {
    browser.kill()
    await Promise.race([new Promise(resolve => browser.once('exit', resolve)), sleep(1500)])
  }
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 4, retryDelay: 150 }) } catch {}
}

