# Export the poster with PowerPoint: re-save the PPTX with its TrueType fonts embedded (so it opens correctly on
# PCs without Plus Jakarta Sans), then a print PDF (fonts embedded) and a PNG preview.
#   powershell -File docs/poster/export.ps1 [-Pptx path] [-Width 4200]
param(
    [string]$Pptx = (Join-Path $PSScriptRoot "..\..\..\poster\Pricee_Poster_A1.pptx"),
    [int]$Width = 4200
)
$Pptx = (Resolve-Path $Pptx).Path
$base = [IO.Path]::ChangeExtension($Pptx, $null).TrimEnd('.')
$embedded = "$base.embedding.pptx"
$app = New-Object -ComObject PowerPoint.Application
try {
    $deck = $app.Presentations.Open($Pptx, $true, $false, $false)  # read-only, no window
    $deck.SaveAs($embedded, 24, -1)                                  # ppSaveAsOpenXMLPresentation, EmbedTrueTypeFonts
    $deck.SaveAs("$base.pdf", 32)                                    # ppSaveAsPDF
    $ratio = $deck.PageSetup.SlideHeight / $deck.PageSetup.SlideWidth
    $deck.Slides(1).Export("${base}_preview.png", "PNG", $Width, [int]($Width * $ratio))
    $deck.Close()
    Move-Item -Force $embedded $Pptx
    "exported $Pptx (fonts embedded), $base.pdf and ${base}_preview.png"
} finally {
    $app.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
