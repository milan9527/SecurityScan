"""Adapt the existing CLI without modifying the upstream checkout."""
import importlib
import os
import urllib.request


def check_runtime():
    if not os.path.isdir('/workspace'):
        raise RuntimeError('Missing microVM workspace')
    request = urllib.request.Request(
        'http://127.0.0.1:48080/graphql',
        data=b'{"query":"{ __typename }"}',
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise RuntimeError('Caido is not ready')


def main():
    os.environ['STRIX_RUNTIME_BACKEND'] = 'agentcore_microvm'
    from strix.runtime.backends import register_backend
    from backend import create_backend
    register_backend('agentcore_microvm', create_backend)
    cli = importlib.import_module('strix.interface.main')
    cli.check_docker_installed = check_runtime
    cli.pull_docker_image = lambda: None
    cli.main()


if __name__ == '__main__':
    main()
