#!/usr/bin/env node
// Smoke test for the Trae IDE adapter. Trae uses .trae/rules/*.md with
// YAML frontmatter. The adapter must carry alwaysApply and the full ruleset
// from AGENTS.md.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const ADAPTER = '.trae/rules/ponytail.md';

const RULE_INVARIANTS = [
  'lazy senior',
  'input validation at trust boundaries',
  'naive heuristic',
  'ONE runnable check',
];

function read(relPath) {
  return fs.readFileSync(path.join(root, relPath), 'utf8');
}

test('Trae adapter file exists', () => {
  assert.ok(fs.existsSync(path.join(root, ADAPTER)), `${ADAPTER} must exist`);
});

test('Trae adapter has alwaysApply frontmatter', () => {
  const content = read(ADAPTER);
  assert.match(content, /^---\n/, 'must start with YAML frontmatter');
  assert.match(content, /alwaysApply:\s*true/, 'must set alwaysApply: true');
  assert.match(content, /---\n[\s\S]*?---\n/, 'must have closing frontmatter delimiter');
});

test('Trae adapter carries the ponytail rules', () => {
  const content = read(ADAPTER);
  for (const phrase of RULE_INVARIANTS) {
    assert.ok(content.includes(phrase), `adapter missing rule invariant: "${phrase}"`);
  }
});

test('Trae adapter rules match AGENTS.md', () => {
  const agents = read('AGENTS.md').replace(/\n\n\(Yes, this file also applies[\s\S]*?\)\n?$/, '').trim();
  const adapter = read(ADAPTER).replace(/^---\n[\s\S]*?\n---\n*/, '').trim();
  assert.equal(adapter, agents, 'adapter body must match AGENTS.md (minus frontmatter)');
});
