# G4（bootstrap_full_self_hosting）を、メモリと時間の監視つきで 1 件だけ実行する（2026-12-10 の確認に使ったもの）。
#
# 記録として残す。コマンドは確認したときのまま（--ignored と --nocapture 付き）。
# 評価器（dele eval）の G4 は --include-ignored を使い、--nocapture は付けない（docs/dele/versions/v0.2.0/spec.md 決めること 1）。
#
# 使い方: powershell -NoProfile -File watch_g4.ps1 [-FavDir <リポジトリ>\fav] [-OutDir <ログの置き場>]
# 2026-12-10 の結果: Stage 1 は通り、Stage 2 の途中、約 50 秒でテストのプロセスの private メモリが 40 GB を超えたので止めた。
# 監視は target がリポジトリの中（fav\target）にある前提で、テストのプロセスをパスで探す。
param(
    [string]$FavDir = (Join-Path $PSScriptRoot '..\..\..\..\fav'),
    [string]$OutDir = $env:TEMP
)
$ErrorActionPreference = 'Stop'
$log = Join-Path $OutDir 'g4-single.log'
$err = Join-Path $OutDir 'g4-single.err.log'
$env:CARGO_TERM_COLOR = 'never'
$p = Start-Process -FilePath 'cargo' -ArgumentList @('test', '--locked', '--bin', 'fav', '--', '--ignored', '--exact', 'driver::self_tests::bootstrap_full_self_hosting', '--test-threads=1', '--nocapture') `
    -WorkingDirectory $FavDir -RedirectStandardOutput $log -RedirectStandardError $err -PassThru -NoNewWindow
$limit = 40GB
$deadline = (Get-Date).AddMinutes(20)
$peak = 0
$start = Get-Date
$killed = ''
while (-not $p.HasExited) {
    Start-Sleep -Milliseconds 500
    $t = Get-Process -Name 'fav-*' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*\target\debug\deps\fav-*.exe' }
    foreach ($x in $t) {
        if ($x.PrivateMemorySize64 -gt $peak) { $peak = $x.PrivateMemorySize64 }
        if ($x.PrivateMemorySize64 -gt $limit) { $killed = 'memory'; & "$env:SystemRoot\System32\taskkill.exe" /F /T /PID $p.Id | Out-Null }
    }
    if ((Get-Date) -gt $deadline) { $killed = 'time'; & "$env:SystemRoot\System32\taskkill.exe" /F /T /PID $p.Id | Out-Null }
}
$p.WaitForExit()
"exit={0} seconds={1:N0} peak_private_GB={2:N2} killed={3}" -f $p.ExitCode, ((Get-Date) - $start).TotalSeconds, ($peak / 1GB), $killed
