# Shared target and process checks for both PowerShell scripts.
function Get-RoburTargets {
    $base = 'C:\Program Files'
    $targets = @(
        foreach ($candidate in Get-ChildItem -LiteralPath $base -Directory -Filter 'Topomatic Robur*') {
            if ($candidate.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                Write-Warning "Skipping link: $($candidate.FullName)"
                continue
            }
            $lib = Join-Path $candidate.FullName 'Lib'
            if (-not (Test-Path -LiteralPath $lib -PathType Container)) {
                Write-Warning "Skipping directory without Lib: $($candidate.FullName)"
                continue
            }
            if ((Get-Item -LiteralPath $lib).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                Write-Warning "Skipping linked Lib: $($candidate.FullName)"
                continue
            }
            $candidate
        }
    )
    if ($targets.Count -eq 0) { throw 'No Robur installations under C:\Program Files\Topomatic Robur* with a Lib directory.' }
    $targets | Sort-Object FullName
}
function Assert-RoburClosed([object[]] $targets) {
    $names = @('Robur')
    foreach ($t in $targets) {
        $names += @(Get-ChildItem -LiteralPath $t.FullName -File -Filter '*.exe' | ForEach-Object { $_.BaseName })
    }
    $running = @(Get-Process -Name ($names | Sort-Object -Unique) -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $PID })
    if ($running.Count -gt 0) { throw "Close all Robur versions first: $($running.ProcessName -join ', ')" }
}
function New-RoburBackup([object[]] $targets, [System.Collections.IDictionary] $files) {
    $backup = Join-Path (Join-Path $env:ProgramData 'HeightTransfer\Backups') ((Get-Date -Format 'yyyyMMdd_HHmmss_fff') + '_' + $PID + '_' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $backup -Force | Out-Null
    $plan = @(
        foreach ($t in $targets) {
            $folder = Join-Path $backup $t.Name
            New-Item -ItemType Directory -Path $folder | Out-Null
            foreach ($name in $files.Keys) {
                $destination = Join-Path $t.FullName $files[$name]
                $old = Join-Path $folder $name
                $existed = Test-Path -LiteralPath $destination
                if ($existed) {
                    $item = Get-Item -LiteralPath $destination
                    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        throw "Plugin destination is a link or directory: $destination"
                    }
                    Copy-Item -LiteralPath $destination -Destination $old
                }
                [pscustomobject]@{ Name=$name; Destination=$destination; Old=$old; Existed=$existed }
            }
        }
    )
    [pscustomobject]@{ Folder=$backup; Plan=$plan }
}
function Restore-RoburFiles([object[]] $touched) {
    $failed = @()
    foreach ($entry in $touched) {
        try {
            if ($entry.Existed) { Copy-Item -LiteralPath $entry.Old -Destination $entry.Destination -Force }
            elseif (Test-Path -LiteralPath $entry.Destination) { Remove-Item -LiteralPath $entry.Destination -Force }
        } catch { $failed += $entry.Destination; Write-Warning "Rollback failed: $($entry.Destination)" }
    }
    if ($failed.Count -gt 0) { Write-Warning 'Some files could not be restored. Use the backup folder.' }
}
