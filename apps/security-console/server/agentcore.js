import {BedrockAgentCoreClient,InvokeAgentRuntimeCommand,StopRuntimeSessionCommand} from '@aws-sdk/client-bedrock-agentcore';
import {S3Client,GetObjectCommand} from '@aws-sdk/client-s3';
import {mkdir,writeFile} from 'node:fs/promises';
import {dirname,resolve,sep} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {SCAN_TIMEOUT_SECONDS,AGENTCORE_TIMEOUT_MS} from './scanLimits.js';
import {scanProvider} from './models.js';
const runtime=new BedrockAgentCoreClient({}),s3=new S3Client({});
export function artifactLocation(uri,bucket,id,work) {
  const prefix=`s3://${bucket}/strix/${id}/`;
  if(!uri.startsWith(prefix))throw new Error('报告路径不属于当前任务');
  const relative=uri.slice(prefix.length);
  const base=resolve(work,'strix_runs'),path=resolve(work,relative);
  if(!relative.startsWith('strix_runs/') || !path.startsWith(base+sep))throw new Error('无效报告路径');
  return {path,key:`strix/${id}/${relative}`};
}
export async function stopAgentcore(id) {
  await runtime.send(new StopRuntimeSessionCommand({agentRuntimeArn:process.env.AGENTCORE_RUNTIME_ARN,runtimeSessionId:id}));
}
export async function runAgentcore(job,work,log,signal) {
  const combined=AbortSignal.any([signal,AbortSignal.timeout(AGENTCORE_TIMEOUT_MS)]);
  const invoke=async payload=>{
    const response=await runtime.send(new InvokeAgentRuntimeCommand({agentRuntimeArn:process.env.AGENTCORE_RUNTIME_ARN,runtimeSessionId:job.id,contentType:'application/json',payload:Buffer.from(JSON.stringify(payload))}),{abortSignal:combined});
    return JSON.parse(await response.response.transformToString());
  };
  try {
    let state=await invoke({action:'start',request_id:job.id,targets:[job.target],provider:scanProvider(job),model_provider:scanProvider(job),scan_mode:job.mode,timeout_seconds:SCAN_TIMEOUT_SECONDS,instruction:`Only test the authorized target ${job.target}. Do not test third-party services, cloud metadata, or unrelated infrastructure. Findings require evidence. ${job.instructions||''}`});
    log.write('AgentCore Runtime: ap-south-1, isolated microVM\n');
    while(['running','exporting','cancelling'].includes(state.status)) {
      await delay(10000,undefined,{signal:combined});state=await invoke({action:'status'});
    }
    log.write(JSON.stringify(state)+'\n');
    for(const uri of state.artifacts||[]) {
      const {path,key}=artifactLocation(uri,process.env.AGENTCORE_REPORT_BUCKET,job.id,work);
      const object=await s3.send(new GetObjectCommand({Bucket:process.env.AGENTCORE_REPORT_BUCKET,Key:key}),{abortSignal:combined});
      await mkdir(dirname(path),{recursive:true});await writeFile(path,await object.Body.transformToByteArray());
    }
    if(!['completed','timed_out'].includes(state.status))throw new Error(`AgentCore 扫描失败：${state.error_type||state.status}`);
    return {code:state.exit_code,timedOut:state.status==='timed_out'};
  } finally {
    await stopAgentcore(job.id).catch(e=>{log.write(`Runtime session cleanup failed: ${e.name}\n`);});
  }
}
