import fs from 'node:fs';
import {fileURLToPath} from 'node:url';

export const IDENTITY_REVIEW_PATH=fileURLToPath(new URL('./identity-review.json',import.meta.url));
export function readIdentityReview(){return JSON.parse(fs.readFileSync(IDENTITY_REVIEW_PATH,'utf8'));}

/** Apply reviewed discovery relationships to a copy of the source records. */
export function applyIdentityReview(sourceGames,review=readIdentityReview()){
  if(!Array.isArray(sourceGames)||review?.version!==1||!Array.isArray(review.editionGroups)||!Array.isArray(review.franchiseAssignments))throw Error('Invalid identity review');
  const byId=new Map(sourceGames.map(game=>[game.id,game]));
  if(byId.size!==sourceGames.length)throw Error('Identity review requires unique catalog IDs');
  const changed=new Map(),editionKeys=new Set(),editionMembers=new Set(),assignmentIds=new Set();
  const sourceUrls=urls=>{
    if(!Array.isArray(urls)||!urls.length)throw Error('Identity review requires source URLs');
    for(const source of urls){let url;try{url=new URL(source);}catch{throw Error(`Invalid identity review source: ${source}`);}
      if(url.protocol!=='https:'||!url.hostname.includes('.'))throw Error(`Invalid identity review source: ${source}`);
    }
  };
  const checked=entry=>{
    const game=byId.get(entry.id);
    if(!game||game.name!==entry.name||game.year!==entry.year||entry.wikidata&&game.externalIds?.wikidata!==entry.wikidata)
      throw Error(`Identity review source record changed: ${entry.id}`);
    return changed.get(entry.id)||game;
  };
  let franchiseAssignments=0;
  const assignFranchise=(game,franchise)=>{
    if(!franchise)return game;
    if(typeof franchise!=='string'||!franchise.trim()||game.franchise&&game.franchise!==franchise)throw Error(`Conflicting reviewed franchise: ${game.id}`);
    if(!game.franchise){franchiseAssignments++;return {...game,franchise};}
    return game;
  };
  for(const group of review.editionGroups){
    if(typeof group.key!=='string'||!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(group.key)||editionKeys.has(group.key))throw Error(`Invalid or duplicate reviewed edition key: ${group.key}`);
    if(!Array.isArray(group.members)||group.members.length<2||typeof group.basis!=='string'||!group.basis.trim())throw Error(`Invalid reviewed edition group: ${group.key}`);
    sourceUrls(group.sources);editionKeys.add(group.key);
    for(const member of group.members){
      if(editionMembers.has(member.id))throw Error(`Duplicate reviewed edition member: ${member.id}`);
      editionMembers.add(member.id);
      const game=checked(member);
      if(game.editionKey)throw Error(`Catalog record already carries an edition key: ${member.id}`);
      changed.set(member.id,{...assignFranchise(game,group.franchise),editionKey:group.key});
    }
  }
  for(const assignment of review.franchiseAssignments){
    if(assignmentIds.has(assignment.id))throw Error(`Duplicate reviewed franchise assignment: ${assignment.id}`);
    assignmentIds.add(assignment.id);sourceUrls([assignment.source]);
    const game=checked(assignment);
    changed.set(assignment.id,assignFranchise(game,assignment.franchise));
  }
  return {games:sourceGames.map(game=>changed.get(game.id)||game),summary:{definition:review.definition,editionGroups:editionKeys.size,editionRecords:editionMembers.size,franchiseAssignments}};
}
