/* JavaScript simple : saisie -> requête Flask -> affichage du résultat. */
const $ = (selecteur) => document.querySelector(selecteur);
const noms = {
  longueur_url: "Longueur de l’URL", longueur_domaine: "Longueur du domaine",
  nb_points: "Nombre de points", nb_tirets: "Nombre de tirets", nb_chiffres: "Nombre de chiffres",
  presence_arobase: "Présence de @", https: "Utilisation de HTTPS", longueur_chemin: "Longueur du chemin",
};
let resultatActuel = null;
let historique = [];
let enCours = false;
const pourcentage = (n) => (100 * n).toLocaleString("fr-FR", { maximumFractionDigits: 2 }) + " %";

async function appelerAPI(chemin, options = {}) {
  const controleur = new AbortController();
  const delai = setTimeout(() => controleur.abort(), 15000);
  try {
    const reponse = await fetch(chemin, { ...options, signal: controleur.signal });
    const donnees = await reponse.json();
    if (!reponse.ok) throw new Error(donnees.erreur || "Le service n’est pas disponible.");
    return donnees;
  } catch (erreur) {
    if (erreur.name === "AbortError") throw new Error("Le serveur met trop de temps à répondre. Réessayez.");
    if (erreur instanceof TypeError) throw new Error("Connexion au serveur impossible. Vérifiez que PhishGuard est lancé.");
    throw erreur;
  } finally { clearTimeout(delai); }
}

document.querySelectorAll("[data-tab]").forEach((bouton) => {
  bouton.addEventListener("click", () => {
    const nom = bouton.dataset.tab;
    document.querySelectorAll(".tab-panel").forEach((p) => { p.hidden = p.id !== `panel-${nom}`; });
    document.querySelectorAll(".nav-item").forEach((b) => {
      const actif = b.dataset.tab === nom;
      b.classList.toggle("active", actif);
      b.setAttribute("aria-selected", String(actif));
    });
    document.title = `PhishGuard · ${nom === "resultats" ? "Résultats du modèle" : nom === "comprendre" ? "Comprendre l’analyse" : "Analyse des liens"}`;
  });
});

function afficherResultat(resultat) {
  resultatActuel = resultat;
  $("#empty-state").hidden = true;
  $("#prediction-content").hidden = false;
  $("#result-card").classList.toggle("suspect", resultat.classe === 1);
  $("#prediction-title").textContent = resultat.classe ? "Lien suspect" : "Probablement légitime";
  $("#prediction-symbol").textContent = resultat.classe ? "!" : "✓";
  $("#prediction-domain").textContent = resultat.domaine;
  $("#prediction-score").textContent = pourcentage(resultat.score_phishing);
  $("#score-meter").value = 100 * resultat.score_phishing;
  const conteneur = $("#feature-values");
  conteneur.replaceChildren();
  Object.entries(resultat.variables).forEach(([nom, valeur]) => {
    const bloc = document.createElement("div");
    const titre = document.createElement("dt");
    const nombre = document.createElement("dd");
    titre.textContent = noms[nom] || nom;
    nombre.textContent = ["https", "presence_arobase"].includes(nom) ? (valeur ? "Oui" : "Non") : valeur;
    bloc.append(titre, nombre); conteneur.append(bloc);
  });
}

function afficherHistorique() {
  const liste = $("#history-list");
  liste.replaceChildren();
  $("#history-empty").hidden = historique.length > 0;
  historique.forEach((resultat) => {
    const ligne = document.createElement("li");
    const url = document.createElement("span");
    url.className = "history-url"; url.textContent = resultat.url; url.title = resultat.url;
    const etiquette = document.createElement("span");
    etiquette.className = `history-result${resultat.classe ? " danger" : ""}`;
    etiquette.textContent = `${resultat.classe ? "Suspect" : "Faible score"} · ${pourcentage(resultat.score_phishing)}`;
    const revoir = document.createElement("button");
    revoir.type = "button"; revoir.className = "text-button"; revoir.textContent = "Revoir";
    revoir.addEventListener("click", () => { $("#url-input").value = resultat.url; afficherResultat(resultat); });
    ligne.append(url, etiquette, revoir); liste.append(ligne);
  });
}

$("#analyse-form").addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  if (enCours) return;
  const erreur = $("#form-error");
  erreur.hidden = true;
  const url = $("#url-input").value.trim();
  if (!url) { erreur.textContent = "Saisissez une URL à analyser."; erreur.hidden = false; $("#url-input").focus(); return; }
  enCours = true;
  $("#analyse-button").disabled = true;
  $("#analyse-button").textContent = "Analyse en cours…";
  $("#analyse-form").setAttribute("aria-busy", "true");
  try {
    const resultat = await appelerAPI("/api/predict", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url }),
    });
    afficherResultat(resultat);
    historique.unshift(resultat); historique = historique.slice(0, 8); afficherHistorique();
  } catch (e) { erreur.textContent = e.message; erreur.hidden = false; }
  finally {
    enCours = false; $("#analyse-button").disabled = false;
    $("#analyse-button").textContent = "Analyser le lien";
    $("#analyse-form").setAttribute("aria-busy", "false");
  }
});
$("#clear-history").addEventListener("click", () => { historique = []; afficherHistorique(); });
$("#export-result").addEventListener("click", () => {
  if (!resultatActuel) return;
  const objet = new Blob([JSON.stringify(resultatActuel, null, 2)], { type: "application/json" });
  const adresse = URL.createObjectURL(objet);
  const lien = document.createElement("a"); lien.href = adresse; lien.download = "analyse_phishguard.json";
  document.body.append(lien); lien.click(); lien.remove(); setTimeout(() => URL.revokeObjectURL(adresse), 1000);
});
$("#examples-list").addEventListener("click", (e) => {
  const bouton = e.target.closest("[data-url]");
  if (bouton && !enCours) { $("#url-input").value = bouton.dataset.url; $("#url-input").focus(); }
});

async function chargerMetriques() {
  try {
    const meta = await appelerAPI("/api/metrics");
    $("#connection").textContent = "Modèle prêt";
    const zone = $("#metrics-grid");
    [["Exactitude · test", "exactitude"], ["Précision · phishing", "precision"],
      ["Rappel · phishing", "rappel"], ["F1-score · phishing", "f1"]].forEach(([titre, cle]) => {
      const bloc = document.createElement("div"); bloc.className = "metric";
      const texte = document.createElement("span"); texte.textContent = titre;
      const valeur = document.createElement("strong"); valeur.textContent = pourcentage(meta.test[cle]);
      bloc.append(texte, valeur); zone.append(bloc);
    });
    meta.comparaison_validation.forEach((ligne) => {
      const tr = document.createElement("tr");
      [ligne.modele, ...["exactitude", "precision", "rappel", "f1"].map((cle) => pourcentage(ligne[cle]))].forEach((valeur) => {
        const td = document.createElement("td"); td.textContent = valeur; tr.append(td);
      }); $("#comparison-body").append(tr);
    });
    const s = meta.partage;
    $("#split-summary").textContent = `${meta.modele} retenu · ${s.apprentissage.lignes.toLocaleString("fr-FR")} URL d’apprentissage · ${s.validation.lignes.toLocaleString("fr-FR")} de validation · ${s.test.lignes.toLocaleString("fr-FR")} de test · aucun domaine commun.`;
  } catch (e) {
    $("#connection").textContent = "Service indisponible"; $("#connection").classList.add("offline");
    $("#metrics-error").textContent = e.message; $("#metrics-error").hidden = false;
  }
}
async function chargerExemples() {
  try {
    const exemples = await appelerAPI("/api/examples");
    exemples.forEach((e, i) => {
      const bouton = document.createElement("button"); bouton.type = "button"; bouton.className = "example-button";
      bouton.dataset.url = e.url; bouton.textContent = `Dataset · ${e.etiquette ? "phishing" : "légitime"} ${i % 2 + 1}`;
      $("#examples-list").append(bouton);
    });
  } catch { /* L'exemple local reste disponible si le fichier des exemples manque. */ }
}
async function chargerDefinitions() {
  try {
    const definitions = await appelerAPI("/api/features");
    Object.entries(noms).forEach(([cle, titre]) => {
      const tr = document.createElement("tr");
      [titre, definitions[cle]].forEach((valeur) => { const td = document.createElement("td"); td.textContent = valeur; tr.append(td); });
      $("#definitions-body").append(tr);
    });
  } catch { $("#definitions-body").textContent = "Définitions temporairement indisponibles."; }
}
chargerMetriques(); chargerExemples(); chargerDefinitions();
