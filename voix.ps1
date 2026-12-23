# Ecoute et parle avec les voix francaises de Windows (tout reste sur ce PC).
# Lance par voix.py pendant un chat vocal. Ordres recus, un par ligne :
#   ecoute | coupe | parle|texte | quitte
# Reponses : pret, hypothese|texte, entendu|confiance|texte, fini, erreur|texte
param([string]$Fichier = "", [string]$Sortie = "")
$utf8 = New-Object System.Text.UTF8Encoding($false)
$ecrit = New-Object System.IO.StreamWriter([Console]::OpenStandardOutput(), $utf8)
$ecrit.AutoFlush = $true
$lit = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), $utf8)
function Dire($ligne) { $ecrit.WriteLine(($ligne -replace "[\r\n]+", " ")) }

try {
Add-Type -AssemblyName System.Speech
$moteur = New-Object System.Speech.Recognition.SpeechRecognitionEngine ([Globalization.CultureInfo]"fr-FR")
$moteur.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$moteur.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(900)
$moteur.EndSilenceTimeoutAmbiguous = [TimeSpan]::FromMilliseconds(1200)
Register-ObjectEvent $moteur SpeechRecognized -SourceIdentifier entendu
Register-ObjectEvent $moteur SpeechHypothesized -SourceIdentifier hypothese
Register-ObjectEvent $moteur RecognizeCompleted -SourceIdentifier complet

$voix = New-Object -ComObject SAPI.SpVoice
$categorie = New-Object -ComObject SAPI.SpObjectTokenCategory
$categorie.SetId("HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", $false)
$choix = @($categorie.EnumerateTokens("Language=40C"))
$julie = @($choix | Where-Object { $_.GetDescription() -like "*Julie*" })
if ($julie.Count) { $voix.Voice = $julie[0] } elseif ($choix.Count) { $voix.Voice = $choix[0] }
if ($Sortie) {
$flux = New-Object -ComObject SAPI.SpFileStream
$flux.Format.Type = 22
$flux.Open($Sortie, 3, $false)
$voix.AudioOutputStream = $flux
}
} catch { Dire ("erreur|" + $_.Exception.Message); exit 1 }

$veut = $false      # on veut ecouter
$tourne = $false    # le micro est ouvert
$parle = $false
Dire "pret"
$ordre = $lit.ReadLineAsync()
while ($true) {
if ($ordre.IsCompleted) {
$ligne = $ordre.Result
if ($null -eq $ligne -or $ligne -eq "quitte") { break }
$ordre = $lit.ReadLineAsync()
if ($ligne -eq "ecoute") { $veut = $true }
elseif ($ligne -eq "coupe") { $veut = $false; if ($parle) { [void]$voix.Speak("", 3); $parle = $false } }
elseif ($ligne.StartsWith("parle|")) { $veut = $false; [void]$voix.Speak($ligne.Substring(6), 19); $parle = $true }
}
foreach ($e in @(Get-Event)) {
Remove-Event -EventIdentifier $e.EventIdentifier
if ($e.SourceIdentifier -eq "complet") {
$tourne = $false
$moteur.SetInputToNull()
if ($Fichier) { $veut = $false }
}
elseif ($veut -or $Fichier) {
$r = $e.SourceEventArgs.Result
if ($e.SourceIdentifier -eq "entendu") { Dire ("entendu|" + $r.Confidence.ToString([Globalization.CultureInfo]::InvariantCulture) + "|" + $r.Text) }
else { Dire ("hypothese|" + $r.Text) }
}
}
if ($veut -and -not $tourne) {
try {
if ($Fichier) { $moteur.SetInputToWaveFile($Fichier) } else { $moteur.SetInputToDefaultAudioDevice() }
$moteur.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
$tourne = $true
} catch { Dire ("erreur|" + $_.Exception.Message); $veut = $false }
}
elseif (-not $veut -and $tourne) { $moteur.RecognizeAsyncCancel() }
if ($parle -and $voix.WaitUntilDone(0)) { $parle = $false; Dire "fini" }
Start-Sleep -Milliseconds 60
}
[void]$voix.Speak("", 3)
if ($Sortie) { $flux.Close() }
$moteur.Dispose()
