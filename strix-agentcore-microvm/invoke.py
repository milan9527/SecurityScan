"""Invoke or poll a scan with a stable Runtime session ID."""
import argparse
import json
import sys
import uuid

import boto3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime-arn', required=True)
    parser.add_argument('--region', required=True)
    parser.add_argument('--session', default=None)
    parser.add_argument('--action', choices=['start', 'status', 'result', 'cancel'], default='start')
    parser.add_argument('--target', action='append')
    parser.add_argument('--model-provider', choices=['gpu', 'bedrock', 'bedrock-ergo'], default='gpu')
    args = parser.parse_args()
    if args.action != 'start' and not args.session:
        parser.error('--session is required for status/result/cancel')
    if args.action == 'start' and not args.target:
        parser.error('--target is required for start')
    session = args.session or str(uuid.uuid4())
    request = {'action': args.action, 'request_id': session, 'targets': args.target, 'model_provider': args.model_provider}
    client = boto3.client('bedrock-agentcore', region_name=args.region)
    print(f'Session: {session}', file=sys.stderr)
    response = client.invoke_agent_runtime(
        agentRuntimeArn=args.runtime_arn,
        runtimeSessionId=session,
        contentType='application/json',
        payload=json.dumps(request).encode(),
    )
    body = response['response']
    try:
        print(body.read().decode())
    finally:
        body.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
