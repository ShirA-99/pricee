param(
    [ValidateSet('pricee_rich_picture', 'pricee_use_case', 'pricee_sequence', 'pricee_class', 'pricee_activity', 'all')]
    [string]$Diagram = 'all',
    [int]$Scale = 3
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$assetRoot = (Resolve-Path (Join-Path $root 'assets')).Path
$assetUri = ([System.Uri]$assetRoot).AbsoluteUri.TrimEnd('/') + '/'
$config = Join-Path $root 'mermaid-config.json'
$css = Join-Path $root 'diagram.css'
$tempParent = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$tempRoot = Join-Path $tempParent ('pricee-mermaid-' + [System.Guid]::NewGuid().ToString('N'))
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$npx = (Get-Command 'npx.cmd' -ErrorAction Stop).Source

function Export-TrimmedPng {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$TemporaryPath,
        [int]$Padding = 30,
        [int]$TargetWidth = 2352
    )

    Add-Type -AssemblyName System.Drawing
    $bitmap = [System.Drawing.Bitmap]::new($Path)
    $bounds = [System.Drawing.Rectangle]::new(0, 0, $bitmap.Width, $bitmap.Height)
    $bitmapData = $bitmap.LockBits(
        $bounds,
        [System.Drawing.Imaging.ImageLockMode]::ReadOnly,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
    )

    try {
        $stride = [Math]::Abs($bitmapData.Stride)
        $pixels = [byte[]]::new($stride * $bitmap.Height)
        [System.Runtime.InteropServices.Marshal]::Copy($bitmapData.Scan0, $pixels, 0, $pixels.Length)
        $minX = $bitmap.Width
        $minY = $bitmap.Height
        $maxX = -1
        $maxY = -1

        for ($y = 0; $y -lt $bitmap.Height; $y++) {
            $rowOffset = $y * $stride
            for ($x = 0; $x -lt $bitmap.Width; $x++) {
                $offset = $rowOffset + ($x * 4)
                $isVisible = $pixels[$offset + 3] -gt 10
                $isNonWhite = $pixels[$offset] -lt 248 -or $pixels[$offset + 1] -lt 248 -or $pixels[$offset + 2] -lt 248

                if ($isVisible -and $isNonWhite) {
                    if ($x -lt $minX) { $minX = $x }
                    if ($x -gt $maxX) { $maxX = $x }
                    if ($y -lt $minY) { $minY = $y }
                    if ($y -gt $maxY) { $maxY = $y }
                }
            }
        }
    }
    finally {
        $bitmap.UnlockBits($bitmapData)
    }

    if ($maxX -lt $minX -or $maxY -lt $minY) {
        $bitmap.Dispose()
        return
    }

    $left = [Math]::Max(0, $minX - $Padding)
    $top = [Math]::Max(0, $minY - $Padding)
    $right = [Math]::Min($bitmap.Width - 1, $maxX + $Padding)
    $bottom = [Math]::Min($bitmap.Height - 1, $maxY + $Padding)
    $crop = [System.Drawing.Rectangle]::new($left, $top, $right - $left + 1, $bottom - $top + 1)
    $cropped = [System.Drawing.Bitmap]::new($crop.Width, $crop.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $graphics = [System.Drawing.Graphics]::FromImage($cropped)

    try {
        $graphics.Clear([System.Drawing.Color]::White)
        $graphics.DrawImage($bitmap, [System.Drawing.Rectangle]::new(0, 0, $crop.Width, $crop.Height), $crop, [System.Drawing.GraphicsUnit]::Pixel)
    }
    finally {
        $graphics.Dispose()
        $bitmap.Dispose()
    }

    $targetHeight = [Math]::Max(1, [int][Math]::Round($cropped.Height * ($TargetWidth / [double]$cropped.Width)))
    $resized = [System.Drawing.Bitmap]::new($TargetWidth, $targetHeight, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $resizeGraphics = [System.Drawing.Graphics]::FromImage($resized)

    try {
        $resizeGraphics.Clear([System.Drawing.Color]::White)
        $resizeGraphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $resizeGraphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
        $resizeGraphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
        $resizeGraphics.DrawImage($cropped, 0, 0, $TargetWidth, $targetHeight)
        $resized.Save($TemporaryPath, [System.Drawing.Imaging.ImageFormat]::Png)
    }
    finally {
        $resizeGraphics.Dispose()
        $resized.Dispose()
        $cropped.Dispose()
    }

    [System.IO.File]::Copy($TemporaryPath, $Path, $true)
}

$allDiagrams = @(
    'pricee_rich_picture',
    'pricee_use_case',
    'pricee_sequence',
    'pricee_class',
    'pricee_activity'
)
$selected = if ($Diagram -eq 'all') { $allDiagrams } else { @($Diagram) }

New-Item -ItemType Directory -Path $tempRoot | Out-Null

try {
    $temporaryCss = Join-Path $tempRoot 'diagram.css'
    $cssSource = [System.IO.File]::ReadAllText($css)
    $renderableCss = $cssSource.Replace('./assets/', $assetUri)
    [System.IO.File]::WriteAllText($temporaryCss, $renderableCss, $utf8NoBom)

    foreach ($name in $selected) {
        $sourcePath = Join-Path $root ($name + '.mmd')
        $outputPath = Join-Path $root ($name + '.png')
        $temporarySource = Join-Path $tempRoot ($name + '.mmd')

        $source = [System.IO.File]::ReadAllText($sourcePath)
        $renderableSource = $source.Replace('./assets/', $assetUri)
        [System.IO.File]::WriteAllText($temporarySource, $renderableSource, $utf8NoBom)

        Write-Host "Rendering $name"
        & $npx -y --package '@mermaid-js/mermaid-cli' mmdc `
            -i $temporarySource `
            -o $outputPath `
            -c $config `
            -C $temporaryCss `
            -b white `
            -s $Scale

        if ($LASTEXITCODE -ne 0) {
            throw "Mermaid rendering failed for $name."
        }

        if ($name -eq 'pricee_use_case') {
            $trimmedOutput = Join-Path $tempRoot 'pricee_use_case.trimmed.png'
            Export-TrimmedPng -Path $outputPath -TemporaryPath $trimmedOutput
        }
    }
}
finally {
    $resolvedTemp = [System.IO.Path]::GetFullPath($tempRoot)
    $safePrefix = $tempParent.TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
    $safeName = [System.IO.Path]::GetFileName($resolvedTemp).StartsWith('pricee-mermaid-')

    if ($safeName -and $resolvedTemp.StartsWith($safePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $resolvedTemp -Recurse -Force
    }
}
