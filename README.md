# PhishGuard

Mini-projet de Machine Learning : classification d’URL de phishing, API Flask et application web interactive.

**Réalisation :** Tasnym Mejri, L3, ISI Kef.

**Enseignante :** Raouia BOUABDALLAH.

## Démarrage

Python 3.12 est la version utilisée. Depuis la racine du dépôt, sous Windows :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Ouvrir ensuite [http://127.0.0.1:5000](http://127.0.0.1:5000). Le modèle entraîné est fourni : aucun nouvel entraînement n’est nécessaire pour essayer l’application.

Sur macOS/Linux, remplacer `.\.venv\Scripts\python.exe` par `.venv/bin/python`.

## Comprendre le projet

- [Fiche complète en tounsi bel latin, « bel fale9i »](FICHE_PHISHGUARD_BEL_FALE9I.txt)
- [Instructions détaillées](LIRE_MOI.txt)
- [Notebook exécuté](phishguard_analyse.ipynb)
- [Rapport PDF de 12 pages](output/pdf/rapport_phishguard.pdf)
- [Documentation de l’API](API.txt)
- [Guide de soutenance](GUIDE_ORAL.txt)

## Fonctionnement

L’utilisateur saisit une URL. `features.py` vérifie sa forme et calcule huit variables numériques. Le modèle sauvegardé estime un score de phishing ; Flask renvoie la classe, le score et les variables à l’interface HTML/CSS/JavaScript. Le site analysé n’est pas visité.

L’interface propose l’analyse, les caractéristiques calculées, un historique de session, un export JSON et la consultation des métriques et graphiques.

## Données et protocole

Le projet utilise [PhiUSIIL, UCI](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset). Après nettoyage : **235 366 URL**. Les domaines principaux sont distincts entre apprentissage, validation et test.

Les candidats sont une référence majoritaire, deux arbres de décision et une Random Forest. Le choix dépend du F1 de validation. Le modèle retenu est réentraîné sur apprentissage + validation avant l’évaluation sur les **45 376 URL de test**. Convention du projet : `1 = phishing`, `0 = légitime`.

| Mesure sur le test | Résultat |
|---|---:|
| Exactitude | 99,52 % |
| Précision phishing | 99,92 % |
| Rappel phishing | 98,90 % |
| F1 phishing | 0,9941 |
| Fausses alertes | 15 |
| Phishing manqués | 201 |

**Portée des résultats :** ces chiffres décrivent ce test historique. Le corpus présente notamment un biais sur HTTPS ; l’expérience sans HTTPS et les limites sont documentées. Le score ne garantit pas la sécurité d’un site et aucune validation sur un corpus externe récent n’a été effectuée.

## Reproduction et vérifications

Avec l’environnement Python activé :

```bash
python entrainer.py
python creer_notebook.py
python creer_rapport.py
python -m unittest -v
python verifier_http.py
```

Les dix tests automatisés passent. Des requêtes HTTP réelles et curl ont été vérifiées ; les cellules du notebook sont exécutées sans erreur. Le rapport a été rendu et inspecté. Le contrôle visuel et les interactions dans un navigateur restent **non validés**, car l’outil navigateur de l’environnement a expiré. [Bilan détaillé](verification/bilan_verification.json).

## Organisation

- `preparer_donnees.py` : source UCI, nettoyage, variables et groupes de domaines.
- `features.py` : calcul partagé entre entraînement et API.
- `entrainer.py` : comparaison, sélection, modèle final et métriques.
- `graphiques.py` : figures d’analyse et d’évaluation.
- `app.py`, `templates/`, `static/` : API et interface.
- `model/` : modèle entraîné ; `data/` : données et partitions.
- `resultats/`, `verification/` : sorties calculées et contrôles.
- `emballer.py` : création et vérification du ZIP de rendu.

## Source et licence des données

Arvind Prasad et Shalini Chandra (2024), *PhiUSIIL Phishing URL (Website)*, UCI Machine Learning Repository. [DOI](https://doi.org/10.1016/j.cose.2023.103545). Données sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Le CSV original est conservé ; les fichiers dérivés appliquent nettoyage, inversion explicite du label, extraction de huit variables et découpage par domaine. Voir [SOURCE.txt](data/SOURCE.txt).

Le dépôt contient le code et les livrables. Le push sur GitHub ne déploie pas automatiquement l’application Flask.
