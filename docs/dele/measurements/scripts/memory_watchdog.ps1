# コマンドを起動し、<TargetDir>\fav\debug\deps\fav-*.exe の private メモリを 0.5 秒ごとに見て、
# 上限を超えたら（または時間切れなら）コマンドのプロセスの木を taskkill /F /T で止める（DELE v0.3.0 の評価器の対照 C2 のため）。
#
# 使い方（Git Bash から。R はリポジトリのルート）:
#   powershell -NoProfile -File docs/dele/measurements/scripts/memory_watchdog.ps1 -TargetDir "$W/target" -LimitGB 16 -- \
#     uv run --locked --project loop dele eval --candidate "$W/wt" --target-dir "$W/target" --out "$W/out-c2" --gate G3
#
# 最後に 1 行（ASCII）を書く: exit=<コマンドの終了コード> seconds=<秒> peak_private_GB=<最大> seen=<見つけた fav-*.exe の数> killed=<memory|time|空>
#   kill_exit=<taskkill の終了コード。止めなければ空>（0 でなければ止められていない。コマンドが自然に終わるまで待つ）
# 終了コード: 止めなければコマンドの終了コード。止めたら 99（コマンドの終了コードによらず 0 でない）。引数の誤りは 2。
# watch_g4.ps1 と違い、target の場所を引数で受け取り、コマンドを固定しない。
#
# param を宣言しない: 宣言すると powershell -File が -- の後の -x の形の語（--candidate など）を見張りの引数の名前として扱い、
# 誤りになる（2026-12-16 に確かめた）。宣言しなければ、すべての語がそのまま $args に入るので、自分で読む。
# 起動の引数は Windows の規則（CommandLineToArgvW）で 1 つの文字列に組み立てる（.NET Framework には ArgumentList が無いため）。
$ErrorActionPreference = 'Stop'

function Format-Argument([string]$Value) {
    if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') { return $Value }
    $builder = New-Object System.Text.StringBuilder
    [void]$builder.Append('"')
    $backslashes = 0
    foreach ($ch in $Value.ToCharArray()) {
        if ($ch -eq '\') { $backslashes++; continue }
        if ($ch -eq '"') { [void]$builder.Append('\', 2 * $backslashes + 1) }
        elseif ($backslashes -gt 0) { [void]$builder.Append('\', $backslashes) }
        $backslashes = 0
        [void]$builder.Append($ch)
    }
    # 閉じる引用符の前の \ は倍にする
    if ($backslashes -gt 0) { [void]$builder.Append('\', 2 * $backslashes) }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Stop-Usage([string]$Message) {
    [Console]::Error.WriteLine("memory_watchdog: $Message (usage: -TargetDir <dir> -LimitGB <GB> [-TimeoutMinutes <min>] -- <command>)")
    exit 2
}

$TargetDir = ''
$LimitGB = [double]0
$TimeoutMinutes = [double]180
$words = @()
$index = 0
while ($true) {
    if ($index -ge $args.Count) { Stop-Usage 'no -- before the command' }
    $word = [string]$args[$index]
    if ($word -eq '--') {
        $words = @($args | Select-Object -Skip ($index + 1) | ForEach-Object { [string]$_ })
        break
    }
    if ($index + 1 -ge $args.Count) { Stop-Usage "missing value for $word" }
    $value = [string]$args[$index + 1]
    $number = [double]0
    switch -CaseSensitive ($word) {
        '-TargetDir' { $TargetDir = $value }
        '-LimitGB' {
            if (-not [double]::TryParse($value, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture, [ref]$number)) { Stop-Usage "not a number: $value" }
            $LimitGB = $number
        }
        '-TimeoutMinutes' {
            if (-not [double]::TryParse($value, [System.Globalization.NumberStyles]::Float, [System.Globalization.CultureInfo]::InvariantCulture, [ref]$number)) { Stop-Usage "not a number: $value" }
            $TimeoutMinutes = $number
        }
        default { Stop-Usage "unknown option $word" }
    }
    $index += 2
}
if ($TargetDir -eq '') { Stop-Usage '-TargetDir is required' }
if (-not ($LimitGB -gt 0) -or -not ($TimeoutMinutes -gt 0)) { Stop-Usage '-LimitGB and -TimeoutMinutes must be greater than 0' }
if ($words.Count -eq 0) { Stop-Usage 'no command after --' }

# \ と / が混ざっても当たるように、絶対パスに直してから照合する
$deps = [System.IO.Path]::GetFullPath((Join-Path $TargetDir 'fav\debug\deps')).TrimEnd('\')
$application = Get-Command -Name $words[0] -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $application) { Stop-Usage "command not found: $($words[0])" }

$info = New-Object System.Diagnostics.ProcessStartInfo
$info.FileName = $application.Source
$info.Arguments = (@($words | Select-Object -Skip 1) | ForEach-Object { Format-Argument $_ }) -join ' '
$info.UseShellExecute = $false
[Console]::Error.WriteLine("memory_watchdog: deps=$deps limit_GB=$LimitGB timeout_minutes=$TimeoutMinutes")
[Console]::Error.WriteLine("memory_watchdog: start $($info.FileName) $($info.Arguments)")

$limit = [long]($LimitGB * 1GB)
$start = Get-Date
$deadline = $start.AddMinutes($TimeoutMinutes)
$peak = [long]0
$seen = @{}
$killed = ''
$killExit = ''
$process = [System.Diagnostics.Process]::Start($info)
while (-not $process.HasExited) {
    Start-Sleep -Milliseconds 500
    foreach ($candidate in @(Get-Process -Name 'fav-*' -ErrorAction SilentlyContinue)) {
        $path = $candidate.Path
        if ($null -eq $path) { continue }
        if (-not [string]::Equals([System.IO.Path]::GetDirectoryName($path), $deps, [System.StringComparison]::OrdinalIgnoreCase)) { continue }
        $seen[$candidate.Id] = $true
        if ($candidate.PrivateMemorySize64 -gt $peak) { $peak = $candidate.PrivateMemorySize64 }
        if ($candidate.PrivateMemorySize64 -gt $limit) { $killed = 'memory' }
    }
    if ($killed -eq '' -and (Get-Date) -gt $deadline) { $killed = 'time' }
    if ($killed -ne '') {
        & "$env:SystemRoot\System32\taskkill.exe" /F /T /PID $process.Id | Out-Null
        $killExit = $LASTEXITCODE
        break
    }
}
$process.WaitForExit()
$seconds = ((Get-Date) - $start).TotalSeconds
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$line = [string]::Format($culture, 'exit={0} seconds={1:0} peak_private_GB={2:0.00} seen={3} killed={4} kill_exit={5}', $process.ExitCode, $seconds, ($peak / 1GB), $seen.Count, $killed, $killExit)
[Console]::Out.WriteLine($line)
if ($killed -ne '') { exit 99 }
exit $process.ExitCode
