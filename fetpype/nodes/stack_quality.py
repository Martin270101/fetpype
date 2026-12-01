"""Select the NeSVoR stacks and record the assessment."""

from collections import Counter
import json
import math
from pathlib import Path
import re
import shlex
from tempfile import NamedTemporaryFile

import nibabel as nib
import numpy as np

from fetpype.dicom_selection import _plane
from fetpype.nodes import get_directory, get_mount_docker
from fetpype.utils.logging import run_and_tee


QUALITY_DIR = "quality"
CASE_NAME = re.compile(r"(sub-[A-Za-z0-9]+(?:_ses-[A-Za-z0-9]+)?)_")


def _stack_id(name):
    return Path(name).name.removesuffix(".gz").removesuffix(".nii")


def rank_stacks(stacks, planes, assessment):
    stack_ids = [_stack_id(stack) for stack in stacks]
    results = assessment["output_assessment"]
    scores = {_stack_id(result["name"]): result["score"] for result in results}
    if len(set(stack_ids)) != len(stacks) or len(scores) != len(results) or set(scores) != set(stack_ids):
        raise ValueError("NeSVoR assessment does not identify each input stack exactly once.")

    rows = []
    for index, (stack, plane) in enumerate(zip(stacks, planes, strict=True)):
        score = scores[stack_ids[index]]
        if not isinstance(score, (int, float)) or not math.isfinite(score):
            score = None
        rows.append(dict(index=index, stack=Path(stack).name, plane=plane, score=score,
                         plane_rank=None, selected=False, replacement=False))
    rows.sort(key=lambda row: (
        row["score"] is None, -(row["score"] or 0), row["stack"],
    ))
    ranked = [row for row in rows if row["score"] is not None]
    plane_counts = Counter()
    for row in ranked:
        if row["plane"]:
            plane_counts[row["plane"]] += 1
            row["plane_rank"] = plane_counts[row["plane"]]
    if len(ranked) >= 3:
        winners = [row for row in ranked if row["plane_rank"] == 1]
        replacements = [row for row in ranked if row["plane_rank"] != 1][:3 - len(winners)]
        for row in winners + replacements:
            row["selected"] = True
        for row in replacements:
            row["replacement"] = True
    return rows


def _stack_plane(stack):
    directions = nib.load(stack).affine[:3, :2].T
    lengths = np.linalg.norm(directions, axis=1)
    if not np.all(np.isfinite(lengths)) or np.any(lengths == 0):
        return None
    return _plane(directions / lengths[:, None])


def assess_and_select(stacks, masks, cmd, output_dir, report_dir=None):
    prefix, separator, _ = cmd.partition(" nesvor reconstruct ")
    if not separator or "<mount>" not in prefix:
        raise ValueError("Plane-based selection requires the NeSVoR Docker command.")
    if not stacks or len(stacks) != len(masks):
        raise ValueError("NeSVoR requires exactly one mask per input stack.")
    output_dir = Path(output_dir)
    report_path = output_dir / "stack_quality.json"
    if report_dir:
        cases = {CASE_NAME.match(Path(stack).name) for stack in stacks}
        if None in cases or len({match[1] for match in cases}) != 1:
            raise ValueError("NeSVoR assessment requires stacks from the same BIDS examination.")
        report_path = Path(report_dir) / (cases.pop()[1] + ".json")
    report_path.unlink(missing_ok=True)
    assessment_path = output_dir / "assessment.json"
    assessment_path.unlink(missing_ok=True)
    mounts = get_mount_docker(get_directory(stacks), get_directory(masks), str(output_dir))
    args = [
        "nesvor", "assess", "--metric", "iqa2d", "--filter-method", "none",
        "--output-json", str(assessment_path), "--input-stacks", *stacks,
        "--stack-masks", *masks,
    ]
    run_and_tee(prefix.replace("<mount>", mounts) + " " + shlex.join(args))
    assessment = json.loads(assessment_path.read_text(encoding="utf-8"))
    rows = rank_stacks(stacks, [_stack_plane(stack) for stack in stacks], assessment)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=report_path.parent,
                            delete=False) as report:
        json.dump(rows, report, allow_nan=False)
    Path(report.name).replace(report_path)
    indices = [row["index"] for row in rows if row["selected"]]
    if not indices:
        raise ValueError("NeSVoR reconstruction requires three stacks with valid iqa2d scores.")
    return [stacks[index] for index in indices], [masks[index] for index in indices]
