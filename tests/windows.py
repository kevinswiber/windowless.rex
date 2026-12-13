"""Run on a quiet Windows desktop with a sibling clutch.rex checkout."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess as sp
import sys
import tempfile
import time

from wintrace import Trace, interrupt_worker

if not __debug__:
    raise RuntimeError("Run without -O so test checks are enabled")
sys.stdout.reconfigure(encoding="utf-8")

root = Path(__file__).resolve().parents[1]
clutch = Path(os.environ.get("CLUTCH_REPO", root.with_name("clutch.rex"))).resolve()
cli = Path(shutil.which("rex.exe"))
base = Path(tempfile.mkdtemp(prefix="wl-"))
print(base, flush=True)
env = runpy.run_path(str(clutch / "tests/run-windows.py"))["environment"](base, cli)
env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(base / "gitconfig"), GIT_ALLOW_PROTOCOL="file")
cfg = base / "config/rex/init.lua"
cfg.parent.mkdir()
remote = base / "windowless.rex"
remote.mkdir()
shutil.copytree(root / "lua", remote / "lua")


def git(*args):
    sp.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", *args],
           env=env, cwd=remote, check=True, timeout=15)


git("init", "-b", "main")
git("add", ".")
git("commit", "-m", "initial")
state = base / "records & (雪) ! ^ %PATH%"
jobs = state / "jobs"
cfg.write_text(f'''
package.path="{clutch.as_posix()}/lua/?.lua;{clutch.as_posix()}/lua/?/init.lua;"..package.path
require("clutch").setup({{
  {{url="{remote.as_uri()}", name="windowless.rex", opts={{}}, lazy=false,
    build=function()
      local f = io.open("{base.as_posix()}/pause", "r")
      if f then
        f:close()
        assert(io.open("{base.as_posix()}/building", "w")):close()
        rex.sleep(15)
      end
    end}},
  {{"kevinswiber/clutch.rex", pin=true}},
}}, {{
  root="{base.as_posix()}/plugins", state_dir="{state.as_posix()}",
  install={{missing=false}}, git={{filter=false}},
}})
''', encoding="utf-8")


def call(*args):
    return sp.check_output([cli, "--autostart=false", *args], cwd=base, env=env,
                           timeout=15).decode().strip()


def wait(check, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(.08)
    raise TimeoutError(check)


def blocks():
    return set(call("block", "ls", "-s", sid, "-q").splitlines())


def sync(label, wrapped, close=False):
    before = blocks()
    start = len(trace.events)
    print(label, flush=True)
    result = json.loads(call("do", "-s", sid, "--origin=palette", "clutch_sync", "--json"))
    print(result, flush=True)
    run = jobs / "runs" / result["id"]
    pane = wait(lambda: blocks() - before).pop()
    if close:
        call("block", "close", "-s", sid, pane)
        wait(lambda: pane not in blocks())
        assert not (run / "exit").exists()
    wait(lambda: (run / "pid").exists() or (run / "exit").exists())
    pid = int((run / "pid").read_text())
    processes = trace.processes
    parent, name = processes[pid]
    assert name == "rex.exe" and processes[parent][1] == "cmd.exe"
    ancestor = processes[parent][0]
    assert (processes[ancestor][1] == "windowless.exe") == wrapped
    assert (processes[ancestor][0] if wrapped else ancestor) == server.pid
    wait(lambda: (run / "exit").exists() and (run / "exit").stat().st_size)
    print((run / "output.log").read_text(encoding="utf-8"), flush=True)
    assert int((run / "exit").read_text()) == 0
    assert json.loads((run / "status.json").read_text())["ok"]
    if not close:
        wait(lambda: "Type q" in call("block", "capture", "-s", sid, "-b", pane, "--trim"))
        call("block", "send-key", "-s", sid, "-b", pane, "q", "enter")
        wait(lambda: pane not in blocks())
    time.sleep(.5)
    print(label, "shows", trace.events[start:], flush=True)
    return len(trace.events) - start


def install(*flags):
    build_env = dict(os.environ, LOCALAPPDATA=env["LOCALAPPDATA"],
                     GOCACHE=sp.check_output(["go", "env", "GOCACHE"], text=True).strip(),
                     GOFLAGS=" ".join(flags))
    path = sp.check_output(["pwsh", "-NoProfile", "-File", root / "install.ps1"],
                           env=build_env, text=True, encoding="utf-8", timeout=180)
    binary = Path(path.strip())
    assert binary.is_file() and Path(env["LOCALAPPDATA"]) in binary.parents
    return binary


def interrupted_build():
    (base / "pause").touch()
    result = json.loads(call("do", "clutch_build", "force=true", "--json"))
    run = jobs / "runs" / result["id"]
    wait(lambda: (base / "building").exists())
    busy = json.loads(call("do", "clutch_sync", "--json"))
    assert not busy["started"] and busy["blocker"] == result["id"]
    previous = binary.read_bytes()
    assert install() == binary and binary.read_bytes() != previous
    assert not (run / "exit").exists()
    interrupt_worker(int((run / "pid").read_text()), server.pid)
    exit_file = run / "exit"
    wait(lambda: exit_file.exists() and exit_file.stat().st_size)
    assert int(exit_file.read_text()) == 43
    assert install() == binary
    assert not list(binary.parent.glob("previous-*.exe"))
    (base / "pause").unlink()
    print("busy lock and interrupted worker verified", flush=True)


trace = Trace()
with (base / "server.log").open("wb") as log:
    server = sp.Popen([cli, "server", "run", "--listen", env["REX_SERVER"],
                       "--state-dir", base / "server-state", "--restore=false", "--config", cfg],
                      cwd=base, env=env, stdin=sp.DEVNULL, stdout=log, stderr=log,
                      creationflags=sp.DETACHED_PROCESS)
try:
    time.sleep(1)
    sid = call("session", "new", "qa", "--shell=none", "--", "cmd.exe", "/d", "/q")
    sync("install", False)
    assert sync("missing", False) == 2
    binary = install("-tags=previous")
    call("config", "reload")
    time.sleep(.5)
    assert sync("enabled", True) == 1
    sync("close", True, True)
    (remote / "updated").write_text("updated")
    git("add", ".")
    git("commit", "-m", "update")
    sync("update", True)
    assert (base / "plugins/windowless.rex/updated").exists()
    interrupted_build()
    sync("recovery", True)
    binary.rename(binary.with_suffix(".old"))
    failed = json.loads(call("do", "clutch_sync", "--json"))
    assert not failed["started"] and failed["error"]
    last = json.loads((jobs / "last.json").read_text())
    status = json.loads((jobs / "runs" / last["id"] / "status.json").read_text())
    assert status["state"] == "finished" and not status["ok"]
finally:
    try:
        call("api", "call", "server.stop")
    finally:
        try:
            server.wait(timeout=15)
        except sp.TimeoutExpired:
            server.kill()
            server.wait()
            raise


def retry_readonly(func, path, exc):
    if not isinstance(exc[1], PermissionError):
        raise exc[1]
    os.chmod(path, 0o600)
    func(path)


shutil.rmtree(base, onerror=retry_readonly)
