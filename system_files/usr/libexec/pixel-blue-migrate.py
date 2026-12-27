"""One-time bridge for the old Pixel Blue channels. Never reboot the host."""
import json
from pathlib import Path
import re
import subprocess

DONE = Path("/var/lib/pixel-blue-migrate/switched")
REF = re.compile(
    r"(?P<prefix>[a-z0-9][a-z0-9.-]*(?::[0-9]+)?(?:/[a-z0-9][a-z0-9._-]*)*)"
    r"/zhchmmx/(?P<repo>pixel-blue(?:-china)?):(?P<tag>latest|testing)"
)


def plan(host):
    spec, status = host["spec"], host["status"]
    boot = status.get("booted") or {}
    if (status.get("staged") or boot.get("incompatible")
            or spec.get("bootOrder", "default") != "default"):
        return
    ref = spec.get("image")
    actual = (boot.get("image") or {}).get("image")
    if not ref or ref != actual or ref.get("transport") != "registry":
        return
    source = ref["image"]
    match = REF.fullmatch(source)
    if not match:
        return
    target = match["prefix"] + "/zhoneworks/" + match["repo"] + ":" + match["tag"]
    policy = ref.get("signature")
    cmd = ["bootc", "switch"]
    if match["repo"] == "pixel-blue-china":
        if policy not in (None, "insecure"):
            print("China custom signature policy: manual migration required")
            return
    elif policy == "containerPolicy" or (
        match["prefix"] == "ghcr.io" and policy in (None, "insecure")
    ):
        cmd.append("--enforce-container-sigpolicy")
    elif policy not in (None, "insecure"):
        return
    return cmd + [target]


def read_host():
    return json.loads(subprocess.check_output(["bootc", "status", "--json"]))


def migrate():
    if DONE.exists():
        return
    cmd = plan(read_host())
    if not cmd or plan(read_host()) != cmd:
        return
    subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL)
    # StateDirectory persists across deployments. Do not undo a user rollback.
    DONE.touch(mode=0o600)
    print("Pixel Blue switch staged; waiting for normal reboot")


if __name__ == "__main__":
    migrate()
