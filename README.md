# energy-pipeline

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

## Construire la table horaire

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
sont retirées avant de garder la première ligne par timestamp ; le vent ou
l'humidité peuvent rester manquants.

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
tests/test_config.py              tests de configuration
tests/test_transform.py           tests unitaires et contrôle des données figées
notebooks/messy_notebook.ipynb     archive pédagogique, imports/chemins corrigés
notebooks/exploration.ipynb        exploration utilisant les fonctions du paquet
data/frozen/                      sources versionnées
data/processed/                   résultats régénérables, ignorés par Git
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

## Rappel TP0 : `.gitignore`

`.venv/` exclut l'environnement local, recréable avec `uv sync` à partir de
`pyproject.toml` et `uv.lock`. `data/frozen/` reste versionné pour disposer des mêmes
sources. `data/processed/` est ignoré : ces résultats sont régénérables, peuvent
être volumineux et risquent d'être obsolètes si les sources changent.
