#!/usr/bin/env node
// Detect drift between the English README and translated READMEs.
// Compares agent/platform count mentioned in each file. Translations that
// reference an outdated number signal stale copies that need updating.
//
// Run:  node scripts/check-readme-sync.js

const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');

function read(relPath) {
  return fs.readFileSync(path.join(root, relPath), 'utf8').replace(/\r\n/g, '\n');
}

// Count distinct AI platforms/agents referenced in a README.
// Matches patterns like "**Claude Code**", "### Claude", "- Cursor", etc.
function countAgents(text) {
  const agents = new Set();

  // Match bold platform names: **Name**
  for (const m of text.matchAll(/\*\*([^*]+)\*\*/g)) {
    const name = m[1].trim();
    if (name.length > 2 && name.length < 40) agents.add(name.toLowerCase());
  }

  // Match heading names: ### Name
  for (const m of text.matchAll(/^#{1,3}\s+(.+)$/gm)) {
    const name = m[1].trim().replace(/\*\*/g, '');
    if (name.length > 2 && name.length < 40) agents.add(name.toLowerCase());
  }

  // Match table row first column (adapter names)
  for (const m of text.matchAll(/^\|\s*([^|]+?)\s*\|/gm)) {
    const name = m[1].trim().replace(/\*\*/g, '');
    if (name.length > 2 && name.length < 40 && !name.match(/^(host|adapter|tier|file|platform|notes|layer)/i)) {
      agents.add(name.toLowerCase());
    }
  }

  return agents;
}

const english = read('README.md');
const englishCount = countAgents(english);

const translations = [
  { file: 'README.es.md', lang: 'Spanish' },
  { file: 'README.ko.md', lang: 'Korean' },
];

let failed = false;

for (const { file, lang } of translations) {
  try {
    const translated = read(file);
    const translatedCount = countAgents(translated);
    if (translatedCount.size !== englishCount.size) {
      console.error(`${lang} (${file}): agent count ${translatedCount.size} ≠ English ${englishCount.size}`);
      failed = true;
    }
  } catch (err) {
    if (err.code === 'ENOENT') {
      console.error(`${lang} (${file}): file not found`);
      failed = true;
    } else {
      throw err;
    }
  }
}

if (failed) {
  console.error('\nTranslated READMEs have drifted from English source. Update the translations.');
  process.exit(1);
}

console.log(`All ${translations.length} translation(s) match English agent count (${englishCount.size}).`);
