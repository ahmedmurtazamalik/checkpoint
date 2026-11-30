import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {test} from 'node:test';
import {FACTORS,DEFAULT_WEIGHTS,prepareGames,similarityScore,getRecommendations,getFranchise} from '../dist/similarity.js';
import {createRuntime} from '../server/runtime.js';
import {SEEDS,loadGames,evaluate} from '../scripts/evaluate-similarity.mjs';

const fixture=(id,tags,extra={})=>({id,name:`Fixture ${id}`,tags,genres:[],platforms:['Windows'],year:2020,positive:9000,negative:1000,rating:90,popularity:.6,...extra});
const only=factor=>Object.fromEntries(FACTORS.map(name=>[name,name===factor?100:0]));
const term=(game,factor,key)=>game._terms[factor].find(entry=>entry.key===key);

test('a label most of the catalog carries weighs less than a distinctive one',()=>{
  // 40 puzzle games and three tennis games: sharing Tennis says far more.
  const filler=Array.from({length:40},(_,index)=>fixture(`puzzle-${index}`,['Puzzle',index%2?'Logic':'Hidden Object']));
  const games=prepareGames([fixture('query',['Puzzle','Tennis']),fixture('common',['Puzzle','Fishing']),fixture('distinctive',['Tennis','Golf']),...filler]);
  const [query,common,distinctive]=games;
  assert.ok(term(query,'gameplay','tag:tennis').value>term(query,'gameplay','tag:puzzle').value*2,'the rare label dominates the query vector');
  assert.ok(similarityScore(query,distinctive,only('gameplay'))>similarityScore(query,common,only('gameplay')),'the distinctive shared label ranks first');
  assert.deepEqual(getRecommendations(query,games,{weights:only('gameplay'),popularityWeight:0},2).map(result=>result.game.id)[0],'distinctive');
});

test('a factor block is weighted by the evidence it holds, not always as a full unit',()=>{
  const games=prepareGames([
    fixture('query',['Metroidvania','Souls-like','Hack and Slash','Dungeon Crawler','Story Rich']),
    fixture('mechanics',['Metroidvania','Souls-like','Hack and Slash','Dungeon Crawler']),
    fixture('one-label',['Visual Novel','Story Rich']),
  ]);
  const [query,mechanics,oneLabel]=games;
  for(const game of games)for(const factor of FACTORS){
    const {mass,values}=game._vectors[factor];
    assert.ok(mass>=0&&mass<1,'a block never reaches unit mass');
    assert.ok(Math.abs(mass-values.reduce((sum,value)=>sum+value*value,0))<1e-15,'mass is the squared length of the stored values');
  }
  assert.ok(query._vectors.gameplay.mass>query._vectors.story.mass*2,'four specific mechanics outweigh one story label');
  // Equal slider positions: the well-described block decides the match.
  const equal={...only('gameplay'),story:100};
  assert.ok(similarityScore(query,mechanics,equal)>similarityScore(query,oneLabel,equal));
  // The sliders still decide: with gameplay off, only the story match remains.
  assert.ok(similarityScore(query,oneLabel,only('story'))>0);
  assert.equal(similarityScore(query,mechanics,only('story')),0);
  const self=prepareGames([fixture('a',['Metroidvania','Souls-like','Roguelike']),fixture('b',['Metroidvania','Souls-like','Roguelike'])]);
  assert.ok(Math.abs(similarityScore(self[0],self[1])-1)<1e-9,'identical, well-corroborated records still score one');
});

test('console source genre claims add discounted evidence without changing display tags',()=>{
  const consoleGame=(id,tags,originalGenres)=>fixture(id,tags,{steamId:null,positive:null,negative:null,rating:null,source:{name:'Wikidata',originalGenres}});
  const games=prepareGames([
    consoleGame('claimed',['Action RPG','Melee'],['soulslike','action role-playing game','dark fantasy video game','an unmapped label']),
    fixture('tagged',['Souls-like','Action RPG','Dark Fantasy','Melee']),
    consoleGame('plain',['Action RPG','Melee'],['action role-playing game']),
  ]);
  const [claimed,tagged,plain]=games;
  assert.deepEqual(claimed.tags,['Action RPG','Melee'],'reviewed display tags are untouched');
  assert.ok(term(claimed,'gameplay','tag:souls like'),'a source genre claim enters the model');
  assert.ok(term(claimed,'atmosphere','tag:dark fantasy'));
  assert.ok(!claimed._terms.gameplay.some(entry=>/unmapped/.test(entry.key)),'labels outside the translation table are ignored');
  assert.ok(term(claimed,'gameplay','tag:souls like').value<term(claimed,'gameplay','tag:action rpg').value,'a claim counts less than a reviewed tag');
  assert.equal(claimed._terms.gameplay.filter(entry=>entry.key==='tag:action rpg').length,1,'a claim the tags already state is not counted twice');
  assert.ok(!term(plain,'gameplay','tag:souls like'));
  assert.ok(similarityScore(tagged,claimed)>similarityScore(tagged,plain),'the claim connects a sparse console record to its tagged peers');
  assert.equal(getRecommendations(tagged,games,{popularityWeight:0},1)[0].game.id,'claimed');
});

test('title-derived series keep one representative and never recommend another edition of the selection',()=>{
  const tags=['Racing','Driving','Arcade'],named=(id,name,extra={})=>fixture(id,tags,{name,...extra});
  const umbrella=Array.from({length:6},(_,index)=>named(`brand-${index}`,`Brand Saga: ${['Dawn','Dusk','Storm','Ember','Tide','Frost'][index]}`));
  const games=prepareGames([
    named('query','Gravel Stars'),
    named('first','Rally Kings'),named('second','Rally Kings 2',{positive:90000}),named('third','Rally Kings III: Night Stages'),named('spin-off','Rally Kings: Dirt Days'),
    named('edition','Rally Kings - Definitive Edition'),
    named('owned','Mud League',{franchise:'Mud League'}),named('owned-sequel','Mud League 2'),
    named('lookalike','Rally Kingdom'),named('brand','Brand Saga'),...umbrella,
  ]);
  const byId=Object.fromEntries(games.map(game=>[game.id,game]));
  for(const id of ['first','second','third','spin-off','edition'])assert.equal(byId[id]._series,'title:rally kings',`${id} belongs to the inferred series`);
  assert.equal(byId['owned-sequel']._series,'mud league','an untagged sequel joins the one source franchise its title matches');
  assert.equal(getFranchise(byId['owned-sequel']),null,'inference never changes the displayed franchise');
  assert.equal(byId.lookalike._series,'','a different title is not a sequel');
  assert.ok(umbrella.every(game=>game._series===''),'many unnumbered subtitles mark a brand umbrella, not one series');
  assert.equal(byId.first._title,byId.edition._title,'edition wording does not make a different game');
  assert.notEqual(byId.first._title,byId.second._title);
  // Names outside the Latin alphabet keep their identity; only a number or
  // symbol in common must never merge two games.
  const world=prepareGames([named('q','Gravel Stars'),named('zh-a','幻想三国志2'),named('zh-b','明星志願2'),named('ja-a','風色幻想 3'),named('ja-b','富甲天下 3'),named('sym-a','100$'),named('sym-b','€100'),
    named('ru-a','Дорога домой'),named('ru-b','Дорога домой 2'),named('accent-a','Pokémon Réseau'),named('accent-b','Pokemon Reseau: Definitive Edition')]);
  const w=Object.fromEntries(world.map(game=>[game.id,game]));
  assert.notEqual(w['zh-a']._title,w['zh-b']._title,'different non-Latin titles are different games');
  assert.notEqual(w['ja-a']._title,w['ja-b']._title);
  assert.ok(w['zh-a']._title.length>1&&!w['zh-a']._series&&!w['ja-a']._series&&!w['ja-b']._series,'a shared trailing number is not a series');
  assert.equal(w['sym-a']._title,'','a title with no letters carries no identity');
  assert.match(w['ru-a']._series,/^title:дорога дом/);assert.equal(w['ru-b']._series,w['ru-a']._series,'numbered sequels are recognized in any script');
  assert.equal(w['accent-a']._title,w['accent-b']._title,'accents and edition wording do not split one game');
  const worldResults=getRecommendations(w.q,world,{},30).map(result=>result.game.id);
  for(const id of ['zh-a','zh-b','ja-a','ja-b','sym-a','sym-b'])assert.ok(worldResults.includes(id),`${id} stays discoverable`);
  assert.ok(getRecommendations(w['zh-a'],world,{},30).some(result=>result.game.id==='zh-b'),'an unrelated game sharing only a number is still recommended');
  const results=getRecommendations(byId.query,games,{},30).map(result=>result.game.id);
  assert.deepEqual(results.filter(id=>byId[id]._series==='title:rally kings'),['second'],'the strongest installment represents the series');
  assert.equal(results.filter(id=>id.startsWith('owned')).length,1);
  assert.equal(results.filter(id=>id.startsWith('brand')).length,7,'umbrella titles stay individually discoverable');
  assert.equal(getRecommendations(byId.query,games,{diversifyFranchises:false},30).length,games.length-1,'diversification stays optional');
  const forEdition=getRecommendations(byId.edition,games,{},30).map(result=>result.game.id);
  assert.ok(!forEdition.includes('first'),'the same game under another edition name is excluded');
  assert.ok(getRecommendations(byId.edition,games,{includeFranchise:true,diversifyFranchises:false},30).some(result=>result.game.id==='first'),'explicitly including the franchise restores it');
});

test('real catalog: packed index matches the reference for every evaluation seed and each factor alone',async()=>{
  const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
  const config=JSON.parse(await fs.readFile(path.join(root,'server/runtime-config.json'),'utf8'));
  const runtime=await createRuntime(config,async pathname=>{try{return new Response(await fs.readFile(path.join(root,'dist/client',pathname)));}catch{return new Response('Not found',{status:404});}});
  const games=loadGames(),byId=new Map(games.map(game=>[game.id,game]));
  assert.equal(runtime.stats.count,games.length);
  const bully=byId.get('steam-12200');
  const bullyMatches=getRecommendations(bully,games,{},24).map(result=>result.game.id);
  assert.ok(bullyMatches.includes('steam-1030840'),'Bully still finds the story-led action of Mafia: Definitive Edition');
  assert.ok(!bullyMatches.includes('steam-265930'),'shared humor and open-world tags alone do not prioritize Goat Simulator');
  const packedBully=await runtime.recommendations({id:bully.id,limit:24});
  assert.deepEqual(packedBully.results.map(result=>result.game.id),bullyMatches);
  const solo=FACTORS.map(factor=>({weights:only(factor)}));
  const extremes=FACTORS.flatMap(factor=>[{weights:{...DEFAULT_WEIGHTS,[factor]:0}},{weights:{...DEFAULT_WEIGHTS,[factor]:100}}]);
  const FULL=6; // seeds that also run every factor at 0 and at 100
  let compared=0;
  for(const [position,seed] of SEEDS.entries()){
    const query=byId.get(seed.id);assert.ok(query,`evaluation seed ${seed.name} is present`);
    // Every seed: defaults, audience extremes, no diversification and each
    // factor alone. The first seeds add each factor at 0 and at 100.
    const options=[{},{popularityWeight:0},{popularityWeight:1},{diversifyFranchises:false},...solo,...(position<FULL?extremes:[])];
    for(const option of options){
      const expected=getRecommendations(query,games,option,24),actual=await runtime.recommendations({id:query.id,...option,limit:24});
      assert.deepEqual(actual.results.map(result=>result.game.id),expected.map(result=>result.game.id),`${seed.name}: ordering ${JSON.stringify(option)}`);
      actual.results.forEach((result,index)=>{
        // Both implementations rank from identical float32-precision inputs.
        assert.ok(Math.abs(result.score-expected[index].score)<1e-12,`${seed.name}: score`);
        assert.ok(Math.abs(result.similarity-expected[index].similarity)<1e-12,`${seed.name}: similarity`);
        assert.deepEqual(result.reasons,expected[index].reasons,`${seed.name}: explanations`);
      });
      compared++;
    }
  }
  assert.equal(compared,SEEDS.length*(4+FACTORS.length)+FULL*FACTORS.length*2);
});

test('real catalog: evaluation quality stays above the pre-improvement baseline',()=>{
  // Quick mode reads the tuned seeds and a fixed aggregate sample only.
  // Baseline (model 2026-11-20.1): on-target@12 0.326, found@24 0.393,
  // lead-tag coverage 0.641, same-series 0.036, duplicate editions 0.017.
  const {summary}=evaluate({quick:true}),tuned=summary.seeds.tuned.default,steam=summary.aggregate.steam.default,other=summary.aggregate.other.default;
  assert.ok(tuned.onTargetAt12>=.39,`expected neighbours fill the first dozen (${tuned.onTargetAt12.toFixed(3)})`);
  assert.ok(tuned.recallAt24>=.46,`expected neighbours are found in 24 results (${tuned.recallAt24.toFixed(3)})`);
  assert.ok(steam.leadTagCoverage>=.66,`results keep the selection's leading tags (${steam.leadTagCoverage.toFixed(3)})`);
  assert.ok(steam.sameSeriesShare<=.02,`series are not repeated (${steam.sameSeriesShare.toFixed(3)})`);
  assert.ok(steam.duplicateEditionShare<=.008,`editions are not repeated (${steam.duplicateEditionShare.toFixed(3)})`);
  assert.ok(steam.lowEvidenceShare<=.01&&other.lowEvidenceShare<=.3,'low-evidence results stay rare');
});
