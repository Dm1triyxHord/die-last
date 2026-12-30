$d = $PSScriptRoot
& 'Z:\blender\blender.exe' --background --factory-startup --python-exit-code 1 --python "$d\build_1970.py" | Select-String -Pattern 'TRIS|BOUNDS|Error|Traceback|File "|ALL DONE' | ForEach-Object { $_.Line }
if (-not (Test-Path "$d\preview\ortho.png")) { return }
Add-Type -AssemblyName System.Drawing
$bmp = New-Object System.Drawing.Bitmap 2100, 1800
$g = [System.Drawing.Graphics]::FromImage($bmp); $i = 0
foreach ($n in 'front', 'side', 'rear', 'nose', 'interior', 'top') {
    $im = [System.Drawing.Image]::FromFile("$d\preview\$n.png")
    $g.DrawImage($im, ($i % 2) * 1050, [math]::Floor($i / 2) * 600, 1050, 600); $im.Dispose(); $i++
}
$bmp.Save("$d\preview\sheet.png"); $g.Dispose(); $bmp.Dispose()
# side photo on top, 50/50 overlay with the model below
$ph = [System.Drawing.Image]::FromFile('Z:\testimage\reference\reference car\3d4e184546c1c966d74a9ebae9ed0e53.jpg')
$or = [System.Drawing.Image]::FromFile("$d\preview\ortho.png")
$bmp = New-Object System.Drawing.Bitmap 1280, 900
$g = [System.Drawing.Graphics]::FromImage($bmp)
$src = New-Object System.Drawing.Rectangle 0, 380, 1280, 450
$g.DrawImage($ph, (New-Object System.Drawing.Rectangle 0, 0, 1280, 450), $src, 'Pixel')
$g.DrawImage($ph, (New-Object System.Drawing.Rectangle 0, 450, 1280, 450), $src, 'Pixel')
$cm = New-Object System.Drawing.Imaging.ColorMatrix; $cm.Matrix33 = 0.55
$ia = New-Object System.Drawing.Imaging.ImageAttributes; $ia.SetColorMatrix($cm)
$g.DrawImage($or, (New-Object System.Drawing.Rectangle 0, 450, 1280, 450), 0, 380, 1280, 450, [System.Drawing.GraphicsUnit]::Pixel, $ia)
$bmp.Save("$d\preview\overlay.png"); $g.Dispose(); $bmp.Dispose(); $ph.Dispose(); $or.Dispose()
'sheets done'
