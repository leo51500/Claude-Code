//! Memes scenarios que outils/test_connecteur.py.
use crate::analyse::*;
use crate::suivi::{Monde, Suivi};
use std::thread::sleep;
use std::time::Duration;

fn noms(modele: &str, extra: &[&str]) -> Vec<Nom> {
    let fin = ["Copier", "Sauvegarder", "Noter positivement", "Noter négativement"];
    let modele = format!("Modèles: {modele}");
    let mut liste = vec!["France Student IA"];
    liste.extend(fin);
    liste.extend(extra);
    liste.extend([modele.as_str(), "anthropic logo", "Envoyer un message...", "Options", "Réduire", "Fermer"]);
    liste.iter().map(|t| Nom { texte: t.to_string(), genre: BOUTON }).collect()
}

fn textes(liste: &[&str]) -> Vec<String> {
    liste.iter().map(|t| t.to_string()).collect()
}

#[test]
fn modeles() {
    assert_eq!(fournisseur_de("Claude Opus 5.6"), Some("claude"));
    assert_eq!(fournisseur_de("GPT 6 Sol"), Some("openai"));
    assert_eq!(fournisseur_de("o3 mini"), Some("openai"));
    assert_eq!(fournisseur_de("Mistral Large 3"), Some("mistral_large"));
    assert_eq!(fournisseur_de("Mistral Medium 3.5"), Some("mistral"));
    assert_eq!(fournisseur_de("Devstral 2"), Some("mistral"));
    assert_eq!(fournisseur_de("Gemini 3.1 Pro"), None);
}

#[test]
fn lecture() {
    let o = analyser(&noms("Claude Opus 5.6", &[]), None);
    assert!(!o.arret && o.vivants.is_empty() && !o.erreur);
    let o = analyser(&noms("Claude", &["Réflexion en cours...", "Arrêter"]), None);
    assert!(o.arret && o.reflexion);
    assert!(!analyser(&noms("Claude", &["Arrêter la dictée"]), None).arret);
    let mut page = noms("Claude", &["Arrêter et dicter : les boutons existent"]);
    page[5].genre = 50020;
    assert!(!analyser(&page, None).arret);
    assert!(analyser(&noms("Claude", &["Une erreur est survenue."]), None).erreur);
    assert_eq!(action_de(&textes(&["Exécution de read_file", "{\"path\": \"a\"}"])), ("Lit un fichier".into(), false));
    assert_eq!(action_de(&textes(&["Commande : dir"])), ("Commande : dir".into(), true));
    assert_eq!(fichiers_en_cours(&textes(&["Exécution de edit_file", "{\"path\": \"outils/a.py\", \"old"])), ["a.py"]);
    assert!(fichiers_en_cours(&textes(&["Exécution de read_file", "{\"path\": \"a.py\"}"])).is_empty());
}

#[test]
fn quota() {
    let page = [
        "Vos limites d'utilisation", "Budget chat quotidien (24 h)", "Réinitialisation dans 21 heures 56 minutes",
        "65 % utilisé", "Transcription audio en texte", "0 % utilisé",
    ];
    assert_eq!(quota_de(&noms("Claude", &page)), Some((65, 1316)));
    assert_eq!(quota_de(&noms("Claude", &page[1..])), None); // simple phrase dans une discussion
    let coupe =
        ["Vos limites d’utilisation", "Budget chat quotidien (24 h)", "Réinitialisation dans 5 minutes", "65", "% utilisé"];
    assert_eq!(quota_de(&noms("Claude", &coupe)), Some((65, 5)));
    let mut s = Suivi::new(Faux::default());
    pas(&mut s, "Gemini 3", &page);
    pas(&mut s, "Gemini 3", &page);
    assert_eq!(s.monde.bulles.iter().filter(|b| *b == r#"{"quota":{"utilise":65,"minutes":1316}}"#).count(), 1);
}

#[test]
fn reglages_ouverts() {
    let mut s = Suivi::new(Faux::default());
    pas(&mut s, "Claude", &[]);
    s.monde.envoyes.clear();
    s.monde.page = vec![Nom { texte: "Usage".into(), genre: FENETRE }];
    s.tick(1);
    assert!(s.monde.envoyes.is_empty());
}

#[test]
fn message() {
    let page: Vec<Nom> = ["Afficher les informations du modèle Claude", "Bonjour", "Bonjour", "toi", "Copier"]
        .iter()
        .map(|t| Nom { texte: t.to_string(), genre: BOUTON })
        .collect();
    assert_eq!(dernier_message(&page, 300), "Bonjour toi");
    assert_eq!(queue("éàü", 2), "àü");
}

#[derive(Default)]
struct Faux {
    page: Vec<Nom>,
    statuts: Vec<String>,
    chat: Option<(String, String)>,
    envoyes: Vec<String>,
    bulles: Vec<String>,
}

impl Monde for Faux {
    fn noms(&mut self, _: isize) -> (Vec<Nom>, bool) {
        (self.page.clone(), !self.statuts.is_empty())
    }
    fn chat(&mut self, _: isize) -> Option<(String, String)> {
        self.chat.clone()
    }
    fn statuts(&mut self, _: isize) -> Vec<String> {
        self.statuts.clone()
    }
    fn envoyer(&mut self, perso: &str, etat: &str) -> bool {
        self.envoyes.push(format!("{perso}={etat}"));
        true
    }
    fn bulle(&mut self, json: &str) {
        self.bulles.push(json.to_string());
    }
}

fn pas(s: &mut Suivi<Faux>, modele: &str, extra: &[&str]) -> Vec<String> {
    s.monde.page = noms(modele, extra);
    s.monde.envoyes.clear();
    s.tick(1);
    s.monde.envoyes.clone()
}

#[test]
fn scenario() {
    let mut s = Suivi::new(Faux::default());
    s.delai_fin = 0.2;
    s.absence();
    assert!(s.monde.envoyes.is_empty());
    let c = "Claude Opus 5.6";
    assert_eq!(pas(&mut s, c, &[]), ["openai=cache", "mistral=cache", "mistral_large=cache", "claude=attente"]);
    assert_eq!(pas(&mut s, c, &["Réflexion en cours…", "Arrêter"]), ["claude=reflexion"]);
    sleep(Duration::from_millis(700));
    assert_eq!(pas(&mut s, c, &["Voici \"la\" reponse", "Arrêter"]), ["claude=travail"]);
    assert!(s.monde.bulles.last().unwrap().contains(r#""texte":"Voici \"la\" reponse""#));
    assert!(pas(&mut s, c, &[]).is_empty());
    sleep(Duration::from_millis(300));
    assert_eq!(pas(&mut s, c, &[]), ["claude=termine"]);
    assert!(pas(&mut s, c, &["Commande : python essai.py"]).is_empty());

    // Une commande vraiment en cours, puis changement de discussion.
    s.monde.statuts = textes(&["Commande : python essai.py"]);
    s.monde.chat = Some(("/chat/a".into(), "A".into()));
    pas(&mut s, c, &["Commande : python essai.py"]);
    assert_eq!(s.actif, Some("claude"));
    s.monde.chat = Some(("/chat/b".into(), "B".into()));
    s.monde.statuts.clear();
    pas(&mut s, c, &[]);
    assert!(s.actif.is_none() && s.monde.bulles.last().unwrap().contains("retire"));

    // Changement de modele, puis Mistral.
    assert_eq!(pas(&mut s, "GPT 6 Sol", &[]), ["claude=cache", "openai=attente"]);
    assert_eq!(pas(&mut s, "Mistral Medium 3", &[]), ["openai=cache", "mistral=attente"]);
    assert_eq!(pas(&mut s, "Mistral Large 3", &[]), ["mistral=cache", "mistral_large=attente"]);
    assert_eq!(pas(&mut s, "Gemini 3", &[]), ["mistral_large=cache"]);

    // Demande d'autorisation.
    pas(&mut s, c, &["Arrêter"]);
    assert_eq!(pas(&mut s, c, &["Arrêter", "Autoriser", "Refuser"]), ["claude=besoin"]);

    // Range au bord pendant une reponse : plus rien n'est suivi.
    s.monde.envoyes.clear();
    assert!(!s.ranger());
    assert_eq!(s.monde.envoyes, ["claude=attente"]);
    s.absence();
    assert_eq!(s.monde.envoyes, ["claude=attente", "claude=cache"]);
    assert!(s.ranger());
    s.choisir_personnage(1);
    assert_eq!(s.monde.envoyes.last().unwrap(), "claude=attente");
}
