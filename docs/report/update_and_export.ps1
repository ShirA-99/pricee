# Update every field (TOC, lists, PAGE, PAGEREF) in the report with Word, save, and export a PDF beside it.
param([Parameter(Mandatory = $true)][string]$Docx)

$ErrorActionPreference = 'Stop'
$path = (Resolve-Path $Docx).Path
$pdf = [System.IO.Path]::ChangeExtension($path, '.pdf')
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($path, $false, $false)
    # Twice: the first pass fills the TOCs (which adds pages), the second fixes their page numbers.
    foreach ($pass in 1..2) {
        foreach ($story in $doc.StoryRanges) {
            $range = $story
            while ($null -ne $range) {
                [void]$range.Fields.Update()
                $range = $range.NextStoryRange
            }
        }
        foreach ($toc in $doc.TablesOfContents) { [void]$toc.Update() }
        $doc.Repaginate()
    }
    $pages = $doc.ComputeStatistics(2)
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1)
    $doc.Close($false)
    Write-Output "Word: fields updated, $pages pages, PDF $pdf"
}
finally {
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
