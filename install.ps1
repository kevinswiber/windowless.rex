$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT' -or !$env:LOCALAPPDATA) {
    throw 'Run this installer on Windows with LOCALAPPDATA set.'
}
$dir = Join-Path $env:LOCALAPPDATA 'rex\windowless\v1'
$target = Join-Path $dir 'windowless.exe'
[IO.Directory]::CreateDirectory($dir) | Out-Null
$temp = Join-Path $dir ("build-" + [guid]::NewGuid() + ".exe")
Push-Location -LiteralPath $PSScriptRoot
try {
    if ((go env GOOS) -ne 'windows' -or (go env GOARCH) -notin 'arm64','amd64') {
        throw 'Use Go for Windows arm64 or amd64.'
    }
    go build -trimpath -buildvcs=false -ldflags="-H windowsgui" -o $temp .
    if ($LASTEXITCODE) { throw 'Launcher build failed.' }
    if ([IO.File]::Exists($target)) {
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $temp).Hash) {
            throw "A different build exists. After jobs finish, move $target aside and retry."
        }
    } else {
        [IO.File]::Move($temp, $target)
    }
    Write-Output $target
} finally {
    Pop-Location
    [IO.File]::Delete($temp)
}
