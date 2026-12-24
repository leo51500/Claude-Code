//! Analyse des textes de la fenetre : memes regles que connecteur.py.
use regex::Regex;
use std::collections::HashSet;
use std::sync::OnceLock;

pub const BOUTON: i32 = 50000;
pub const FENETRE: i32 = 50032;

#[derive(Clone, Debug, PartialEq)]
pub struct Nom {
    pub texte: String,
    pub genre: i32,
}

const BOUTONS_FIN: [&str; 4] = ["Copier", "Sauvegarder", "Noter positivement", "Noter négativement"];
pub const BOUTONS_OUI: [&str; 7] =
["Autoriser", "Toujours autoriser", "Autoriser une fois", "Approuver", "Accepter", "Allow", "Approve"];
pub const BOUTONS_NON: [&str; 5] = ["Refuser", "Rejeter", "Interdire", "Deny", "Reject"];
const STATIQUES: [&str; 21] = [
    "Réduire", "Agrandir", "Restaurer", "Fermer", "Système", "FR", "🇫🇷", "Masquer", "Options",
    "Envoyer un message...", "Caractères du message", "Démarrer la dictée", "Activer les notifications",
    "Activer les notifications de réponse du chat", "Activez les notifications quand l'assistant répond.",
    "Fermer le menu latéral", "Envoyer", "Éditer", "Repères de la conversation", "Modifier le message", "Régénérer",
];
const DEBUTS_STATIQUES: [&str; 9] = [
    "Choisir des fichiers", "Modèles:", "Modèle:", "Models:", "Model:", "Aller au message",
    "Afficher les informations", "Afficher les sections", "Masquer les sections",
];

macro_rules! motif {
    ($nom:ident, $texte:expr) => {
        pub fn $nom() -> &'static Regex {
            static M: OnceLock<Regex> = OnceLock::new();
            M.get_or_init(|| Regex::new($texte).unwrap())
        }
    };
}
motif!(modele, r"^(?:Mod[èe]les?|Models?)\s*:\s*(.+)$");
motif!(modele_info, r"^Afficher les informations du mod[èe]le\s+(.+)$");
motif!(debut_arret, r"(?i)^(arr[êe]ter|stop|interrompre)\b");
motif!(pas_arret, r"(?i)(dict[ée]e|lecture|enregistrement|partage)");
motif!(reflexion, r"(?i)(r[ée]flexion|r[ée]fl[ée]chit|thinking|raisonnement)");
motif!(
    erreur,
    concat!(
        r"(?i)^erreur|^une erreur|^error|^[ée]chec|^failed|",
        r"erreur (lors|est survenue|interne|serveur|r[ée]seau|inattendue)|",
        r"rencontre une erreur|pas acc[èe]s|limite de d[ée]bit|trop de requ[êe]tes|",
        r"r[ée]essay|indisponible|surcharg|satur[ée]|quota|d[ée]lai d[ée]pass[ée]|",
        r"timeout|connexion (perdue|interrompue|[ée]chou[ée]e)"
    )
);
motif!(
    logos,
    r"(?i)^(anthropic|openai|google|gemini|mistral|meta|deepseek|xai|perplexity|cohere|qwen|alibaba|moonshot[a-z]*|zai|z-ai|minimax) "
);
motif!(execution, r"^Exécution de (\w+)$");
motif!(
    vraie_action,
    r"^(Commande|Lecture|[ÉE]criture|Modification|Cr[ée]ation|Recherche|Liste|Exploration) ?(:|de |du |dans |sur )"
);
motif!(chemin_json, r#""path"\s*:\s*"([^"]+)""#);
motif!(ecriture, r"^(?:[ÉE]criture|Modification|Cr[ée]ation)(?: de| du fichier| dans)?\s*:?\s+(\S+)");
motif!(actions_pc, r"^\d+ actions? sur ton ordinateur$");
motif!(modele_o, r"^o\d");
motif!(limites, r"^Vos limites d.utilisation$");
motif!(part_utilisee, r"(\d+)(?:[.,]\d+)?\s*%\s*utilis");
motif!(
    delai_quota,
    r"Réinitialisation dans\s+(?:(\d+)\s*j\w*)?\s*(?:(\d+)\s*h\w*)?\s*(?:et\s*)?(?:(\d+)\s*min)?"
);

/// La page « Usage » affichee : (pourcentage utilise, minutes avant la remise a zero).
pub fn quota_de(noms: &[Nom]) -> Option<(u32, u32)> {
    noms.iter().find(|n| limites().is_match(&n.texte))?;
    let debut = noms.iter().position(|n| n.texte.starts_with("Budget chat quotidien") && court(&n.texte, 45))?;
    let suite: Vec<&str> = noms[debut..].iter().take(14).map(|n| n.texte.as_str()).collect();
    let texte = suite.join(" ");
    let part = part_utilisee().captures(&texte)?[1].parse().ok()?;
    let delai = delai_quota().captures(&texte);
    let nombre = |i: usize| -> u32 {
        delai.as_ref().and_then(|c| c.get(i)).and_then(|m| m.as_str().parse().ok()).unwrap_or(0)
    };
    Some((part, nombre(1) * 1440 + nombre(2) * 60 + nombre(3)))
}

pub fn est_arret(texte: &str) -> bool {
    debut_arret().find(texte).is_some_and(|m| !pas_arret().is_match(&texte[m.end()..]))
}

pub fn fournisseur_de(modele: &str) -> Option<&'static str> {
    let m = modele.to_lowercase();
    let a = |mots: &[&str]| mots.iter().any(|mot| m.contains(mot));
    if a(&["claude", "anthropic", "fable"]) {
        Some("claude")
    } else if a(&["gpt", "openai"]) || modele_o().is_match(&m) {
        Some("openai")
    } else if a(&["mistral large", "mistral-large"]) {
        Some("mistral_large")
    } else if a(&["mistral", "magistral", "codestral", "devstral", "ministral", "pixtral", "voxtral", "mixtral"]) {
        Some("mistral")
    } else {
        None
    }
}

fn est_statique(nom: &str) -> bool {
    STATIQUES.contains(&nom)
        || DEBUTS_STATIQUES.iter().any(|d| nom.starts_with(d))
        || nom.to_lowercase().ends_with(" logo")
}

fn est_fin(nom: &Nom) -> bool {
    nom.genre == BOUTON && BOUTONS_FIN.contains(&nom.texte.as_str())
}

pub fn court(texte: &str, n: usize) -> bool {
    texte.chars().count() < n
}

#[derive(Default, Debug)]
pub struct Observation {
    pub modele: String,
    pub fournisseur: Option<&'static str>,
    pub reflexion: bool,
    pub arret: bool,
    pub erreur: bool,
    pub demande: bool,
    pub vivants: Vec<String>,
}

pub fn analyser(noms: &[Nom], anciens: Option<&HashSet<String>>) -> Observation {
    let mut obs = Observation::default();
    for nom in noms {
        if let Some(m) = modele().captures(&nom.texte).or_else(|| modele_info().captures(&nom.texte)) {
            obs.modele = m[1].trim().to_string();
        }
    }
    obs.fournisseur = fournisseur_de(&obs.modele);
    let bouton = |liste: &[&str]| noms.iter().any(|n| n.genre == BOUTON && liste.contains(&n.texte.as_str()));
    obs.arret = noms.iter().any(|n| n.genre == BOUTON && est_arret(&n.texte));
    obs.demande = bouton(&BOUTONS_OUI) && bouton(&BOUTONS_NON);
    if let Some(ancre) = noms.iter().rposition(est_fin) {
        obs.vivants =
        noms[ancre + 1..].iter().filter(|n| !est_statique(&n.texte)).map(|n| n.texte.clone()).collect();
    }
    obs.reflexion = obs.vivants.iter().any(|n| court(n, 90) && reflexion().is_match(n));
    let suspect = |n: &str| court(n, 240) && erreur().is_match(n);
    obs.erreur = obs.vivants.iter().any(|n| suspect(n))
        || anciens.is_some_and(|a| noms.iter().any(|n| !a.contains(&n.texte) && suspect(&n.texte)));
    obs
}

pub fn action_de(statuts: &[String]) -> (String, bool) {
    let Some(dernier) = statuts.iter().rev().find(|t| !t.is_empty() && !t.starts_with(['{', '['])) else {
        return (String::new(), false);
    };
    if let Some(outil) = execution().captures(dernier) {
        let clair = match &outil[1] {
            "run_command" => "Lance une commande",
            "read_file" => "Lit un fichier",
            "write_file" => "Écrit un fichier",
            "edit_file" => "Modifie un fichier",
            "search_files" => "Cherche dans les fichiers",
            "list_directory" => "Regarde un dossier",
            "web_search" => "Cherche sur le web",
            _ => dernier,
        };
        return (clair.to_string(), false);
    }
    (dernier.clone(), vraie_action().is_match(dernier))
}

pub fn fichiers_en_cours(statuts: &[String]) -> Vec<String> {
    let mut trouves: Vec<&str> = Vec::new();
    if statuts.iter().any(|t| t == "Exécution de write_file" || t == "Exécution de edit_file") {
        trouves.extend(statuts.iter().filter_map(|t| chemin_json().captures(t)).map(|m| m.get(1).unwrap().as_str()));
    }
    trouves.extend(statuts.iter().filter_map(|t| ecriture().captures(t)).map(|m| m.get(1).unwrap().as_str()));
    trouves
        .iter()
        .map(|c| c.replace('\\', "/").trim_end_matches('…').rsplit('/').next().unwrap_or("").to_string())
        .collect()
}

pub fn dernier_message(noms: &[Nom], longueur: usize) -> String {
    let Some(mut fin) = noms.iter().rposition(est_fin) else { return String::new() };
    while fin > 0 && BOUTONS_FIN.contains(&noms[fin - 1].texte.as_str()) {
        fin -= 1;
    }
    let debut = match noms[..fin].iter().rposition(|n| modele_info().is_match(&n.texte)) {
        Some(i) => i + 1,
        None => fin.saturating_sub(1) + usize::from(fin == 0),
    };
    let mut textes: Vec<&str> = Vec::new();
    for nom in &noms[debut.min(fin)..fin] {
        let t = nom.texte.as_str();
        if !est_statique(t) && !textes.contains(&t) && !actions_pc().is_match(t) {
            textes.push(t);
        }
    }
    textes.join(" ").chars().take(longueur).collect()
}

/// Les n derniers caracteres.
pub fn queue(texte: &str, n: usize) -> String {
    let total = texte.chars().count();
    texte.chars().skip(total.saturating_sub(n)).collect()
}
