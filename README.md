# Fetpype  [![](https://img.shields.io/badge/Docs-https%3A%2F%2Ffetpype.github.io%2Ffetpype%2F-green)](https://fetpype.github.io/fetpype/)

Fetpype is a pipeline for processing *in vivo* human fetal brain MRI

This pipeline is the fruit of a collaborative effort shared across teams involved in the ERANET MultiFact project. *Fetpype* is in active development, contributions and feedback are very warmly welcome.

# What is *Fetpype*?
*Fetpype* is a library that aims at facilitating the analysis of fetal brain MRI by integrating the variety of tools commonly used in processing pipelines. 
Starting from clinical acquisition of fetal brain MRI (T2-weighted fast spin echo sequences), it performs pre-processing, reconstruction, segmentation and surface extraction.

It aims at making easy the integration of a variety of tools existing to process fetal brain MR images by providing a wrapper around docker/singularity containers and working with BIDS formatted data. 

More information are available on the [documentation](https://fetpype.github.io/fetpype/).

## DICOM import, NeSVoR and SVRTK Multi-BOUNTI

This fork adds automatic DICOM series selection, DICOM-to-BIDS conversion,
a NeSVoR and SVRTK Multi-BOUNTI preset, and single-case and batch processing
with ODS reports.

From the fork checkout, install the locked Python environment with uv and
Python 3.10 or later. The launcher uses Bash and GPU-enabled Docker on Linux.

```bash
uv sync --locked
source .venv/bin/activate
```

Organize DICOM files as `STUDY_ROOT/PERSON/EXAM/`. The person and examination
folder names become the BIDS participant and session labels. Place DICOMs
directly in the examination folder or in export-created series subfolders.

```bash
bash scripts/run_dicom_multibounti.sh --single /path/to/study/person/exam /path/to/bids
bash scripts/run_dicom_multibounti.sh --all /path/to/study /path/to/bids
```

Use `--range FIRST_ID LAST_ID` in place of `--all` to select an inclusive
range by the numeric suffix of participant folder names.

Variant B is the default. The DICOM header rules admit eligible T2 and
WAHNSINN/bSSFP series. Use `--series-rules A` after the mode for T2 only.
After preprocessing, NeSVoR scores the remaining stacks with `iqa2d` and
selects the highest-scoring stack in each of the axial, sagittal and coronal
orientations. If an orientation is missing, the highest-scoring unselected
stack fills that slot. Reconstruction requires three valid scores.
Multi-BOUNTI segments the resulting 3D volume.

Reconstruction, segmentation, and ODS reports go to
`derivatives/nesvor_multibounti/` in the BIDS output. The ODS reports list
the DICOM series and import decisions, plus the quality scores, ranks and
stacks selected for reconstruction, including replacements.

See the [DICOM input guide](docs/input_data.md#dicom-to-bids-conversion) for series selection
and BIDS-organized DICOM input. For existing BIDS-NIfTI data, select the
[NeSVoR and Multi-BOUNTI preset](configs/nesvor_multibounti_docker.yaml)
with `fetpype_run --config`.

# Reference
If you use `Fetpype` in your research, please cite the following paper:

```
@article{sanchez2026fetpype,
  author = {Sanchez, Thomas and Martí-Juan, Gerard and Meunier, David and Ballester, Miguel Angel Gonzalez and Camara, Oscar and Eixarch, Elisenda and Piella, Gemma and Cuadra, Meritxell Bach and Auzias, Guillaume},
  title = {Fetpype: An Open-Source Pipeline for Reproducible Fetal Brain MRI Analysis}, 
  doi = {10.21105/joss.10278},
  url = {https://doi.org/10.21105/joss.10278},
  year = {2026},
  publisher = {The Open Journal},
  volume = {11},
  number = {122},
  pages = {10278},
  journal = {Journal of Open Source Software}
}
```



