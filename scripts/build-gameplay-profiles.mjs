#!/usr/bin/env node
/** Audit the profiles used during feature preparation. Optional JSONL retains evidence per game. */
import {createWriteStream} from 'node:fs';
import {once} from 'node:events';
import {parseArgs} from 'node:util';
import {readCatalog} from './catalog-source.mjs';
import {extractGameplayProfile, GAMEPLAY_PROFILE_VERSION} from '../dist/gameplay-profiles.js';

const {values} = parseArgs({options:{
  out:{type:'string'},
  game:{type:'string',multiple:true,default:[]},
  help:{type:'boolean',default:false},
}});

if (values.help) {
  console.log('Usage: node scripts/build-gameplay-profiles.mjs [--out PATH] [--game GAME-ID ...]');
} else {
  const catalog = readCatalog();
  const games = Array.isArray(catalog) ? catalog : catalog.games;
  const ids = new Set(values.game);
  const selected = ids.size ? games.filter(game => ids.has(game.id)) : games;
  if (ids.size && selected.length !== ids.size) {
    const found = new Set(selected.map(game => game.id));
    throw new Error('Unknown game IDs: ' + [...ids].filter(id => !found.has(id)).join(', '));
  }
  const output = values.out && createWriteStream(values.out,{encoding:'utf8',flags:'wx'});
  let withEvidence = 0;
  let withCoreEvidence = 0;
  const byFactor = {};
  const byEvidenceKind = {};
  const byRole = {};
  const byTerm = new Map();
  const examples = [];

  function increment(table,key) { table[key] = (table[key] || 0) + 1; }
  try {
    for (const game of selected) {
      const {features} = extractGameplayProfile(game);
      if (features.length) withEvidence++;
      if (features.some(feature => feature.role === 'core')) withCoreEvidence++;
      for (const factor of new Set(features.map(feature => feature.factor))) increment(byFactor,factor);
      for (const {evidence, role} of features) {
        increment(byEvidenceKind,evidence.kind);
        increment(byRole,role);
      }
      for (const term of new Set(features.map(feature => feature.term))) byTerm.set(term,(byTerm.get(term) || 0) + 1);
      const row = {id:game.id, name:game.name, features};
      if (ids.size) examples.push(row);
      if (output && !output.write(JSON.stringify(row) + '\n')) await once(output,'drain');
    }
    if (output) {
      output.end();
      await once(output,'finish');
    }
  } catch (error) {
    output?.destroy();
    throw error;
  }

  const summary = {
    profileVersion:GAMEPLAY_PROFILE_VERSION,
    games:selected.length,
    withEvidence,
    withCoreEvidence,
    gamesByFactor:byFactor,
    featuresByEvidenceKind:byEvidenceKind,
    featuresByRole:byRole,
    gamesByTerm:Object.fromEntries([...byTerm].sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0]))),
    ...(examples.length ? {examples} : {}),
  };
  console.log(JSON.stringify(summary,null,2));
}
