import assert from 'node:assert/strict';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {readIdentityReview,applyIdentityReview} from '../scripts/identity-review.mjs';
import {getFranchise} from '../dist/similarity.js';

const source=readCatalog(),review=readIdentityReview();
const sourceById=new Map(source.map(game=>[game.id,game]));
const result=applyIdentityReview(source,review),byId=new Map(result.games.map(game=>[game.id,game]));
assert.equal(result.games.length,source.length);
assert.deepEqual(result.summary,{definition:review.definition,editionGroups:5,editionRecords:10,franchiseAssignments:9});
for(const group of review.editionGroups){
  assert.equal(group.members.length,2);
  for(const member of group.members){
    const game=byId.get(member.id),original=sourceById.get(member.id);
    assert.equal(game.editionKey,group.key);
    assert.equal(original.editionKey,undefined,'The source catalog must stay unchanged');
  }
}
for(const assignment of review.franchiseAssignments){
  assert.equal(getFranchise(byId.get(assignment.id)),assignment.franchise);
  assert.equal(sourceById.get(assignment.id).franchise,undefined,'A reviewed franchise must not rewrite the source record');
}
for(const id of ['steam-1536610','wikidata-Q725120','steam-975370','wikidata-Q248810']){
  assert.equal(getFranchise(sourceById.get(id)),null);
  assert.ok(getFranchise(byId.get(id)));
}
for(const id of ['steam-2124490','wikidata-Q752835','steam-1173770','wikidata-Q1415970'])assert.equal(byId.get(id)?.editionKey,undefined,'Remakes and remasters must not be merged merely by title');
assert.equal(byId.get('steam-33220').editionKey,undefined);
assert.equal(byId.get('steam-33229').editionKey,undefined);
assert.equal(byId.get('steam-33229').steamProductReview.kind,'configuration-alias');
assert.equal(byId.get('steam-33229').parentSteamId,33220);

const fixture=[Object.freeze({id:'one',name:'One',year:2001,externalIds:Object.freeze({wikidata:'Q1'})}),Object.freeze({id:'two',name:'Two',year:2002})];
const synthetic={version:1,definition:'Fixture',editionGroups:[{key:'fixture',basis:'Reviewed same game',sources:['https://example.org/one'],members:[{id:'one',name:'One',year:2001,wikidata:'Q1'},{id:'two',name:'Two',year:2002}]}],franchiseAssignments:[{id:'two',name:'Two',year:2002,franchise:'Fixture',source:'https://example.org/two'}]};
const applied=applyIdentityReview(fixture,synthetic);
assert.deepEqual(fixture,[{id:'one',name:'One',year:2001,externalIds:{wikidata:'Q1'}},{id:'two',name:'Two',year:2002}]);
assert.equal(applied.games[0].editionKey,'fixture');
assert.equal(applied.games[1].franchise,'Fixture');
for(const changed of [
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[{...synthetic.editionGroups[0].members[0],name:'Wrong'},synthetic.editionGroups[0].members[1]]}]},
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[{...synthetic.editionGroups[0].members[0],wikidata:'Q2'},synthetic.editionGroups[0].members[1]]}]},
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[synthetic.editionGroups[0].members[0],synthetic.editionGroups[0].members[0]]}]},
])assert.throws(()=>applyIdentityReview(fixture,changed),/source record changed|Duplicate reviewed edition member/);
assert.throws(()=>applyIdentityReview(fixture,{...synthetic,editionGroups:[{...synthetic.editionGroups[0],sources:['http://example.org/one']}]}),/Invalid identity review source/);
console.log('PASS reviewed edition/franchise identities, source preservation and fail-closed validation');
