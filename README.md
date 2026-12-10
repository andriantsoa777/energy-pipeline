# energy-pipeline

![tests](https://github.com/andriantsoa777/energy-pipeline/actions/workflows/tests.yml/badge.svg)

Ce projet nettoie la consommation et la production électriques en
Provence-Alpes-Côte d'Azur, puis les joint à la météo de Marseille dans une table
horaire UTC reproductible.

## Données

Les copies figées utilisées pour les TP sont versionnées dans `data/frozen/` :

- `consumption_paca.csv` : ODRÉ, éCO2mix régional, puissance en MW à intervalles de
  15 ou 30 minutes ; séparateur `;`.
- `weather_marseille.csv` : Open-Meteo, température, vent et humidité horaires à
  Marseille ; séparateur `,`.

Le TP1 utilise ces fichiers locaux : aucun téléchargement de données ni secret
n'est nécessaire. Avec les fichiers fournis, la jointure contient **18 190 lignes
et 9 colonnes**, du 1er novembre 2024 à 00:00 UTC au 28 novembre 2026 à 23:00 UTC.
La jointure interne ne garde que les heures communes aux deux sources : elle ne
promet donc pas une série sans lacunes.

## Installation

Prérequis : Git et Python **3.11 minimum** ; Python 3.12 est recommandé et indiqué
dans `.python-version`. Ouvrir le terminal à la racine du projet, à côté de
`pyproject.toml`. Ne pas utiliser l'environnement conda `base`.

### Récupérer le projet

Sur Etulab, avec une clé SSH déjà associée au compte AMU :

```bash
git clone git@etulab.univ-amu.fr:n22021899/energy-pipeline.git
cd energy-pipeline
```

Copie publique : `https://github.com/andriantsoa777/energy-pipeline`.
Si le dossier du TP est déjà présent, s'y placer directement sans le cloner.

### Option A : uv (recommandée)

Si uv n'est pas installé, sur macOS/Linux :

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Sur Windows, dans PowerShell :

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Rouvrir le terminal après installation, revenir dans le projet, puis :

```bash
uv sync --locked
uv run python check_setup.py
```

`uv sync` installe Python si nécessaire et crée `.venv` avec les dépendances de
`pyproject.toml` aux versions de `uv.lock`. Le groupe de développement est inclus
par défaut. `check_setup.py` vérifie aussi l'identité Git et l'accès à GitHub :
ces contrôles nécessitent Git configuré et une connexion réseau.

### Option B : conda

```bash
conda create -n mlops python=3.12 -y
conda activate mlops
python -m pip install --upgrade pip
python -m pip install -e . --group dev
python check_setup.py
```

Pour les commandes suivantes, conserver cet environnement activé et retirer le
préfixe `uv run`. Conda/pip respecte les bornes de `pyproject.toml`, mais ne
réutilise pas les versions exactes de `uv.lock`.

## Configuration

`config.toml` contient le dossier de données, le code de région `93` et les
coordonnées de Marseille (`43.2965`, `5.3698`). Ces valeurs ne sont pas secrètes.
Dans ce TP, région et coordonnées décrivent les copies figées : les changer ne
télécharge pas de nouvelles données.

```bash
uv run python -c "from energy_pipeline.config import load_config; print(load_config())"
```

`DATA_DIR`, si cette variable d'environnement n'est pas vide, remplace
`paths.data_dir`. Les chemins relatifs, y compris ceux de `DATA_DIR`, sont
interprétés par rapport au dossier de `config.toml`, pas au terminal courant.
Le dossier choisi doit contenir `frozen/` avec les deux CSV.

```bash
DATA_DIR=/chemin/vers/data uv run python -c "from energy_pipeline.config import load_config; print(load_config())"
```

Sous PowerShell : `$env:DATA_DIR = 'C:\chemin\vers\data'`, puis lancer la commande
Python. Retirer la surcharge avec `Remove-Item Env:DATA_DIR` si nécessaire.

## Pipeline complet (TP2)

```text
ingest -> validate -> transform -> validate -> save
```

Une seule commande construit la table `data/processed/energy_hourly.parquet` :

```bash
uv run python -m energy_pipeline.pipeline --source frozen          # copie figée, sans réseau
uv run python -m energy_pipeline.pipeline --source api --days 10   # API ODRÉ et Open-Meteo
```

Le pipeline peut être relancé sans risque : une heure déjà présente est remplacée
par la nouvelle valeur au lieu d'être dupliquée, donc deux exécutions donnent le
même fichier qu'une seule.

- `ingest.py` lit la copie figée ou interroge les API (avec `timeout` et
  `raise_for_status()`).
- `validate.py` contient deux schémas pandera : un pour la consommation brute, un
  pour la table horaire finale (`strict=True`, timestamps UTC, uniques et triés).
- `pipeline.py` enchaîne les étapes, écrit une ligne de log par étape et quitte
  avec le code 1 sans rien enregistrer si une validation échoue.

## Automatisation (TP3)

Deux workflows GitHub Actions, dans `.github/workflows/` :

| Workflow | Quand | Ce qu'il fait |
| --- | --- | --- |
| `tests.yml` (*tests*) | à chaque `push` sur n'importe quelle branche et à chaque pull request | `uv sync --locked`, puis `ruff check`, `ruff format --check` et `pytest` sur une machine Linux neuve |
| `refresh.yml` (*refresh data*) | chaque jour à **05:17 UTC** (06:17 à Paris en hiver, 07:17 en été), ou à la main avec le bouton *Run workflow* | lance `python -m energy_pipeline.pipeline --source api --days 10`, puis commite `data/processed/energy_hourly.parquet` au nom de `github-actions[bot]` seulement si la table a changé |

Où voir les résultats :

- le badge *tests* en haut de ce README (vert = la dernière exécution sur `main` passe) ;
- l'onglet **Actions** du dépôt GitHub : chaque exécution, chaque étape et son journal ;
- l'historique des commits : les commits `Refresh data AAAA-MM-JJ` viennent du workflow
  quotidien ; en cas d'échec (validation, API indisponible), GitHub envoie un e-mail et
  rien n'est enregistré.

`data/processed/energy_hourly.parquet` est désormais versionné (exception dans
`.gitignore`) : le workflow quotidien le met à jour. Après une exécution planifiée,
faire `git pull` avant de travailler (ou `git pull --rebase` si un `push` est refusé).

Les modifications passent par une branche et une pull request : le check *tests* doit
être vert avant la fusion dans `main`.

### Clés d'API

Aucune clé n'est nécessaire pour ODRÉ et Open-Meteo. Si une source en demande une :
la mettre dans `.env` (ignoré par Git) sous la forme `DEMO_API_KEY=...`, lancer avec
`uv run --env-file .env python ...`, et sur GitHub la déclarer dans
*Settings > Secrets and variables > Actions*. Le code lit `os.environ` et s'arrête avec un
message clair si la variable manque.

## Application (TP5)

Une application web Streamlit affiche les trois produits du TP4 (indicateurs, jour de forte
demande, types de journée) et l'état des données. Elle se lance avec **une seule commande**,
depuis la racine du dépôt :

```bash
uv run streamlit run app/streamlit_app.py      # conda : streamlit run app/streamlit_app.py
```

Le navigateur s'ouvre sur <http://localhost:8501> (sinon, ouvrir l'adresse à la main ;
`--server.port 8502` si le port est occupé). Arrêt : `Ctrl+C` dans le terminal.

| Onglet | Contenu |
| --- | --- |
| *Indicators* | pic, énergie du dernier jour, thermosensibilité, part renouvelable régionale, plus longue série de jours de forte demande, avec la définition de chaque chiffre ; deux graphiques |
| *High-demand day* | probabilité pour un jour saisi dans un formulaire, décision selon un seuil réglable, prédictions en lot depuis un CSV (téléchargeables) |
| *Types of day* | profils moyens des deux types de journée (hiver / été), leur répartition par mois, le type d'un jour donné |
| *Monitoring* | lignes, âge de la dernière ligne, heures manquantes, tableau de dérive (`reports/monitoring.json`) |

L'application ne lit que des fichiers versionnés :
`data/processed/energy_hourly.parquet` (table horaire), `models/*.joblib` et
`models/*.json` (modèles et leurs fiches, produits par
`uv run python -m energy_pipeline.export_models` à partir du registre MLflow local), et
`reports/monitoring.json`. Elle ne calcule rien qui ne soit déjà une fonction de `src/`.
Le thème est dans `.streamlit/config.toml`. Le test `tests/test_app.py` vérifie qu'elle
démarre sans erreur.

## Monitoring (TP6)

```bash
uv run python -m energy_pipeline.monitoring           # écrit reports/monitoring.html et .json
uv run python -m energy_pipeline.monitoring --check   # idem, code de sortie 1 si un contrôle échoue
```

**Ce qui est surveillé** (`src/energy_pipeline/monitoring.py`), sur la table horaire :

| Contrôle | Question | Seuil d'alerte | Bloquant ? |
| --- | --- | --- | --- |
| Fraîcheur | la dernière ligne est-elle récente ? | plus de **72 heures** | **oui** |
| Complétude | manque-t-il des heures sur les 30 derniers jours ? | plus de **2 %** des heures (plus de 14 h sur 720) | **oui** |
| Dérive | les 30 derniers jours ressemblent-ils aux mêmes jours un an plus tôt ? | distance de Wasserstein normalisée > 0,1, par colonne (`consumption_mw`, `temperature_c`, `wind_kmh`, `humidity_pct`, `solar_mw`) | non : signalée seulement |
| Classifieur | précision et rappel sur les 30 derniers jours, à côté de ceux de la fiche du modèle | (aucun seuil : peu de jours forts en 30 jours) | non |
| Clustering | part de chaque type de journée, période récente et même période un an plus tôt | (aucun seuil) | non |

**Où voir les résultats.** `reports/monitoring.json` (résumé court, commité chaque matin
par le workflow), l'onglet *Monitoring* de l'application, et la page complète d'Evidently
`reports/monitoring.html` (non versionnée, trop lourde) : localement, ou dans l'artefact
`monitoring-report` de chaque exécution de *refresh data* (conservé 14 jours).

**Ce que veut dire une exécution rouge.** Chaque matin, *refresh data* lance le pipeline
puis `monitoring --check`. Si l'exécution est rouge à l'étape *Monitor the data*, les
données sont **périmées** (plus de 72 h : l'API ne répond plus, le pipeline échoue, ou le
workflow n'a pas tourné) ou **incomplètes** (plus de 2 % d'heures manquantes sur 30
jours). La ligne `CHECK FAILED` du journal donne la raison. La page Evidently et le
résumé JSON sont quand même conservés (`if: always()`). Une dérive seule ne rend jamais
l'exécution rouge.

**Qui est prévenu.** GitHub envoie un e-mail au propriétaire du workflow (le compte qui a
modifié en dernier la planification `cron`, ici le propriétaire du dépôt). L'application
affiche aussi un bandeau rouge dès que les données ont plus de 72 heures.

## Construire la table horaire à la main (TP1)

Depuis la racine, exécuter ce code avec les fonctions du paquet (macOS/Linux) :

```bash
uv run python - <<'PY'
import pandas as pd
from energy_pipeline.config import load_config
from energy_pipeline.transform import clean_consumption, clean_weather, build_hourly_table

config = load_config()
consumption = pd.read_csv(config.data_dir / "frozen/consumption_paca.csv", sep=";")
weather = pd.read_csv(config.data_dir / "frozen/weather_marseille.csv")
hourly = build_hourly_table(clean_consumption(consumption), clean_weather(weather))
output = config.data_dir / "processed/hourly.parquet"
output.parent.mkdir(parents=True, exist_ok=True)
hourly.to_parquet(output, index=False)
print(hourly.shape)  # (18190, 9) avec les données figées fournies
print(hourly.head(3))
print(f"Table enregistrée : {output}")
PY
```

Sur Windows ou avec conda, exécuter le même code Python dans la console de
l'environnement ou le notebook d'exploration. Le Parquet produit est ignoré par
Git. La puissance reste en **MW** : ce n'est pas une énergie en MWh. La conversion
en GW est réservée aux figures.

### Colonnes de sortie

| Colonne | Signification | Unité |
| --- | --- | --- |
| `timestamp` | Début de l'heure avec fuseau UTC | UTC |
| `consumption_mw` | Puissance consommée, moyenne des mesures de l'heure | MW |
| `solar_mw` | Production solaire, moyenne horaire | MW |
| `wind_mw` | Production éolienne, moyenne horaire | MW |
| `hydro_mw` | Production hydraulique, moyenne horaire | MW |
| `thermal_mw` | Production thermique, moyenne horaire | MW |
| `temperature_c` | Température de l'air à 2 mètres à Marseille | °C |
| `wind_kmh` | Vitesse du vent à 10 mètres à Marseille | km/h |
| `humidity_pct` | Humidité relative à 2 mètres à Marseille | % |

La consommation donne priorité aux données définitives, puis consolidées, puis
temps réel, puis aux natures inconnues. À priorité égale, la première ligne est
conservée. Les valeurs non numériques deviennent manquantes ; les heures sans
consommation sont retirées. Pour la météo, les lignes sans température numérique
sont retirées, ainsi que celles dont le vent est négatif (TP3), avant de garder la
première ligne par timestamp ; le vent ou l'humidité peuvent rester manquants.

`validate="one_to_one"` interdit les timestamps dupliqués dans l'une des tables
nettoyées : sinon, une jointure plusieurs-à-plusieurs pourrait multiplier les
lignes et fausser les statistiques. Les fonctions ne modifient pas leurs entrées
et trient leurs résultats par date.

## Vérifications

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

Les tests couvrent moyenne horaire, priorités indépendantes de l'ordre des lignes,
nombres textuels, entrées non modifiées, UTC/changement d'heure, météo, jointure,
configuration et résultat sur les données figées. Ils ne dépendent pas d'une API
distante.

L'expérience demandée a été effectuée : remplacer temporairement `.mean()` par
`.max()` fait échouer le test de moyenne (`4000` obtenu au lieu de `3500`).
La version livrée utilise bien `.mean()` et tous les tests passent.

## Notebooks et organisation

```text
config.toml                       paramètres sans secrets
pyproject.toml / uv.lock           dépendances et versions
src/energy_pipeline/config.py     chargement de la configuration
src/energy_pipeline/transform.py  nettoyage et jointure sans effets de bord
src/energy_pipeline/ingest.py     lecture de la copie figée ou des API
src/energy_pipeline/validate.py   schémas pandera (données brutes et table finale)
src/energy_pipeline/pipeline.py   commande unique du pipeline
tests/test_config.py              tests de configuration
tests/test_transform.py           tests unitaires et contrôle des données figées
tests/test_validate.py            acceptation et refus du schéma horaire
tests/test_pipeline.py            pipeline hors ligne, idempotence, chemins, code 1
notebooks/messy_notebook.ipynb     archive pédagogique, imports/chemins corrigés
notebooks/exploration.ipynb        exploration utilisant les fonctions du paquet
data/frozen/                      sources versionnées
data/processed/                   résultats régénérables ; seul energy_hourly.parquet est versionné (TP3)
.github/workflows/                tests.yml (à chaque push) et refresh.yml (chaque matin)
src/energy_pipeline/kpis.py       indicateurs journaliers (TP4, partie A)
src/energy_pipeline/features.py   variables, découpage temporel, profils journaliers
src/energy_pipeline/train.py      classification et clustering suivis avec MLflow
src/energy_pipeline/describe_clusters.py  interprétation des clusters (exercice F)
tests/test_kpis.py, test_features.py, test_train.py   tests du TP4
reports/                          captures MLflow et figures des clusters
```

Lancer `uv run jupyter lab`, ouvrir `notebooks/exploration.ipynb` et choisir le
kernel Python de `.venv`. Ce notebook importe les fonctions, garde les MW intacts
et peut être réexécuté sans convertir deux fois les données.

Le notebook historique reste une archive pédagogique ; l'exécuter avec le dossier
`notebooks/` comme répertoire courant. Son export `final_final2.csv` est ignoré par
Git et peut être supprimé. Ruff exclut `notebooks/`, conformément au TP.

## TP1 : observations et réponses

### Étape 1 : erreurs et figures

L'import de `seaborn` échouait avec `ModuleNotFoundError`. Cette bibliothèque
n'est pas utilisée par les figures : l'import a été retiré sans rien installer.
Les chemins absolus Windows désignaient un dossier personnel de l'auteur ; ils
ont été remplacés par `../data/frozen/consumption_paca.csv` et
`../data/frozen/weather_marseille.csv`.

Le nuage de points journalier présente une relation **en U asymétrique** :
consommation élevée par temps froid, minimale autour de 17-20 °C, puis remontant
quand il fait chaud. C'est compatible avec des besoins de chauffage puis de
climatisation, sans prouver une causalité. La météo de Marseille est locale,
alors que la consommation concerne toute la région PACA.

Relancer la cellule qui divise `final['consommation']` par 1000 divise à nouveau
les valeurs par 1000. La moyenne des moyennes journalières passe d'environ
`4,438304` à `0,004438304`. Les figures gardent globalement la même forme mais
leurs ordonnées sont divisées par 1000 ; le nombre de jours dépassant `5,2`
passe de **113 à 0**. Ce n'est pas une nouvelle information, mais un état global
modifié deux fois. L'exploration propre crée une colonne `consumption_gw` distincte
sans altérer `consumption_mw`.

### Question 1 : obstacles à la réutilisation dans six mois

1. Dépendance `seaborn` non déclarée et inutile : l'import bloque immédiatement.
2. Chemins absolus spécifiques à une machine et un utilisateur Windows.
3. État global et ordre d'exécution des cellules indispensables au résultat.
4. Conversion en place non idempotente : une relance change les unités.
5. Noms peu explicites (`df2`, `final2`) et axes sans unités claires.
6. Paramètres et seuils dispersés, sans configuration centralisée.
7. Aucun test pour détecter une moyenne ou une jointure incorrecte.
8. Déduplication dépendant de l'ordre des lignes plutôt que de la qualité publiée.
9. Jointure non validée : des doublons peuvent multiplier les lignes.
10. Avertissements masqués et export au nom ambigu dépendant du dossier courant.

### Question 2 : notebook seul et dépendances

Sans `pyproject.toml`, un collègue doit deviner les bibliothèques, leurs versions
compatibles et la version de Python. Avec seulement le notebook, `import seaborn`
échouerait s'il n'est pas installé ; un succès sur la machine de l'auteur ne rend
pas le travail reproductible.

Les dépendances du projet sont `pandas`, `pyarrow`, `requests`, `pandera` et
`matplotlib`. Le groupe `dev` contient `pytest`, `ruff` et `jupyterlab` ;
`requires-python = ">=3.11"` fixe la version minimale.

### Question 3 : pourquoi `path.parent / data_dir` ?

1. `pathlib` assemble des objets `Path` avec les séparateurs adaptés à Windows,
   macOS ou Linux, sans concaténations fragiles ni mélange `Path`/chaîne.
2. L'ancrage dans le dossier du fichier de configuration rend le chemin indépendant
   du répertoire depuis lequel Python est lancé.

### Question 4 : doublons et priorité de publication

Les quatre timestamps dupliqués sont `2025-03-30T01:00:00+00:00`,
`2025-03-30T01:30:00+00:00`, `2026-03-29T01:00:00+00:00` et
`2026-03-29T01:30:00+00:00`. Chaque paire a la même nature : les deux méthodes
gardent donc la première occurrence, même si certaines valeurs diffèrent.
Sans date de révision supplémentaire, le critère de nature ne peut départager
deux corrections de même nature.

Si une première ligne temps réel vaut `9999` MW et qu'une ligne consolidée du même
timestamp vaut ensuite `3000` MW, le notebook conserve à tort `9999`, simplement
car cette ligne apparaît d'abord. Le tri par priorité conserve `3000`, quelle que
soit la position des deux lignes ; une version définitive serait encore
prioritaire. Les tests vérifient ces cas.

### Question 5 : pourquoi copier l'entrée ?

`raw.copy()` évite de modifier les données de l'appelant. Nettoyages et conversions
n'accumulent plus leurs effets sur une variable globale lorsque la fonction est
rappelée. Pour des entrées identiques, le résultat est identique ; les sources
restent disponibles pour une autre analyse.

### Exercice D : changement d'heure

Le test crée 48 mesures UTC espacées de 30 minutes le 30 mars 2025 et retrouve
24 heures UTC distinctes. UTC n'avance ni ne recule au changement d'heure :
il n'y a pas d'heure locale manquante ou ambiguë dans la clé de jointure.
Le jour civil en France métropolitaine n'a, lui, que 23 heures à cette date ;
ce n'est pas le même intervalle que la journée UTC du test. Convertir vers
`Europe/Paris` seulement si une restitution en heure locale est souhaitée.

## TP2 : réponses

### Question 1 : la colonne `nature`

- *Données temps réel* : valeurs publiées presque en direct, non vérifiées.
- *Données consolidées* : valeurs revues et corrigées quelques semaines après.
- *Données définitives* : valeurs finales, validées une fois par an par RTE.

Pour un rapport, les données définitives sont les plus fiables. Dans la copie
figée : 20 446 lignes définitives, 11 663 consolidées et 8 548 temps réel.

### Question 2 : `NaN` dans les dernières heures météo

L'archive Open-Meteo est construite à partir d'observations et de réanalyses
publiées avec quelques jours de retard : pour les heures les plus récentes, la
valeur n'existe pas encore. Dans `clean_weather`, la ligne
`df.dropna(subset=["temperature_c"])` retire ces heures avant la jointure.

### Question 3 : plage 500–15 000 MW

Trop étroite (par exemple 2 600–7 700), elle rejetterait des valeurs réelles mais
inhabituelles (vague de froid, canicule) et bloquerait le pipeline pour rien.
Trop large (par exemple 0–1 000 000), elle laisserait passer des erreurs grossières
comme une valeur en kW au lieu de MW ou un zéro dû à une panne de capteur.

### Question 4 : `strict=True`

Si l'API ajoute une colonne ou en renomme une, la table finale contient une colonne
non décrite et la validation échoue tout de suite. Sans `strict=True`, une colonne
renommée pourrait disparaître ou arriver vide sans que personne ne le remarque.

### Question 5 : Parquet plutôt que CSV

`pd.read_parquet(...).dtypes` donne `timestamp` en `datetime64[ns, UTC]` et les
mesures en `float64`. Un CSV ne stocke que du texte : relu, le `timestamp` revient
en `object` (chaîne) et il faut reparser les dates et le fuseau UTC. Parquet
conserve les types, le fuseau horaire, et il est aussi plus compact.

### Question 6 : ce que montrent les comptes de lignes

Si l'étape `ingest` annonce 40 657 lignes de consommation mais `transform` n'en
garde que quelques centaines, la jointure a presque tout perdu : par exemple une
météo d'une autre période ou un décalage de fuseau horaire. De même, 0 ligne en
`ingest` avec `--source api` signale une requête qui ne renvoie rien.

### Exercice B et question 7 : idempotence

`merge_with_existing` concatène l'ancien fichier et les nouvelles lignes, puis
garde la **dernière** ligne de chaque `timestamp` (`drop_duplicates(keep="last")`)
et trie par date. Les deux exécutions `frozen` donnent 18 190 lignes ; l'exécution
`api` du 4 décembre 2026 a ajouté les heures récentes (18 310 lignes).

On garde la nouvelle ligne car une même heure est d'abord publiée en *temps réel*,
puis remplacée par une version *consolidée* puis *définitive*. La nouvelle valeur
est donc plus corrigée que l'ancienne.

### Vérifications de l'étape 7

`data/processed/` n'apparaît pas dans `git status` car il est dans `.gitignore` :
ce fichier se régénère avec une commande, il peut être gros et deviendrait
obsolète dès que les sources changent. (Depuis le TP3, seule la table
`energy_hourly.parquet` est versionnée, pour le workflow quotidien.)

## TP3 : réponses

### Question 1 : pourquoi `uv sync --locked` sur un serveur ?

Sur le serveur, personne ne regarde ce qui s'installe. Sans `--locked`, uv pourrait
résoudre de nouvelles versions et le serveur testerait d'autres paquets que ceux du
portable : un test vert ne prouverait plus rien sur le code livré. Avec `--locked`, un
`uv.lock` désynchronisé de `pyproject.toml` fait échouer le run tout de suite, au lieu
de laisser passer silencieusement un environnement différent. Le run est reproductible :
mêmes versions sur toutes les machines, aujourd'hui comme dans six mois.

### Question 2 : ce que la machine GitHub aurait révélé dans le notebook

1. Les **chemins absolus Windows** (`C:\Users\...`) : le fichier n'existe pas sur la
   machine Linux, la lecture échoue immédiatement.
2. **`import seaborn`** non déclaré : la machine n'installe que ce qui est dans
   `pyproject.toml`/`uv.lock`, d'où un `ModuleNotFoundError`.

(Plus généralement : l'ordre d'exécution des cellules et l'état caché du noyau n'existent
pas sur une machine neuve.)

### Question 3 : qu'est-ce qui a protégé `main` ?

Le workflow *tests*, déclenché automatiquement par le `push` et par la pull request.
Dans la PR #1, `.max()` a fait échouer `test_clean_consumption_averages_within_the_hour`
(`assert np.int64(4000) == 3500.0`) et le contrôle des données figées
(`[3483.0, 3466.0, 3288.0] == [3480.0, 3410.5, 3250.5]`). La PR affichait une croix
rouge : l'erreur restait sur la branche `try-max` et n'a été fusionnée qu'après le
retour à `.mean()` (check vert). Exercice A : PR #2, `clean_weather` retire les vents
négatifs (test `test_clean_weather_drops_negative_wind_speed`).

### Question 4 : relancer 10 jours chaque jour

C'est l'**idempotence** construite au TP2 : `merge_with_existing` garde la dernière
ligne de chaque `timestamp`, donc une heure déjà présente est remplacée, pas dupliquée.
On prend 10 jours plutôt qu'un car (1) les valeurs *temps réel* sont corrigées ensuite
(consolidées) et on récupère ces corrections, (2) la météo d'archive arrive avec
quelques jours de retard, et (3) si un run échoue ou démarre en retard, ou si une API est
en panne un jour, les jours suivants rattrapent le trou automatiquement.

### Question 5 : « No new data. » plutôt qu'un commit vide

Le second run lancé juste après le premier a affiché `No new data.` sans commit.
Un commit par jour sans changement pollue l'historique (on ne voit plus quand les données
ont vraiment changé), alourdit le dépôt, oblige à faire `git pull` pour rien et provoque
des `push` refusés. Un commit n'apparaît que lorsque les données changent :
l'historique documente les vraies mises à jour.

### Question 6 : pourquoi Git ne convient pas aux grosses données

1. Git garde **toutes les versions** de chaque fichier binaire : un Parquet de plusieurs
   centaines de Mo modifié chaque jour fait exploser la taille du dépôt et le temps de
   `clone` (GitHub refuse les fichiers de plus de 100 Mo).
2. Git ne sait pas faire de diff ni de fusion utile sur un binaire et n'est pas fait
   pour des écritures fréquentes et concurrentes : conflits, `push` refusés.

Dans ce cas, on stocke les données dans un stockage objet (S3, GCS, MinIO) ou une base de
données, et on ne versionne dans Git que le code et une référence aux données
(DVC, Git LFS, ou un format de table versionnée comme Delta Lake/Iceberg).

### Exercice B : échec de validation la nuit

Sur la branche `break-validation`, la plage `in_range(500, 4000)` a fait échouer le run
*refresh data* (croix rouge) avec :

```text
ERROR validation failed, nothing was saved. 960 problem(s), first ones:
consommation in_range(500, 4000)        4812.0
```

Le pipeline a quitté avec le code 1 avant l'écriture : **rien n'a été enregistré ni
commité**, la table de `main` est restée intacte. La branche a ensuite été supprimée.

### Exercice C : un secret dans le journal

Avec `print(len(os.environ['DEMO_API_KEY']))` le journal affiche `6`. Avec
`echo $DEMO_API_KEY`, il affiche `***` : GitHub masque automatiquement la valeur des
secrets dans les journaux. L'étape a été testée sur une branche temporaire, puis retirée.

### Question 7 : une clé commitée puis supprimée

Le commit qui contenait la clé reste dans l'historique Git : n'importe qui peut le
consulter (`git log -p`, la page du commit sur GitHub, les clones et forks existants), et
les robots qui scannent les dépôts publics l'ont peut-être déjà récupérée en quelques
minutes. Supprimer le fichier ne retire que la version courante. La seule vraie
solution est de **révoquer la clé et d'en générer une nouvelle** chez le fournisseur,
puis de la placer dans `.env` / les secrets GitHub. Réécrire l'historique ne suffit pas :
la clé a pu être copiée entre-temps.

## TP4 : trois produits à partir du pipeline

```bash
uv run python -m energy_pipeline.train classify        # classifieur « jour de forte demande »
uv run python -m energy_pipeline.train cluster         # groupes de jours au profil semblable
uv run python -m energy_pipeline.describe_clusters     # exercice F : figures dans reports/
uv run mlflow ui --backend-store-uri sqlite:///mlflow.db   # http://127.0.0.1:5000
```

`mlflow.db`, `mlruns/` et `mlartifacts/` sont ignorés par Git : ce sont des résultats
régénérables. Les captures demandées sont dans `reports/` :
`mlflow_compare_classification.png` (comparaison des runs de classification),
`mlflow_registered_model.png` et `mlflow_registered_model_version.png` (modèle enregistré
`high-demand-classifier`, versions 1 et 2), ainsi que `clusters_k2.png` et `clusters_k4.png`.

### Partie A : KPIs (`kpis.py`, `tests/test_kpis.py`)

Sur la table rafraîchie par le TP3 (jusqu'au 7 décembre 2026) : **767 jours**,
thermosensibilité de **174 MW par degré**, seuil de forte demande de **5 200 MW**, pic
journalier le plus souvent à **19 h** (323 jours), puis 13 h (185) et 14 h (82).

**Question 1.** En juillet, Paris est en UTC+2 : le jour UTC se termine à **02:00 heure
locale** (et commence à 02:00 la veille). Un jour UTC mélange donc la fin de soirée d'un
jour local avec la nuit suivante. Le « pic du soir » de 19-21 h locales tombe à
17-19 h UTC ; l'heure de pointe serait décalée de 1 à 2 heures selon la saison, et elle
sauterait d'une heure à chaque changement d'heure. Un indicateur destiné à des humains
doit suivre le jour civil qu'ils vivent.

**Question 2.** Un jour incomplet fausse surtout les **sommes** : `energy_gwh` (somme
des heures) serait sous-estimée en proportion des heures manquantes, et `peak_mw` /
`peak_hour` aussi si l'heure du pic manque. Les **moyennes et ratios** bougent peu :
`mean_mw`, `mean_temperature_c` et `renewable_share` (rapport de deux sommes sur les
mêmes heures) restent proches de la vraie valeur.

**Question 3.** La région **échange** de l'électricité avec ses voisines : une partie de
l'hydraulique ou du solaire produit en PACA est exportée, et une partie de l'électricité
consommée est importée (en grande partie nucléaire de la vallée du Rhône). Le ratio
production renouvelable / consommation n'est donc pas la composition de l'électricité
consommée ; il peut même dépasser 100 % sans que les habitants consomment 100 %
d'électricité renouvelable. L'avertissement doit figurer **à côté du chiffre** sur le
tableau de bord (titre ou info-bulle de l'indicateur), et dans la docstring du KPI.

**Exercice A.** Trois tests ajoutés : une journée d'été (1er juillet 2025) donne une seule
ligne datée du 1er juillet ; une journée de 5 heures est retirée ; la thermosensibilité
vaut 100 sur `[0, 5, 10, 25]` °C / `[5000, 4500, 4000, 9999]` MW. Le 4e jour (25 °C) est
au-dessus du seuil de chauffage de 15 °C : il est exclu de la régression. Le 9 999 MW
(climatisation ou valeur aberrante) ne peut donc pas tordre la pente du chauffage.

**Exercice B.** Nouveau KPI `longest_high_demand_streak(daily, threshold_mw)` : le plus
grand nombre de **jours consécutifs** au-dessus du seuil de forte demande. Un jour
manquant interrompt la série au lieu de relier deux épisodes. Sur les données : **21
jours** d'affilée. Pour un gestionnaire de réseau, une vague de froid longue est plus
critique que des pics isolés. Test : `test_longest_high_demand_streak_counts_consecutive_days_only`.

### Partie B : classifieur suivi avec MLflow (`features.py`, `train.py`)

**Question 4.** `mean_mw` du jour **est** la cible : le jour de forte demande est défini
par `mean_mw > seuil`. Le modèle n'aurait qu'à recopier ce seuil et obtiendrait un score
parfait, mais au matin du jour on ne connaît pas encore cette moyenne : le modèle est
inutilisable en production. C'est une **fuite de données** (*data leakage*, plus
précisément une fuite de la cible).

**Question 5.** Les jours voisins se ressemblent beaucoup (autocorrélation : une vague de
froid dure plusieurs jours). Avec un tirage aléatoire, le modèle voit dans l'apprentissage
le lundi et le mercredi d'une semaine froide, puis il est testé sur le mardi : il
« reconnaît » la période au lieu de prédire. Le score est surestimé. En production, on
prédit toujours un futur jamais vu : seul un découpage chronologique reproduit cette
situation.

**Question 6.** Le seuil (quantile 85 %) calculé sur toutes les données utiliserait les
consommations de la période de test. L'information du futur influencerait la définition
même des étiquettes d'apprentissage (fuite par le seuil). Dans la réalité, le seuil doit
être fixé avant de connaître l'année testée.

**Le cas des 150 jours.** La période de test va du **4 juin au 31 octobre 2026** :
printemps tardif, été et début d'automne. Le seuil appris est d'environ 5 300 MW, alors que
la moyenne journalière maximale de cette période n'est que de 5 105 MW. Il n'y a donc
**aucun jour de forte demande** dans le test (pas d'hiver) et une seule classe : précision,
rappel et F1 ne sont pas définis. D'où le `ValueError`.

**Exercice C.** `tests/test_features.py` : décalages (premier jour = 8 janvier, `lag1` =
7 janvier, `lag7` = 1er janvier), découpage chronologique, refus d'un test à une seule
classe.

**Lecture de `run_classification`.** Un run commence au `with mlflow.start_run(...)` et se
termine à la sortie du bloc `with`. On enregistre les **paramètres** (`log_params` :
modèle, hyperparamètres, seuil et dates), les **métriques** (`log_metrics` : f1,
précision, rappel, AUC) et le **modèle** (`log_model`). Le modèle est un `Pipeline` qui
contient le `StandardScaler` : la standardisation est apprise sur l'apprentissage seulement
et elle est sauvegardée avec le modèle. Charger le modèle redonne exactement le même
prétraitement, sans risque d'oublier de standardiser ou de le faire avec d'autres
moyennes.

Résultats (test du 8 décembre 2025 au 7 décembre 2026, seuil 5 227,9 MW) :

| Modèle | Paramètres | F1 | AUC |
| --- | --- | --- | --- |
| baseline | `strategy=prior` | 0,000 | 0,500 |
| logistic_regression | C = 0,1 / 1 / 10 | 0,753 / 0,843 / 0,857 | 0,986 / 0,994 / 0,997 |
| random_forest | max_depth = 4 / None | 0,860 / **0,884** | 0,993 / 0,993 |
| gradient_boosting | 100 × 0,1 / 300 × 0,05 | 0,833 / 0,847 | 0,993 / 0,992 |
| k_neighbors (ex. D) | k = 5 uniforme / k = 15 distance | 0,727 / 0,493 | 0,948 / 0,968 |

Modèle enregistré : `high-demand-classifier`, **random forest sans limite de profondeur**
(F1 = 0,884).

**Question 7.** La baseline sert de **point de référence** : elle prédit toujours la
classe majoritaire (« jour ordinaire »). Un modèle ne vaut que par son écart avec elle. La
garder dans MLflow prouve que les autres modèles apprennent vraiment quelque chose. Elle
sert aussi de garde-fou : un modèle « sophistiqué » proche de 0,5 d'AUC ne ferait pas
mieux que le hasard.

**Question 8.** Les variables dominantes sont **`mean_mw_lag1`** (consommation de la
veille, importance 0,32 dans la forêt, coefficient +5,4 en régression logistique) et la
**température du jour** (0,24 ; coefficient −7,1). La consommation change peu d'un jour au
suivant et dépend surtout du froid : prédire « demain sera fort si hier l'était et qu'il
fait froid » est presque trivial. Le problème est donc **facile**, et une AUC de 0,99 ne
prouve pas un modèle remarquable. Des questions plus difficiles et plus utiles : prévoir à
**J+7** (sans la veille), prévoir la **valeur** du pic horaire en MW (régression), ou
détecter les jours où la demande sera forte **alors que la veille ne l'était pas**
(changement de régime).

**Question 9.** Dans trois mois, la table aura grandi et le même code donnera une autre
période de test et un autre seuil. Ces paramètres disent **sur quelles données** chaque
score a été obtenu. Ils permettent de reproduire le run, de savoir si deux runs sont
comparables (même période, même seuil) et de comprendre une baisse de score (dérive des
données plutôt que modèle moins bon).

**Exercice D.** Famille `k_neighbors` ajoutée (k = 5 uniforme, k = 15 pondéré par la
distance). Ses arbres de recherche (`KDTree`, `EuclideanDistance64`) ont dû être ajoutés
à `TRUSTED_TYPES`, sinon `log_model` refuse de les sauvegarder. Les KNN restent moins bons
que la forêt. Une deuxième exécution enregistre une **version 2** de
`high-demand-classifier` : même famille (random forest) et même F1, mais **pas le même
run** (run `500d7d5d…` pour la v2, `a6215c3d…` pour la v1). Chaque exécution crée de
nouveaux runs ; le registre garde la trace de chaque modèle et de son run d'origine.

**Exercice E.** Chaque run contient `confusion_matrix.png` (onglet *Artifacts*), créé par
`log_confusion_matrix` avec `ConfusionMatrixDisplay.from_predictions` puis
`mlflow.log_figure`.

### Partie C : clustering suivi de la même façon

| Algorithme | k | Silhouette | Davies-Bouldin | Stabilité (ARI) | Plus petit groupe |
| --- | --- | --- | --- | --- | --- |
| kmeans | 2 | **0,408** | 0,936 | 0,995 | 352 |
| kmeans | 3 | 0,313 | 1,189 | 1,000 | 225 |
| kmeans | 4 | 0,321 | 1,089 | 0,956 | 117 |
| kmeans | 5 | 0,283 | 1,202 | 0,975 | 122 |
| kmeans | 6 | 0,285 | 1,131 | 0,961 | 92 |
| gaussian_mixture | 2 | 0,403 | 0,949 | 1,000 | 378 |
| gaussian_mixture | 3 | 0,305 | 1,195 | 0,957 | 205 |
| gaussian_mixture | 4 | 0,318 | 1,086 | 1,000 | 116 |
| gaussian_mixture | 5 | 0,276 | 1,235 | 0,993 | 120 |
| gaussian_mixture | 6 | 0,243 | 1,261 | **0,714** | 103 |

Modèle enregistré : `daily-profile-clusters`, **k-means k = 2** (silhouette 0,408).

**Question 10.**
- **Silhouette** (entre −1 et 1, **élevée** = mieux) : chaque jour est-il plus proche de son
  groupe que du groupe voisin ? Mesure la séparation des groupes.
- **Davies-Bouldin** (≥ 0, **faible** = mieux) : rapport entre la dispersion interne des
  groupes et la distance entre leurs centres.
- **Stabilité ARI** (**élevée**, 1 = mêmes groupes à chaque fois) : les groupes
  survivent-ils à un autre point de départ ?
- **Taille du plus petit groupe** (**pas trop petite**) : un groupe de quelques jours
  correspond à des anomalies, pas à un « type de journée ».

**Question 11.** Une stabilité de 0,4 signifie que, relancé avec une autre graine,
l'algorithme range les jours dans des groupes très différents : les groupes sont un
**artefact de l'initialisation**, pas une structure des données. Un rapport qui décrit
« le groupe 3 » décrirait un groupe qui n'existerait plus au prochain calcul. Ce n'est
ni reproductible ni vérifiable. La silhouette ne note qu'**une** exécution. Ici, la
mixture gaussienne k = 6 (stabilité 0,71) est dans ce cas.

**Question 12.** Non. La silhouette favorise les découpages grossiers et bien séparés :
k = 2 coupe simplement l'année en « hiver » et « été ». C'est vrai mais peu
informatif : la température en dit autant. Un découpage plus fin, un peu moins bien noté,
peut être bien plus utile (k = 4 isole les week-ends, voir exercice F). Les métriques
servent à **éliminer** les mauvais candidats. Le **choix final revient à l'humain qui
connaît le métier et l'usage** (ici l'exploitant du réseau, avec l'analyste), selon que
les groupes sont interprétables et utiles pour la décision.

**Exercice F : que sont les clusters ?** (`describe_clusters.py`, figures `reports/clusters_k2.png`
et `reports/clusters_k4.png`)

*k = 2 (modèle enregistré)*

| Cluster | Jours | Mois | Profil | Nom proposé |
| --- | --- | --- | --- | --- |
| 0 | 412 | novembre → avril | creux de nuit modéré, bosse le matin, creux vers 16-17 h, **pic du soir à 19 h** | « journée d'hiver (chauffage et éclairage le soir) » |
| 1 | 352 | juin → septembre (et une partie de mai et d'octobre) | creux de nuit profond, **gros plateau de 12 h à 15 h** | « journée d'été (climatisation l'après-midi) » |

Semaine et week-end se répartissent pareil (54 % / 46 %) : k = 2 ne sépare que les saisons.

*k = 4 (run k-means k = 4)*

| Cluster | Jours | Quand | Nom proposé |
| --- | --- | --- | --- |
| 0 | 192 | juin → septembre | « journée d'été chaude » : pic de 14 h, le plus marqué |
| 1 | 117 | 50 % des week-ends, 2 % des jours de semaine, toute l'année | « week-end / jour férié » : réveil tardif, pas de rampe à 7-8 h |
| 2 | 259 | novembre → mars | « jour d'hiver » : profil plat en journée, pic du soir à 19 h |
| 3 | 196 | semaine d'avril-mai et de septembre-novembre | « jour ouvré de mi-saison » : rampe matinale et midi marqués, sans chauffage ni climatisation forts |

**Choix pour un exploitant du réseau : k = 4.** Il reste stable (ARI 0,96, plus petit groupe
de 117 jours), et il sépare ce qui compte pour piloter le réseau : la saison
(chauffage ou climatisation) **et** le type de jour (le week-end supprime la rampe du matin).
k = 2 ne dit que « hiver ou été », que l'exploitant sait déjà par le calendrier.

**Exercice G.** `run_clustering` compare deux algorithmes, `kmeans` et `gaussian_mixture`
(covariance diagonale), avec un paramètre `model` journalisé et des noms de run
`kmeans_k4`, `gaussian_mixture_k4`… La mixture gaussienne donne des résultats proches,
mais elle devient instable à k = 6. Certains algorithmes, comme `AgglomerativeClustering`
ou DBSCAN, n'ont **pas de `predict`** : ils étiquettent seulement les jours vus pendant
l'apprentissage. Pour classer **demain** dans un groupe, il faudrait tout réentraîner
(groupes et numéros pouvant changer) ou ajouter un second modèle, par exemple un plus
proche centroïde ou un classifieur entraîné sur les étiquettes. C'est pourquoi les deux
algorithmes retenus ici ont un `predict`.

## TP5 : l'application

Fichiers : `src/energy_pipeline/export_models.py`, `models/` (deux modèles et leurs
fiches), `app/streamlit_app.py`, `.streamlit/config.toml`, `tests/test_app.py`.

Modèles exportés : `high-demand-classifier` **version 2** (random forest, seuil
5 227,9 MW, apprentissage du 8 novembre 2024 au 7 décembre 2025, test du 8 décembre 2025
au 7 décembre 2026, F1 0,884, précision 0,974, rappel 0,809, AUC 0,993) et
`daily-profile-clusters` **version 1** (k-means k = 2, silhouette 0,408, stabilité 0,995).

**Question 1.** Les trois éléments à examiner d'abord :
1. **Les dates d'apprentissage et de test** (`train_from` … `test_to`) : le modèle n'a vu
   que des données jusqu'au 7 décembre 2025. Si la période signalée en mars ressemble peu
   à ce qu'il a appris (hiver exceptionnellement doux, nouvelle habitude de consommation),
   il est simplement trop ancien.
2. **Le seuil** `threshold_mw` (5 227,9 MW) : il **définit** la cible. Si le niveau de
   consommation a changé (sobriété, nouveaux usages), un jour « fort » d'après ce seuil
   n'est plus celui que l'utilisateur considère comme fort : les prédictions peuvent être
   cohérentes avec le modèle et pourtant paraître fausses.
3. **Les métriques** (F1, précision, rappel) : elles donnent la performance attendue. On
   recalcule précision et rappel sur les semaines récentes, dont on connaît maintenant la
   vérité, et on compare. Avec un rappel de 0,81, un jour fort sur cinq était déjà manqué
   au moment du choix : une erreur isolée n'est pas une panne.

Le `run_id` permet ensuite de retrouver dans MLflow le run complet (matrice de confusion,
paramètres) pour enquêter.

**Question 2.** `joblib` repose sur `pickle` : charger le fichier peut exécuter n'importe
quel code qu'il contient. C'est acceptable ici parce que **nous avons produit le fichier
nous-mêmes**, à partir de notre propre run MLflow, et qu'il arrive dans l'application par
notre dépôt Git : on sait qui l'a écrit, chaque changement est un commit visible et relu.
Ce ne serait **pas** acceptable si le fichier venait d'une source non maîtrisée : un
fichier téléversé par un utilisateur dans l'application, un modèle téléchargé sur Internet,
une pull request d'un inconnu qui remplace `models/*.joblib`, ou un espace de stockage
partagé où d'autres peuvent écrire. Dans ces cas, il faut un format qui ne contient pas de
code (skops avec une liste de types de confiance, comme `TRUSTED_TYPES` au TP4, ou ONNX),
ou vérifier une empreinte (hash) du fichier avant de le charger.

**Question 3.** Sans `ttl`, `st.cache_data` garde le résultat **tant que le serveur
Streamlit tourne**. Demain, après le rafraîchissement quotidien et `git pull`, le fichier
Parquet sur disque est nouveau, mais l'application continue d'afficher la table d'hier :
mêmes indicateurs, même date dans le bandeau. Pire, l'âge des données est calculé avec
l'heure actuelle : il augmente chaque heure, et au bout de 72 heures le bandeau devient
rouge (« le rafraîchissement est peut-être cassé ») alors que les données sont à jour sur
le disque. Seul un redémarrage (ou *Clear cache*) corrigerait l'affichage. Avec
`ttl=3600`, la table est relue au plus une heure après la mise à jour.

**Question 4.** Toute la logique (`kpis`, `features`, `monitoring`) est dans `src/` et
déjà couverte par des tests unitaires rapides (`test_kpis.py`, `test_features.py`,
`test_monitoring.py`) qui n'ont besoin ni de navigateur ni de Streamlit. L'application
n'est qu'une couche d'affichage : un simple test de démarrage suffit pour elle, et une
erreur de calcul est détectée par un test précis, au bon endroit. Si Streamlit est
remplacé (Dash, une API FastAPI, un rapport, Power BI), on réutilise les **mêmes
fonctions** : rien n'est à réécrire ni à retester, et chaque outil affiche **les mêmes
chiffres**, car il n'y a qu'une seule définition de chaque indicateur.

**Question 5.** Dans la copie propre :
- le **code** vient du dépôt GitHub (`git clone`) : `src/`, `app/`, `.streamlit/` ;
- les **données** viennent de `data/processed/energy_hourly.parquet`, versionné depuis le
  TP3 (exception dans `.gitignore`) et mis à jour chaque matin par le workflow
  *refresh data* ;
- les **modèles** viennent de `models/*.joblib` et `models/*.json`, copiés hors de MLflow
  par `export_models` puis commités : l'application n'a pas besoin de `mlflow.db` ;
- les **paquets** viennent de PyPI : `uv sync` lit `pyproject.toml` et `uv.lock`, installe
  exactement les versions verrouillées dans un nouveau `.venv` (et la version de Python
  indiquée par `.python-version`).

**Exercice A.** Dans *Indicators*, cinquième indicateur : **plus longue série de jours de
forte demande** (`kpis.longest_high_demand_streak`, défini au TP4), **21 jours**, avec sa
définition dessous : nombre maximal de jours civils consécutifs dont la consommation
moyenne dépasse le seuil de forte demande (85e centile des moyennes journalières) ; un
jour manquant interrompt la série.

**Exercice B.** Dans *High-demand day*, un curseur `st.slider` règle le seuil de décision
(0,05 à 0,95, par défaut 0,5). Une phrase en clair donne la décision (« mercredi 9 décembre
2026 : jour de forte demande attendu (93 % ≥ 50 %) » en rouge, sinon « jour ordinaire » en
vert). Une ligne explique le compromis : **baisser** le seuil donne plus d'alertes et
manque moins de jours forts (rappel plus élevé, plus de fausses alertes) ; **l'augmenter**
donne des alertes plus sûres mais en manque davantage (précision plus élevée, rappel plus
faible). Le même seuil ajoute une colonne `high_demand` aux prédictions en lot.

**Exercice C.** Dans *Types of day*, « Type 0 » et « Type 1 » sont remplacés par les noms
du TP4 (dictionnaire `CLUSTER_NAMES`) : **Winter day (evening peak: heating and
lighting)** pour le cluster 0 (novembre → avril) et **Summer day (afternoon plateau: air
conditioning)** pour le cluster 1 (juin → septembre). Les noms apparaissent dans la
légende des deux graphiques et dans la phrase « 2026-12-08 was a Winter day… ».

**Vérifications.** `ruff check` et `pytest` passent (43 tests). L'application a été
relancée depuis une copie neuve du dépôt (`git clone` puis `uv sync`) : les quatre onglets
fonctionnent, sans « No model yet ». Le workflow *refresh data* lancé à la main a commité
`Refresh data 2026-12-10` ; après `git pull`, le bandeau indique des données jusqu'au
9 décembre 2026 à 23:00 UTC.

## TP6 : monitoring

Fichiers : `src/energy_pipeline/monitoring.py` (plus les exercices C et D),
`tests/test_monitoring.py` (9 tests), `.github/workflows/refresh.yml` (étapes de
monitoring), `.gitignore` (`reports/monitoring.html`), `reports/monitoring.json`.

Résultat du 10 décembre 2026 (table jusqu'au 9 décembre 23:00 UTC, 18 454 lignes) :
fraîcheur **14 h** (ok), **0 heure manquante** sur 720 (ok). Période récente du 10 novembre
au 9 décembre 2026, référence du 10 novembre au 9 décembre 2025.

| Colonne | Score (Wasserstein normalisé) | Seuil | Dérive | Moyenne 2025 → 2026 |
| --- | --- | --- | --- | --- |
| `consumption_mw` | 0,432 | 0,1 | oui | 4 891 → 4 590 MW |
| `temperature_c` | 0,384 | 0,1 | oui | 10,1 → 11,7 °C |
| `wind_kmh` | 0,341 | 0,1 | oui | 17,1 → 14,0 km/h |
| `humidity_pct` | 0,337 | 0,1 | oui | 75,3 → 79,3 % |
| `solar_mw` | 0,032 | 0,1 | non | 230 → 232 MW |

Le workflow *refresh data* lancé à la main avec l'étape de monitoring est vert
([exécution 48554303527](https://github.com/andriantsoa777/energy-pipeline/actions/runs/48554303527)) :
l'artefact `monitoring-report` (1,2 Mo) est téléchargeable, et le bot a commité
`reports/monitoring.json` (`Refresh data 2026-12-10`). Après `git pull`, l'onglet
*Monitoring* de l'application affiche le tableau de dérive.

**Question 1.** Avec les **30 jours précédents** (11 octobre → 9 novembre 2026), on
compare un mois encore doux à un début d'hiver : température moyenne 15,0 °C contre
11,7 °C, consommation 3 774 MW contre 4 590 MW (+22 %). La dérive serait signalée **chaque
automne** (et chaque printemps, en sens inverse) pour la seule raison que les saisons
changent : une fausse alarme garantie deux fois par an, qui apprendrait à tout le monde à
l'ignorer. Avec **tout l'historique** comme référence, on compare un mois d'une seule
saison au mélange de toutes les saisons : 30 jours de décembre ne ressemblent jamais à une
année entière. La dérive serait signalée **presque toute l'année**, sauf peut-être aux
intersaisons, dont la distribution est proche de la moyenne annuelle. Dans les deux cas,
le contrôle mesure le calendrier, pas un changement réel des données.

**Question 2.** Trois questions différentes :
- **Combien de degrés ?** Dans la page Evidently, la distribution de `temperature_c` est
  décalée vers la droite. La moyenne passe de **10,1 °C** (novembre-décembre 2025) à
  **11,7 °C** (2026) : **environ 1,6 °C** de plus cette année. Le score 0,384 est cet écart
  exprimé en écarts-types (0,38 × ≈ 4 °C ≈ 1,6 °C). Avec un seuil de 0,1, un dixième
  d'écart-type (0,4 °C) suffit à déclencher l'alerte, ce que la variabilité normale d'une
  année à l'autre dépasse facilement.
- **Le pipeline est-il cassé ?** **Non.** Les contrôles qui concernent le pipeline sont
  verts : données de moins de 14 h, aucune heure manquante, et la validation pandera
  (plages, types, unicité) passe à chaque exécution. Les valeurs restent plausibles et
  cohérentes entre elles : un automne plus chaud fait baisser la consommation (−6 %),
  comme le prévoit la thermosensibilité. Le solaire, qui dépend surtout de la durée du
  jour (identique d'une année sur l'autre), ne dérive pas. Une panne donnerait plutôt des
  valeurs constantes, nulles, dans une autre unité, ou des heures manquantes.
- **Le modèle de l'an dernier est-il encore valable ?** La dérive des entrées ne suffit
  pas à répondre : le modèle a appris une **relation** (froid et consommation de la
  veille → jour fort), et un automne plus doux reste dans le domaine qu'il a vu. Il faut
  mesurer sa performance sur les jours dont on connaît maintenant la vérité
  (exercice C) : sur les 30 derniers jours, 4 jours forts, 3 prédits, précision 0,67 et
  rappel 0,50, contre 0,97 et 0,81 sur la fiche. C'est plus bas, mais sur 4 jours
  seulement (2 jours manqués et 1 fausse alerte) : ce n'est pas encore une preuve. On
  surveille cet écart sur tout l'hiver et on réentraîne s'il se confirme (et le seuil de
  5 228 MW, fixé sur 2024-2025, doit aussi être revu si le niveau de consommation baisse
  durablement).

**Question 3.** Des données **périmées** ou **incomplètes** sont toujours une panne du
pipeline (API indisponible, workflow arrêté, trou dans la table) : il y a quelque chose à
réparer, et les chiffres affichés sont faux. Une **dérive**, au contraire, décrit le plus
souvent le monde réel (météo différente d'une année à l'autre, sobriété énergétique) : les
données sont justes. La rendre bloquante ferait passer le workflow au rouge presque tous
les jours (4 colonnes sur 5 aujourd'hui), ce qui crée de la fatigue d'alerte, et on
finirait par ignorer aussi les vraies pannes. C'est un signal à examiner, pas une erreur.
Je la rendrais bloquante dans deux cas : (1) une dérive **impossible physiquement**, qui
trahit un bug plutôt que la météo : score très élevé (par exemple distance > 1 écart-type
sur `consumption_mw`, soit un changement d'unité ou de source, ou une colonne devenue
constante) ; (2) quand un modèle prend des **décisions automatiques** à partir de ces
colonnes : on bloquerait alors la publication des prédictions ou un réentraînement
automatique tant qu'un humain n'a pas vérifié que les nouvelles entrées sont valides.

**Question 4.** Sans `method=DRIFT_METHOD`, Evidently choisit seul : avec 720 lignes
(moins de 1 000), il prend le **test de Kolmogorov-Smirnov** (`K-S p_value`, seuil 0,05).
Le score devient une **p-value**, et la dérive correspond à une p-value **inférieure** au
seuil. Résultat obtenu : p-value **0,0** pour `consumption_mw`, `temperature_c`,
`wind_kmh` et `humidity_pct`, **0,0056** pour `solar_mw`. La page Evidently annonce 5
colonnes en dérive sur 5. Mais la ligne `drifted = value > threshold` donnerait
`0,0 > 0,05` → **faux** pour toutes les colonnes : le résumé JSON, l'application et le
journal diraient « aucune dérive » au moment exact où tout dérive. Le sens du test est
inversé. De plus, ce choix dépend du nombre de lignes : au-delà de 1 000 (par exemple
`CURRENT_DAYS = 60`), Evidently repasse à Wasserstein, et la signification du score
changerait sans que personne ne s'en aperçoive. L'argument a été remis.

**Question 5.** Sans `if: always()`, quand `monitoring --check` échoue, GitHub saute toutes
les étapes suivantes. On perdrait, le jour même où l'on en a besoin : (1) la **page
Evidently** (artefact `monitoring-report`), qui sert à comprendre ce qui s'est passé ;
(2) le **commit de `reports/monitoring.json`**, donc l'onglet *Monitoring* de
l'application continuerait d'afficher le résumé d'hier, où tout allait bien, et
l'historique Git ne garderait aucune trace de l'incident ; (3) le **commit de la table** :
les heures que le pipeline a bien récupérées (par exemple si seules quelques heures
manquent) seraient jetées, alors qu'elles sont valides.

**Question 6.** Pour un workflow planifié, GitHub prévient **une seule personne** : le
compte qui a modifié en dernier la ligne `cron` du fichier (ou qui a lancé l'exécution à
la main). Les autres membres du groupe ne reçoivent rien et peuvent travailler plusieurs
jours avec des données périmées. Pour que tout le groupe le sache :
- ajouter au workflow une étape `if: failure()` qui **ouvre une issue GitHub**
  (`gh issue create --title "Refresh failed $(date -u +%F)" --assignee ...`) en assignant
  ou mentionnant tous les membres : tout le monde reçoit une notification et l'issue garde
  la trace de l'incident jusqu'à sa résolution ;
- ou envoyer un message sur le **canal du groupe** (Discord, Slack, Teams) par un webhook
  dont l'adresse est un secret GitHub (`secrets.ALERT_WEBHOOK`) ;
- et demander à chaque membre de **suivre le dépôt** (*Watch* > *Custom* > *Actions*), puis
  désigner dans le README la personne de garde chaque semaine.

**Exercice A.** Six tests ajoutés dans `tests/test_monitoring.py`, en plus de celui du
sujet :
- `test_freshness_fails_when_last_row_is_nine_days_old` : âge de 216 h, `ok` faux ;
- `test_completeness_counts_two_missing_days_near_the_end` : table de 40 jours, deux jours
  retirés près de la fin → **48 heures manquantes** sur 720 (6,7 %), `ok` faux ;
- `test_completeness_ok_when_nothing_is_missing` : 0 heure manquante, `ok` vrai ;
- `test_failed_checks_one_message_when_only_freshness_fails` : **un seul message**, qui
  commence par `data is stale` ;
- `test_failed_checks_nothing_when_only_drift_is_flagged` : **aucun message** quand seule
  la dérive est signalée ;
- `test_failed_checks_two_messages_when_stale_and_incomplete` : deux messages.

Deux autres tests vérifient que la référence est la même période décalée de 365 jours,
et le calcul des parts de clusters (exercice D) avec un faux modèle.

**Étape 3 : déclencher une alerte.** En retirant les 7 derniers jours :
`{'last_timestamp': '2026-12-02T22:00:00+00:00', 'age_hours': 183.3, 'ok': False}` et
`['data is stale: last row is 183.3 h old']`.

**Exercice B.** En retirant trois jours au milieu du dernier mois (du 22 au 24 novembre
2026) : fraîcheur **ok** (14,3 h, la dernière ligne est toujours là), complétude **en
échec** : 72 heures manquantes sur 720 (10 %), message `72 hours missing in 30 days`.
C'est **le contrôle de complétude** qui détecte le trou. La fraîcheur seule ne l'aurait
**pas vu** : elle ne regarde que la dernière ligne, et un trou au milieu laisse la fin de
la table intacte. C'est exactement ce qui arrive si le workflow ne tourne pas pendant plus
de 10 jours (il ne recharge que les 10 derniers jours) : le trou ne se comble jamais.

**Exercice C (classification).** `classifier_performance` charge le classifieur exporté
(`models/high-demand-classifier.joblib`), reconstruit les variables des 30 derniers
jours, les étiquette avec le seuil de la fiche (la vraie consommation d'hier est connue ce
matin), et ajoute à `monitoring.json` la précision et le rappel à côté de ceux de la
fiche. Résultat (10 novembre → 9 décembre 2026) : 4 jours forts réels, 3 prédits,
**précision 0,67** (fiche 0,97) et **rappel 0,50** (fiche 0,81). C'est nettement plus bas,
mais calculé sur 4 jours positifs seulement : un jour de plus ou de moins change le rappel
de 0,25. Ce contrôle n'est pas bloquant. Pour le rendre bloquant, il faudrait une fenêtre
plus longue (tout l'hiver) ou un nombre minimal de jours forts avant de comparer.

**Exercice D (clustering).** `cluster_shares` classe chaque journée complète des deux
périodes avec le modèle exporté et ajoute la part de chaque groupe à `monitoring.json` :

| Type de journée | 10 nov. → 9 déc. 2025 | 10 nov. → 9 déc. 2026 |
| --- | --- | --- |
| 0 : journée d'hiver (pic du soir) | 93,1 % | 79,3 % |
| 1 : journée d'été (plateau l'après-midi) | 6,9 % | 20,7 % |

Un jour sur cinq de cet automne a encore un profil « d'été ». C'est cohérent avec la
question 2 (automne plus chaud de 1,6 °C) : le chauffage a démarré plus tard. Le modèle
reste utilisable, mais c'est le premier indicateur qui bougerait si les habitudes de
consommation changeaient durablement.

Ces résultats s'affichent aussi dans l'onglet *Monitoring* de l'application (indicateurs
du classifieur et parts des types de journée).

## Rappel TP0 : `.gitignore`

`.venv/` exclut l'environnement local, recréable avec `uv sync` à partir de
`pyproject.toml` et `uv.lock`. `data/frozen/` reste versionné pour disposer des mêmes
sources. `data/processed/` est ignoré : ces résultats sont régénérables, peuvent
être volumineux et risquent d'être obsolètes si les sources changent.
