#!/usr/bin/env node
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DEFAULT_BASE = 'https://remand-theta.vercel.app';
const ROUTES = [
  '/',
  '/context',
  '/trial',
  '/checks',
  '/og/landing.png',
  '/og/context.png',
  '/og/trial.png',
  '/og/checks.png',
  '/assets/remand-e11-ladder.svg',
];
const PARITY_FILES = new Map([
  ['/context', resolve(ROOT, 'data/public/context.html')],
  ['/trial', resolve(ROOT, 'data/public/trial.html')],
  ['/checks', resolve(ROOT, 'data/public/checks.html')],
  ['/og/checks.png', resolve(ROOT, 'data/public/og/checks.png')],
]);
const EXPECTED_MISSIONS = 63;

function parseArgs(argv) {
  let base = DEFAULT_BASE;
  let offline = false;
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--offline') {
      offline = true;
    } else if (arg === '--base') {
      if (i + 1 >= argv.length) {
        console.error('Missing value for --base');
        process.exit(2);
      }
      base = argv[i + 1];
      i += 1;
    } else if (arg.startsWith('--base=')) {
      base = arg.slice('--base='.length);
    } else if (arg === '-h' || arg === '--help') {
      console.log('Usage: node scripts/check_live.mjs [--base <url>] [--offline]');
      process.exit(0);
    } else {
      console.error(`Unknown argument: ${arg}`);
      process.exit(2);
    }
  }
  return { base: base.replace(/\/+$/, ''), offline };
}

function sha256(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

function checkMissions() {
  const path = resolve(ROOT, 'bench/missions.json');
  try {
    const parsed = JSON.parse(readFileSync(path, 'utf8'));
    const list = Array.isArray(parsed) ? parsed : parsed?.missions;
    const count = Array.isArray(list) ? list.length : -1;
    return {
      name: 'local bench/missions.json',
      ok: count === EXPECTED_MISSIONS,
      detail: `${count} entries (expected ${EXPECTED_MISSIONS})`,
    };
  } catch (err) {
    return {
      name: 'local bench/missions.json',
      ok: false,
      detail: err instanceof Error ? err.message : String(err),
    };
  }
}

async function checkRoute(base, route) {
  const url = `${base}${route}`;
  try {
    const res = await fetch(url, { redirect: 'follow', signal: AbortSignal.timeout(15000) });
    const body = Buffer.from(await res.arrayBuffer());
    const ok = res.status === 200;
    return {
      row: {
        name: `GET ${route}`,
        ok,
        detail: `HTTP ${res.status} (${body.length} bytes)`,
      },
      body: ok ? body : null,
    };
  } catch (err) {
    return {
      row: {
        name: `GET ${route}`,
        ok: false,
        detail: err instanceof Error ? err.message : String(err),
      },
      body: null,
    };
  }
}

async function main() {
  const { base, offline } = parseArgs(process.argv.slice(2));
  const results = [];

  if (offline) {
    for (const localPath of PARITY_FILES.values()) {
      const rel = relative(ROOT, localPath);
      if (!existsSync(localPath)) {
        results.push({ name: `local ${rel}`, ok: false, detail: 'missing file' });
      } else {
        const buf = readFileSync(localPath);
        results.push({
          name: `local ${rel}`,
          ok: buf.length > 0,
          detail: `${buf.length} bytes, sha256 ${sha256(buf).slice(0, 12)}...`,
        });
      }
    }
  } else {
    const fetched = await Promise.all(ROUTES.map((route) => checkRoute(base, route)));
    for (let i = 0; i < ROUTES.length; i += 1) {
      const route = ROUTES[i];
      const { row, body } = fetched[i];
      results.push(row);
      const localPath = PARITY_FILES.get(route);
      if (localPath) {
        const rel = relative(ROOT, localPath);
        if (!existsSync(localPath)) {
          results.push({ name: `local ${rel}`, ok: false, detail: 'missing file' });
        } else if (!body) {
          results.push({
            name: `sha256 ${route}`,
            ok: false,
            detail: `skipped comparison vs ${rel} (request failed)`,
          });
        } else {
          const remoteHash = sha256(body);
          const localHash = sha256(readFileSync(localPath));
          results.push({
            name: `sha256 ${route}`,
            ok: remoteHash === localHash,
            detail:
              remoteHash === localHash
                ? `matches ${rel} (${remoteHash.slice(0, 12)}...)`
                : `mismatch: live ${remoteHash.slice(0, 12)}... vs local ${localHash.slice(0, 12)}...`,
          });
        }
      }
    }
  }

  results.push(checkMissions());

  const nameWidth = Math.max(...results.map((r) => r.name.length), 16);
  let passed = 0;
  for (const r of results) {
    if (r.ok) passed += 1;
    const tag = r.ok ? 'PASS' : 'FAIL';
    console.log(`[${tag}] ${r.name.padEnd(nameWidth)}  ${r.detail}`);
  }
  console.log(`${passed} of ${results.length} passed.`);
  process.exit(passed === results.length ? 0 : 1);
}

await main();
