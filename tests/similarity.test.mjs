import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import { prepareGames, getRecommendations, scoreGames, similarityScore, matchesFilters, getFranchise, DEFAULT_WEIGHTS, PRESETS } from '../dist/similarity.js';
import { generateLayout } from '../dist/layout-worker.js';

const fixture=(id,name,tags,reviews=10000)=>({id,name,tags,genres:[],platforms:['Windows'],positive:Math.round(reviews*.9),negative:Math.round(reviews*.1),rating:90,popularity:.6,year:2020});

test('audience preference meaningfully reorders equally similar games without changing similarity',()=>{
  const tags=['Metroidvania','Difficult','Exploration','2D Platformer'];
  const games=prepareGames([fixture('q','Query',tags),fixture('n','Niche',tags,500),fixture('p','Popular',tags,80000)]);
  assert.equal(similarityScore(games[0],games[1]),similarityScore(games[0],games[2]));
  assert.ok(Math.abs(scoreGames(games[0],games[1],DEFAULT_WEIGHTS,0).score-scoreGames(games[0],games[2],DEFAULT_WEIGHTS,0).score)<.01);
  assert.ok(scoreGames(games[0],games[2]).score>scoreGames(games[0],games[1]).score*1.7);
});

test('changing active factors changes the retrieved nearest game',()=>{
  const games=prepareGames([
    fixture('q','Query',['Metroidvania','Souls-like','Difficult','Dark Fantasy','Hand-drawn']),
    fixture('mechanics','Mechanical match',['Metroidvania','Souls-like','Difficult','Sci-fi','3D']),
    fixture('mood','Mood match',['Visual Novel','Relaxing','Dark Fantasy','Hand-drawn']),
  ]);
  const only=f=>Object.fromEntries(Object.keys(DEFAULT_WEIGHTS).map(key=>[key,key===f?100:0]));
  assert.equal(getRecommendations(games[0],games,{weights:only('gameplay'),popularityWeight:0},1)[0].game.id,'mechanics');
  assert.equal(getRecommendations(games[0],games,{weights:only('atmosphere'),popularityWeight:0},1)[0].game.id,'mood');
});

test('franchise installments are excluded and filter bounds apply',()=>{
  const games=prepareGames([
    fixture('a','Hollow Knight',['Metroidvania','Singleplayer']),
    fixture('b','Hollow Knight: Silksong',['Metroidvania','Singleplayer']),
    fixture('c','Other Game',['Metroidvania','Singleplayer']),
  ]);
  assert.equal(getFranchise(games[0]),getFranchise(games[1]));
  assert.deepEqual(getRecommendations(games[0],games).map(r=>r.game.id),['c']);
  assert.equal(matchesFilters(games[2],{platform:'linux'}),false);
  assert.equal(matchesFilters(games[2],{minYear:2021}),false);
  assert.equal(matchesFilters(games[2],{minRating:91}),false);
  assert.equal(matchesFilters(games[2],{platform:'windows',minYear:2020,minRating:90}),true);
});

test('real catalog: established Hollow Knight matches precede small-audience matches',()=>{
  const source=JSON.parse(fs.readFileSync(new URL('../dist/data/games.json',import.meta.url),'utf8'));
  const games=prepareGames(Array.isArray(source)?source:source.games);
  assert.equal(games.length,5000);
  const query=games.find(g=>g.name==='Hollow Knight');
  const results=getRecommendations(query,games,{},5000);
  const rank=part=>results.findIndex(r=>r.game.name.toLowerCase().includes(part.toLowerCase()));
  for(const title of ['Nine Sols','Blasphemous','Ori and','ENDER LILIES'])assert.ok(rank(title)>=0&&rank(title)<8,`${title} should appear in first eight, observed ${rank(title)}`);
  assert.ok(rank('Vigil')>rank('Blasphemous'));
  assert.ok(rank('Islets')>rank('Nine Sols'));
  assert.ok(!results.some(r=>getFranchise(r.game)==='Hollow Knight'));
  const keys=results.map(r=>getFranchise(r.game)).filter(Boolean);
  assert.equal(new Set(keys).size,keys.length);
});

test('real catalog: Metroidvania neighborhoods preserve bridges to shared mechanics',()=>{
  const source=JSON.parse(fs.readFileSync(new URL('../dist/data/games.json',import.meta.url),'utf8'));
  const games=prepareGames(Array.isArray(source)?source:source.games);
  const metroidvanias=games.filter(game=>game._tags.includes('metroidvania'));
  // Check actual retrieval, before projection. An isolated genre-only graph
  // cannot be repaired by changing UMAP or manually repositioning its island.
  let bridges=0;
  for(const game of metroidvanias) {
    const neighbors=games.filter(other=>other!==game)
      .map(other=>({game:other,similarity:similarityScore(game,other)}))
      .sort((a,b)=>b.similarity-a.similarity).slice(0,20);
    bridges+=neighbors.filter(other=>!other.game._tags.includes('metroidvania')).length;
  }
  const fraction=bridges/(metroidvanias.length*20);
  assert.ok(fraction>.03,`shared mechanics should bridge subgenres (${(fraction*100).toFixed(1)}% of nearest neighbors)`);
});

test('weighted worker rebuild changes geometry and remains deterministic',()=>{
  const games=prepareGames(Array.from({length:45},(_,i)=>fixture(`g${i}`,`Game ${i}`,[
    ...(i%3===0?['Metroidvania','Difficult']:i%3===1?['Visual Novel','Story Rich']:['Strategy','Turn-Based Tactics']),
    ...(i%2===0?['Dark Fantasy','Hand-drawn']:['Sci-fi','Realistic']),
  ])));
  const first=generateLayout(games,DEFAULT_WEIGHTS);
  const second=generateLayout(games,PRESETS.atmosphere,first.positions);
  const again=generateLayout(games,DEFAULT_WEIGHTS);
  assert.deepEqual(first.positions,again.positions);
  assert.equal(Object.keys(first.positions).length,games.length);
  const movement=games.reduce((sum,g)=>sum+Math.hypot(first.positions[g.id][0]-second.positions[g.id][0],first.positions[g.id][1]-second.positions[g.id][1]),0)/games.length;
  assert.ok(movement>15,`weights should change geometry (${movement.toFixed(1)})`);
  assert.ok(Object.values(second.positions).flat().every(Number.isFinite));
});
