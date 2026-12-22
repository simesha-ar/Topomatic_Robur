$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'installer\targets.ps1')
. (Join-Path $PSScriptRoot 'installer\bundle.ps1')
$targets = @(Get-RoburTargets)
Assert-RoburClosed $targets
$files = [ordered]@{
    'height_transfer.py' = 'Lib\height_transfer.py'
    'height_transfer.plugin' = 'height_transfer.plugin'
}
foreach ($name in $files.Keys) {
    $source = Join-Path (Join-Path $PSScriptRoot 'src') $name
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "Source file not found: $source" }
}
$root = Join-Path $PSScriptRoot 'src'
$scriptText = Get-HeightTransferScript $root
$bundle = [IO.Path]::GetTempFileName()
try {
    [IO.File]::WriteAllText($bundle, $scriptText, [Text.UTF8Encoding]::new($false))
    $sources = @{
        'height_transfer.py' = $bundle
        'height_transfer.plugin' = Join-Path $root 'height_transfer.plugin'
    }
    Write-Host "Installing Height Transfer 0.0.34 into $($targets.Count) Robur directories:"
    $targets | ForEach-Object { Write-Host $_.FullName }
    $transaction = New-RoburBackup $targets $files
    Write-Host "Backup: $($transaction.Folder)"
    Assert-RoburClosed $targets
    $done = @()
    try {
        foreach ($entry in $transaction.Plan) {
            $source = $sources[$entry.Name]
            $done += $entry
            Copy-Item -LiteralPath $source -Destination $entry.Destination -Force
            if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $entry.Destination -Algorithm SHA256).Hash) {
                throw "Hash mismatch: $($entry.Destination)"
            }
            Write-Host "Installed and verified: $($entry.Destination)" -ForegroundColor Green
        }
    } catch {
        Restore-RoburFiles $done
        throw
    }
    Write-Host "Height Transfer 0.0.34 installed in $($targets.Count) Robur directories."
} finally {
    Remove-Item -LiteralPath $bundle -Force
}
