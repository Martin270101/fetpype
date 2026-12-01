# Fetpype auf rightHemisphere

Lokaler Checkout: `/data/users/mfloiger/fetpype` (`Martin270101/fetpype`).
Der Rechner läuft mit Ubuntu 26.04.1 LTS, NVIDIA RTX 4090 und System-Python
3.14.4. Docker und NVIDIA Container Toolkit sind bereits installiert.
Die folgenden Schritte benötigen kein sudo.

## Installation

Diese Anleitung gehört zum Fork. Für einen Beitrag an das Originalprojekt
die allgemeinen Installationsschritte aus `README.md` verwenden und diese
Datei aus dem Beitrag auslassen.

uv ist auf rightHemisphere bereits installiert (0.13.10). Für einen neuen
Benutzeraccount lässt es sich lokal installieren:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv --version
```

```bash
cd /data/users/mfloiger/fetpype
uv sync
source .venv/bin/activate
```

`uv sync --locked` bricht ab, falls die Projektdefinition und das Lockfile
nicht übereinstimmen. Zur gezielten Prüfung mit dem System-Python:

```bash
uv sync --locked --python /usr/bin/python3
source .venv/bin/activate
python --version
python -c 'from importlib.metadata import version; print({p: version(p) for p in ("nipype", "filelock", "pydicom", "odfpy", "dcm2bids", "dcm2niix")})'
dcm2bids --help
dcm2bids_scaffold --help
dcm2niix --version
fetpype_run --help
```

Ein vollständiger Pipeline-Lauf mit Python 3.11 war bei der vorherigen
manuellen Installation erfolgreich. Für den Vergleich mit dem neuen Lockfile
`uv sync --locked --python 3.11` ausführen und die Umgebung erneut aktivieren.
Für die Freigabe von Python 3.14 auf rightHemisphere den unten beschriebenen
Einzellauf mit einem repräsentativen Fall prüfen.

## Docker und NVIDIA

```bash
nvidia-smi -L
docker info --format '{{json .Runtimes}}'
docker run --rm --gpus all ubuntu nvidia-smi
```

Falls erst `docker run --rm --runtime=nvidia --gpus all ubuntu nvidia-smi`
funktioniert, in der Pipeline-Shell einen lokalen Docker-Wrapper aktivieren.
Er fügt die Runtime vor `--gpus` ein und gilt auch in Einzel- und Batchläufen.
Die bereits in `.gitignore` ausgeschlossene Ablage `local/` eignet sich dafür.
Den folgenden Block einmal aus einer Shell ohne aktiven Wrapper ausführen:

```bash
export FETPYPE_DOCKER_BIN="$(type -P docker)"
test -x "$FETPYPE_DOCKER_BIN" && mkdir -p local/bin &&
cat > local/bin/docker <<'EOF'
#!/usr/bin/env bash
if [[ ${1:-} == run ]]; then
    for arg in "$@"; do
        if [[ $arg == --runtime || $arg == --runtime=* ]]; then
            exec "$FETPYPE_DOCKER_BIN" "$@"
        fi
    done
    for arg in "$@"; do
        if [[ $arg == --gpus || $arg == --gpus=* ]]; then
            shift
            exec "$FETPYPE_DOCKER_BIN" run --runtime=nvidia "$@"
        fi
    done
fi
exec "$FETPYPE_DOCKER_BIN" "$@"
EOF
chmod +x local/bin/docker
export PATH="$PWD/local/bin:$PATH"
docker run --rm --gpus all ubuntu nvidia-smi
```

In jeder neuen Pipeline-Shell vor dem Start erneut den echten Docker-Pfad
in `FETPYPE_DOCKER_BIN` exportieren und danach `local/bin` im PATH voranstellen.

```bash
docker pull junshenxu/nesvor:v0.5.0
docker pull fetpype/fetpype_utils:latest
docker pull fetpype/fetpype_utils:0.1.2
docker pull fetalsvrtk/svrtk:perinatal_brain_mri_analysis_amd
docker image inspect --format '{{json .RepoDigests}}' \
  junshenxu/nesvor:v0.5.0 \
  fetpype/fetpype_utils:latest \
  fetpype/fetpype_utils:0.1.2 \
  fetalsvrtk/svrtk:perinatal_brain_mri_analysis_amd
```

Das Python-Lockfile erfasst die Docker-Images nicht. Die Tags können auf andere
Images zeigen. Für wiederholbare GPU-Läufe die ausgegebenen Digests zusammen
mit der Ausgabe von `python --version` und dem Git-Commit protokollieren.

## Einzellauf zur Prüfung

Einen repräsentativen DICOM-Fall und einen neuen, beschreibbaren BIDS-Ausgabeordner
ohne Leerzeichen verwenden:

```bash
bash scripts/run_dicom_multibounti.sh --single "$DICOM_EXAM" "$BIDS_OUT"
```

Anschließend die NIfTI-Stacks im BIDS-Datensatz, die Laufprotokolle unter
`$BIDS_OUT/reports/` sowie den ODS-Report, die Rekonstruktion und die
Segmentierung unter `$BIDS_OUT/derivatives/nesvor_multibounti/` prüfen.
