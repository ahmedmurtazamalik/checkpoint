import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {loadGameEmbeddings} from '../scripts/game-embeddings.mjs';
import {similarityRankingScore} from '../dist/similarity-scoring.js';
import { prepareGames, getRecommendations, scoreGames, factorSimilarities, similarityScore, matchesFilters, getFranchise, audienceScore, receptionScore, DEFAULT_WEIGHTS, PRESETS } from '../dist/similarity.js';
import { generateLayout } from '../dist/layout-worker.js';
import {normalize as packedNormalize} from '../server/packed-format.js';

const fixture=(id,name,tags,reviews=10000)=>({id,name,tags,genres:[],platforms:['Windows'],positive:Math.round(reviews*.9),negative:Math.round(reviews*.1),rating:90,popularity:.6,year:2020});

test('source spelling aliases share mechanics without counting duplicate evidence',()=>{
  const games=prepareGames([
    fixture('raw','Raw source',['Rogue-like','Rogue-lite','Point & Click','Soulslike']),
    fixture('canonical','Canonical',['Roguelike','Roguelite','Point and Click','Souls-like']),
    fixture('duplicates','Aliases repeated',['Rogue-like','Roguelike','Rogue-lite','Roguelite','Point & Click','Point and Click','Soulslike','Souls-like']),
  ]);
  for(const tag of ['Rogue-like','Rogue-lite','Point & Click','Soulslike'])assert.ok(games[0]._tags.includes(packedNormalize(tag)));
  for(const factor of Object.keys(DEFAULT_WEIGHTS)){
    assert.deepEqual(games[0]._vectors[factor].keys,games[1]._vectors[factor].keys);
    assert.deepEqual(games[0]._vectors[factor].values,games[1]._vectors[factor].values);
    assert.deepEqual(games[1]._vectors[factor].keys,games[2]._vectors[factor].keys);
    assert.deepEqual(games[1]._vectors[factor].values,games[2]._vectors[factor].values);
  }
  assert.equal(matchesFilters(games[0],{genres:['Roguelike']}),true);
  assert.equal(matchesFilters(games[1],{genres:['Rogue-like']}),true);
});

test('audience preference meaningfully reorders equally similar games without changing similarity',()=>{
  const tags=['Metroidvania','Difficult','Exploration','2D Platformer'];
  const games=prepareGames([fixture('q','Query',tags),fixture('n','Niche',tags,500),fixture('p','Popular',tags,80000)]);
  assert.equal(similarityScore(games[0],games[1]),similarityScore(games[0],games[2]));
  assert.ok(Math.abs(scoreGames(games[0],games[1],DEFAULT_WEIGHTS,0).score-scoreGames(games[0],games[2],DEFAULT_WEIGHTS,0).score)<.01);
  const ratio=scoreGames(games[0],games[2]).score/scoreGames(games[0],games[1]).score;
  assert.ok(ratio>1.10&&ratio<1.30,'audience should order peers without overwhelming content');
  assert.equal(similarityRankingScore(.40,1,.75,1),similarityRankingScore(.40,0,.75,1));
  assert.ok(similarityRankingScore(.70,0,.75,1)>similarityRankingScore(.40,1,.75,1));
});

test('generic Action and overlapping humor labels are not combat or story evidence',()=>{
  const games=prepareGames([
    fixture('a','Open-world A',['Action','Open World','Comedy','Funny','Dark Humor']),
    fixture('b','Open-world B',['Action','Open World','Comedy','Funny','Dark Humor']),
  ]);
  const factors=factorSimilarities(games[0],games[1]);
  assert.equal(factors.combat,0);
  assert.equal(factors.story,0);
  assert.ok(factors.atmosphere>0);
  assert.ok(similarityScore(games[0],games[1])<.4,'related broad labels give limited evidence');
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
  const source=readCatalog();
  const catalog=Array.isArray(source)?source:source.games;
  const games=prepareGames(catalog,{embeddings:loadGameEmbeddings(catalog)?.index});
  assert.ok(games.length>=30000,`expanded catalog should have at least 30,000 games, got ${games.length}`);
  const query=games.find(g=>g.name==='Hollow Knight');
  const results=getRecommendations(query,games,{},5000);
  const rank=part=>results.findIndex(r=>r.game.name.toLowerCase().includes(part.toLowerCase()));
  for(const title of ['Nine Sols','Blasphemous','Ori and','ENDER LILIES'])assert.ok(rank(title)>=0&&rank(title)<8,`${title} should appear in first eight, observed ${rank(title)}`);
  assert.ok(rank('Vigil')>rank('Blasphemous'));
  assert.ok(rank('Islets')>rank('Nine Sols'));
  assert.ok(!results.some(r=>getFranchise(r.game)==='Hollow Knight'));
  const keys=results.map(r=>getFranchise(r.game)).filter(Boolean);
  assert.equal(new Set(keys).size,keys.length);
  // A console game's secondary stealth sequences must not outweigh its core
  // platforming/exploration and boss challenge when metadata crosses sources.
  const dread=games.find(g=>g.name==='Metroid Dread');
  assert.ok(dread,'console benchmark is present');
  const dreadMatches=getRecommendations(dread,games,{},100);
  assert.ok(dreadMatches.slice(0,2).every(r=>r.game._tags.includes('metroidvania')));
  const ori=dreadMatches.findIndex(r=>/^Ori and/.test(r.game.name));
  const metalGear=dreadMatches.findIndex(r=>r.game.name==='Metal Gear Solid');
  assert.ok(ori>=0&&(metalGear<0||ori<metalGear),'core traversal should precede a secondary stealth match');
  const bully=games.find(g=>g.id==='steam-12200'), goat=games.find(g=>g.id==='steam-265930');
  assert.ok(bully&&goat,'the reported cross-genre mismatch is present');
  const matches=getRecommendations(bully,games,{},24);
  assert.ok(!matches.some(result=>result.game===goat),'shared comedy and an open world should not produce a top Bully match');
  for(const name of [/^Sleeping Dogs/,/^Yakuza 0/]){
    const peer=games.find(g=>name.test(g.name));
    assert.ok(peer&&scoreGames(bully,peer).score>scoreGames(bully,goat).score);
  }
});

test('fixed benchmark: Metroidvania neighborhoods retain bridges after catalog growth',()=>{
  const source=readCatalog();
  const games=prepareGames(Array.isArray(source)?source:source.games);
  // Keep the original isolation benchmark fixed: adding hundreds of new
  // Metroidvanias changes top-20 neighborhood density even with the same model.
  // Features still use document frequencies from the complete expanded catalog.
  const baseline=JSON.parse(fs.readFileSync(new URL('./fixtures/metroidvania-baseline.json',import.meta.url),'utf8'));
  const candidateIds=new Set(baseline.candidateIds),queryIds=new Set(baseline.queryIds);
  const candidates=games.filter(game=>candidateIds.has(game.id));
  const metroidvanias=games.filter(game=>queryIds.has(game.id));
  assert.equal(candidates.length,baseline.candidateIds.length);
  assert.equal(metroidvanias.length,baseline.queryIds.length);
  // Check actual retrieval, before projection. An isolated genre-only graph
  // cannot be repaired by changing UMAP or manually repositioning its island.
  let bridges=0;
  for(const game of metroidvanias) {
    const neighbors=candidates.filter(other=>other!==game)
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


test('console audience evidence works without invented Steam reviews or reception',()=>{
  const consoleGame={id:'console',name:'A console game',audience:{source:'wikidata-sitelinks',score:.8},platforms:['PlayStation 4'],rating:null};
  assert.equal(audienceScore(consoleGame),.8);
  assert.equal(audienceScore({popularity:null}),.5);
  assert.equal(receptionScore(consoleGame),.75);
  assert.equal(matchesFilters(consoleGame,{platform:'playstation'}),true);
  assert.equal(matchesFilters(consoleGame,{platform:'pc'}),false);
  assert.equal(matchesFilters(consoleGame,{minRating:70}),false);
  assert.equal(matchesFilters({platforms:['macOS']},{platform:'macos'}),true);
  assert.equal(matchesFilters({platforms:['Nintendo Switch']},{platform:'nintendo'}),true);
  assert.equal(matchesFilters({platforms:['Sega Genesis']},{platform:'nintendo'}),false);
  assert.equal(matchesFilters({platforms:['SNES']},{platform:'nintendo'}),true);
  assert.equal(matchesFilters({platforms:['Xbox Series X/S']},{platform:'xbox'}),true);
});
