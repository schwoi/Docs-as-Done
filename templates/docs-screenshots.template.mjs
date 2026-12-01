#!/usr/bin/env node
// Regenerates the user guide's screenshots by driving the real app with Playwright.
//
//   DOCS_BASE_URL=http://localhost:5173 DOCS_TARGET=scratch-1234 node docs-screenshots.mjs
//   DOCS_ONLY=getting-started,rec-new-form node docs-screenshots.mjs     # chapters or single images
//
// Settings (environment):
//   DOCS_BASE_URL     the app to drive (required)
//   DOCS_TARGET       the throwaway account/tenant/workspace the script may change (required)
//   DOCS_PROTECTED    comma-separated targets the script refuses (shared demo, staging, production)
//   DOCS_ONLY         comma-separated chapter names or image names; empty = everything
//   DOCS_OUT          output folder (default docs/user/images)
//   DOCS_HEADED=1     show the browser
//
// Rules: drive the app by visible labels (getByRole/getByLabel), so a renamed control breaks the script and tells you
// the docs need updating. Name images <chapter prefix><topic>. Look at every regenerated image before committing it.
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright'

const base = process.env.DOCS_BASE_URL
const target = process.env.DOCS_TARGET
const protectedTargets = ['production', 'demo', ...(process.env.DOCS_PROTECTED ?? '').split(',')].filter(Boolean)
if (!base || !target) throw new Error('DOCS_BASE_URL and DOCS_TARGET are required')
if (protectedTargets.includes(target)) throw new Error(`refusing to run against protected target "${target}"`)

const out = process.env.DOCS_OUT ?? 'docs/user/images'
const only = (process.env.DOCS_ONLY ?? '').split(',').filter(Boolean)
mkdirSync(out, { recursive: true })

// One chapter per user guide page. `prefix` ties images to the chapter for DOCS_ONLY.
const chapters = {
  'getting-started': {
    prefix: 'gs-',
    async run(page, snap) {
      await page.goto(base)
      await snap(page, 'gs-sign-in', page.getByRole('button', { name: 'Sign in' }))
    },
  },
}

const wanted = (chapter, name) =>
  !only.length || only.includes(chapter) || only.includes(name)

const browser = await chromium.launch({ headless: !process.env.DOCS_HEADED })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 })
let taken = 0
try {
  for (const [name, chapter] of Object.entries(chapters)) {
    if (only.length && !only.some((o) => o === name || o.startsWith(chapter.prefix))) continue
    const snap = async (p, image, highlight) => {
      if (!wanted(name, image)) return
      if (highlight) await highlight.evaluate((el) => (el.style.outline = '3px solid #e5484d'))
      await p.screenshot({ path: join(out, `${image}.png`) })
      if (highlight) await highlight.evaluate((el) => (el.style.outline = ''))
      taken++
      console.log(`saved ${image}.png`)
    }
    await chapter.run(page, snap)
  }
} finally {
  await browser.close()
}
console.log(`${taken} screenshot(s) saved to ${out}`)
