import test from 'node:test';
import assert from 'node:assert/strict';
import {initial,transition,sweep,validateScan} from '../server/domain.js';
test('deployment never adopts an existing GPU',()=>assert.equal(transition(initial(),{type:'reserveStop'},999999).phase,'unmanaged'));
test('last session ending starts 600 second grace; restart cancels it',()=>{
 let s=transition(initial(),{type:'begin',user:'a'},0);s.phase='active';
 s=transition(s,{type:'end',user:'a'},30);assert.equal(s.stopAt,630);
 assert.equal(transition(s,{type:'reserveStop'},629).phase,'active');
 assert.equal(transition(s,{type:'reserveStop'},630).phase,'stopping');
 assert.equal(transition(s,{type:'begin',user:'b'},500).stopAt,null);
});
test('a running job prevents stop even with no browser',()=>{
 let s=transition(initial(),{type:'begin',user:'a'},0);s.phase='active';
 s=transition(s,{type:'job',user:'a',id:'job'},1);
 s=transition(s,{type:'end',user:'a'},2);assert.equal(s.stopAt,null);
 assert.equal(sweep(s,1000).stopAt,null);
 s=transition(s,{type:'finish',id:'job'},1001);assert.equal(s.stopAt,1601);
});
test('expired sessions and stopping intent reject heartbeat/start',()=>{
 let s=transition(initial(),{type:'begin',user:'a'},0);
 assert.throws(()=>transition(s,{type:'heartbeat',user:'a'},601));
 s.phase='stopping';assert.throws(()=>transition(s,{type:'begin',user:'a'},1));
});
test('GitHub validation accepts any repository and rejects malformed addresses',()=>{
 const input={kind:'code',target:'https://github.com/milan9527/AgentcoreShell',mode:'standard',authorized:true};
 assert.equal(validateScan(input).kind,'code');
 assert.equal(validateScan({...input,target:'https://github.com/other/repo.git'}).target,'https://github.com/other/repo');
 for(const target of ['https://github.com.evil.test/milan9527/AgentcoreShell','https://user@github.com/milan9527/AgentcoreShell','http://github.com/milan9527/AgentcoreShell','https://github.com/owner','https://github.com/owner/repo/tree/main','https://github.com:8443/owner/repo'])assert.throws(()=>validateScan({...input,target}));
});

test('inactivity stops at ten minutes without an additional grace period',()=>{
 const s=transition(initial(),{type:'begin',user:'a'},0);
 assert.equal(transition(s,{type:'reserveStop'},599).phase,'starting');
 assert.equal(transition(s,{type:'reserveStop'},600).phase,'stopping');
 assert.equal(sweep(s,650).stopAt,600);
});
test('activity and other users extend protection, reads do not',()=>{
 let s=transition(initial(),{type:'begin',user:'a'},0);
 s=transition(s,{type:'heartbeat',user:'a'},300);
 assert.equal(sweep(s,500).sessions.a,900);
 s=transition(s,{type:'begin',user:'b'},400);
 assert.equal(transition(s,{type:'reserveStop'},999).phase,'starting');
 assert.equal(transition(s,{type:'reserveStop'},1000).phase,'stopping');
});
test('paused GPU never reserves stop after inactivity',()=>{
 const s={...initial(),phase:'active',stopPaused:true,stopAt:1};
 assert.equal(transition(s,{type:'reserveStop'},999999).phase,'active');
});
test('both engines accept code, web and API without configured suggestions',()=>{
 for(const engine of ['ecs','agentcore']) {
  for(const [kind,target] of [['code','https://github.com/other/repo'],['web','https://other.example.com/Page'],['api','https://api.example.com:8443/v1']]) {
   const input={engine,kind,target,mode:'quick',authorized:true};
   assert.equal(validateScan(input).target,target);
   assert.equal(validateScan(input,[],[]).engine,engine);
   assert.equal(validateScan(input,['unrelated/repository'],['unrelated.example.com']).kind,kind);
  }
 }
});

test('target normalization preserves path case and basic scan validation',()=>{
 const input={kind:'web',target:'https://APP.Example.COM:443/CaseSensitive',mode:'quick',authorized:true};
 assert.equal(validateScan(input).target,'https://app.example.com/CaseSensitive');
 assert.equal(validateScan({...input,kind:'code',target:'https://GitHub.com/Owner/Repo'}).target,'https://github.com/Owner/Repo');
 for(const kind of ['web','api']) {
  for(const target of ['not a URL','http://example.com','https://user:password@example.com','https://example.com?q=1','https://example.com/#section'])assert.throws(()=>validateScan({...input,kind,target}));
 }
 for(const change of [{authorized:false},{authorized:'true'},{engine:'other'},{kind:'other'},{mode:'other'},{instructions:'x'.repeat(4001)}])assert.throws(()=>validateScan({...input,...change}));
});
