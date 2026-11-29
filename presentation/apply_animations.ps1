param([string]$Path, [string]$PngDir = "", [string]$Mp4 = "")
# Effect name -> msoAnimEffect id, duration (s), stagger between shapes in a group (s)
$fx = @{
  "fade"     = @(10, 0.50, 0.04)
  "rise"     = @(42, 0.55, 0.03)
  "wipe"     = @(22, 0.55, 0.03)
  "zoom"     = @(23, 0.55, 0.03)
  "fadezoom" = @(53, 0.50, 0.03)
  "cell"     = @(10, 0.20, 0.010)
  "cellzoom" = @(53, 0.35, 0.05)
  "pop"      = @(23, 0.45, 0.12)
}
$ppt = New-Object -ComObject PowerPoint.Application
try {
  $pres = $ppt.Presentations.Open($Path, 0, 0, 0)
  $total = 0
  foreach ($slide in $pres.Slides) {
    $seq = $slide.TimeLine.MainSequence
    for ($i = $seq.Count; $i -ge 1; $i--) { $seq.Item($i).Delete() }
    $tagged = @()
    foreach ($sh in $slide.Shapes) { if ($sh.Name -like "ANIM|*") { $tagged += $sh } }
    $tagged = $tagged | Sort-Object { $_.Name }
    $lastGroup = ""; $k = 0; $first = $true
    foreach ($sh in $tagged) {
      $parts = $sh.Name.Split("|"); $grp = $parts[1]; $name = $parts[2]
      $p = $fx[$name]; if (-not $p) { $p = $fx["fade"] }
      if ($grp -ne $lastGroup) { $trigger = 3; $k = 0; $lastGroup = $grp } else { $trigger = 2; $k++ }
      $e = $seq.AddEffect($sh, [int]$p[0], 0, $trigger)
      $e.Timing.Duration = [double]$p[1]
      if ($trigger -eq 2) { $e.Timing.TriggerDelayTime = [double]$p[2] * $k }
      elseif ($first) { $e.Timing.TriggerDelayTime = 0.25; $first = $false }
      if ($name -eq "wipe") { try { $e.EffectParameters.Direction = 4 } catch {} }
      $total++
    }
    "slide $($slide.SlideIndex): $($seq.Count) effects, transition=$($slide.SlideShowTransition.EntryEffect)"
  }
  $pres.Save()
  "total effects: $total"
  if ($PngDir) {
    New-Item -ItemType Directory -Force -Path $PngDir | Out-Null
    foreach ($slide in $pres.Slides) { $slide.Export((Join-Path $PngDir ("s{0:D2}.png" -f $slide.SlideIndex)), "PNG", 1280, 720) }
  }
  if ($Mp4) {
    $pres.CreateVideo($Mp4, $false, 4, 720, 25, 85)
    $t = 0
    # CreateVideoStatus: 1 = in progress, 2 = queued, 3 = done
    while ((1, 2) -contains $pres.CreateVideoStatus -and $t -lt 400) { Start-Sleep 2; $t += 2 }
    "video status: $($pres.CreateVideoStatus) after ${t}s"
  }
  $pres.Close()
} finally {
  $ppt.Quit()
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($ppt)
}
