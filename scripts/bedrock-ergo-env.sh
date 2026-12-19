#!/usr/bin/env bash
# Source this file before launching Strix with Bedrock Ergo.
export STRIX_LLM=bedrock/converse/global.amazon.ergo-1.0
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1
export STRIX_API_TYPE=chat_completions
unset LLM_API_BASE LLM_API_KEY STRIX_CONTEXT_TOKENS
unset STRIX_LLM_INPUT_COST_PER_MTOK STRIX_LLM_OUTPUT_COST_PER_MTOK
export LLM_EXTRA_BODY='{"max_tokens":8192,"service_tier":"flex"}'
export STRIX_OUTPUT_TOKENS=8192
export STRIX_PROMPT_CACHE=false LLM_DISABLE_STREAMING=true
