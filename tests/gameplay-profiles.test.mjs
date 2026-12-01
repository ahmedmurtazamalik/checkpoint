import assert from 'node:assert/strict';
import {test} from 'node:test';
import {extractGameplayProfile} from '../dist/gameplay-profiles.js';
import {readCatalog} from '../scripts/catalog-source.mjs';

const features = game => extractGameplayProfile(game).features;
const matches = (values, term, factor) => values.find(feature => feature.term === term && feature.factor === factor);

test('negated mechanics, comparisons and display prose do not become gameplay facts', () => {
  const values = features({
    tags:['Action','Adventure','Singleplayer'],
    name:'The Greatest Flight and Farming Simulator',
    description:"Unlike the previous game, you can’t build your own base. It is often compared to a game where you grind rails. Choose your own goals.",
    discoveryDescription:'Harvest crops, manage hunger and train military units.',
  });

  assert.equal(matches(values,'freely chosen sandbox goals','gameplay').evidence.text,'Choose your own goals');
  assert.ok(!values.some(feature => /base|skating|crops|survival|production/.test(feature.term)));
  assert.ok(!values.some(feature => feature.factor === 'combat'), 'generic action alone describes no combat loop');
  assert.deepEqual(features({id:'missing-publisher-prose', description:'1999 video game', tags:['Action']}), []);
});

test('a corrected DLC profile uses its documented mechanics in place of inherited prose', () => {
  const values = features({
    description:'Build your own base and harvest resources.',
    steamProductReview:{playEvidence:{summary:'Choose your own goals.',url:'https://example.com/manual',section:'Rules'}},
  });
  assert.equal(matches(values,'freely chosen sandbox goals','gameplay').evidence.url,'https://example.com/manual');
  assert.ok(!values.some(feature => /base|resources/.test(feature.term)));
});

test('only current reviewed tags count and optional co-op stays secondary', () => {
  const values = features({
    steamId:1234,
    tags:['Base Building','Co-op'],
    categories:['Online Co-op','Steam Achievements'],
    description:'The optional co-op mode lets you work together to survive.',
    gameplayEnrichment:{evidence:[
      {tag:'Base building',excerpt:'base building',sourceUrl:'https://example.com/source',section:'Gameplay'},
      {tag:'Metroidvania',excerpt:'Metroidvania',sourceUrl:'https://example.com/removed',section:'Genre'},
    ]},
  });

  assert.equal(matches(values,'building shelters and bases','gameplay').evidence.url,'https://example.com/source');
  assert.equal(matches(values,'building shelters and bases','gameplay').evidence.kind,'reviewed-tag');
  assert.equal(matches(values,'optional cooperative mode','gameplay').role,'secondary');
  assert.equal(matches(values,'cooperative interdependent play','gameplay').role,'secondary');
  assert.ok(!values.some(feature => feature.family === 'exploration structure'));
});

test('tag-only narrative action needs an explicit third-person label', () => {
  const base = ['Open World','Story Rich','Action-Adventure'];
  const match = game => matches(features(game),'story led action in an open area','gameplay');
  assert.equal(match({tags:[...base,'Isometric','Top-Down']}), undefined);
  assert.equal(match({tags:[...base,'Third Person']}).evidence.kind, 'tag-combination');
  assert.equal(match({description:'Move across the city in this open-world action adventure.'}).evidence.kind, 'source-description');
});

test('open-world driving requires affirmative play evidence or a foreground driving combination', () => {
  const match=(game,factor='gameplay')=>matches(features(game),'driving freely through an open world',factor);
  assert.equal(match({tags:['Open World','Racing','Driving']},'exploration').evidence.kind,'tag-combination');
  assert.equal(match({description:'An open-world action driving game.'}).evidence.kind,'source-description');
  assert.equal(match({description:'An optional open-world racing mode.'}).role,'secondary');
  assert.equal(match({description:'Unlike an open-world racing game, this game has fixed tracks.'}),undefined);
  assert.equal(match({tags:['Racing','Driving','Arcade','Multiplayer','Open World']}),undefined);
  assert.equal(match({tags:['Open World','Adventure','Driving']}),undefined);
});

test('narrative role-playing profiles require a supported combination of mechanics and story', () => {
  const match=tags=>matches(features({tags}),'narrative choices in role playing','story');
  assert.equal(match(['RPG','CRPG','Story Rich','Choices Matter']).evidence.kind,'tag-combination');
  assert.equal(match(['RPG','Dice','Tabletop','Narrative']).role,'core');
  assert.equal(match(['RPG','CRPG','Story Rich']),undefined);
  assert.equal(match(['RPG','Dice','Tabletop']),undefined);
});

test('real catalog: profiles separate narrative action, physics toys, and traversal', () => {
  const catalog = readCatalog();
  const games = new Map((Array.isArray(catalog) ? catalog : catalog.games).map(game => [game.id, game]));
  const get = id => features(games.get(id));
  const bully = get('steam-12200');
  const goat = get('steam-265930');
  const yakuza = get('steam-638970');
  const dread = get('wikidata-Q17006956');
  const coop = get('steam-1426210');

  assert.equal(matches(goat,'physics experimentation and destruction','gameplay').role,'core');
  assert.equal(matches(goat,'score chasing','challenge').role,'core');
  assert.equal(matches(goat,'optional cooperative mode','gameplay').role,'secondary');
  assert.equal(matches(goat,'story led action in an open area','gameplay'),undefined);
  assert.equal(matches(goat,'skating tricks and lines','gameplay'),undefined);
  assert.equal(matches(bully,'school and coming of age setting','story').role,'core');
  assert.equal(matches(bully,'relationship and social roles','story').role,'core');
  for (const values of [bully,yakuza]) assert.equal(matches(values,'story led action in an open area','gameplay').role,'core');
  assert.equal(matches(dread,'revisiting areas with new abilities','exploration').role,'core');
  assert.equal(matches(dread,'avoiding enemy detection','combat').role,'secondary');
  assert.equal(matches(coop,'cooperative interdependent play','gameplay').role,'core');
});
