# energy-pipeline

You will write this README in TP1.

## TP0 — Question sur `.gitignore`

La ligne `.venv/` exclut l'environnement virtuel : il est propre à chaque machine
et peut être recréé avec `uv sync` à partir de `pyproject.toml` et `uv.lock`.

`data/frozen/` est versionné car il contient une copie figée des données sources :
chacun dispose ainsi des mêmes entrées pour reproduire les résultats.
`data/processed/` est ignoré car il contient des données dérivées, régénérables par
le pipeline à partir de ces sources. Les versionner dupliquerait l'information,
alourdirait le dépôt et risquerait de conserver des résultats obsolètes.
