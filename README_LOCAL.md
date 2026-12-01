# Fetpype auf rightHemisphere

Lokaler Checkout: `/data/users/mfloiger/fetpype` (`Martin270101/fetpype`).
Der Rechner läuft mit Ubuntu 26.04.1 LTS, NVIDIA RTX 4090 und System-Python
3.14.4. Docker und NVIDIA Container Toolkit sind bereits installiert.
Die folgenden Schritte benötigen kein sudo.

## Installation

Diese Anleitung gehört zum Fork. Für einen Beitrag an das Originalprojekt
die allgemeinen Installationsschritte aus `README.md` verwenden und diese
Datei aus dem Beitrag auslassen.

Falls `uv` noch fehlt, einmalig im Benutzerkonto installieren:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
```

```bash
cd /data/users/mfloiger/fetpype
uv sync --locked
source .venv/bin/activate
```

## Docker und NVIDIA

Auf rightHemisphere braucht Docker die explizite NVIDIA-Runtime. Führe diesen
Befehl einmal im Repository aus. Er ergänzt die Runtime vor `--gpus`
und kann bei Bedarf erneut ausgeführt werden.

```bash
sed -i '/--runtime[=[:space:]]/!s/--gpus/--runtime=nvidia --gpus/' \
  configs/preprocessing/default.yaml \
  configs/reconstruction/{nesvor,niftymic}.yaml \
  configs/segmentation/{fetalsynthseg,multibounti}.yaml
```

Die YAML-Anpassung gehört nur in den lokalen Checkout. Falls der frühere
Docker-Wrapper schon im PATH steht, starte für den nächsten Lauf eine frische
Shell und aktiviere dort `.venv`.

### Docker-Images bei Bedarf vorab laden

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
