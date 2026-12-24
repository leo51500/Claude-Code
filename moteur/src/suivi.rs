//! Suivi de la reponse en cours : quand et quoi dire au compagnon.
use crate::analyse::*;
use std::collections::{HashMap, HashSet};
use std::time::Instant;

const PERSONNAGES: [&str; 4] = ["claude", "openai", "mistral", "mistral_large"];
const SANS_CHANGEMENT: f64 = 900.0;
const PAUSE_AVANT_REESSAI: f64 = 3.0;

/// Ce que le suivi lit et envoie ; remplace par un faux dans les tests.
pub trait Monde {
    /// Textes de la fenetre, et vrai si une zone d'etat y est presente.
    fn noms(&mut self, hwnd: isize) -> (Vec<Nom>, bool);
    fn chat(&mut self, hwnd: isize) -> Option<(String, String)>;
    fn statuts(&mut self, hwnd: isize) -> Vec<String>;
    fn envoyer(&mut self, perso: &str, etat: &str) -> bool;
    fn bulle(&mut self, json: &str);
}

pub struct Suivi<M: Monde> {
    pub monde: M,
    pub delai_fin: f64,
    pub au_plan: bool,
    pub actif: Option<&'static str>,
    depart: Instant,
    anciens: Option<HashSet<String>>,
    travail: bool,
    debut: f64,
    erreur_vue: bool,
    repos: Option<&'static str>,
    dernier_texte: Option<Vec<String>>,
    texte_depuis: f64,
    noms: Vec<Nom>,
    chat: (String, String),
    demande: bool,
    fin_depuis: Option<f64>,
    annonce: (&'static str, String, String),
    annonce_le: f64,
    actions: Vec<String>,
    fichiers: Vec<String>,
    a_voir: HashSet<String>,
    statuts: Vec<String>,
    statuts_lus: bool,
    desire: Vec<(&'static str, &'static str)>,
    envoye: HashMap<&'static str, &'static str>,
    prochain_essai: f64,
    quota: Option<(u32, u32)>,
}

fn citer(texte: &str) -> String {
    let mut s = String::with_capacity(texte.len() + 2);
    s.push('"');
    for c in texte.chars() {
        match c {
            '"' => s.push_str("\\\""),
            '\\' => s.push_str("\\\\"),
            c if (c as u32) < 0x20 => s.push_str(&format!("\\u{:04x}", c as u32)),
            c => s.push(c),
        }
    }
    s.push('"');
    s
}

fn liste(textes: &[String]) -> String {
    format!("[{}]", textes.iter().map(|t| citer(t)).collect::<Vec<_>>().join(","))
}

impl<M: Monde> Suivi<M> {
    pub fn new(monde: M) -> Self {
        Suivi {
            monde,
            delai_fin: 2.0,
            au_plan: false,
            actif: None,
            depart: Instant::now(),
            anciens: None,
            travail: false,
            debut: 0.0,
            erreur_vue: false,
            repos: None,
            dernier_texte: None,
            texte_depuis: 0.0,
            noms: Vec::new(),
            chat: Default::default(),
            demande: false,
            fin_depuis: None,
            annonce: ("", String::new(), String::new()),
            annonce_le: 0.0,
            actions: Vec::new(),
            fichiers: Vec::new(),
            a_voir: HashSet::new(),
            statuts: Vec::new(),
            statuts_lus: false,
            desire: Vec::new(),
            envoye: HashMap::new(),
            prochain_essai: 0.0,
            quota: None,
        }
    }

    fn maintenant(&self) -> f64 {
        self.depart.elapsed().as_secs_f64()
    }

    fn voulu(&self, perso: &str) -> Option<&'static str> {
        self.desire.iter().find(|d| d.0 == perso).map(|d| d.1)
    }

    pub fn ordonner(&mut self, perso: &'static str, etat: &'static str) {
        self.desire.retain(|d| d.0 != perso);
        self.desire.push((perso, etat));
        self.verifier_envoi();
    }

    /// Montre ce personnage et cache celui qui etait la.
    fn montrer(&mut self, perso: &'static str, etat: &'static str) {
        for autre in PERSONNAGES {
            if autre != perso && self.voulu(autre) != Some("cache") {
                self.ordonner(autre, "cache");
            }
        }
        self.ordonner(perso, etat);
    }

    /// Renvoie les ordres en attente (compagnon pas encore pret, par exemple).
    pub fn verifier_envoi(&mut self) {
        for (perso, etat) in self.desire.clone() {
            if self.envoye.get(perso) == Some(&etat) {
                continue;
            }
            let maintenant = self.maintenant();
            if maintenant < self.prochain_essai {
                return;
            }
            if self.monde.envoyer(perso, etat) {
                self.envoye.insert(perso, etat);
            } else {
                self.prochain_essai = maintenant + PAUSE_AVANT_REESSAI;
                return;
            }
        }
    }

    fn annoncer(&mut self, niveau: &'static str, texte: String, complet: String) {
        let maintenant = self.maintenant();
        let duree = if matches!(niveau, "running" | "waiting") { ",\"duree\":45" } else { "" };
        let dernieres = &self.actions[self.actions.len().saturating_sub(4)..];
        let json = format!(
            "{{\"bulle\":{{\"id\":{},\"titre\":{},\"niveau\":\"{}\",\"texte\":{},\"complet\":{},\"actions\":{},\"fichiers\":{},\"ecoule\":{}{}}}}}",
            citer(&self.chat.0), citer(&self.chat.1), niveau, citer(&texte), citer(&complet),
            liste(dernieres), liste(&self.fichiers), (maintenant - self.debut) as i64, duree
        );
        self.annonce = (niveau, texte, complet);
        self.annonce_le = maintenant;
        self.monde.bulle(&json);
    }

    fn retirer(&mut self) {
        self.annoncer("retire", String::new(), String::new());
    }

    fn cacher_repos(&mut self) {
        if let Some(perso) = self.repos.take() {
            self.ordonner(perso, "cache");
        }
    }

    /// L'application est fermee ou reduite : plus personne a l'ecran.
    pub fn absence(&mut self) {
        if let Some(perso) = self.actif {
            self.retirer();
            self.ordonner(perso, "cache");
            self.oublier();
        }
        self.cacher_repos();
        self.au_plan = false;
    }

    fn oublier(&mut self) {
        self.actif = None;
        self.dernier_texte = None;
        self.fin_depuis = None;
        self.erreur_vue = false;
        self.demande = false;
    }

    /// Compagnon range au bord : on ne suit plus rien. Vrai s'il faut encore
    /// une lecture pour savoir quel personnage montrer.
    pub fn ranger(&mut self) -> bool {
        if let Some(perso) = self.actif {
            self.retirer();
            self.oublier();
            self.repos = Some(perso);
            self.ordonner(perso, "attente");
        }
        self.anciens = None;
        self.repos.is_none()
    }

    pub fn choisir_personnage(&mut self, hwnd: isize) {
        let (noms, _) = self.monde.noms(hwnd);
        if let Some(perso) = analyser(&noms, None).fournisseur {
            self.montrer(perso, "attente");
            self.repos = Some(perso);
        }
    }

    fn conclure(&mut self, obs: &Observation, perso: &'static str) {
        if !obs.vivants.is_empty() && (obs.erreur || self.erreur_vue) {
            self.ordonner(perso, "erreur");
            let texte = self.noms.iter().rev().find(|n| court(&n.texte, 240) && erreur().is_match(&n.texte));
            let texte = texte.map(|n| n.texte.clone()).unwrap_or_default();
            self.annoncer("failed", texte, String::new());
        } else {
            self.ordonner(perso, "termine");
            let (texte, complet) = (dernier_message(&self.noms, 300), dernier_message(&self.noms, 2500));
            self.annoncer("review", texte, complet);
        }
        self.a_voir.insert(self.chat.0.clone());
        self.repos = Some(perso);
        self.oublier();
    }

    /// Lit la fenetre une fois et met a jour le compagnon.
    pub fn tick(&mut self, hwnd: isize) {
        let (noms, zone_etat) = self.monde.noms(hwnd);
        if noms.is_empty() {
            return; // fenetre en chargement ou lecture ratee : on ne change rien
        }
        if let Some((part, minutes)) = quota_de(&noms) {
            if self.quota != Some((part, minutes)) {
                self.quota = Some((part, minutes));
                self.monde.bulle(&format!("{{\"quota\":{{\"utilise\":{part},\"minutes\":{minutes}}}}}"));
            }
        }
        let obs = analyser(&noms, self.anciens.as_ref());
        if obs.modele.is_empty() && noms.iter().any(|n| n.genre == FENETRE && !n.texte.starts_with("France")) {
            return; // les reglages couvrent la discussion : on garde le personnage
        }
        self.anciens = Some(noms.iter().map(|n| n.texte.clone()).collect());
        self.noms = noms;
        let maintenant = self.maintenant();

        if self.actif.is_some() {
            if let Some(chat) = self.monde.chat(hwnd) {
                if chat.0 != self.chat.0 {
                    self.retirer();
                    if !self.chat.0.is_empty() {
                        self.oublier(); // l'utilisateur regarde une autre discussion
                    }
                }
                self.chat = chat;
            }
        }

        // Le bouton d'arret suffit a savoir que ca travaille : le detail est lu une fois sur deux.
        self.statuts_lus = !(obs.arret && self.statuts_lus);
        if self.statuts_lus {
            let utile = zone_etat && !obs.vivants.is_empty();
            self.statuts = if utile { self.monde.statuts(hwnd) } else { Vec::new() };
        }
        let mut statuts = self.statuts.clone();
        statuts.retain(|t| obs.vivants.contains(t));
        let mut en_cours = obs.arret || obs.demande || !statuts.is_empty();
        if self.actif.is_some() && self.dernier_texte.is_some() && maintenant - self.texte_depuis > SANS_CHANGEMENT {
            en_cours = false;
        }
        match (en_cours, self.actif) {
            (true, None) => self.commencer(hwnd, &obs, maintenant),
            (true, Some(perso)) => self.continuer(&obs, &statuts, perso, maintenant),
            (false, Some(perso)) => {
                let depuis = *self.fin_depuis.get_or_insert(maintenant);
                self.erreur_vue |= obs.erreur;
                if maintenant - depuis >= self.delai_fin {
                    self.conclure(&obs, perso);
                }
            }
            (false, None) => self.reposer(hwnd, &obs),
        }
    }

    fn commencer(&mut self, hwnd: isize, obs: &Observation, maintenant: f64) {
        self.fin_depuis = None;
        let Some(perso) = obs.fournisseur else {
            return self.cacher_repos(); // modele sans personnage
        };
        self.actif = Some(perso);
        self.travail = false;
        self.debut = maintenant;
        self.actions.clear();
        self.fichiers.clear();
        self.erreur_vue = obs.erreur;
        self.repos = None;
        self.dernier_texte = None;
        self.montrer(perso, "reflexion");
        self.chat = self.monde.chat(hwnd).unwrap_or_default();
        self.annoncer("running", String::new(), String::new());
    }

    fn continuer(&mut self, obs: &Observation, statuts: &[String], perso: &'static str, maintenant: f64) {
        self.fin_depuis = None;
        self.erreur_vue |= obs.erreur;
        if obs.demande != self.demande {
            self.demande = obs.demande;
            self.travail = true;
            self.ordonner(perso, if obs.demande { "besoin" } else { "travail" });
            if obs.demande {
                let utiles: Vec<&str> = obs
                    .vivants
                    .iter()
                    .map(|n| n.as_str())
                    .filter(|n| !BOUTONS_OUI.contains(n) && !BOUTONS_NON.contains(n) && !est_arret(n))
                    .collect();
                let (texte, complet) = (queue(&obs.vivants.join(" "), 200), queue(&utiles.join("\n"), 1500));
                self.annoncer("waiting", texte, complet);
            }
        }
        let depuis = maintenant - self.debut;
        if !self.travail && ((!obs.reflexion && depuis > 0.6) || depuis > 2.0) {
            self.travail = true;
            self.ordonner(perso, "travail");
        }
        for fichier in fichiers_en_cours(statuts) {
            if !self.fichiers.contains(&fichier) {
                self.fichiers.push(fichier);
            }
        }
        let (action, vraie) = action_de(statuts);
        if vraie && self.actions.last() != Some(&action) {
            self.actions.push(action.clone());
        }
        if self.dernier_texte.as_ref() != Some(&obs.vivants) {
            self.dernier_texte = Some(obs.vivants.clone());
            self.texte_depuis = maintenant;
            if !obs.demande {
                let texte = if action.is_empty() {
                    obs.vivants.iter().rev().find(|n| !court(n, 4) && !est_arret(n)).cloned().unwrap_or_default()
                } else {
                    action
                };
                self.annoncer("running", texte.chars().take(200).collect(), String::new());
            }
        } else if maintenant - self.annonce_le > 15.0 {
            let (niveau, texte, complet) = self.annonce.clone();
            self.annoncer(niveau, texte, complet); // toujours en cours : la bulle reste
        }
    }

    fn reposer(&mut self, hwnd: isize, obs: &Observation) {
        if self.au_plan && !self.a_voir.is_empty() {
            if let Some(chat) = self.monde.chat(hwnd) {
                self.chat = chat;
            }
            if self.a_voir.remove(&self.chat.0) {
                self.annoncer("vu", String::new(), String::new());
            }
        }
        match obs.fournisseur {
            None => self.cacher_repos(),
            Some(perso) if self.repos != Some(perso) => {
                self.montrer(perso, "attente");
                self.repos = Some(perso);
            }
            _ => {}
        }
    }
}
