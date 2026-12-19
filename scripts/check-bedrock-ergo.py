"""Check Ergo text and tool calls using the installed Strix model adapter.

Run with strix-src/.venv/bin/python; requests use AWS credentials and are billed.
"""
import argparse
import asyncio
import json
import os
import time


async def check(tier):
    import boto3
    from botocore.config import Config

    started = time.monotonic()
    result = {'tier': tier, 'model': 'global.amazon.ergo-1.0', 'region': 'ap-south-1'}
    client = boto3.client('bedrock-runtime', region_name=result['region'],
                          config=Config(retries={'total_max_attempts': 1}, read_timeout=60))
    try:
        reply = await asyncio.to_thread(
            client.converse, modelId=result['model'],
            messages=[{'role': 'user', 'content': [{'text': 'Reply with OK.'}]}],
            inferenceConfig={'maxTokens': 64},
            **({'serviceTier': {'type': 'flex'}} if tier == 'flex' else {}),
        )
        text = ''.join(block.get('text', '') for block in reply['output']['message']['content'])
        if text.strip() != 'OK':
            raise RuntimeError('Unexpected text response')
        result.update(text=text, usage=reply['usage'])
    except Exception as exc:
        result.update(ok=False, stage='text', error=type(exc).__name__)
        if hasattr(exc, 'response'):
            result['message'] = exc.response.get('Error', {}).get('Message')
        result['seconds'] = round(time.monotonic() - started, 3)
        return result

    from agents import Agent, Runner, RunConfig, function_tool
    from agents.retry import ModelRetrySettings
    from strix.config import load_settings
    from strix.config.models import StrixProvider, configure_sdk_model_defaults
    from strix.core.inputs import make_model_settings

    settings = load_settings()
    configure_sdk_model_defaults(settings)
    options = make_model_settings(None, model_name=settings.llm.model,
                                  prompt_cache=False, request_timeout=60,
                                  extra_body={'max_tokens': 8192, **({'service_tier': 'flex'} if tier == 'flex' else {})})
    options.retry = ModelRetrySettings(max_retries=0)
    options.extra_args = {**options.extra_args, 'num_retries': 0}
    calls = []

    @function_tool
    def get_test_value() -> int:
        """Return the number for this integration test."""
        calls.append('get_test_value')
        return 42

    try:
        agent = Agent(name='Ergo compatibility check',
                      instructions='Call get_test_value once, then reply with only the returned number.',
                      tools=[get_test_value])
        reply = await asyncio.wait_for(Runner.run(
            agent, 'Read the test value using the tool.',
            run_config=RunConfig(model=settings.llm.model, model_provider=StrixProvider(),
                                 model_settings=options, tracing_disabled=True),
            max_turns=3,
        ), timeout=180)
        result.update(ok=calls == ['get_test_value'] and str(reply.final_output).strip() == '42',
                      stage='tool_round_trip', tools=calls, final=str(reply.final_output))
    except Exception as exc:
        result.update(ok=False, stage='tool_round_trip', error=type(exc).__name__,
                      message=str(exc)[:500])
    result['seconds'] = round(time.monotonic() - started, 3)
    return result


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tier', choices=['standard', 'flex'], action='append')
    args = parser.parse_args()
    os.environ.update(STRIX_LLM='bedrock/converse/global.amazon.ergo-1.0',
                      AWS_REGION='ap-south-1', AWS_DEFAULT_REGION='ap-south-1',
                      STRIX_API_TYPE='chat_completions', STRIX_PROMPT_CACHE='false',
                      LLM_DISABLE_STREAMING='true', STRIX_TELEMETRY='false')
    for key in ('LLM_API_BASE', 'LLM_API_KEY'):
        os.environ.pop(key, None)
    results = []
    for tier in args.tier or ['standard', 'flex']:
        result = await check(tier)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if any(result['ok'] for result in results) else 1


if __name__ == '__main__':
    raise SystemExit(asyncio.run(main()))
