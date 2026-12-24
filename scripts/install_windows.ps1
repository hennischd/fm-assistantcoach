# Sets up the co-trainer on Windows, or updates it: BepInEx, .NET SDK, uv, the co-trainer itself and the plugin.
# Started by Installieren.bat. Needs no administrator rights, and skips whatever is already there.
# Has to run on Windows PowerShell 5.1, which every Windows 10 and 11 brings. It needs this file's byte order mark.
param(
    [string]$Game,          # the folder holding fm.exe, if it isn't found through Steam
    [string]$Ref = 'HEAD',  # which version of the co-trainer to download
    [switch]$Yes            # don't ask before starting
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # the progress bar makes downloads many times slower
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$GameName = 'Football Manager 27'
$Target = Join-Path $HOME 'fm-assistantcoach'
$BepInExPage = 'https://builds.bepinex.dev/projects/bepinex_be'
$BepInExKnown = '/projects/bepinex_be/794/BepInEx-Unity.IL2CPP-win-x64-6.0.0-be.794%2B54792c7.zip'

$German = (Get-UICulture).TwoLetterISOLanguageName -eq 'de'
function Say([string]$de, [string]$en, [string]$color = 'Gray') { Write-Host $(if ($German) { $de } else { $en }) -ForegroundColor $color }
function Step([string]$de, [string]$en) { Write-Host ''; Say $de $en 'Cyan' }
function Stop-Setup([string]$de, [string]$en) { Write-Host ''; Say $de $en 'Yellow'; exit 1 }

function Find-Game {
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    foreach ($folder in @($steam, "${env:ProgramFiles(x86)}\Steam") | Where-Object { $_ }) {
        $libraries = @($folder)
        $index = Join-Path $folder 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $index) {
            $listed = [regex]::Matches([IO.File]::ReadAllText($index), '"path"\s+"([^"]+)"')
            $libraries += $listed | ForEach-Object { $_.Groups[1].Value.Replace('\\', '\') }
        }
        foreach ($library in $libraries) {
            # Not Join-Path: it fails on a library whose drive is unplugged.
            $found = "$library\steamapps\common\$GameName".Replace('/', '\')
            if (Test-Path -LiteralPath "$found\fm.exe") { return $found }
        }
    }
}

function Select-Game {
    Say "Ich finde $GameName nicht über Steam. Bitte wähle den Ordner, in dem fm.exe liegt." `
        "I can't find $GameName through Steam. Please choose the folder that holds fm.exe."
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = "$GameName (fm.exe)"
    $dialog.ShowNewFolderButton = $false
    if ($dialog.ShowDialog() -eq 'OK') { return $dialog.SelectedPath }
}

function Test-GameRunning { [bool](Get-Process -Name fm -ErrorAction SilentlyContinue) }

function Wait-GameClosed {
    if (-not (Test-GameRunning)) { return }
    Say 'Das Spiel läuft noch. Bitte speichere und beende es, danach geht es hier von selbst weiter.' `
        'The game is still running. Please save and quit it, then this continues by itself.' 'Yellow'
    while (Test-GameRunning) { Start-Sleep -Seconds 2 }
}

function Install-BepInEx([string]$game) {
    $core = "$game\BepInEx\core"
    if ((Test-Path -LiteralPath $core) -and -not (Test-Path -LiteralPath "$core\BepInEx.Unity.IL2CPP.dll")) {
        Stop-Setup "In $game liegt ein BepInEx, das nicht zu FM27 passt (BepInEx 5 oder Mono). Entferne es und starte die Einrichtung neu." `
            "$game holds a BepInEx that doesn't fit FM27 (BepInEx 5 or Mono). Remove it and start the setup again."
    }
    # A virus scanner sometimes takes winhttp.dll away. Without it BepInEx never starts.
    if ((Test-Path -LiteralPath $core) -and (Test-Path -LiteralPath "$game\winhttp.dll")) {
        Say 'Schon da.' 'Already there.'
        return
    }
    $path = $BepInExKnown
    try {
        $page = (Invoke-WebRequest -UseBasicParsing $BepInExPage).Content
        $newest = [regex]::Match($page, '/projects/bepinex_be/\d+/BepInEx-Unity\.IL2CPP-win-x64-[^"''<>\s]+\.zip')
        if ($newest.Success) { $path = $newest.Value }
    } catch { }  # the page is down or looks different: take the build we know
    $zip = Join-Path $env:TEMP 'cotrainer_bepinex.zip'
    Invoke-WebRequest -UseBasicParsing "https://builds.bepinex.dev$path" -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath $game -Force
    Remove-Item -LiteralPath $zip
    if (-not (Test-Path -LiteralPath "$game\winhttp.dll")) {
        Stop-Setup 'Die Datei winhttp.dll von BepInEx fehlt gleich nach dem Entpacken. Vermutlich hat der Virenschutz sie entfernt, sieh dort im Verlauf nach.' `
            "BepInEx's file winhttp.dll is missing right after unpacking. Your virus scanner probably removed it, check its history."
    }
}

function Find-Uv {
    $command = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    $installed = Join-Path $HOME '.local\bin\uv.exe'
    if (Test-Path -LiteralPath $installed) { return $installed }
}

function Install-Uv {
    $uv = Find-Uv
    if ($uv) { Say 'Schon da.' 'Already there.'; return $uv }
    # In a PowerShell of its own, as uv documents it. Out-Host keeps its output from becoming our return value.
    powershell.exe -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex' | Out-Host
    $uv = Find-Uv
    if (-not $uv) { throw 'uv: installation failed' }
    return $uv
}

function Test-Sdk([string]$dotnet) {
    if (-not $dotnet -or -not (Test-Path -LiteralPath $dotnet)) { return $false }
    [bool]((& $dotnet --list-sdks) | Where-Object { $_ -match '^(\d+)\.' -and [int]$Matches[1] -ge 8 })
}

function Install-Sdk {
    $own = Join-Path $env:LOCALAPPDATA 'Microsoft\dotnet'
    $command = Get-Command dotnet.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command -and (Test-Sdk $command.Source)) { Say 'Schon da.' 'Already there.'; return }
    if (Test-Sdk "$own\dotnet.exe") {
        Say 'Schon da.' 'Already there.'
    } else {
        $script = Join-Path $env:TEMP 'cotrainer_dotnet_install.ps1'
        Invoke-WebRequest -UseBasicParsing 'https://dot.net/v1/dotnet-install.ps1' -OutFile $script
        powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Channel 10.0 -InstallDir $own -NoPath | Out-Host
        Remove-Item -LiteralPath $script
        if (-not (Test-Sdk "$own\dotnet.exe")) { throw '.NET SDK: installation failed' }
    }
    # Only for this window: the build below is all that needs it.
    $env:DOTNET_ROOT = $own
    $env:PATH = "$own;$env:PATH"
}

function Get-CoTrainer {
    if (Test-Path -LiteralPath "$Target\.git") {
        Say "$Target ist ein Git-Ordner, ich lasse ihn, wie er ist." "$Target is a Git folder, I leave it as it is."
        return
    }
    $archive = Join-Path $env:TEMP 'cotrainer.tar.gz'
    Invoke-WebRequest -UseBasicParsing "https://github.com/hennischd/fm-assistantcoach/archive/$Ref.tar.gz" -OutFile $archive
    New-Item -ItemType Directory -Force $Target | Out-Null
    # The full path, because the tar that Git brings takes C: for the name of a computer.
    & "$env:SystemRoot\System32\tar.exe" -xzf $archive --strip-components 1 -C $Target
    if ($LASTEXITCODE -ne 0) { throw 'tar: unpacking failed' }
    Remove-Item -LiteralPath $archive
}

function Test-Interop([string]$game) {
    $made = Get-Item -LiteralPath "$game\BepInEx\interop\Il2Cppmscorlib.dll" -ErrorAction SilentlyContinue
    if (-not $made) { return $false }
    # After an update of the game BepInEx has to make these files again.
    $code = Get-Item -LiteralPath "$game\GameAssembly.dll" -ErrorAction SilentlyContinue
    return (-not $code) -or $made.LastWriteTime -ge $code.LastWriteTime
}

function Start-GameOnce([string]$game) {
    Say 'Das Spiel startet jetzt einmal, damit BepInEx sich einrichten kann.' 'The game now starts once, so that BepInEx can set itself up.'
    Say 'Warte bis zum HAUPTMENÜ und BEENDE das Spiel dann. Hier geht es danach von selbst weiter.' `
        'Wait for the MAIN MENU, then QUIT the game. After that, this continues by itself.' 'Yellow'
    Say 'Das dauert einige Minuten und kann wie eingefroren wirken. Bitte nicht abbrechen und online bleiben.' `
        "This takes a few minutes and can look frozen. Please don't abort it, and stay online."
    $manifest = Get-ChildItem "$game\..\..\appmanifest_*.acf" -ErrorAction SilentlyContinue |
        Where-Object { [IO.File]::ReadAllText($_.FullName) -match ('"installdir"\s+"' + [regex]::Escape((Split-Path $game -Leaf)) + '"') } |
        Select-Object -First 1
    if ($manifest) {
        Start-Process ('steam://rungameid/' + ($manifest.BaseName -replace '\D', ''))
    } else {
        Start-Process -FilePath "$game\fm.exe" -WorkingDirectory $game
    }
    $seen = $false
    $quiet = [Diagnostics.Stopwatch]::StartNew()  # how long the game hasn't been running
    while ($true) {
        Start-Sleep -Seconds 2
        if (Test-GameRunning) { $seen = $true; $quiet.Restart(); continue }
        if (Test-Interop $game) { return }
        # Steam may update the game first, and the game may restart itself once.
        if ($quiet.Elapsed.TotalSeconds -gt $(if ($seen) { 30 } else { 900 })) { break }
    }
    if (-not (Test-Path -LiteralPath "$game\BepInEx\interop\Il2Cppmscorlib.dll")) {
        Stop-Setup 'BepInEx hat sich noch nicht eingerichtet. Starte das Spiel selbst bis zum Hauptmenü, beende es und öffne Installieren.bat noch einmal.' `
            "BepInEx hasn't set itself up yet. Start the game yourself up to the main menu, quit it and open Installieren.bat again."
    }
}

function New-DesktopShortcut {
    try {
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'FM CoTrainer.lnk'))
        $shortcut.TargetPath = "$Target\Co-Trainer.bat"
        $shortcut.WorkingDirectory = $Target
        $shortcut.Save()
        return $true
    } catch { return $false }  # only a convenience
}

try {
    Say 'FM CoTrainer einrichten oder aktualisieren' 'Set up or update FM CoTrainer' 'Cyan'
    Write-Host ''
    Say 'Eingerichtet wird nur, was noch fehlt:' 'Only what is still missing gets installed:'
    Say '  - BepInEx im Spielordner, lädt das Plugin in das Spiel (builds.bepinex.dev)' '  - BepInEx in the game folder, loads the plugin into the game (builds.bepinex.dev)'
    Say '  - .NET SDK von Microsoft, baut das Plugin passend zu deiner Spielversion' "  - Microsoft's .NET SDK, builds the plugin for your version of the game"
    Say '  - uv, startet die Seite des Co-Trainers (astral.sh)' "  - uv, runs the co-trainer's page (astral.sh)"
    Say "  - der Co-Trainer selbst in $Target (github.com)" "  - the co-trainer itself in $Target (github.com)"
    Write-Host ''
    if (-not $Yes) {
        Read-Host $(if ($German) { 'Enter drücken zum Starten, Fenster schließen zum Abbrechen' } else { 'Press Enter to start, close the window to cancel' }) | Out-Null
    }

    Step "[1/6] $GameName suchen" "[1/6] Finding $GameName"
    if (-not $Game) { $Game = Find-Game }
    if (-not $Game) { $Game = Select-Game }
    if (-not $Game -or -not (Test-Path -LiteralPath "$Game\fm.exe")) {
        Stop-Setup 'Kein Ordner mit fm.exe gewählt. Öffne Installieren.bat noch einmal, wenn du ihn gefunden hast.' `
            "No folder with fm.exe chosen. Open Installieren.bat again once you've found it."
    }
    $Game = $Game.TrimEnd('\')
    Write-Host $Game
    Wait-GameClosed

    Step '[2/6] BepInEx' '[2/6] BepInEx'
    Install-BepInEx $Game
    Step '[3/6] .NET SDK (rund 200 MB, das kann dauern)' '[3/6] .NET SDK (about 200 MB, this can take a while)'
    Install-Sdk
    Step '[4/6] uv' '[4/6] uv'
    $uv = Install-Uv
    Step '[5/6] Co-Trainer herunterladen' '[5/6] Downloading the co-trainer'
    Get-CoTrainer

    Step '[6/6] Plugin bauen und einbauen' '[6/6] Building and installing the plugin'
    if (-not (Test-Interop $Game)) { Start-GameOnce $Game }
    Wait-GameClosed
    & $uv run --no-project "$Target\scripts\build_plugin.py" --game $Game
    if ($LASTEXITCODE -ne 0) { throw 'build_plugin.py' }

    $shortcut = New-DesktopShortcut
    Write-Host ''
    Say 'Fertig!' 'Done!' 'Green'
    Say 'Sichere deine Karriere vor dem ersten Mal unter einem zweiten Namen.' 'Before the first time, save your career under a second name.'
    if ($shortcut) {
        Say 'Starte dann FM27, lade deine Karriere und doppelklicke auf dem Desktop auf "FM CoTrainer".' `
            'Then start FM27, load your career and double-click "FM CoTrainer" on your desktop.'
    } else {
        Say "Starte dann FM27, lade deine Karriere und doppelklicke auf $Target\Co-Trainer.bat." `
            "Then start FM27, load your career and double-click $Target\Co-Trainer.bat."
    }
    Say "Zum Aktualisieren, auch nach einem Spielupdate: $Target\Installieren.bat" "To update, also after an update of the game: $Target\Installieren.bat"
    exit 0
} catch {
    Write-Host ''
    Write-Host "$_" -ForegroundColor Red
    Say 'Das hat nicht geklappt. Du kannst Installieren.bat gefahrlos noch einmal öffnen, Fertiges wird übersprungen.' `
        "That didn't work. You can safely open Installieren.bat again, what is done gets skipped." 'Yellow'
    Say 'Klappt es weiter nicht, melde es mit einem Bild dieses Fensters: https://github.com/hennischd/fm-assistantcoach/issues' `
        'If it still fails, report it with a picture of this window: https://github.com/hennischd/fm-assistantcoach/issues'
    exit 1
}
