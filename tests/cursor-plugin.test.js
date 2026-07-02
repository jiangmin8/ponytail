#!/usr/bin/env node
// Smoke test for the Cursor adapter. Cursor uses .cursor/rules/*.mdc files
// for always-on project rules.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const ADAPTER = '.cursor/rules/ponytail.mdc';

const RULE_INVARIANTS = [
  'lazy senior',
  'input validation at trust boundaries',
  'naive heuristic',
  'ONE runnable check',
];

function read(relPath) {
  return fs.readFileSync(path.join(root, relPath), 'utf8');
}

function stripFrontmatter(text) {
  return text.replace(/^---\n[\s\S]*?\n---\n*/, '').trim();
}

test('Cursor adapter file exists', () => {
  assert.ok(fs.existsSync(path.join(root, ADAPTER)), `${ADAPTER} must exist`);
});

test('Cursor adapter carries the ponytail rules', () => {
  const content = read(ADAPTER);
  for (const phrase of RULE_INVARIANTS) {
    assert.ok(content.includes(phrase), `adapter missing rule invariant: "${phrase}"`);
  }
});

test('Cursor adapter rules match AGENTS.md', () => {
  const agents = read('AGENTS.md').replace(/\n\n\(Yes, this file also applies[\s\S]*?\)\n?$/, '').trim();
  const adapter = stripFrontmatter(read(ADAPTER));
  assert.equal(adapter, agents, 'adapter body must match AGENTS.md');
});
