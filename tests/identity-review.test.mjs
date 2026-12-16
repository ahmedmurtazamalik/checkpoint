import assert from 'node:assert/strict';
import {readCatalog} from '../scripts/catalog-source.mjs';
import {readIdentityReview,applyIdentityReview} from '../scripts/identity-review.mjs';
import {getFranchise} from '../dist/similarity.js';

const source=readCatalog(),review=readIdentityReview();
const sourceById=new Map(source.map(game=>[game.id,game]));
const result=applyIdentityReview(source,review),byId=new Map(result.games.map(game=>[game.id,game]));
assert.equal(result.games.length,source.length);
assert.ok(review.editionGroups.length>=100,'The reviewed edition list must cover the broader catalog');
assert.deepEqual(result.summary,{
  definition:review.definition,
  editionGroups:review.editionGroups.length,
  editionRecords:review.editionGroups.flatMap(group=>group.members).reduce((count,member)=>count+1+(member.aliases?.length??0),0),
  franchiseAssignments:9,
});
assert.equal(Object.keys(result.editionGroups).length,review.editionGroups.length,'Every reviewed group exposes edition choices');
for(const group of review.editionGroups){
  for(const member of group.members){
    for(const {id} of [member,...(member.aliases??[])]){
      assert.equal(byId.get(id).editionKey,group.key);
      assert.equal(sourceById.get(id).editionKey,undefined,'The source catalog must stay unchanged');
    }
  }
}
assert.deepEqual(result.editionGroups['grand-theft-auto-v'],{
  title:'Grand Theft Auto V',primaryId:'steam-271590',
  members:[{id:'steam-271590',label:'Legacy'},{id:'steam-3240220',label:'Enhanced'}],
});
assert.equal(byId.get('steam-271590').name,'Grand Theft Auto V Legacy');
assert.equal(byId.get('steam-3240220').name,'Grand Theft Auto V Enhanced');
for(const assignment of review.franchiseAssignments){
  assert.equal(getFranchise(byId.get(assignment.id)),assignment.franchise);
  assert.equal(sourceById.get(assignment.id).franchise,undefined,'A reviewed franchise must not rewrite the source record');
}
for(const id of ['steam-1536610','wikidata-Q725120','steam-975370','wikidata-Q248810']){
  assert.equal(getFranchise(sourceById.get(id)),null);
  assert.ok(getFranchise(byId.get(id)));
}
for(const id of ['steam-2124490','wikidata-Q752835','steam-482400','steam-1030840','steam-40990'])assert.equal(byId.get(id)?.editionKey,undefined,'A standalone remake must stay distinct');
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
assert.deepEqual(applied.editionGroups,{});
for(const changed of [
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[{...synthetic.editionGroups[0].members[0],name:'Wrong'},synthetic.editionGroups[0].members[1]]}]},
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[{...synthetic.editionGroups[0].members[0],wikidata:'Q2'},synthetic.editionGroups[0].members[1]]}]},
  {...synthetic,editionGroups:[{...synthetic.editionGroups[0],members:[synthetic.editionGroups[0].members[0],synthetic.editionGroups[0].members[0]]}]},
])assert.throws(()=>applyIdentityReview(fixture,changed),/source record changed|Duplicate reviewed edition member/);
assert.throws(()=>applyIdentityReview(fixture,{...synthetic,editionGroups:[{...synthetic.editionGroups[0],sources:['http://example.org/one']}]}),/Invalid identity review source/);
assert.throws(()=>applyIdentityReview(fixture,{...synthetic,editionGroups:[{...synthetic.editionGroups[0],title:'Fixture',primaryId:'missing'}]}),/Invalid reviewed edition display metadata/);
const displayed={...synthetic.editionGroups[0],title:'Fixture',primaryId:'one',members:[
  {...synthetic.editionGroups[0].members[0],label:'Original',aliases:[{id:'one-copy',name:'One',year:2001}]},
  {...synthetic.editionGroups[0].members[1],label:'Enhanced'},
]};
const withAlias=applyIdentityReview([...fixture,{id:'one-copy',name:'One',year:2001}],{...synthetic,editionGroups:[displayed]});
assert.equal(withAlias.games[2].editionKey,'fixture');
assert.deepEqual(withAlias.editionGroups.fixture.members,[{id:'one',label:'Original'},{id:'two',label:'Enhanced'}]);
assert.deepEqual(withAlias.editionGroups.fixture.aliases,{'one-copy':'one'});
assert.throws(()=>applyIdentityReview([...fixture,{id:'one-copy',name:'One',year:2001}],{
  ...synthetic,editionGroups:[{...displayed,members:[displayed.members[0],{...displayed.members[1],label:'original'}]}],
}),/Invalid reviewed edition display metadata/);
console.log('PASS reviewed edition/franchise identities, source preservation and fail-closed validation');
