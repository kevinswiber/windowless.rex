$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT' -or !$env:LOCALAPPDATA) {
    throw 'Run this installer on Windows with LOCALAPPDATA set.'
}
$source = Join-Path $PSScriptRoot 'main_windows.go'
$hash = (Get-FileHash -LiteralPath $source).Hash
$revision = $hash.Substring(0, 16).ToLowerInvariant()
$dir = Join-Path $env:LOCALAPPDATA "rex\windowless\v1\$revision"
$target = Join-Path $dir 'windowless.exe'
[IO.Directory]::CreateDirectory($dir) | Out-Null
$temp = Join-Path $dir ("build-" + [guid]::NewGuid() + ".exe")
Push-Location -LiteralPath $PSScriptRoot
try {
    if ((go env GOOS) -ne 'windows' -or (go env GOARCH) -notin 'arm64','amd64') {
        throw 'Use Go for Windows arm64 or amd64.'
    }
    go build -trimpath -buildvcs=false -ldflags="-H windowsgui" -o $temp $source
    if ($LASTEXITCODE) { throw 'Launcher build failed.' }
    if ((Get-FileHash -LiteralPath $source).Hash -ne $hash) {
        throw 'The launcher source changed during the build. Run install.ps1 again.'
    }
    if ([IO.File]::Exists($target)) {
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $temp).Hash) {
            # Replace in one step so a concurrent Sync can always open the path.
            $backup = Join-Path $dir ("previous-" + [guid]::NewGuid() + ".exe")
            [IO.File]::Replace($temp, $target, $backup)
        }
    } else {
        [IO.File]::Move($temp, $target)
    }
    # A running image can stay locked until the job exits. Retry on later installs.
    foreach ($file in [IO.Directory]::EnumerateFiles($dir, 'previous-*.exe')) {
        if ([IO.Path]::GetFileName($file) -match '^previous-[0-9a-f-]{36}\.exe$') {
            try { [IO.File]::Delete($file) }
            catch [IO.IOException] {}
            catch [UnauthorizedAccessException] {}
        }
    }
    Write-Output $target
} finally {
    Pop-Location
    [IO.File]::Delete($temp)
}
