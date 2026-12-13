'use strict';
const assert=require('node:assert/strict'),G=require('../openrf/static/camp-games.js');
const id='a'.repeat(24), step=(p,m)=>G.chessMove(p,m), seq=(moves)=>moves.split(' ').reduce(step,G.initial());
assert.equal(G.legalMoves(G.initial()).length,20);
assert.equal(G.legalMoves(G.initial()).reduce((n,m)=>n+G.legalMoves(step(G.initial(),m)).length,0),400);
for(const bad of ['e2e5','e1e2','a1a3','e7e5','e2e4q','e2e2','e2f3','xxx'])assert.throws(()=>step(G.initial(),bad));
assert.equal(G.replay('c',['f2f3','e7e5','g2g4','d8h4']).outcome,'Black wins by checkmate');
assert.throws(()=>G.replay('c',['f2f3','e7e5','g2g4','d8h4','a2a3']));
const ep=seq('e2e4 a7a6 e4e5 d7d5 e5d6');assert.equal(ep.board[27],'.');assert.equal(ep.board[19],'P');
const castle=seq('e2e4 e7e5 g1f3 b8c6 f1e2 g8f6 e1g1');assert.equal(castle.board[62],'K');assert.equal(castle.board[61],'R');assert(!castle.castle.includes('K'));
function fixture(pieces,turn='w',castle=''){const b=Array(64).fill('.');for(const [i,p] of pieces)b[i]=p;return {board:b,turn,castle,ep:-1};}
assert.throws(()=>step(fixture([[60,'K'],[63,'R'],[0,'k'],[5,'r']],'w','K'),'e1g1'));
assert.throws(()=>step(fixture([[60,'K'],[52,'R'],[0,'k'],[4,'r']]),'e2f2'));
const promo=fixture([[63,'K'],[7,'k'],[8,'P']]);assert.throws(()=>step(promo,'a7a8'));assert.equal(step(promo,'a7a8n').board[0],'N');
assert.equal(G.chessOutcome(fixture([[0,'k'],[18,'K'],[17,'Q']],'b')),'Draw by stalemate');
assert.equal(G.replay('t',['1','4','2','5','3']).outcome,'X wins');assert.equal(G.replay('t',['1','2','3','5','4','6','8','7','9']).outcome,'Draw');
assert.throws(()=>G.replay('t',['1','1']));assert.throws(()=>G.replay('t',['1','4','2','5','3','6']));
for(const kind of ['c','t']){let a=G.create(kind,id), b=G.join(G.wire(a,`I ${kind}`));assert.throws(()=>G.play(a,kind==='c'?'e2e4':'1'));a=G.receive(a,b.reply).g;b=b.g;const m=G.play(a,kind==='c'?'e2e4':'1');a=m.g;assert.throws(()=>G.receive(a,m.reply));assert.throws(()=>G.receive(b,G.wire(b,`M 3 ${kind==='c'?'a2a3':'2'}`)));let r=G.receive(b,m.reply);b=r.g;assert.deepEqual(a.moves,b.moves);a=G.receive(a,r.reply).g;assert.equal(a.ack,1);assert.deepEqual(G.receive(b,m.reply).g,b);assert.throws(()=>G.receive(b,G.wire(b,`M 1 ${kind==='c'?'d2d4':'2'}`)));assert.equal(G.resend(a,1),m.reply);r=G.play(b,kind==='c'?'e7e5':'5');b=r.g;a=G.receive(a,r.reply).g;assert.deepEqual(a.moves,b.moves);assert.deepEqual(G.load(JSON.stringify({format:'OpenRF-game-1',game:b})),b);assert.throws(()=>G.receive(b,G.wire({...a,id:'b'.repeat(24)},'K 2')));}
for(const x of ['ORF1 '+id+' M 513 e2e4','ORF1 '+id+' M 01 1','ORF1 '+id+' M 1 e2e4 extra','ORF2 '+id+' A','x'.repeat(81)])assert.throws(()=>G.parse(x));
assert.throws(()=>G.load(JSON.stringify({format:'OpenRF-game-1',game:{...G.create('c',id),moves:['e2e4']}})));assert.throws(()=>G.load('x'.repeat(12001)));
console.log('PASS camp games: chess perft depth 2, special moves, mate/stalemate, tic-tac-toe, invitation/ack/replay/conflict/save validation');
