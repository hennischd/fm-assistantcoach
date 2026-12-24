# Runs Installieren.bat from start to end against a stand-in for the game. Only for the CI: it changes the Steam entry in the
# registry and installs into the user's folder.
$ErrorActionPreference = 'Stop'
if (-not $env:CI) { throw 'Only for the CI.' }
$root = Split-Path $PSScriptRoot
$steam = Join-Path $env:RUNNER_TEMP 'Steam'
$game = Join-Path $env:RUNNER_TEMP 'Second library\steamapps\common\Football Manager 27'
New-Item -ItemType Directory -Force "$steam\steamapps", $game, 'HKCU:\Software\Valve\Steam' | Out-Null
Set-ItemProperty 'HKCU:\Software\Valve\Steam' SteamPath $steam.Replace('\', '/')
$library = (Split-Path (Split-Path (Split-Path $game))).Replace('\', '\\')
Set-Content "$steam\steamapps\libraryfolders.vdf" "`"libraryfolders`" { `"1`" { `"path`"`t`t`"$library`" } }"
# Like BepInEx on the first start: leaves the interop files behind.
Add-Type -OutputType ConsoleApplication -OutputAssembly "$game\fm.exe" -TypeDefinition @'
public static class Game {
    public static void Main() {
        string folder = System.IO.Path.Combine(System.AppDomain.CurrentDomain.BaseDirectory, "BepInEx", "interop");
        System.IO.Directory.CreateDirectory(folder);
        System.Threading.Thread.Sleep(5000);
        System.IO.File.WriteAllText(System.IO.Path.Combine(folder, "Il2Cppmscorlib.dll"), "");
    }
}
'@

$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
$env:DOTNET_ROOT = $null
$env:UseGameStubs = 'true'  # MSBuild takes it as a property
$target = Join-Path $HOME 'fm-assistantcoach'
$plugin = "$game\BepInEx\plugins\CoTrainer\CoTrainer.Plugin.dll"

function Install([string]$bat) {
    cmd.exe /c "`"$bat`" -Yes -Ref $env:GITHUB_SHA < nul"
    if ($LASTEXITCODE -ne 0) { throw "$bat failed" }
}
function Assert-File([string]$file) { if (-not (Test-Path -LiteralPath $file)) { throw "Missing: $file" } }

Install "$root\Installieren.bat"
Assert-File $plugin
Assert-File "$game\winhttp.dll"
Assert-File "$game\BepInEx\core\BepInEx.Unity.IL2CPP.dll"
Assert-File "$(Join-Path ([Environment]::GetFolderPath('Desktop')) 'FM CoTrainer.lnk')"

Write-Host '--- Update, started from the installed folder, which it replaces'
Remove-Item -LiteralPath $plugin
Install "$target\Installieren.bat"
Assert-File $plugin

Write-Host '--- The page starts by double-click'
$page = Start-Process cmd.exe "/c `"`"$target\Co-Trainer.bat`"`"" -PassThru -WindowStyle Hidden
try {
    $deadline = (Get-Date).AddMinutes(3)
    while ($true) {
        try { $status = (Invoke-WebRequest -UseBasicParsing 'http://localhost:5128/' -TimeoutSec 5).StatusCode; break } catch {
            if ((Get-Date) -gt $deadline) { throw 'The page did not start.' }
            Start-Sleep -Seconds 2
        }
    }
    Write-Host "The page answers: $status"
} finally { taskkill.exe /T /F /PID $page.Id | Out-Null }
exit 0
