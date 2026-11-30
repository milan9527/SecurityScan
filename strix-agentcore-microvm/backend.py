"""Run tools inside the Runtime microVM; never launch nested containers."""
import uuid
from pathlib import Path

from agents.sandbox.entries import LocalDir
from agents.sandbox.workspace_paths import SandboxPathGrant

from agents.sandbox.sandboxes.unix_local import (
    UnixLocalSandboxClient,
    UnixLocalSandboxSessionState,
)
from agents.sandbox.snapshot import resolve_snapshot


class MicroVMClient(UnixLocalSandboxClient):
    async def delete(self, session):
        await session.shutdown()


async def create_backend(*, image, manifest, exposed_ports, bind_mounts=None):
    if bind_mounts:
        raise ValueError("Host bind mounts are unavailable in AgentCore Runtime")
    # Strix clones repositories outside /workspace. Grant only the source
    # directories supplied by its manifest so the SDK can stage their contents.
    source_grants = tuple(
        SandboxPathGrant(path=str(Path(entry.src).resolve()), read_only=True)
        for entry in manifest.entries.values()
        if isinstance(entry, LocalDir) and entry.src is not None
    )
    manifest = manifest.model_copy(
        update={"extra_path_grants": (*manifest.extra_path_grants, *source_grants)}
    )
    client = MicroVMClient()
    session_id = uuid.uuid4()
    # create() rewrites /workspace to a temporary directory; Strix needs /workspace.
    state = UnixLocalSandboxSessionState(
        session_id=session_id,
        manifest=manifest,
        snapshot=resolve_snapshot(None, str(session_id)),
        workspace_root_owned=False,
        exposed_ports=exposed_ports,
    )
    session = await client.resume(state)
    await session.start()
    return client, session
