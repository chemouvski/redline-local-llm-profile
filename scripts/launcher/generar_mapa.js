#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const REPO_ROOT = 'E:\\redline-omega-psp-cloud';
const WWW_ROOT = path.join(REPO_ROOT, 'app', 'src', 'main', 'assets', 'www');
const OUT_MAP = 'E:\\IA\\mapa_redline_ligero.txt';
const OUT_8K = 'E:\\IA\\bench_redline\\ctx_trabajo_8k.txt';
const OUT_35K = 'E:\\IA\\bench_redline\\ctx_techo_35k.txt';

function walkFiles(dir, relBase = '') {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    const full = path.join(dir, entry.name);
    const rel = relBase ? `${relBase}/${entry.name}` : entry.name;
    if (entry.isDirectory()) {
      out.push(...walkFiles(full, rel));
    } else if (entry.isFile()) {
      out.push({ full, rel, size: fs.statSync(full).size });
    }
  }
  return out;
}

function extractJsSummary(text, rel) {
  const classes = new Set();
  const funcs = [];
  const consts = [];

  for (const m of text.matchAll(/(?:export\s+)?class\s+([A-Za-z_$][\w$]*)/g)) {
    classes.add(m[1]);
  }
  for (const m of text.matchAll(/(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)/g)) {
    const name = m[1];
    const params = m[2].replace(/\s+/g, ' ').trim();
    if (!name.startsWith('_') && funcs.length < 7) {
      funcs.push(`${name}(${params.slice(0, 36)})`);
    }
  }
  for (const m of text.matchAll(/export\s+const\s+([A-Z][A-Z0-9_]{2,})/g)) {
    if (consts.length < 5) consts.push(m[1]);
  }
  if (consts.length === 0) {
    for (const m of text.matchAll(/const\s+([A-Z][A-Z0-9_]{3,})\s*=/g)) {
      if (consts.length < 4) consts.push(m[1]);
    }
  }

  const rlMatch = text.match(/RL\.([a-zA-Z0-9_]+)\s*=/g);
  const rlTags = rlMatch ? [...new Set(rlMatch.map((s) => s.replace(/\s*=$/, '')))].slice(0, 3) : [];

  const parts = [];
  if (classes.size) parts.push(`cls:${[...classes].slice(0, 3).join(',')}`);
  if (rlTags.length) parts.push(`ns:${rlTags.join(',')}`);
  if (consts.length) parts.push(`K:${consts.join(',')}`);
  if (funcs.length) parts.push(`fn:${funcs.join('; ')}`);
  return parts.length ? parts.join(' | ') : '(datos/config)';
}

function buildCompactMap() {
  const allWww = walkFiles(WWW_ROOT);
  const coreModules = [];
  const dataStoryFiles = [];
  let legacyCount = 0;

  for (const f of allWww) {
    if (f.rel.startsWith('js/legacy/')) {
      legacyCount++;
      continue;
    }
    if (f.rel.startsWith('vendor/')) continue;
    if (!/\.(js|html|json)$/i.test(f.rel)) continue;
    if (f.rel.startsWith('js/data/') || f.rel.startsWith('js/story/') || f.rel.startsWith('data/')) {
      dataStoryFiles.push(f);
    } else {
      coreModules.push(f);
    }
  }

  const lines = [];
  lines.push('# REDLINE: OMEGA — INDICE LIGERO DE REPO (SOLO ESTRUCTURA, ~2K TOKENS)');
  lines.push(`Repo: ${REPO_ROOT} | WWW: app/src/main/assets/www | Legacy omitidos: ${legacyCount} | Vendor: three.module.js`);
  lines.push('Root: AGENTS.md, PLAN_NOCTURNO.md, ESTADO_NOCTURNO.md, TASK_PLAN.md, build.gradle.kts, settings.gradle.kts');
  lines.push('');
  lines.push('## Modulos activos (core, engine, render, shaders, systems, textures, ui, vehicles, world)');

  for (const f of coreModules) {
    const kb = Math.max(1, Math.round(f.size / 1024));
    if (f.rel.endsWith('.js')) {
      const content = fs.readFileSync(f.full, 'utf8');
      const sum = extractJsSummary(content, f.rel);
      lines.push(`- ${f.rel} (${kb}KB) -> ${sum}`);
    } else {
      lines.push(`- ${f.rel} (${kb}KB)`);
    }
  }

  lines.push('');
  lines.push('## Datos y narrativa (no leer completos salvo necesidad puntual)');
  const dsList = dataStoryFiles.map((f) => `${f.rel}(${Math.round(f.size / 1024)}K)`).join(', ');
  lines.push(dsList);

  let mapText = lines.join('\n');
  // Garantizar tope ~1500-2200 tokens (~6200 chars máx)
  if (mapText.length > 6200) {
    const trimmed = [];
    let len = 0;
    for (const l of lines) {
      const shortL = l.length > 155 && l.startsWith('- ') ? l.slice(0, 152) + '...' : l;
      if (len + shortL.length + 1 > 6150) break;
      trimmed.push(shortL);
      len += shortL.length + 1;
    }
    mapText = trimmed.join('\n');
  }
  return { mapText, coreModules };
}

function main() {
  fs.mkdirSync(path.dirname(OUT_8K), { recursive: true });
  const { mapText, coreModules } = buildCompactMap();
  fs.writeFileSync(OUT_MAP, mapText, 'utf8');

  // Paquete de trabajo realista ~7K-8K tokens (~23.500 chars: mapa ligero + post_psp.js + ui_board.js)
  const activeWorkRel = [
    'js/render/post_psp.js',
    'js/ui/ui_board.js',
  ];
  const workChunks = [mapText];
  for (const rel of activeWorkRel) {
    const p = path.join(WWW_ROOT, rel);
    if (fs.existsSync(p)) {
      workChunks.push(`\n=== FILE: app/src/main/assets/www/${rel} ===\n` + fs.readFileSync(p, 'utf8'));
    }
  }
  const workTxt = workChunks.join('\n');
  fs.writeFileSync(OUT_8K, workTxt, 'utf8');

  // Paquete techo 35K (~33K-35K tokens -> ~107.000 chars con archivos activos reales + 3 agujas RULER)
  const ceilingChunks = [mapText];
  let totalChars = mapText.length;
  const preferredOrder = [
    'js/render/camera_psp.js',
    'js/engine/physics.js',
    'js/core/bus.js',
    'js/core/config.js',
    'js/render/post_psp.js',
    'js/render/renderer_psp.js',
    'js/shaders/car_paint.js',
    'js/shaders/wet_asphalt.js',
    'js/vehicles/vehicle_visuals.js',
    'js/vehicles/heroes/kael_sedan.js',
    'js/systems/nemesis_engine.js',
    'js/ui/hud.js',
  ];
  const seen = new Set();
  const candidates = [];
  for (const r of preferredOrder) {
    const found = coreModules.find((m) => m.rel === r);
    if (found) { candidates.push(found); seen.add(found.rel); }
  }
  for (const m of coreModules) {
    if (!seen.has(m.rel) && m.rel.endsWith('.js')) candidates.push(m);
  }
  for (const m of candidates) {
    const body = fs.readFileSync(m.full, 'utf8');
    const block = `\n=== FILE: app/src/main/assets/www/${m.rel} ===\n${body}`;
    if (totalChars + block.length > 98500) {
      if (totalChars < 93000) {
        const rem = 97000 - totalChars;
        ceilingChunks.push(block.slice(0, rem));
        totalChars += rem;
      }
      break;
    }
    ceilingChunks.push(block);
    totalChars += block.length;
  }

  const ceilingLines = ceilingChunks.join('\n').split('\n');
  const n = ceilingLines.length;
  ceilingLines.splice(Math.floor(n * 0.88), 0, '// [OMEGA_RULE_35K_C] PURSUIT_ESCALATION_THRESHOLD = 520;');
  ceilingLines.splice(Math.floor(n * 0.55), 0, '// [OMEGA_RULE_35K_B] DISTRICT_SECURE_CODE = "UMBRA-314";');
  ceilingLines.splice(Math.floor(n * 0.15), 0, '// [OMEGA_RULE_35K_A] DAMAGE_MULT_CONST = 3.85;');
  const ceilingTxt = ceilingLines.join('\n');
  fs.writeFileSync(OUT_35K, ceilingTxt, 'utf8');

  console.log(JSON.stringify({
    mapa_chars: mapText.length,
    mapa_est_tok: Math.round(mapText.length / 3.15),
    ctx_8k_chars: workTxt.length,
    ctx_8k_est_tok: Math.round(workTxt.length / 3.15),
    ctx_35k_chars: ceilingTxt.length,
    ctx_35k_est_tok: Math.round(ceilingTxt.length / 3.15),
  }, null, 2));
}

main();
