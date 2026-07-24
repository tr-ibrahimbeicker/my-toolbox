#!/usr/bin/env pwsh
# Windows installer for my-toolbox.
# Generates a .cmd shim for each Python script in a local bin directory
# and ensures that directory is on your user PATH.

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BinDir = Join-Path $HOME ".local\bin"

# Pick a Python launcher: prefer the `py` launcher, fall back to `python`.
$PyCmd = if (Get-Command py -ErrorAction SilentlyContinue) { "py -3" }
         elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" }
         else { $null }

if (-not $PyCmd) {
    Write-Error "Python 3 not found on PATH. Install it from https://python.org (check 'Add Python to PATH')."
}

New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

Get-ChildItem -Path $ScriptDir -Filter *.py | ForEach-Object {
    $name = $_.BaseName
    $target = $_.FullName
    $shim = Join-Path $BinDir "$name.cmd"

    # %* forwards all arguments to the script.
    Set-Content -Path $shim -Encoding ASCII -Value @(
        "@echo off",
        "$PyCmd `"$target`" %*"
    )
    Write-Host "Installed: $name -> $shim"
}

# Check whether BinDir is on the user PATH.
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$BinDir*") {
    Write-Host ""
    Write-Host "WARNING: $BinDir is not on your PATH."
    $answer = Read-Host "Add it to your user PATH now? [y/N]"
    if ($answer -eq "y" -or $answer -eq "Y") {
        $newPath = if ($userPath) { "$userPath;$BinDir" } else { $BinDir }
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Write-Host "Added. Open a new terminal for the change to take effect."
    } else {
        Write-Host "Add this directory to your PATH manually to run the tools by name."
    }
}

Write-Host ""
Write-Host "Done."
