param(
  [Parameter(Mandatory=$true)][string]$Deck,
  [Parameter(Mandatory=$true)][string]$Pdf
)
$ErrorActionPreference = 'Stop'
$src = (Resolve-Path -LiteralPath $Deck).Path
$dst = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Pdf)
if ([IO.Path]::GetExtension($dst) -ne '.pdf' -or (Test-Path -LiteralPath $dst)) {
  throw 'Choose a new .pdf output path.'
}
# Open an untitled, read-only copy so an existing authoring session is not saved or closed.
$app = New-Object -ComObject PowerPoint.Application
$opened = $null
try {
  $opened = $app.Presentations.Open($src,-1,-1,0)
  $opened.SaveAs($dst,32)
} finally {
  if ($null -ne $opened) {
    $opened.Close()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($opened)
  }
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
}
