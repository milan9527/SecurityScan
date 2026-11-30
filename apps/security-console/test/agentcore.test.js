import test from 'node:test';
import assert from 'node:assert/strict';
import {artifactLocation} from '../server/agentcore.js';
test('reports remain inside the current task and report directory',()=>{
 assert.equal(artifactLocation('s3://reports/strix/id/strix_runs/run/report.md','reports','id','/work/id').path,'/work/id/strix_runs/run/report.md');
 for(const uri of ['s3://other/strix/id/strix_runs/x','s3://reports/strix/other/strix_runs/x','s3://reports/strix/id/strix_runs/../../secret','s3://reports/strix/id/secret'])assert.throws(()=>artifactLocation(uri,'reports','id','/work/id'));
});
