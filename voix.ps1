# Ecoute et parle avec les voix francaises de Windows (tout reste sur ce PC).
# Lance par voix.py pendant un chat vocal. Ordres recus, un par ligne :
#   ecoute | coupe | parle|texte | quitte
# -Appareil : debut du nom du micro ; sans lui, le premier qui capte vraiment du son.
# Reponses : pret, micro|nom, hypothese|texte, entendu|confiance|texte, fini, erreur|texte
param([string]$Fichier = "", [string]$Sortie = "", [string]$Appareil = "")
$utf8 = New-Object System.Text.UTF8Encoding($false)
$ecrit = New-Object System.IO.StreamWriter([Console]::OpenStandardOutput(), $utf8)
$ecrit.AutoFlush = $true
$lit = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), $utf8)
function Dire($ligne) { $ecrit.WriteLine(($ligne -replace "[\r\n]+", " ")) }

try {
Add-Type -AssemblyName System.Speech
Add-Type -IgnoreWarnings -TypeDefinition @"
using System;
using System.IO;
using System.Threading;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public class Micro : Stream {
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
  public struct Fiche { public ushort a, b; public uint v; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string nom; public uint f; public ushort c, r; }
  [StructLayout(LayoutKind.Sequential, Pack = 1)]
  public struct Son { public ushort genre, voies; public uint hz, debit; public ushort bloc, bits, plus; }
  [StructLayout(LayoutKind.Sequential)]
  public struct Paquet { public IntPtr data; public uint taille, lu; public IntPtr user; public uint etat, tours; public IntPtr suite, res; }
  [DllImport("winmm.dll")] static extern int waveInGetNumDevs();
  [DllImport("winmm.dll", CharSet = CharSet.Unicode)] static extern int waveInGetDevCapsW(IntPtr i, out Fiche f, int n);
  [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr h, int i, ref Son s, IntPtr a, IntPtr b, int c);
  [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h, IntPtr p, int n);
  [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h, IntPtr p, int n);
  [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h, IntPtr p, int n);
  [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h);
  [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h);
  [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
  const int TAILLE = 1600, NOMBRE = 20;  // paquets de 50 ms, une seconde en reserve
  static readonly int N = Marshal.SizeOf(typeof(Paquet));
  readonly object verrou = new object();
  IntPtr h; IntPtr[] paquets = new IntPtr[NOMBRE];
  int suivant, pos = TAILLE; bool ferme;
  byte[] tampon = new byte[TAILLE];
  public string Nom;

  public Micro(int i) {
    Nom = Lire(i);
    Son s = new Son(); s.genre = 1; s.voies = 1; s.hz = 16000; s.debit = 32000; s.bloc = 2; s.bits = 16;
    int e = waveInOpen(out h, i, ref s, IntPtr.Zero, IntPtr.Zero, 0);
    if (e != 0) throw new Exception("Micro indisponible (" + e + ") : " + Nom);
    for (int k = 0; k < NOMBRE; k++) {
      Paquet p = new Paquet(); p.data = Marshal.AllocHGlobal(TAILLE); p.taille = TAILLE;
      paquets[k] = Marshal.AllocHGlobal(N); Marshal.StructureToPtr(p, paquets[k], false);
      waveInPrepareHeader(h, paquets[k], N); waveInAddBuffer(h, paquets[k], N);
    }
    waveInStart(h);
  }
  static string Lire(int i) { Fiche f; return waveInGetDevCapsW((IntPtr)i, out f, Marshal.SizeOf(typeof(Fiche))) == 0 ? f.nom : ""; }

  bool Prendre() {  // le paquet suivant, s'il est rempli
    lock (verrou) {
      if (ferme) return false;
      Paquet p = (Paquet)Marshal.PtrToStructure(paquets[suivant], typeof(Paquet));
      if ((p.etat & 1) == 0) return false;
      Marshal.Copy(p.data, tampon, 0, TAILLE); pos = 0;
      waveInAddBuffer(h, paquets[suivant], N); suivant = (suivant + 1) % NOMBRE;
      return true;
    }
  }
  public override int Read(byte[] b, int o, int n) {
    int fait = 0;
    while (fait < n && !ferme) {
      if (pos >= TAILLE && !Prendre()) { Thread.Sleep(8); continue; }
      int c = Math.Min(n - fait, TAILLE - pos);
      Array.Copy(tampon, pos, b, o + fait, c); pos += c; fait += c;
    }
    return fait;
  }
  int Crete(int ms) {  // le son le plus fort entendu pendant ce temps ; un micro coupe reste a 0 ou 1
    int max = 0; DateTime debut = DateTime.UtcNow;
    while ((DateTime.UtcNow - debut).TotalMilliseconds < ms) {
      if (!Prendre()) { Thread.Sleep(8); continue; }
      for (int k = 0; k < TAILLE; k += 2) max = Math.Max(max, Math.Abs((int)BitConverter.ToInt16(tampon, k)));
    }
    pos = TAILLE;
    return max;
  }
  public static Micro Ouvrir(string voulu) {
    int total = waveInGetNumDevs();
    if (total == 0) throw new Exception("Aucun micro n'est branche.");
    if (voulu != "") for (int i = 0; i < total; i++) if (Lire(i) == voulu) return new Micro(i);
    Micro defaut = null;
    try { defaut = new Micro(-1); if (defaut.Crete(450) > 3) return defaut; } catch (Exception) { }
    List<Micro> autres = new List<Micro>();
    for (int i = 0; i < total; i++) try { autres.Add(new Micro(i)); } catch (Exception) { }
    Micro choisi = defaut; int mieux = 3;
    Thread.Sleep(450);
    foreach (Micro m in autres) { int c = m.Crete(60); if (c > mieux) { mieux = c; if (choisi != null) choisi.Dispose(); choisi = m; } else m.Dispose(); }
    if (choisi == null) throw new Exception("Aucun micro ne repond.");
    return choisi;
  }
  protected override void Dispose(bool d) {
    lock (verrou) {
      if (ferme || h == IntPtr.Zero) return;
      ferme = true; waveInReset(h);
      foreach (IntPtr p in paquets) {
        waveInUnprepareHeader(h, p, N);
        Marshal.FreeHGlobal(((Paquet)Marshal.PtrToStructure(p, typeof(Paquet))).data); Marshal.FreeHGlobal(p);
      }
      waveInClose(h);
    }
  }
  public override bool CanRead { get { return true; } }
  public override bool CanSeek { get { return false; } }
  public override bool CanWrite { get { return false; } }
  public override long Length { get { return -1; } }
  public override long Position { get { return 0; } set { } }
  public override long Seek(long o, SeekOrigin s) { return 0; }
  public override void SetLength(long v) { }
  public override void Write(byte[] b, int o, int n) { }
  public override void Flush() { }
}
"@
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$source = $null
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
if ($source) { $source.Dispose(); $source = $null }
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
if ($Fichier) { $moteur.SetInputToWaveFile($Fichier) } else { $source = [Micro]::Ouvrir($Appareil); $moteur.SetInputToAudioStream($source, $format); Dire ("micro|" + $source.Nom) }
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
