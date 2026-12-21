# windowless.rex

A Windows plugin for [clutch.rex](https://github.com/kevinswiber/clutch.rex) that hides the console that stays open during Install, Update, Sync, Restore, Build, Clean and other detached jobs. Progress still appears in the Rex floating pane. Close it whenever you like. The job keeps running.

A brief console can still appear while clutch.rex reserves the run directory. First installs and config reloads can open other windows too.

## Rex 1.1 doesn't need this plugin

Since server 1.1.0-preview.1, Rex on Windows opens no console for the programs it starts. Once you run Rex 1.1, remove the `kevinswiber/windowless.rex` spec. When no jobs are running, delete `%LOCALAPPDATA%\rex\windowless`.

The stable release, 1.0.1, still opens consoles. To see which server you have, run `rex server status`.

## Use native.rex on older versions

[native.rex](https://github.com/kevinswiber/native.rex) replaces this plugin. It hides the same console, the brief one while clutch.rex reserves the run directory, and both during automatic installation of missing plugins. It also handles clutch.rex's file and lock work. It needs Go 1.25 or newer and a version of clutch.rex with the `native` option.

To switch:

1. Remove the `kevinswiber/windowless.rex` spec. If you keep both, clutch.rex starts jobs through windowless.rex, not native.rex.
2. Turn on the helper in your clutch.rex setup.

   ```lua
   require("clutch").setup({
     native = true,
     spec = {
       { "kevinswiber/native.rex", build = "go run ./cmd/install", lazy = true },
       -- your plugins
     },
   })
   ```

3. Run **Plugins: Sync**. clutch.rex uses the helper from the next config load on. This first Sync can still show a console.
4. Once no jobs are running, delete `%LOCALAPPDATA%\rex\windowless`.

If you can't use native.rex, windowless.rex still works as described below.

## Installation

This is a source build for Windows ARM64 and AMD64. You need Git, Go 1.22 or newer, PowerShell and a version of clutch.rex with [detached job launcher support](https://github.com/kevinswiber/clutch.rex/pull/35). There are no published binaries.

Add a plugin spec to your Rex configuration, for example in %APPDATA%\rex\plugins\windowless.lua.

```lua
return {
  "kevinswiber/windowless.rex",
  lazy = false,
  opts = {},
}
```

Run **Plugins: Sync** once. Then build the executable from the installed checkout in PowerShell. With the default Windows plugin root, run

```powershell
& "$env:LOCALAPPDATA\rex\clutch\windowless.rex\install.ps1"
rex config reload
```

If you set a custom root or XDG_DATA_HOME, run `install.ps1` from that checkout instead. The installer builds for your Go target and prints the installed path under `%LOCALAPPDATA%\rex\windowless\v1\<revision>\`. Keep this location outside the plugin root so a running launcher can finish while clutch.rex updates the checkout.

## Upgrades

After Sync, a change to the Go source requires a new build. If Rex logs **windowless.rex inactive**, rerun the two PowerShell commands above. Until then, jobs use the built-in launcher. The revision directory uses the first 16 hex digits of the SHA-256 of `main_windows.go`. The Lua plugin looks only for the matching revision. A previous installation directly under `v1` also needs this one-time rebuild.

You can rerun the installer while a job is running. It leaves identical builds alone. For a different build of the same source (for example after upgrading Go), it replaces the executable and retries cleanup of locked backups on later installs. Older revisions remain available for rollback. Once their jobs finish, you can remove revisions you no longer need.

Remove the spec and reload to disable the plugin. You can remove the installed executable once all jobs finish. On other operating systems the Lua module does nothing.

## How it works

During startup the plugin checks for the file and registers its path with `clutch.set_job_launcher`. It never downloads, compiles or runs the binary at config load. A missing binary or API leaves the normal launcher in place and logs a warning. Automatic installation of missing plugins starts before plugin setup and still uses the built-in launcher.

Rex starts a detached Windows GUI program. It passes the original arguments to the existing shell with `CREATE_NO_WINDOW`, inherits the working directory and environment, forwards standard streams and returns the shell's exit code. The fixed command in clutch.rex continues to redirect output and record the worker's exit code. The PID file identifies the actual `rex do` worker when its PowerShell probe succeeds.

If Rex cannot start the registered executable, clutch.rex reports a failed run. If the executable cannot start the shell, it writes the error to the job log and records exit 127. Neither failure triggers a retry. If the launcher itself dies before reporting, the run can remain unconfirmed.

## Tests

```powershell
go test ./...
rex config check tests/windowless_spec.lua
python tests/windows.py
```

The integration test requires Python 3.9+, PowerShell 7, Git for Windows, Go, Rex on PATH and a sibling clutch.rex checkout with the launcher API. Set `CLUTCH_REPO` to use a different checkout. Run it on a quiet Windows desktop. It opens real windows and counts terminal show events across the desktop, so unrelated terminal activity can affect the counts.

The test starts a detached scratch server on its own named pipe, installs a local Git fixture and compares repeat palette Sync runs with and without the executable. It samples process ancestry, checks the worker PID, closes a running viewer, updates the plugin, replaces a running launcher, tests a busy lock, interrupts a scratch worker and verifies recovery and failed launch reporting. It prints the fixture directory and keeps it on failure.

When editing `main_windows.go`, run `go test ./...` on Windows. The revision test prints the updated Lua declaration to put in `lua/windowless/init.lua`. Git keeps the Go source in LF format so the installer and test agree across checkouts.

On Windows 11 ARM64 with Rex 1.0.2-snapshot.3201, a repeat Sync showed two Windows Terminal windows without the executable (110 ms and 2,078 ms) and one with it (93 ms). These are show-to-destroy times from one local run. An update that reloaded the config showed another brief console.
