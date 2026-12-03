/**
 * @lee31-ak/dsh-selfmedia-publisher
 *
 * Registers the `selfmedia-publish` skill so that any session in the profile
 * can run the self-media publishing pipeline:
 *
 *   1. Bootstrap the publisher into the current workspace (assets/).
 *   2. Follow the outbox/ content convention (title + Markdown + images).
 *   3. One-click or scheduled publishing to Xiaohongshu / Douyin / Weibo /
 *      WeChat Official Accounts via Playwright browser automation.
 *
 * The skill body is a template; {{PLUGIN_DIR}} is replaced with the absolute
 * package directory so the agent knows where the bundled assets live.
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const PLUGIN_DIR = dirname(fileURLToPath(import.meta.url))
const SKILL_PATH = join(PLUGIN_DIR, 'skills', 'selfmedia-publish', 'SKILL.md')

export const inject = ['skills']

function renderSkill() {
  let content
  try {
    content = readFileSync(SKILL_PATH, 'utf-8')
  } catch {
    return null
  }
  return content
    .replace(/^\uFEFF?---[\s\S]*?---\s*/u, '') // strip optional YAML frontmatter
    .replaceAll('{{PLUGIN_DIR}}', PLUGIN_DIR)
}

export function apply(ctx) {
  const body = renderSkill()
  if (!body) {
    ctx.logger?.warn?.('[selfmedia-publisher] skill body missing, skill not registered')
    return
  }

  const metadata = {
    name: 'selfmedia-publish',
    description:
      'Self-media one-click publishing pipeline: turn a copywriting template plus images into ' +
      'platform-ready posts (outbox/ convention), then publish one-click or on a schedule to ' +
      'Xiaohongshu, Douyin, Weibo, and WeChat Official Accounts via browser automation.',
    whenToUse:
      'The user wants to create self-media content from a template and images, publish posts to ' +
      'Xiaohongshu/Douyin/Weibo/WeChat, run the self-media pipeline, or set up scheduled posting.',
    source: 'runtime',
    provider: 'selfmedia-publisher',
    invocation: { modelInvocable: true, userInvocable: true },
  }

  const dispose = ctx.skills.registerProvider(() => ({
    name: 'selfmedia-publisher',
    list: async () => [{ ...metadata, rank: 250, locator: 'selfmedia-publish' }],
    get: async () => ({ ...metadata, content: body }),
  }))
  return dispose
}
