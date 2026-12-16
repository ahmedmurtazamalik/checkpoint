import {test} from 'node:test';
import assert from 'node:assert/strict';
import {loadHistory,updateDays,updateMarkup} from '../dist/updates.js';

test('daily history is newest first and ignores invalid calendar dates',()=>{
  const dates = ['2026-05-03','2026-03-21','2026-02-31','2026-04-30','2026-5-09'];
  assert.deepEqual(updateDays({days:dates.map(date=>({date}))}).map(day=>day.date),['2026-05-03','2026-04-30','2026-03-21']);
  assert.deepEqual(updateDays({days:[]}),[]);
  assert.throws(()=>updateDays({}),/Missing/);
  assert.throws(()=>updateDays({days:[null]}),/Invalid/);
});

test('the next batch, additions, launches and pending games have distinct labels and destinations',()=>{
  const url = 'https://store.steampowered.com/app/1/';
  const html = updateMarkup({
    next:[{name:'Next',id:'steam-1',url}],
    added:[{name:'Added',id:'steam-2',url}],
    upcoming:[{name:'Future',releaseDate:'2027-01-03',url},{name:'Unknown',releaseDate:'Spring 2027'}],
    pending:Array.from({length:5},(_,index)=>({name:'Waiting '+index})),
    counts:{pending:22},
  });
  assert.match(html,/Coming to Checkpoint.*Added to the map.*Upcoming releases.*Under review/s);
  assert.match(html,/href="#steam-2" data-update-game="steam-2"/);
  assert.doesNotMatch(html,/#steam-1/);
  assert.match(html,/href="https:\/\/store.steampowered.com\/app\/1\/" target="_blank" rel="noopener noreferrer"/);
  assert.match(html,/<time datetime="2027-01-03">Jan 3, 2027<\/time>/);
  assert.match(html,/Spring 2027/);
  assert.match(html,/5 of 22/);
  assert.match(html,/Show 2 more/);
  assert.match(updateMarkup({}),/No changes/);
});

test('feed text remains text and unsafe links cannot navigate or load assets',()=>{
  const urls = ['javascript:bad()','http://www.igdb.com/games/x','https://store.steampowered.com.evil.example/',
    'https://user:password@store.steampowered.com/','https://127.0.0.1/'];
  const html = updateMarkup({
    summary:'<script>alert(1)</script>',
    upcoming:urls.map(url=>({name:'<img onerror=bad>',url,cover:url,releaseDate:'<b>text</b>'})),
    added:[{name:'Bad ID',id:'" onclick="bad'}],
  });
  assert.doesNotMatch(html,/<script|<img|<a |<b>|onclick/);
  assert.match(html,/&lt;script&gt;/);
});

test('only production requests the daily feed, keeping the bundled copy on stale, failed or mismatched responses',async t=>{
  const catalogSha256 = 'a'.repeat(64);
  const bundled = {catalogSha256,days:[{date:'2026-10-05'}]};
  const fresh = {catalogSha256,days:[{date:'2026-10-06'}]};
  let remote = fresh;
  const calls = [];
  t.mock.method(globalThis,'fetch',async (url,options)=>{
    calls.push(url);
    assert.equal(options.credentials,'omit');
    if (url==='./updates.json') return Response.json(bundled);
    assert.equal(url,'https://raw.githubusercontent.com/ahmedmurtazamalik/checkpoint/checkpoint-updates/updates.json');
    if (!remote) throw Error('Unavailable');
    return Response.json(remote);
  });
  async function read(host='findmynextgame.app') {
    const displayed = [];
    await loadHistory(host,new AbortController().signal,days=>displayed.push(days[0].date));
    return displayed;
  }
  for (const host of ['127.0.0.1','preview.workers.dev']) assert.deepEqual(await read(host),['2026-10-05']);
  assert.deepEqual(calls,['./updates.json','./updates.json']);
  assert.deepEqual(await read(),['2026-10-05','2026-10-06']);
  for (remote of [null,{}, {...fresh,catalogSha256:'b'.repeat(64)}, {catalogSha256,days:[{date:'2026-10-04'}]}, {catalogSha256,days:[]}]) {
    assert.deepEqual(await read(),['2026-10-05']);
  }
});
