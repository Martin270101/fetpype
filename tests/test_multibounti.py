import json
import re
import shlex
from pathlib import Path

import pytest
import nibabel as nib
import numpy as np
from omegaconf import open_dict

from fetpype.nodes.reconstruction import run_recon_cmd
from fetpype.nodes.segmentation import run_seg_cmd
from fetpype.pipelines.full_pipeline import create_full_pipeline, get_recon
from fetpype.utils.utils_bids import create_bids_datasink
from fetpype.workflows.utils import check_valid_pipeline, init_and_load_cfg


CONFIG = Path(__file__).resolve().parents[1] / "configs/nesvor_multibounti_docker.yaml"


def test_quality_selection_prefers_each_plane_then_fills_by_score():
    from fetpype.nodes.stack_quality import rank_stacks

    stacks = ["ax1.nii.gz", "ax2.nii.gz", "cor1.nii.gz", "cor2.nii.gz"]
    planes = ["AX", "AX", "COR", "COR"]
    assessment = {"output_assessment": [
        {"name": name, "score": score}
        for name, score in zip(stacks, [0.8, 0.9, 0.5, 0.7])
    ]}
    rows = rank_stacks(stacks, planes, assessment)
    assert [row["stack"] for row in rows if row["selected"]] == [
        "ax2.nii.gz", "ax1.nii.gz", "cor2.nii.gz",
    ]
    assert [row["stack"] for row in rows if row["replacement"]] == ["ax1.nii.gz"]
    assert [row["plane_rank"] for row in rows] == [1, 2, 1, 2]


def test_multibounti_workflow():
    cfg = init_and_load_cfg(CONFIG)
    check_valid_pipeline(cfg)
    assert cfg.reconstruction.output_resolution == 0.5
    workflow = create_full_pipeline(cfg)
    assert workflow.get_node("Segmentation.multibounti") is not None
    assert "SurfaceExtraction" not in workflow.list_node_names()


def test_multibounti_segmentation_has_bids_derivative_name(tmp_path):
    output = (tmp_path / "derivatives/nesvor_multibounti").as_posix()
    sink = create_bids_datasink(
        out_dir=output, pipeline_name="nesvor_multibounti",
        strip_dir=tmp_path.as_posix(), rec_label="nesvor", seg_label="multibounti",
    )
    saved = f"{output}/_session_20250612_subject_Patient01/seg.nii.gz"
    for pattern, replacement in sink.inputs.regexp_substitutions:
        saved = re.sub(pattern, replacement, saved)
    assert saved == (
        f"{output}/sub-Patient01/ses-20250612/anat/"
        "sub-Patient01_ses-20250612_rec-nesvor_seg-multibounti_dseg.nii.gz"
    )


@pytest.mark.parametrize(
    ("preset", "resolution", "metric"),
    [
        ("nesvor_multibounti_docker.yaml", "0.5", "iqa2d"),
        ("default_docker.yaml", "0.8", None),
    ],
)
def test_nesvor_reconstruction_command(tmp_path, monkeypatch, preset, resolution, metric):
    cfg = init_and_load_cfg(CONFIG.with_name(preset))
    if metric:
        with open_dict(cfg.reconstruction):
            cfg.reconstruction.stack_quality_report_dir = str(tmp_path / "quality")
    node = get_recon(cfg).get_node("nesvor")
    monkeypatch.chdir(tmp_path)
    stacks = [
        f"input/sub-01_ses-02_acq-{plane}_T2w.nii.gz"
        for plane in ("axial", "sagittal", "coronal")
    ]
    masks = ["masks/axial.nii.gz", "masks/sagittal.nii.gz", "masks/coronal.nii.gz"]
    commands = []
    if metric:
        Path("input").mkdir()
        for stack, axes in zip(stacks, ([0, 1, 2, 3], [1, 2, 0, 3], [0, 2, 1, 3])):
            nib.save(nib.Nifti1Image(np.zeros((2, 2, 2), dtype="float32"), np.eye(4)[:, axes]), stack)

    def run_container(command):
        commands.append(command)
        if " nesvor assess " in command:
            args = shlex.split(command, posix=False)
            assert args[args.index("--metric") + 1] == metric
            assert args[args.index("--filter-method") + 1] == "none"
            output_json = args[args.index("--output-json") + 1].strip("'")
            Path(output_json).write_text(json.dumps({
                "output_assessment": [
                    {"name": stack, "score": 0.9} for stack in stacks
                ]
            }))

    monkeypatch.setattr("fetpype.utils.logging.run_and_tee", run_container)
    if metric:
        monkeypatch.setattr("fetpype.nodes.stack_quality.run_and_tee", run_container)

    output = run_recon_cmd(stacks, masks, node.inputs.cmd, node.inputs.cfg)

    if metric:
        assert len(commands) == 2
        rows = json.loads((tmp_path / "quality/sub-01_ses-02.json").read_text())
        assert {row["plane"] for row in rows if row["selected"]} == {"AX", "SAG", "COR"}
        commands.pop(0)
    (command,) = commands
    args = shlex.split(command, posix=False)
    stack_start = args.index("--input-stacks") + 1
    mask_start = args.index("--stack-masks") + 1
    output_flag = args.index("--output-volume")
    expected_order = [0, 2, 1] if metric else [0, 1, 2]
    assert args[stack_start : mask_start - 1] == [stacks[i] for i in expected_order]
    assert args[mask_start:output_flag] == [masks[i] for i in expected_order]
    assert Path(args[output_flag + 1]) == Path(output) == tmp_path / "recon/recon.nii.gz"
    assert args[args.index("--output-resolution") + 1] == resolution
    assert "--metric" not in args
    assert "--filter-method" not in args


@pytest.mark.parametrize("create_output", [True, False])
def test_multibounti_segmentation_output(tmp_path, monkeypatch, create_output):
    cfg = init_and_load_cfg(CONFIG).segmentation
    source = tmp_path / "recon.nii.gz"
    source.write_bytes(b"reconstruction")
    monkeypatch.chdir(tmp_path)

    def run_container(command):
        args = shlex.split(command, posix=False)
        assert "fetalsvrtk/svrtk:perinatal_brain_mri_analysis_amd" in args
        assert "run-multi-bounti-fetal-brain-segmentation-2026-general.sh" in args[-4]
        assert Path(args[-2]).read_bytes() == source.read_bytes()
        if create_output:
            Path(args[-1]).write_bytes(b"labels")

    monkeypatch.setattr("fetpype.utils.logging.run_and_tee", run_container)
    seg = tmp_path / "seg/out/seg.nii.gz"
    seg.parent.mkdir(parents=True)
    seg.write_bytes(b"stale output")
    if create_output:
        assert Path(run_seg_cmd(source, cfg.docker.cmd, cfg)) == seg
        assert seg.read_bytes() == b"labels"
    else:
        with pytest.raises(RuntimeError, match="did not produce"):
            run_seg_cmd(source, cfg.docker.cmd, cfg)
