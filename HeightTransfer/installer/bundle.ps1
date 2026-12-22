# Match installer/bundle.py without requiring Python on the target machine.
function Get-HeightTransferScript([string] $SourceRoot) {
    $encoding = [Text.UTF8Encoding]::new($false, $true)
    $entry = [IO.File]::ReadAllText((Join-Path $SourceRoot 'height_transfer.py'), $encoding).Replace("`r`n", "`n")
    $pattern = '(?m)^from (ht_robur\.\w+\.\w+) import (\w+)$'
    $expand = [Text.RegularExpressions.MatchEvaluator] {
        param($match)
        $relative = $match.Groups[1].Value.Replace('.', '/') + '.py'
        $path = Join-Path $SourceRoot $relative
        $text = [IO.File]::ReadAllText($path, $encoding).Replace("`r`n", "`n")
        $start = $text.IndexOf(('class ' + $match.Groups[2].Value + '('), [StringComparison]::Ordinal)
        if ($start -lt 0) { throw "Missing class in $path" }
        $separator = if ($entry.Substring($match.Index + $match.Length).StartsWith("`n`n`n")) { '' } else { "`n`n" }
        return $text.Substring($start).TrimEnd() + $separator
    }
    $scriptText = [regex]::Replace($entry, $pattern, $expand)
    if ($scriptText -eq $entry -or $scriptText.Contains('from ht_robur.')) {
        throw 'Invalid ht_robur imports'
    }
    return $scriptText
}
