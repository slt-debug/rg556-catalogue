param([string]$Out)
# Dossiers de la carte qui ne sont pas des systèmes, ou qui ne contiennent que des données d'émulateur
$skipSys = 'Pictures','Movies','Download','LOST.DIR','Audiobooks','Alarms','Recordings','Android','@Téléchargements','System Volume Information','Music','Documents','Podcasts','DCIM','Notifications','Ringtones','ppsspp'
# Sous-dossiers à ignorer : images, vidéos, BIOS, réglages d'émulateurs
$skipDir = '^(images?|videos?|media|bios|mame2003-plus|mame2003|mame2010|mame|fbneo|finalburn neo|bluemsx|dc|hi|nvram|cfg|saves?|states?)$'
# Fichiers qui ne sont pas des jeux
$skipFile = '^(gamelist\.xml|_info\.txt|psp2updat\.pup|psvupdat\.pup)$|\.(xml|txt|png|jpe?g|gif|mp4|nfo|db|ini|cfg|dat|srm|sav|state\d*|pdf|md|bak|log|json|keep|nomedia|pup)$'
# Pistes secondaires d'un jeu en plusieurs fichiers (le .cue ou .m3u suffit)
$sidecar = '\.(bin|img|sub|ccd)$'
$sh = New-Object -ComObject Shell.Application
$dev = $sh.NameSpace(17).Items() | Where-Object Name -like '*RG556*'
$root = $dev.GetFolder.Items() | Where-Object Name -eq 'games'
$rows = New-Object System.Collections.Generic.List[object]
function FileName($it) { $f = $it.ExtendedProperty('System.FileName'); if ($f) { $f } else { $it.Name } }
function AddFiles($folder, $sys, $prefix) {
  $items = @($folder.GetFolder.Items())
  $names = $items | Where-Object { -not $_.IsFolder } | ForEach-Object { FileName $_ }
  $hasCue = @($names | Where-Object { $_ -match '\.(cue|m3u|gdi|chd)$' }).Count -gt 0
  foreach ($it in $items) {
    if ($it.IsFolder) {
      if ($it.Name -match $skipDir) { continue }
      if ($it.Name -eq 'games') { AddFiles $it $sys ''; continue }  # psp/games
      # Un sous-dossier de jeu (PS1 multi-pistes, jeu PS Vita...) compte pour un jeu
      $rows.Add([pscustomobject]@{Systeme=$sys; Jeu=$it.Name; Fichier=$it.Name + '/'}); continue
    }
    $f = FileName $it
    if ($f -match '\.(sta|sram|cmos|nv|eep|rtc)$') { continue }
    if ($f -match '\.p8(\.png)?$') { $rows.Add([pscustomobject]@{Systeme=$sys; Jeu=($f -replace '\.p8(\.png)?$',''); Fichier=$f}); continue }
    if ($f -match $skipFile) { continue }
    if ($hasCue -and $f -match $sidecar) { continue }
    $rows.Add([pscustomobject]@{Systeme=$sys; Jeu=[IO.Path]::GetFileNameWithoutExtension($f); Fichier=$f})
  }
}
foreach ($s in $root.GetFolder.Items()) {
  if (-not $s.IsFolder -or $skipSys -contains $s.Name) { continue }
  AddFiles $s $s.Name ''
}
$rows = $rows | Sort-Object Systeme, Jeu -Unique
$rows | Export-Csv -Path $Out -NoTypeInformation -Encoding UTF8 -Delimiter ';'
$rows | Group-Object Systeme | Sort-Object Count -Descending | ForEach-Object { "{0,-14} {1}" -f $_.Name, $_.Count }
"TOTAL " + @($rows).Count
