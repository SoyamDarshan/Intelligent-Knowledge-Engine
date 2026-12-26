// managed by boilerplate sha256=b33b274067f1c65db6a62c92ee26f8df24f30f630ea10c693d6ef7cd3b0e7aee
// Give a test run a temp folder of its own, deleted when the run ends.
//
// vitest:       globalSetup: ['<path to>/.boilerplate/boilerplate-test-temp.mjs']
// node --test:  import '<path to>/.boilerplate/boilerplate-test-temp.mjs'
//               as the first import of each test file that makes temp folders
//
// Loading the module does the work. The folder is <temp>/test-runs/<project>/r-*,
// and TEMP, TMP and TMPDIR name it for this process and everything it starts. A
// run started inside another run shares that run's folder. Each run first removes
// this project's r-* folders older than 24 hours: what crashed runs left behind.
// BOILERPLATE_KEEP_TEST_TEMP=1 keeps the folder (k-*) and prints its path.
// A folder that cannot be made or deleted never fails the tests; its path and the
// reason are printed.

import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const SHARED = 'BOILERPLATE_TEST_TEMP'
const KEEP = 'BOILERPLATE_KEEP_TEST_TEMP'
const PARENT = 'test-runs'
const MAX_AGE_MS = 24 * 60 * 60 * 1000

// The repo name in the `origin` URL, as on GitHub; empty without one.
function originName(gitDir) {
  let config
  try {
    config = fs.readFileSync(path.join(gitDir, 'config'), 'utf8')
  } catch {
    return ''
  }
  const url = /\[remote "origin"\][^[]*?\burl[ \t]*=[ \t]*(.+)/.exec(config)
  if (!url) return ''
  const parts = url[1].trim().replace(/[/\\]+$/, '').split(/[/\\:]/)
  return parts[parts.length - 1].replace(/\.git$/, '')
}

// The repo's name on GitHub, else the main checkout's folder name; the same in a
// linked worktree. Reads `.git` itself: during a push, git's own variables can
// point elsewhere.
function projectName(helper) {
  const root = path.dirname(path.dirname(fs.realpathSync.native(helper)))
  let text = ''
  try {
    text = fs.readFileSync(path.join(root, '.git'), 'utf8')
  } catch {
    // A folder in the main checkout.
  }
  // The path can be relative to the worktree: `../../.git/worktrees/name`.
  const link = (text.split('gitdir:')[1] ?? '').trim()
  const gitDir = path.resolve(root, link || '.git')
  const found = /([^/\\]+)[/\\]\.git[/\\]worktrees[/\\]/.exec(gitDir)
  const shared = gitDir.replace(/[/\\]worktrees[/\\][^/\\]+$/, '')
  const names = [originName(shared), found ? found[1] : path.basename(root)]
  // `..` would lead out of our own folder.
  const name = names.find((n) => !['', '.', '..'].includes(n))
  if (!name) throw new Error(`no project name for ${root}`)
  // Tests put temp paths into commands, where a space splits the path.
  return name.replace(/\s+/g, '-')
}

function remove(folder, { quiet = false } = {}) {
  try {
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 })
  } catch (error) {
    if (quiet || !fs.existsSync(folder)) return
    try {
      // Also written while the process exits, unlike process.stderr.
      fs.writeSync(2, `test temp: could not delete ${folder}: ${error.message}\n`)
    } catch {
      // Nobody reads stderr any more.
    }
  }
}

function isRealFolder(folder) {
  try {
    return fs.lstatSync(folder).isDirectory() // false for a link or junction
  } catch {
    return false
  }
}

function isOld(folder) {
  return isRealFolder(folder) && Date.now() - fs.statSync(folder).mtimeMs > MAX_AGE_MS
}

function parentFolder(project) {
  let folder = os.tmpdir()
  for (const name of [PARENT, project]) {
    folder = path.join(folder, name)
    fs.mkdirSync(folder, { recursive: true })
    if (!isRealFolder(folder)) throw new Error(`${folder} is a link`)
  }
  return folder
}

function sweep(parent) {
  for (const name of fs.readdirSync(parent)) {
    const folder = path.join(parent, name)
    if (name.startsWith('r-') && isOld(folder)) remove(folder)
  }
}

// The run folder; undefined when it is shared or cannot be made.
function start() {
  if (process.env[SHARED] && fs.existsSync(process.env[SHARED])) return undefined
  const keep = process.env[KEEP] === '1'
  let folder
  try {
    const parent = parentFolder(projectName(fileURLToPath(import.meta.url)))
    sweep(parent)
    folder = fs.mkdtempSync(path.join(parent, keep ? 'k-' : 'r-'))
  } catch (error) {
    process.stderr.write(`test temp: using the normal temp folder: ${error.message}\n`)
    return undefined
  }
  for (const name of ['TEMP', 'TMP', 'TMPDIR', SHARED]) process.env[name] = folder
  if (keep) process.stderr.write(`test temp: kept ${folder}\n`)
  else process.on('exit', () => remove(folder))
  return keep ? undefined : folder
}

const run = start()

// A watch can stay open for days: without this, another run's sweep takes the folder.
function renew() {
  const now = new Date()
  fs.mkdirSync(run, { recursive: true })
  fs.utimesSync(run, now, now)
}

// vitest's globalSetup: returns the teardown.
export default function setup(project) {
  if (!run) return () => {}
  project?.onTestsRerun?.(renew)
  return () => remove(run, { quiet: true }) // tried again, and named, at exit
}
