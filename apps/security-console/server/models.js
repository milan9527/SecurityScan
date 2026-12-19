export const BEDROCK_MODEL = 'bedrock/converse/global.zai.glm-5.3';
export const ERGO_MODEL = 'bedrock/converse/global.amazon.ergo-1.0';
export const BEDROCK_REGION = 'ap-south-1';
export const modelOptions = [
  {id:'gpu',label:'GPU · GLM 5.3'},
  {id:'bedrock',label:'Amazon Bedrock · GLM 5.3'},
  {id:'bedrock-ergo',label:'Amazon Bedrock · Ergo 1.0'},
];

export function modelProvider(value) {
  const provider = value ?? 'gpu';
  if (!modelOptions.some(option=>option.id===provider)) throw new Error('无效模型提供方');
  return provider;
}

export function scanProvider(scan) {
  if (scan.provider != null && scan.modelProvider != null && scan.provider !== scan.modelProvider) throw new Error('模型提供方参数冲突');
  return modelProvider(scan.modelProvider ?? scan.provider);
}

export function modelEnvironment(provider, base, privateIp) {
  const env = {...base};
  if (modelProvider(provider)!=='gpu') {
    for (const key of ['LLM_API_BASE','LLM_API_KEY','STRIX_CONTEXT_TOKENS','STRIX_LLM_INPUT_COST_PER_MTOK','STRIX_LLM_OUTPUT_COST_PER_MTOK']) delete env[key];
    const ergo = provider==='bedrock-ergo';
    if (!ergo) env.STRIX_CONTEXT_TOKENS='262144';
    return {...env,STRIX_LLM:ergo?ERGO_MODEL:BEDROCK_MODEL,AWS_REGION:BEDROCK_REGION,AWS_DEFAULT_REGION:BEDROCK_REGION,
      STRIX_API_TYPE:'chat_completions',LLM_EXTRA_BODY:JSON.stringify({max_tokens:ergo?8192:32768,service_tier:'flex'}),STRIX_OUTPUT_TOKENS:ergo?'8192':'32768',
      STRIX_PROMPT_CACHE:'false',LLM_DISABLE_STREAMING:'true',LLM_TIMEOUT:'600',LLM_PREFLIGHT_TIMEOUT:'180'};
  }
  if (!privateIp) throw new Error('GPU 地址不可用');
  return {...env,STRIX_LLM:'openai/glm-5.3',STRIX_API_TYPE:'chat_completions',LLM_API_BASE:`http://${privateIp}:8000/v1`,
    LLM_API_KEY:'EMPTY',LLM_EXTRA_BODY:JSON.stringify({max_tokens:32768,chat_template_kwargs:{reasoning_effort:'low'}}),
    STRIX_CONTEXT_TOKENS:'262144',STRIX_OUTPUT_TOKENS:'32768',STRIX_PROMPT_CACHE:'false',LLM_DISABLE_STREAMING:'true',
    STRIX_LLM_INPUT_COST_PER_MTOK:'0',STRIX_LLM_OUTPUT_COST_PER_MTOK:'0'};
}
