import assert from 'node:assert/strict';
import {test} from 'node:test';
import {chooseDrawing,installSkywriting,skywritingFrame} from '../dist/skywriting.js';

test('the gamepad, orbit and egg occupy 55%, 35% and 10% of the random draw',()=>{
  const draws=Array.from({length:100},(_,i)=>chooseDrawing(i/100));
  assert.deepEqual(draws,[
    ...Array(55).fill('gamepad'),...Array(35).fill('orbit'),...Array(10).fill('egg'),
  ]);
});

test('the cursor docks before the drawing fades and the map eases back to full brightness',()=>{
  const start=skywritingFrame(0),drawing=skywritingFrame(2),docked=skywritingFrame(4.95);
  assert.equal(start.flight,0);
  assert.equal(start.shade,0);
  assert.equal(drawing.flight,1);
  assert.equal(docked.flight,0);
  for(const frame of [drawing,docked,skywritingFrame(5.65)]){
    assert.equal(frame.shade,1);
    assert.equal(frame.ink,1);
  }

  let previous=skywritingFrame(5.65);
  for(let tick=566;tick<=725;tick++){
    const frame=skywritingFrame(tick/100);
    assert.equal(frame.flight,0,'The logo must stay docked throughout the fade');
    for(const layer of ['shade','ink']){
      const delta=previous[layer]-frame[layer];
      assert(frame[layer]>=0&&delta>=0&&delta<.03,layer+' should fade steadily without a jump at '+tick/100+'s');
    }
    previous=frame;
  }
  assert.equal(skywritingFrame(7).ink,0);
  assert.equal(previous.shade,0);
});

function setup(t){
  const symbol=new EventTarget(),svg={},arrow={},wordmark={},flights=[],visits=[];
  symbol.contains=target=>[symbol,svg,arrow].includes(target);
  globalThis.document=new EventTarget();
  globalThis.location={assign:url=>visits.push(url)};
  t.after(()=>{delete globalThis.document;delete globalThis.location;});
  t.mock.timers.enable({apis:['setTimeout']});
  t.mock.method(Math,'random',()=>.92);
  installSkywriting(symbol,(mark,drawing)=>new Promise(finish=>flights.push({mark,drawing,finish})));

  let now=1000;
  function advance(ms){now+=ms;t.mock.timers.tick(ms);}
  function click(target=symbol,options={},gap=100){
    advance(gap);
    const event=Object.assign(new Event('click',{cancelable:true}),{button:0,detail:1,...options});
    Object.defineProperties(event,{target:{value:target},timeStamp:{value:now}});
    // Node's EventTarget has no DOM tree. Run document capture before the icon handler.
    document.dispatchEvent(event);
    if(symbol.contains(target))symbol.dispatchEvent(event);
    return event.defaultPrevented;
  }
  function tap(count,gap){for(let i=0;i<count;i++)assert(click(symbol,{},gap));}
  return {advance,click,tap,symbol,svg,arrow,wordmark,flights,visits};
}

test('one icon click and partial sequences leave the current game open',t=>{
  const {advance,click,tap,flights,visits}=setup(t);
  assert(click());
  advance(3000);
  assert.deepEqual(visits,[]);
  tap(6);
  advance(3000);
  assert.equal(flights.length,0);
  assert.deepEqual(visits,[]);
});

test('seven taps 800ms apart trigger the drawing without navigating',t=>{
  const {tap,flights,visits}=setup(t);
  tap(6,800);
  assert.equal(flights.length,0);
  tap(1,800);
  assert.equal(flights.length,1);
  assert.deepEqual(visits,[]);
});

test('the wordmark keeps native navigation and resets a partial icon sequence',t=>{
  const {click,tap,wordmark,flights}=setup(t);
  tap(6);
  assert.equal(click(wordmark),false);
  tap(6);
  assert.equal(flights.length,0);
  tap(1);
  assert.equal(flights.length,1);
});

test('modified and non-primary clicks do not count towards the drawing',t=>{
  const {click,tap,symbol,flights,visits}=setup(t);
  assert.equal(click(symbol,{ctrlKey:true}),false);
  assert.equal(click(symbol,{metaKey:true}),false);
  assert.equal(click(symbol,{button:1}),false);
  tap(6);
  assert.equal(flights.length,0);
  assert.deepEqual(visits,[]);
});

test('clicks on the icon and its SVG launch once and only rearm after the flight ends',async t=>{
  const {advance,click,tap,symbol,svg,arrow,flights,visits}=setup(t);
  tap(5);
  assert(click(svg));
  assert.equal(flights.length,0);
  assert(click(arrow));
  assert.equal(flights.length,1);
  assert.equal(flights[0].mark,symbol);
  assert.equal(flights[0].drawing,'egg');
  tap(7);
  advance(1000);
  assert.equal(flights.length,1);
  assert.deepEqual(visits,[]);
  flights[0].finish();
  await new Promise(setImmediate);
  tap(6);
  assert.equal(flights.length,1);
  tap(1);
  assert.equal(flights.length,2);
});

test('an outside click or a two-second timeout breaks the sequence',t=>{
  const {advance,click,tap,flights,visits}=setup(t);
  tap(6);
  click(document);
  tap(6);
  advance(2001);
  tap(6);
  assert.equal(flights.length,0);
  advance(1800);
  tap(1);
  assert.equal(flights.length,1,'A sequence may last more than two seconds when individual gaps stay short');
  assert.deepEqual(visits,[]);
});
