$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'installer\targets.ps1')
$targets = @(Get-RoburTargets)
Assert-RoburClosed $targets
$files = [ordered]@{
    'height_transfer.py' = 'Lib\height_transfer.py'
    'height_transfer.plugin' = 'height_transfer.plugin'
}
$transaction = New-RoburBackup $targets $files
Write-Host "Backup: $($transaction.Folder)"
Assert-RoburClosed $targets
$done = @()
try {
    foreach ($entry in $transaction.Plan) {
        if ($entry.Existed) {
            $done += $entry
            Remove-Item -LiteralPath $entry.Destination -Force
            Write-Host "Removed: $($entry.Destination)"
        }
    }
} catch {
    Restore-RoburFiles $done
    throw
}
Write-Host "Only Height Transfer files were removed from all $($targets.Count) Robur directories."
