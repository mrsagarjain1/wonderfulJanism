$ErrorActionPreference = 'Stop'
$pptx = 'C:\Users\user\Documents\philosphy\wonderfulJanism\3-episodes\ep07-who-writes-your-future\The_Architecture_of_Destiny.pptx'
$outDir = 'C:\Users\user\Documents\philosphy\wonderfulJanism\3-episodes\ep07-who-writes-your-future\build\slides'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$pp = New-Object -ComObject PowerPoint.Application
try {
    $pres = $pp.Presentations.Open($pptx, $true, $false, $false)
    $i = 0
    foreach ($slide in $pres.Slides) {
        $i++
        $name = Join-Path $outDir ('slide-{0:d2}.png' -f $i)
        $slide.Export($name, 'PNG', 1920, 1080)
        Write-Output "exported $name"
    }
    Write-Output "total slides: $i"
    $pres.Close()
} finally {
    $pp.Quit()
}
