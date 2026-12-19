"""Select a model per scan without changing the Runtime's AWS region."""
import json

BEDROCK_MODEL = 'bedrock/converse/global.zai.glm-5.3'
ERGO_MODEL = 'bedrock/converse/global.amazon.ergo-1.0'
BEDROCK_REGION = 'ap-south-1'


def model_environment(provider, base):
    env = dict(base)
    if provider == 'gpu':
        return env
    if provider not in ('bedrock', 'bedrock-ergo'):
        raise ValueError('Invalid model_provider')
    for key in ('LLM_API_BASE', 'LLM_API_KEY', 'STRIX_CONTEXT_TOKENS',
                'STRIX_LLM_INPUT_COST_PER_MTOK', 'STRIX_LLM_OUTPUT_COST_PER_MTOK'):
        env.pop(key, None)
    ergo = provider == 'bedrock-ergo'
    if not ergo:
        env['STRIX_CONTEXT_TOKENS'] = '262144'
    env.update(
        STRIX_LLM=ERGO_MODEL if ergo else BEDROCK_MODEL, AWS_REGION=BEDROCK_REGION,
        AWS_DEFAULT_REGION=BEDROCK_REGION, STRIX_API_TYPE='chat_completions',
        LLM_EXTRA_BODY=json.dumps({'max_tokens': 8192 if ergo else 32768, 'service_tier': 'flex'}),
        STRIX_OUTPUT_TOKENS='8192' if ergo else '32768', STRIX_PROMPT_CACHE='false',
        LLM_DISABLE_STREAMING='true',
        LLM_TIMEOUT='600', LLM_PREFLIGHT_TIMEOUT='180',
    )
    return env
