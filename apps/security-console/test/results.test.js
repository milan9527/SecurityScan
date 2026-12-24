import test from 'node:test';
import assert from 'node:assert/strict';
import {Readable} from 'node:stream';
import {gzipSync} from 'node:zlib';
import tar from 'tar-stream';
import {readResults} from '../server/results.js';
async function archive(entries){const pack=tar.pack();const chunks=[];const done=(async()=>{for await(const chunk of pack)chunks.push(chunk);})();for(const [name,body] of entries)pack.entry({name},body);pack.finalize();await done;return Readable.from(gzipSync(Buffer.concat(chunks)));}
test('complete findings, severity counts and evidence survive archive reading',async()=>{
 const rows=Array.from({length:201},(_,i)=>({id:i,title:`Finding ${i}`,severity:i%2?'high':'critical',evidence:'<script>literal</script>',cvss:{score:9}}));
 const result=await readResults(await archive([['run/vulnerabilities.json',JSON.stringify(rows)],['run/report.md','# full report'],['run/evidence.txt','all evidence']]));
 assert.deepEqual(result.findings,rows);assert.deepEqual(result.counts,{critical:101,high:100});assert.equal(result.files.length,3);assert.equal(result.files[2].content,'all evidence');assert.deepEqual(result.warnings,[]);
 assert.equal(result.hasFindingList,true);
});
test('invalid JSON preserves original and warns; binary files are identified',async()=>{
 const result=await readResults(await archive([['vulnerabilities.json','bad json'],['screen.png',Buffer.from([0,1,2])]]));
 assert.equal(result.findings.length,0);assert.equal(result.files[0].content,'bad json');assert.equal(result.warnings.length,2);
});
test('coverage gaps survive a run with no vulnerability list or binary preview',async()=>{
 const run='strix_runs/example';
 const coverage=JSON.stringify({gaps:[{risk_area:'Reachability',detail:'The target returned no DNS records.'}]});
 const result=await readResults(await archive([
   [`./${run}/coverage.json`,coverage],
   [`${run}/.state/coverage.json`,coverage],
   [`${run}/findings.sarif`,'{"runs":[{"results":[{"kind":"open"}]}]}'],
   [`${run}/.state/agents.db`,Buffer.from([0,1,2])],
 ]));
 assert.deepEqual(result.coverageGaps,[{title:'Reachability',detail:'The target returned no DNS records.'}]);
 assert.deepEqual(result.findings,[]);
 assert.equal(result.hasFindingList,false);
 assert.deepEqual(result.warnings,[]);
 assert.equal(result.files.length,3);
});
test('corrupt archives fail instead of returning incomplete results',async()=>{await assert.rejects(readResults(Readable.from(Buffer.from('not gzip'))));});
