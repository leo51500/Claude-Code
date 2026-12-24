//! Connecteur France Student IA -> compagnon de bureau.
//!
//! Lit la fenetre de l'application avec l'accessibilite de Windows, sans la
//! modifier et sans Internet, puis previent le compagnon sur 127.0.0.1.
//!
//!     connecteur.exe --lancer pythonw.exe compagnon.pyw   (utilise par lanceur.pyw)
//!     connecteur.exe --une-fois      (une lecture, pour verifier)
#![windows_subsystem = "windows"]
mod analyse;
mod suivi;
#[cfg(test)]
mod tests;

use analyse::{analyser, dernier_message, logos, Nom};
use std::io::{Read, Write};
use std::net::TcpStream;
use std::os::windows::process::CommandExt;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};
use suivi::{Monde, Suivi};
use windows::core::{w, Interface, BSTR, VARIANT};
use windows::Win32::Foundation::{BOOL, HANDLE, HWND, LPARAM, WAIT_OBJECT_0};
use windows::Win32::System::Com::{CoCreateInstance, CoInitializeEx, CLSCTX_INPROC_SERVER, COINIT_MULTITHREADED};
use windows::Win32::System::SystemInformation::GetTickCount;
use windows::Win32::System::Threading::{CreateEventW, CreateMutexW, WaitForSingleObject};
use windows::Win32::UI::Accessibility::*;
use windows::Win32::UI::Input::KeyboardAndMouse::{GetLastInputInfo, LASTINPUTINFO};
use windows::Win32::UI::WindowsAndMessaging::*;

const NOM: UIA_PROPERTY_ID = UIA_NamePropertyId;
const GENRE: UIA_PROPERTY_ID = UIA_ControlTypePropertyId;
const VALEUR: UIA_PROPERTY_ID = UIA_ValueValuePropertyId;

struct Fenetre {
    uia: IUIAutomation,
    port: Option<u16>,
    /// Adresse, (chemin, titre) et heure de la derniere discussion lue.
    chat: Option<(String, (String, String), Instant)>,
}

fn poignee(hwnd: isize) -> HWND {
    HWND(hwnd as *mut _)
}

fn valeur(e: &IUIAutomationElement) -> String {
    let v = unsafe { e.GetCachedPropertyValue(VALEUR) };
    v.ok().and_then(|v| BSTR::try_from(&v).ok()).map(|b| b.to_string()).unwrap_or_default()
}

impl Fenetre {
    fn lire_noms(&self, hwnd: isize) -> windows::core::Result<(Vec<Nom>, bool)> {
        unsafe {
            let demande = self.uia.CreateCacheRequest()?;
            demande.AddProperty(NOM)?;
            demande.AddProperty(GENRE)?;
            let tout = self.uia.RawViewCondition()?;
            demande.SetTreeFilter(&tout)?;
            demande.SetAutomationElementMode(AutomationElementMode_None)?;
            // Seulement les elements qui ont un nom, et la zone d'etat : moitie moins de travail.
            let vide = self.uia.CreatePropertyCondition(NOM, &VARIANT::from(BSTR::new()))?;
            let nommes = self.uia.CreateNotCondition(&vide)?;
            let utiles = self.uia.CreateOrCondition(&nommes, &self.genre(UIA_StatusBarControlTypeId)?)?;
            let racine = self.uia.ElementFromHandle(poignee(hwnd))?;
            let trouves = racine.FindAllBuildCache(TreeScope(5), &utiles, &demande)?;
            let (mut noms, mut zone) = (Vec::new(), false);
            for i in 0..trouves.Length()? {
                let e = trouves.GetElement(i)?;
                let genre = e.CachedControlType()?.0;
                zone |= genre == UIA_StatusBarControlTypeId.0;
                let texte = e.CachedName()?.to_string();
                let texte = texte.trim();
                if !texte.is_empty() {
                    noms.push(Nom { texte: texte.to_string(), genre });
                }
            }
            Ok((noms, zone))
        }
    }

    fn genre(&self, genre: UIA_CONTROLTYPE_ID) -> windows::core::Result<IUIAutomationCondition> {
        unsafe { self.uia.CreatePropertyCondition(GENRE, &VARIANT::from(genre.0)) }
    }

    fn lire_chat(&mut self, hwnd: isize) -> windows::core::Result<(String, String)> {
        unsafe {
            let demande = self.uia.CreateCacheRequest()?;
            demande.AddProperty(NOM)?;
            demande.AddProperty(VALEUR)?;
            let racine = self.uia.ElementFromHandle(poignee(hwnd))?;
            let document = self.genre(UIA_DocumentControlTypeId)?;
            let page = racine.FindFirstBuildCache(TreeScope_Descendants, &document, &demande)?;
            let adresse = valeur(&page);
            let Some((_, reste)) = adresse.split_once("/chat/") else {
                return Ok(Default::default());
            };
            // Meme discussion : son titre est deja connu, inutile de le rechercher.
            if let Some((connue, chat, quand)) = &self.chat {
                let delai = if chat.1.is_empty() { 3 } else { 30 };
                if *connue == adresse && quand.elapsed().as_secs() < delai {
                    return Ok(chat.clone());
                }
            }
            let meme = self.uia.CreatePropertyCondition(VALEUR, &VARIANT::from(BSTR::from(adresse.as_str())))?;
            let lien = self.uia.CreateAndCondition(&self.genre(UIA_HyperlinkControlTypeId)?, &meme)?;
            let titre = racine.FindFirstBuildCache(TreeScope_Descendants, &lien, &demande);
            let titre = titre.and_then(|t| t.CachedName()).map(|t| t.to_string()).unwrap_or_default();
            let chemin = format!("/chat/{}", reste.split('?').next().unwrap_or(""));
            let chat = (chemin, logos().replace(titre.trim(), "").to_string());
            self.chat = Some((adresse, chat.clone(), Instant::now()));
            Ok(chat)
        }
    }

    fn lire_statuts(&self, hwnd: isize) -> windows::core::Result<Vec<String>> {
        unsafe {
            let demande = self.uia.CreateCacheRequest()?;
            demande.AddProperty(NOM)?;
            let racine = self.uia.ElementFromHandle(poignee(hwnd))?;
            let zones = racine.FindAll(TreeScope_Descendants, &self.genre(UIA_StatusBarControlTypeId)?)?;
            let texte = self.genre(UIA_TextControlTypeId)?;
            let mut textes = Vec::new();
            for i in 0..zones.Length()? {
                let trouves = zones.GetElement(i)?.FindAllBuildCache(TreeScope_Descendants, &texte, &demande)?;
                for k in 0..trouves.Length()? {
                    textes.push(trouves.GetElement(k)?.CachedName()?.to_string().trim().to_string());
                }
            }
            Ok(textes)
        }
    }

    /// Le compagnon prend le premier port libre a partir de 8765 : on le cherche.
    fn trouver_port(&mut self) -> Option<u16> {
        if self.port.is_none() {
            self.port = (8765..8785)
                .find(|&p| http(p, "GET", "/", "", 400).is_some_and(|r| r.contains("\"etats\"")));
        }
        self.port
    }
}

fn http(port: u16, methode: &str, chemin: &str, corps: &str, delai: u64) -> Option<String> {
    let delai = Duration::from_millis(delai);
    let mut s = TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), delai).ok()?;
    s.set_read_timeout(Some(delai)).ok()?;
    s.set_write_timeout(Some(delai)).ok()?;
    let requete = format!(
        "{methode} {chemin} HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{corps}",
        corps.len()
    );
    s.write_all(requete.as_bytes()).ok()?;
    let mut reponse = Vec::new();
    s.take(65536).read_to_end(&mut reponse).ok()?;
    let reponse = String::from_utf8_lossy(&reponse).into_owned();
    reponse.lines().next()?.contains(" 200 ").then_some(reponse)
}

impl Monde for Fenetre {
    fn noms(&mut self, hwnd: isize) -> (Vec<Nom>, bool) {
        self.lire_noms(hwnd).unwrap_or_default()
    }

    fn chat(&mut self, hwnd: isize) -> Option<(String, String)> {
        self.lire_chat(hwnd).ok()
    }

    fn statuts(&mut self, hwnd: isize) -> Vec<String> {
        self.lire_statuts(hwnd).unwrap_or_default()
    }

    fn envoyer(&mut self, perso: &str, etat: &str) -> bool {
        let Some(port) = self.trouver_port() else { return false };
        let ok = http(port, "GET", &format!("/etat?personnage={perso}&etat={etat}"), "", 1500).is_some();
        if !ok {
            self.port = None;
        }
        ok
    }

    fn bulle(&mut self, json: &str) {
        if let Some(port) = self.port {
            http(port, "POST", "/bulle", json, 1500);
        }
    }
}

unsafe extern "system" fn chercher(hwnd: HWND, trouve: LPARAM) -> BOOL {
    let mut tampon = [0u16; 256];
    if IsWindowVisible(hwnd).as_bool() {
        let n = GetClassNameW(hwnd, &mut tampon) as usize;
        if String::from_utf16_lossy(&tampon[..n]) == "Tauri Window" {
            let n = GetWindowTextW(hwnd, &mut tampon) as usize;
            let titre = String::from_utf16_lossy(&tampon[..n]).to_lowercase().replace(' ', "");
            if titre.contains("francestudent") {
                *(trouve.0 as *mut isize) = hwnd.0 as isize;
                return false.into();
            }
        }
    }
    true.into()
}

fn trouver_fenetre() -> Option<isize> {
    let mut trouve = 0isize;
    unsafe {
        let _ = EnumWindows(Some(chercher), LPARAM(&mut trouve as *mut isize as isize));
    }
    (trouve != 0).then_some(trouve)
}

fn valide(hwnd: isize) -> bool {
    unsafe { IsWindow(poignee(hwnd)).as_bool() && IsWindowVisible(poignee(hwnd)).as_bool() }
}

fn au_premier_plan(hwnd: isize) -> bool {
    unsafe {
        let premier = GetForegroundWindow();
        !premier.is_invalid() && (premier == poignee(hwnd) || GetAncestor(premier, GA_ROOT) == poignee(hwnd))
    }
}

/// Vrai si la souris ou le clavier a servi dans les 2 dernieres secondes.
fn activite_recente() -> bool {
    let mut info = LASTINPUTINFO { cbSize: 8, dwTime: 0 };
    unsafe { !GetLastInputInfo(&mut info).as_bool() || GetTickCount().wrapping_sub(info.dwTime) < 2000 }
}

/// Secondes entre deux lectures pendant une reponse.
const RYTHME_REPONSE: f64 = 1.0;

fn surveiller(mut suivi: Suivi<Fenetre>, relire: HANDLE, range: HANDLE) -> ! {
    let depart = Instant::now();
    let t = || depart.elapsed().as_secs_f64();
    let (mut hwnd, mut present) = (0isize, false);
    // "suivre" : jusqu'a quand relire souvent, meme si l'application est derriere.
    let (mut prochain, mut dernier, mut suivre, mut etait_range) = (0.0f64, 0.0f64, 10.0f64, false);
    loop {
        suivi.verifier_envoi();
        if !valide(hwnd) {
            hwnd = trouver_fenetre().unwrap_or(0);
        }
        if hwnd == 0 {
            suivi.absence();
            present = false;
            std::thread::sleep(Duration::from_secs(2));
            continue;
        }
        if !present {
            present = true;
            prochain = 0.0;
            suivre = t() + 10.0;
        }
        let est_range = unsafe { WaitForSingleObject(range, 0) } == WAIT_OBJECT_0;
        if est_range {
            // Range au bord : presque rien. Un clic dessus declenche "relire".
            if suivi.ranger() && t() >= prochain {
                suivi.choisir_personnage(hwnd);
                prochain = t() + 10.0;
            }
            etait_range = true;
            unsafe { WaitForSingleObject(relire, 2000) };
            continue;
        }
        if etait_range {
            etait_range = false;
            prochain = 0.0;
            suivre = t() + 10.0;
        }
        let plan = au_premier_plan(hwnd);
        if plan != suivi.au_plan {
            suivi.au_plan = plan;
            prochain = 0.0;
        }
        let maintenant = t();
        let rythme = if suivi.actif.is_some() {
            RYTHME_REPONSE
        } else if maintenant < suivre || activite_recente() {
            let r = if plan || maintenant < suivre { 0.8 } else { 1.5 };
            prochain = prochain.min(dernier + r);
            r
        } else {
            3.0
        };
        if maintenant >= prochain {
            suivi.tick(hwnd);
            dernier = t();
            prochain = dernier + if suivi.actif.is_some() { RYTHME_REPONSE } else { rythme };
        }
        let reste = ((prochain - t()).clamp(0.02, 0.5) * 1000.0) as u32;
        if unsafe { WaitForSingleObject(relire, reste) } == WAIT_OBJECT_0 {
            suivre = t() + 20.0;
            prochain = 0.0;
        }
    }
}

/// Une lecture affichee en clair, pour comparer avec connecteur.py.
fn une_fois(mut f: Fenetre) {
    let Some(hwnd) = trouver_fenetre() else { return println!("application absente") };
    let debut = Instant::now();
    let (noms, zone) = f.noms(hwnd);
    println!("lecture_ms={}", debut.elapsed().as_millis());
    let obs = analyser(&noms, None);
    println!("noms={} zone={}", noms.len(), zone);
    println!("modele={} perso={:?} arret={} demande={}", obs.modele, obs.fournisseur, obs.arret, obs.demande);
    println!("vivants={}", obs.vivants.len());
    println!("message={}", dernier_message(&noms, 300).chars().count());
    println!("chat={}", f.chat(hwnd).unwrap_or_default().0);
    println!("statuts={}", if zone { f.statuts(hwnd).len() } else { 0 });
}

fn main() {
    let options: Vec<String> = std::env::args().skip(1).collect();
    let uia = unsafe {
        let _ = CoInitializeEx(None, COINIT_MULTITHREADED);
        CoCreateInstance::<_, IUIAutomation>(&CUIAutomation8, None, CLSCTX_INPROC_SERVER)
    };
    let Ok(uia) = uia else { std::process::exit(2) };
    if let Ok(uia2) = uia.cast::<IUIAutomation2>() {
        unsafe {
            let _ = uia2.SetConnectionTimeout(2000);
            let _ = uia2.SetTransactionTimeout(5000);
        }
    }
    let fenetre = Fenetre { uia, port: None, chat: None };
    if options.first().is_some_and(|o| o == "--une-fois") {
        return une_fois(fenetre);
    }
    let (relire, range) = unsafe {
        // Le verrou reste tenu jusqu'a la fin : un seul compagnon a la fois.
        let _ = CreateMutexW(None, false, w!("CompagnonFranceStudentIA"));
        (
            CreateEventW(None, false, false, w!("CompagnonFranceStudentRelire")),
            CreateEventW(None, true, false, w!("CompagnonFranceStudentRange")),
        )
    };
    let (Ok(relire), Ok(range)) = (relire, range) else { std::process::exit(3) };
    if let [option, python, compagnon] = options.as_slice() {
        if option == "--lancer" {
            let lance = Command::new(python)
                .args([compagnon, "--cache"])
                .creation_flags(0x0800_0000)
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn();
            let Ok(mut lance) = lance else { std::process::exit(4) };
            std::thread::spawn(move || {
                    let _ = lance.wait();
                    std::process::exit(0); // le compagnon s'arrete : nous aussi
            });
        }
    }
    surveiller(Suivi::new(fenetre), relire, range)
}
