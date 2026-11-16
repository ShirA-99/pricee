# Install the poster's fonts for the current Windows user (no admin): Plus Jakarta Sans and JetBrains Mono.
# Both are SIL Open Font License fonts. Static TTFs are used (PowerPoint handles variable fonts poorly).
#   powershell -File docs/poster/install_fonts.ps1
$ErrorActionPreference = "Stop"
$fonts = Join-Path $PSScriptRoot "assets\fonts"
$wanted = @{
    "PlusJakartaSans-Regular.ttf"   = "https://github.com/tokotype/PlusJakartaSans/releases/download/2.7.1/PlusJakartaSans-2.7.1.zip"
    "PlusJakartaSans-Medium.ttf"    = "https://github.com/tokotype/PlusJakartaSans/releases/download/2.7.1/PlusJakartaSans-2.7.1.zip"
    "PlusJakartaSans-SemiBold.ttf"  = "https://github.com/tokotype/PlusJakartaSans/releases/download/2.7.1/PlusJakartaSans-2.7.1.zip"
    "PlusJakartaSans-Bold.ttf"      = "https://github.com/tokotype/PlusJakartaSans/releases/download/2.7.1/PlusJakartaSans-2.7.1.zip"
    "PlusJakartaSans-ExtraBold.ttf" = "https://github.com/tokotype/PlusJakartaSans/releases/download/2.7.1/PlusJakartaSans-2.7.1.zip"
    "JetBrainsMono-Regular.ttf"     = "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip"
    "JetBrainsMono-Bold.ttf"        = "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip"
}
New-Item -ItemType Directory -Force $fonts | Out-Null

# 1. Get the font files (once; they are kept in assets/fonts with their licences)
$missing = $wanted.Keys | Where-Object { -not (Test-Path (Join-Path $fonts $_)) }
if ($missing) {
    $work = Join-Path ([IO.Path]::GetTempPath()) ("pricee-fonts-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory $work | Out-Null
    try {
        foreach ($url in ($missing | ForEach-Object { $wanted[$_] } | Sort-Object -Unique)) {
            $zip = Join-Path $work ([IO.Path]::GetFileName($url))
            Write-Host "Downloading $url"
            Invoke-WebRequest $url -OutFile $zip -UseBasicParsing
            $dest = Join-Path $work ([IO.Path]::GetFileNameWithoutExtension($zip))
            Expand-Archive $zip -DestinationPath $dest
            foreach ($name in $missing) {
                $found = Get-ChildItem $dest -Recurse -Filter $name | Where-Object { $_.DirectoryName -match "ttf" -and $_.DirectoryName -notmatch "variable" } | Select-Object -First 1
                if ($found) { Copy-Item $found.FullName (Join-Path $fonts $name) }
            }
            $licence = Get-ChildItem $dest -Recurse -Include "OFL.txt", "LICENSE*" | Select-Object -First 1
            if ($licence) { Copy-Item $licence.FullName (Join-Path $fonts ("OFL-" + ([IO.Path]::GetFileNameWithoutExtension($zip) -replace '-[\d.v]+$', '') + ".txt")) }
        }
    } finally {
        Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
    }
}

# 2. Install for this user: copy into the per-user font folder and register it
$userFonts = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
New-Item -ItemType Directory -Force $userFonts | Out-Null
$registry = "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
foreach ($name in $wanted.Keys) {
    $source = Join-Path $fonts $name
    if (-not (Test-Path $source)) { throw "Font file missing: $name" }
    $target = Join-Path $userFonts $name
    $same = (Test-Path $target) -and ((Get-FileHash $target).Hash -eq (Get-FileHash $source).Hash)
    if (-not $same) { Copy-Item $source $target -Force }  # an installed font in use can't be overwritten
    # The registry entry's name is only a label (Windows reads the real names from the file):
    # "PlusJakartaSans-ExtraBold.ttf" -> "Plus Jakarta Sans ExtraBold"
    $family, $style = [IO.Path]::GetFileNameWithoutExtension($name) -split "-", 2
    $title = (($family -creplace '(?<=[a-z])(?=[A-Z])', ' ') + " " + $style).Replace(" Regular", "").Trim()
    New-ItemProperty -Path $registry -Name "$title (TrueType)" -Value $target -PropertyType String -Force | Out-Null
    Write-Host "Installed $title"
}
Write-Host "Done. Restart PowerPoint if it is open so it sees the new fonts."
