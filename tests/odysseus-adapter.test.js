#!/usr/bin/env node
// Smoke test for the Odysseus adapter. The adapter is a JSON preset file
// that users can import into Odysseus's Preset system.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const PRESET = 'odysseus-preset.json';
const DOCS = 'docs/odysseus-setup.md';

const RULE_INVARIANTS = [
  'lazy senior',
  'input validation at trust boundaries',
  'naive heuristic',
  'ONE runnable check',
];

function read(relPath) {
  return fs.readFileSync(path.join(root, relPath), 'utf8');
}

test('Odysseus preset file exists and is valid JSON', () => {
  assert.ok(fs.existsSync(path.join(root, PRESET)), `${PRESET} must exist`);
  const content = read(PRESET);
  assert.doesNotThrow(() => JSON.parse(content), 'must be valid JSON');
});

test('Odysseus preset has required fields', () => {
  const preset = JSON.parse(read(PRESET));
  assert.ok(preset.name, 'preset must have a name');
  assert.ok(preset.description, 'preset must have a description');
  assert.ok(preset.system_prompt, 'preset must have a system_prompt');
});

test('Odysseus preset carries the ponytail rules', () => {
  const preset = JSON.parse(read(PRESET));
  for (const phrase of RULE_INVARIANTS) {
    assert.ok(preset.system_prompt.includes(phrase), `system_prompt missing rule invariant: "${phrase}"`);
  }
});

test('Odysseus setup docs exist', () => {
  assert.ok(fs.existsSync(path.join(root, DOCS)), `${DOCS} must exist`);
  const docs = read(DOCS);
  assert.ok(docs.includes('Odysseus'), 'docs must mention Odysseus');
  assert.ok(docs.includes('odysseus-preset.json'), 'docs must reference the preset file');
});
