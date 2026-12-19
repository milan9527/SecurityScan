import test from 'node:test';
import assert from 'node:assert/strict';
import {modelEnvironment,modelProvider,scanProvider} from '../server/models.js';
import {initial,transition,renewJob,validateScan} from '../server/domain.js';

test('old scans keep GPU and GLM; Ergo is an explicit model choice',()=>{
  assert.equal(modelProvider(undefined),'gpu');
  assert.equal(modelEnvironment('gpu',{},'10.0.0.2').STRIX_LLM,'openai/glm-5.3');
  assert.equal(modelEnvironment('bedrock',{}).STRIX_LLM,'bedrock/converse/global.zai.glm-5.3');
  const input={kind:'web',target:'https://example.com',mode:'quick',authorized:true};
  for(const modelProvider of ['gpu','bedrock','bedrock-ergo']) {
    assert.equal(validateScan({...input,modelProvider}).modelProvider,modelProvider);
  }
  assert.throws(()=>validateScan({...input,modelProvider:'unknown'}));
});

test('deployed provider field remains compatible and conflicting aliases are rejected',()=>{
  assert.equal(scanProvider({provider:'bedrock'}),'bedrock');
  assert.equal(scanProvider({provider:'bedrock-ergo'}),'bedrock-ergo');
  assert.throws(()=>scanProvider({provider:'gpu',modelProvider:'bedrock-ergo'}));
  const input={kind:'web',target:'https://example.com',mode:'quick',authorized:true,provider:'bedrock'};
  const scan=validateScan(input);
  assert.equal(scan.provider,'bedrock');
  assert.equal(scan.modelProvider,'bedrock');
});

test('Ergo uses Flex and AWS credentials without inherited GPU settings',()=>{
  const base={LLM_API_BASE:'http://gpu:8000/v1',LLM_API_KEY:'EMPTY',STRIX_CONTEXT_TOKENS:'262144',
    STRIX_LLM_INPUT_COST_PER_MTOK:'0',STRIX_LLM_OUTPUT_COST_PER_MTOK:'0',
    AWS_REGION:'us-east-1',AWS_CONTAINER_CREDENTIALS_RELATIVE_URI:'/credentials',
    LLM_EXTRA_BODY:'{"chat_template_kwargs":{}}'};
  const env=modelEnvironment('bedrock-ergo',base);
  assert.equal(env.STRIX_LLM,'bedrock/converse/global.amazon.ergo-1.0');
  assert.equal(env.AWS_REGION,'ap-south-1');
  assert.equal(env.AWS_CONTAINER_CREDENTIALS_RELATIVE_URI,'/credentials');
  assert.deepEqual(JSON.parse(env.LLM_EXTRA_BODY),{max_tokens:8192,service_tier:'flex'});
  for(const key of ['LLM_API_BASE','LLM_API_KEY','STRIX_CONTEXT_TOKENS','STRIX_LLM_INPUT_COST_PER_MTOK','STRIX_LLM_OUTPUT_COST_PER_MTOK'])assert.ok(!(key in env));
  assert.equal(base.AWS_REGION,'us-east-1');
});

test('Bedrock leases work with a stopped GPU and never keep it alive',()=>{
  for(const modelProvider of ['bedrock','bedrock-ergo']) {
    let state=transition({...initial(),phase:'active',stopAt:100},{type:'job',id:'b',user:'u',modelProvider},1);
    assert.equal(state.stopAt,100);
    assert.deepEqual(state.jobs,{});
    state=transition(state,{type:'reserveStop'},100);
    assert.equal(state.phase,'stopping');
    state=renewJob(state,'b',modelProvider,101);
    assert.equal(state.bedrockJobs.b,7301);
    state=transition(state,{type:'finish',id:'b'},102);
    assert.deepEqual(state.bedrockJobs,{});
    assert.equal(state.stopAt,100);
  }
});

test('GPU and Bedrock share the queue limit; expired leases cannot renew',()=>{
  let state={...initial(),phase:'active',sessions:{u:600}};
  for(const [id,modelProvider] of [['g','gpu'],['b','bedrock'],['e','bedrock-ergo']])
    state=transition(state,{type:'job',id,user:'u',modelProvider},1);
  assert.throws(()=>transition(state,{type:'job',id:'extra',modelProvider:'bedrock-ergo'},2));
  assert.throws(()=>renewJob(state,'missing','bedrock-ergo',2));
  assert.throws(()=>renewJob(state,'e','bedrock-ergo',14401));
  assert.throws(()=>renewJob({...state,phase:'stopping'},'g','gpu',2));
});
