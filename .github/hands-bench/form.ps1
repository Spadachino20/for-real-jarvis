# A test window for the hands benchmark: buttons and a text box whose clicks and text land in a log file.
param([string]$Log)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$f = New-Object Windows.Forms.Form
$f.Text = "JARVIS Bench"; $f.Width = 520; $f.Height = 320; $f.StartPosition = "CenterScreen"; $f.TopMost = $true
$y = 10
foreach ($t in "Play my playlist", "Play", "Settings") {
    $b = New-Object Windows.Forms.Button
    $b.Text = $t; $b.Left = 10; $b.Top = $y; $b.Width = 200; $y += 40
    $b.Add_Click({ param($s) Add-Content -Path $Log -Value ("click " + $s.Text) -Encoding UTF8 })
    $f.Controls.Add($b)
}
$box = New-Object Windows.Forms.TextBox
$box.Name = "Box"; $box.AccessibleName = "Box"; $box.Left = 10; $box.Top = $y; $box.Width = 300
$box.Add_TextChanged({ Set-Content -Path ($Log + ".text") -Value $box.Text -Encoding UTF8 })
$f.Controls.Add($box)
$f.Add_Shown({ $f.Activate() })
[Windows.Forms.Application]::Run($f)
