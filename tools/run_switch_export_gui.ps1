param(
    [string]$NukeExe = "",
    [string]$Template = "",
    [string]$Source = "",
    [string]$Destination = "",
    [switch]$SafeMode = $true,
    [ValidateSet("single", "range")]
    [string]$FrameMode = "single",
    [Nullable[int]]$Frame = $null,
    [switch]$Overwrite,
    [switch]$StopOnError
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()

if (-not ("Win32Dpi" -as [type])) {
    Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
public static class Win32Dpi {
    [DllImport("user32.dll")]
    public static extern bool SetProcessDPIAware();
}
"@ | Out-Null
}
[void][Win32Dpi]::SetProcessDPIAware()

function Select-Folder {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Title,
        [string]$InitialPath = ""
    )

    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = $Title
    $dialog.Filter = "Folders|*.folder"
    $dialog.CheckFileExists = $false
    $dialog.CheckPathExists = $true
    $dialog.ValidateNames = $false
    $dialog.Multiselect = $false
    $dialog.FileName = "Select this folder"
    if ($InitialPath -and (Test-Path $InitialPath)) {
        $dialog.InitialDirectory = (Resolve-Path $InitialPath).Path
    }

    $result = $dialog.ShowDialog()
    if ($result -ne [System.Windows.Forms.DialogResult]::OK) {
        throw "Canceled by user."
    }

    $selected = $dialog.FileName
    if ($selected -and (Test-Path $selected -PathType Container)) {
        return (Resolve-Path $selected).Path
    }

    $parent = Split-Path -Parent $selected
    if ($parent -and (Test-Path $parent -PathType Container)) {
        return (Resolve-Path $parent).Path
    }

    throw "Could not resolve selected folder."
}

function Select-File {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Title,
        [Parameter(Mandatory = $true)]
        [string]$Filter,
        [string]$InitialDirectory = ""
    )

    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = $Title
    $dialog.Filter = $Filter
    if ($InitialDirectory -and (Test-Path $InitialDirectory)) {
        $dialog.InitialDirectory = $InitialDirectory
    }

    $result = $dialog.ShowDialog()
    if ($result -ne [System.Windows.Forms.DialogResult]::OK) {
        throw "Canceled by user."
    }
    return $dialog.FileName
}

function Test-ExistingPngOutputs {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RootPath
    )

    return $null -ne (
        Get-ChildItem -Path $RootPath -Filter "*.png" -File -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1
    )
}

function Prompt-OverwriteExistingOutputs {
    param(
        [Parameter(Mandatory = $true)]
        [string]$DestinationPath
    )

    $message = "Existing PNGs were found in:`n$DestinationPath`n`nOverwrite them?"
    $result = [System.Windows.Forms.MessageBox]::Show(
        $message,
        "Overwrite Existing PNGs",
        [System.Windows.Forms.MessageBoxButtons]::YesNoCancel,
        [System.Windows.Forms.MessageBoxIcon]::Question
    )

    if ($result -eq [System.Windows.Forms.DialogResult]::Cancel) {
        throw "Canceled by user."
    }

    return $result -eq [System.Windows.Forms.DialogResult]::Yes
}

function Resolve-PlainPath {
    param(
        [Parameter(Mandatory = $true)]
        [string]$PathText
    )

    if (Test-Path -LiteralPath $PathText) {
        return (Resolve-Path -LiteralPath $PathText).ProviderPath
    }

    return [System.IO.Path]::GetFullPath($PathText)
}

function Resolve-NukeExe {
    param([string]$CurrentValue)

    if ($CurrentValue -and (Test-Path $CurrentValue)) {
        return (Resolve-Path $CurrentValue).Path
    }

    $knownCandidates = @(
        $env:NUKE_EXE,
        "C:\Program Files\Nuke15.0v4\Nuke15.0.exe",
        "C:\Program Files\Nuke15.0v5\Nuke15.0.exe",
        "C:\Program Files\Nuke15.1v1\Nuke15.1.exe",
        "C:\Program Files\Nuke15.2v1\Nuke15.2.exe"
    )

    $discovered = @()
    $programFilesRoots = @(
        $env:ProgramFiles,
        $env:ProgramW6432
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique

    foreach ($root in $programFilesRoots) {
        $nukeDirs = @(Get-ChildItem -Path $root -Directory -Filter "Nuke*" -ErrorAction SilentlyContinue)
        foreach ($dir in $nukeDirs) {
            $exe = Get-ChildItem -Path $dir.FullName -File -Filter "Nuke*.exe" -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($exe) {
                $discovered += $exe.FullName
            }
        }
    }

    $candidates = @(
        @($knownCandidates + $discovered) |
        Where-Object { $_ -and (Test-Path $_) } |
        Select-Object -Unique
    )

    if ($candidates.Count -gt 0) {
        return (Resolve-Path $candidates[0]).Path
    }

    $picked = Select-File -Title "Select Nuke Executable" -Filter "Nuke executable (*.exe)|*.exe"
    return (Resolve-Path $picked).Path
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$batchScript = Join-Path $scriptDir "nuke_batch_profiled_export.py"

if (-not (Test-Path $batchScript)) {
    throw "Missing batch script: $batchScript"
}

$NukeExe = Resolve-NukeExe -CurrentValue $NukeExe
$NukeExe = Resolve-PlainPath -PathText $NukeExe

if (-not $Template -or -not (Test-Path $Template)) {
    $Template = Select-File -Title "Select Switch Export Template (.nk)" -Filter "Nuke scripts (*.nk)|*.nk"
}
$Template = Resolve-PlainPath -PathText $Template

if (-not $Source -or -not (Test-Path $Source)) {
    $Source = Select-Folder -Title "Select Source EXR Root Folder" -InitialPath $Source
}
$Source = Resolve-PlainPath -PathText $Source

if (-not $Destination) {
    $Destination = Select-Folder -Title "Select Destination Export Root Folder" -InitialPath $Destination
}
$Destination = Resolve-PlainPath -PathText $Destination

if (-not (Test-Path $Destination)) {
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
}

$effectiveOverwrite = $Overwrite.IsPresent
if (-not $effectiveOverwrite -and (Test-ExistingPngOutputs -RootPath $Destination)) {
    $effectiveOverwrite = Prompt-OverwriteExistingOutputs -DestinationPath $Destination
}

$args = @(
    "-t", $batchScript,
    "--template", $Template,
    "--src", $Source,
    "--dst", $Destination,
    "--profile", "switch_configurator",
    "--ext", "png",
    "--frame-mode", $FrameMode
)

if ($Frame -ne $null) {
    $args += @("--frame", [string]$Frame)
}

if ($effectiveOverwrite) {
    $args += "--overwrite"
}

if ($StopOnError) {
    $args += "--stop-on-error"
}

if ($SafeMode) {
    $args = @("--safe") + $args
}

if ($env:CUDA_CACHE_MAXSIZE) {
    try {
        $cudaCache = [Int64]$env:CUDA_CACHE_MAXSIZE
        if ($cudaCache -lt 2147483648) {
            Remove-Item Env:CUDA_CACHE_MAXSIZE -ErrorAction SilentlyContinue
            Write-Host "Cleared CUDA_CACHE_MAXSIZE for this run (was below 2GB)."
        }
    } catch {
        Remove-Item Env:CUDA_CACHE_MAXSIZE -ErrorAction SilentlyContinue
        Write-Host "Cleared CUDA_CACHE_MAXSIZE for this run (invalid value)."
    }
}

Write-Host "Nuke:" $NukeExe
Write-Host "Template:" $Template
Write-Host "Source:" $Source
Write-Host "Destination:" $Destination
Write-Host "Profile:" "switch_configurator"
Write-Host "SafeMode:" $SafeMode
Write-Host "FrameMode:" $FrameMode
Write-Host "Overwrite:" $effectiveOverwrite
if ($Frame -ne $null) {
    Write-Host "Frame:" $Frame
}
Write-Host ""

& $NukeExe @args
exit $LASTEXITCODE
