"""FlowKit-backed analysis. Plot sampling never determines gate membership."""
from __future__ import annotations

import hashlib
import copy
import io
import json
import math
import platform
import re
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Literal

import flowkit as fk
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from . import __version__
from .config import MAX_FILE_BYTES, MAX_TOTAL_BYTES
from .fcs_import import load_fcs_sample
from .import_review import import_review, prepare_embedded_compensation

ROOT = Path(__file__).resolve().parents[1]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TransformSpec(StrictModel):
    kind: Literal["linear", "logicle", "asinh"] = "linear"
    t: float = Field(default=262144, gt=0, le=1e12)
    m: float = Field(default=4.5, gt=0, le=20)
    w: float = Field(default=0.5, ge=0, le=10)
    a: float = Field(default=0, ge=0, le=20)

    @model_validator(mode="after")
    def valid_logicle(self):
        if self.kind == "logicle" and (2 * self.w > self.m or self.a > self.m - 2 * self.w):
            raise ValueError("Logicle requires 2W ≤ M and A ≤ M − 2W.")
        return self

    def build(self):
        if self.kind == "logicle":
            return fk.transforms.LogicleTransform(self.t, self.w, self.m, self.a)
        if self.kind == "asinh":
            return fk.transforms.AsinhTransform(self.t, self.m, self.a)
        return None


class AxisSpec(StrictModel):
    channel: str = Field(min_length=1, max_length=160)
    transform: TransformSpec = Field(default_factory=TransformSpec)


class GateSpec(StrictModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[^/\x00-\x1f]+$")
    parent: str = "root"
    kind: Literal["rectangle", "polygon", "range", "boolean", "ellipse"]
    x: AxisSpec | None = None
    y: AxisSpec | None = None
    compensation: Literal["raw", "fcs", "xml"] | None = "raw"
    bounds: tuple[float | None, float | None, float | None, float | None] | None = None
    vertices: list[tuple[float, float]] | None = Field(default=None, max_length=1000)
    operation: Literal["and", "or", "not"] | None = None
    operands: list[str] | None = Field(default=None, min_length=1, max_length=16)

    @model_serializer(mode="wrap")
    def serialize_gate(self, handler):
        data = handler(self)
        if self.kind != "boolean":
            # Keep schemas 1–3 readable by older Aureka versions.
            data.pop("operation", None)
            data.pop("operands", None)
        return data

    @model_validator(mode="after")
    def valid_geometry(self):
        self.name = self.name.strip()
        if not self.name or self.name == "root":
            raise ValueError("Choose a population name other than 'root'.")
        if self.kind == "boolean":
            if self.operation is None or not self.operands:
                raise ValueError("A Boolean population requires an operation and saved populations.")
            if len(set(self.operands)) != len(self.operands):
                raise ValueError("Choose each Boolean operand once.")
            if (self.operation == "not" and len(self.operands) != 1) or (self.operation != "not" and len(self.operands) < 2):
                raise ValueError("NOT requires one operand; AND/OR require at least two.")
            if any(value is not None for value in (self.x, self.y, self.bounds, self.vertices)) or self.compensation not in (None, "raw"):
                raise ValueError("Boolean populations combine saved membership; they have no independent axes, geometry or compensation.")
            self.compensation = None
            return self
        if self.operation is not None or self.operands is not None:
            raise ValueError("Only Boolean populations can have logical operations or operands.")
        if self.x is None:
            raise ValueError("A geometric gate requires an X channel.")
        if self.compensation is None:
            raise ValueError("A geometric gate requires an explicit compensation mode.")
        if self.kind != "range" and self.y is None:
            raise ValueError("A two-dimensional gate requires a Y channel.")
        if self.y and self.x.channel == self.y.channel:
            raise ValueError("Choose two different channels for a gate.")
        if self.kind in {"rectangle", "range", "ellipse"}:
            if self.bounds is None:
                raise ValueError("A rectangle or range gate requires bounds.")
            if all(value is None for value in self.bounds):
                raise ValueError("A rectangle or range gate needs at least one boundary.")
            if self.kind == "range" and (self.y is not None or self.bounds[2:] != (None, None)):
                raise ValueError("A histogram range gate has only an X channel and X boundaries.")
            for lo, hi in (self.bounds[:2], self.bounds[2:]):
                if lo is not None and hi is not None and lo >= hi:
                    raise ValueError("Each bounded axis requires min < max.")
            if self.kind == "ellipse":
                if any(value is None for value in self.bounds):
                    raise ValueError("An ellipse requires all four finite bounds.")
                radii = np.asarray([self.bounds[1]/2-self.bounds[0]/2, self.bounds[3]/2-self.bounds[2]/2])
                with np.errstate(over="ignore", under="ignore", divide="ignore"):
                    variances = radii * radii
                    inverse_variances = 1. / variances
                if (not np.isfinite(variances).all() or not (variances > 0).all()
                        or not np.isfinite(inverse_variances).all()):
                    raise ValueError("Ellipse bounds must give finite, positive axis radii and a finite inverse covariance.")
        else:
            if not self.vertices or len(set(self.vertices)) < 3:
                raise ValueError("A polygon requires at least three distinct vertices.")
            p = np.asarray(self.vertices)
            if np.linalg.matrix_rank(p - p[0]) < 2:
                raise ValueError("Polygon vertices cannot all lie on one line.")
        return self


class ViewSpec(StrictModel):
    sample_id: str
    x: AxisSpec
    y: AxisSpec | None = None
    compensation: Literal["raw", "fcs", "xml"] = "raw"
    population: str = "root"
    max_points: int = Field(default=25000, ge=100, le=50000)
    plot_type: Literal["scatter", "histogram"] = "scatter"
    histogram_bins: int = Field(default=128, ge=8, le=512)
    context_population: str | None = None

    @model_validator(mode="after")
    def valid_axes(self):
        if self.plot_type == "scatter" and self.y is None:
            raise ValueError("A scatter plot requires a Y channel.")
        return self


class GateRevisionSpec(StrictModel):
    revision: int = Field(ge=0)


class GateEditSpec(GateRevisionSpec):
    scope: Literal["shared", "sample"] = "shared"
    name: str = Field(min_length=1, max_length=80, pattern=r"^[^/\x00-\x1f]+$")
    bounds: tuple[float | None, float | None, float | None, float | None] | None = None
    vertices: list[tuple[float, float]] | None = Field(default=None, max_length=1000)
    operation: Literal["and", "or", "not"] | None = None
    operands: list[str] | None = Field(default=None, min_length=1, max_length=16)


class GateCopySpec(GateRevisionSpec):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[^/\x00-\x1f]+$")
    parent: str = "root"
    include_children: bool = True


class GateTemplateSpec(GateRevisionSpec):
    group_revision: int = Field(ge=0)
    source_sample_id: str
    gate_name: str = Field(min_length=1, max_length=80)
    group_name: str = Field(min_length=1, max_length=80)
    include_children: bool = True
    policy: Literal["preserve", "replace"] = "preserve"


class GateTemplateApplySpec(GateTemplateSpec):
    review_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class ComparisonSpec(StrictModel):
    sample_ids: list[str] = Field(min_length=1, max_length=24)
    sample_group: str | None = None
    x: AxisSpec
    y: AxisSpec | None = None
    compensation: Literal["raw", "fcs", "xml"] = "raw"
    population: str = "root"
    histogram_axis: Literal["x", "y"] = "y"
    histogram_bins: int = Field(default=100, ge=8, le=512)

    @model_validator(mode="after")
    def valid_histogram_axis(self):
        if self.y is None:
            self.histogram_axis = "x"
        return self


class QuadrantsSpec(StrictModel):
    sample_id: str
    prefix: str = Field(default="YSD", min_length=1, max_length=50)
    parent: str = "root"
    x: AxisSpec
    y: AxisSpec
    compensation: Literal["raw", "fcs", "xml"] = "raw"
    expression_threshold: float
    binding_threshold: float


class SampleGroupSpec(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    source_hashes: list[str] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def valid_group(self):
        self.name = self.name.strip()
        if not self.name or any(ord(c) < 32 or ord(c) == 127 for c in self.name):
            raise ValueError("Sample group names must contain visible text without control characters.")
        if len(set(self.source_hashes)) != len(self.source_hashes) or any(
                not re.fullmatch(r"[a-f0-9]{64}", h) for h in self.source_hashes):
            raise ValueError("Group members require unique FCS SHA-256 hashes.")
        return self


class SampleGroupsSpec(StrictModel):
    revision: int = Field(ge=0)
    groups: list[SampleGroupSpec] = Field(default_factory=list, max_length=32)

    @model_validator(mode="after")
    def unique_names(self):
        if len({g.name for g in self.groups}) != len(self.groups):
            raise ValueError("Sample group names must be unique.")
        return self


class GateOverrideSpec(StrictModel):
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    gate_name: str = Field(min_length=1, max_length=80)
    bounds: tuple[float | None, float | None, float | None, float | None] | None = None
    vertices: list[tuple[float, float]] | None = Field(default=None, max_length=1000)
    template_source_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @model_serializer(mode="wrap")
    def serialize_override(self, handler):
        data = handler(self)
        if self.template_source_sha256 is None:
            data.pop("template_source_sha256", None)
        return data

    def geometry(self):
        return {"bounds": self.bounds} if self.bounds is not None else {"vertices": self.vertices}


def validate_gate_overrides(gates, overrides):
    by_name = {g.name: g for g in gates}
    seen = set()
    for override in overrides:
        key = (override.source_sha256, override.gate_name)
        if key in seen:
            raise ValueError("Each source/gate pair can have only one override.")
        seen.add(key)
        gate = by_name.get(override.gate_name)
        if gate is None or gate.kind == "boolean":
            raise ValueError("Sample overrides require an existing geometric gate.")
        if (override.bounds is None) == (override.vertices is None):
            raise ValueError("A sample override requires exactly one geometry: bounds or vertices.")
        if (gate.kind == "polygon") != (override.vertices is not None):
            raise ValueError("Override geometry must match the shared gate kind.")
        GateSpec.model_validate(gate.model_dump() | override.geometry())


class ProjectSpec(StrictModel):
    format: Literal["aureka-flow-project"]
    schema_version: Literal[1, 2, 3, 4, 5, 6, 7, 8]
    gates: list[GateSpec] = Field(default_factory=list, max_length=100)
    created_at: str | None = None
    software: dict = Field(default_factory=dict)
    samples: list[dict] = Field(default_factory=list)
    notes: str = ""
    workspace: dict | None = None
    sample_groups: list[SampleGroupSpec] = Field(default_factory=list, max_length=32)
    gate_overrides: list[GateOverrideSpec] = Field(default_factory=list, max_length=2400)

    @model_validator(mode="after")
    def valid_workspace(self):
        validate_gate_overrides(self.gates, self.gate_overrides)
        if any(o.template_source_sha256 for o in self.gate_overrides) and self.schema_version < 8:
            raise ValueError("Template source provenance requires project schema 8.")
        if self.gate_overrides and self.schema_version < 7:
            raise ValueError("Sample gate overrides require project schema 7.")
        SampleGroupsSpec(revision=0, groups=self.sample_groups)
        if self.sample_groups and self.schema_version < 6:
            raise ValueError("Sample groups require project schema 6.")
        if any(g.kind == "ellipse" for g in self.gates) and self.schema_version < 5:
            raise ValueError("Ellipse populations require project schema 5.")
        if any(g.kind == "boolean" for g in self.gates) and self.schema_version < 4:
            raise ValueError("Boolean populations require project schema 4.")
        if self.workspace is not None:
            from .bd_workspace import DivaWorkspace
            w = self.workspace
            required = {"source", "worksheet", "mode", "compensation", "bindings"}
            if self.schema_version < 3 or not required.issubset(w):
                raise ValueError("A preserved XML workspace requires schema 3 or 4 and its source/settings/hash bindings.")
            if any(not isinstance(w[key], str) for key in ("worksheet", "mode", "compensation")):
                raise ValueError("XML workspace selection, mode and compensation must be strings.")
            DivaWorkspace.from_source(w["source"])
            if not isinstance(w["bindings"], dict) or len(w["bindings"]) > 2000 or any(
                not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key) or type(value) is not int
                for key, value in w["bindings"].items()
            ):
                raise ValueError("XML sample bindings require FCS SHA-256 hashes and integer sample indices.")
        return self


@dataclass
class SampleRecord:
    sample: fk.Sample
    filename: str
    digest: str
    size: int
    origin: str
    uid: str = field(default_factory=lambda: uuid.uuid4().hex)
    compensation_error: str | None = None
    source_containers: list[dict] = field(default_factory=list)
    xml_compensation: fk.Matrix | None = None

    def info(self):
        s = self.sample
        return {
            "id": self.uid, "filename": self.filename, "sha256": self.digest,
            "events": s.event_count, "size_bytes": self.size, "origin": self.origin,
            "fcs_version": s.version,
            "compensation_available": s.compensation is not None,
            "compensation_error": self.compensation_error,
            "source_containers": list(self.source_containers),
            "xml_compensation_available": self.xml_compensation is not None,
            "import_review": import_review(s, self.compensation_error),
            "channels": [
                {"id": n, "label": f"{n} · {p}" if p else n,
                 "stain": p, "parameter_number": i + 1, "fluorescence": i in s.fluoro_indices}
                for i, (n, p) in enumerate(zip(s.pnn_labels, s.pns_labels))
            ],
        }


def finite_number(value):
    return float(value) if np.isfinite(value) else None


def _finite_axis_mean(values):
    """Mean of finite binary64 coordinates, retaining cancellation residuals."""
    if not len(values):
        return None
    try:
        return finite_number(math.fsum(values) / len(values))
    except OverflowError:
        # A finite mean can have an overflowing sum (even an intermediate sum).
        # Every finite binary64 value is an integer multiple of 2**-1074.
        # Accumulate only one integer; do not allocate a Fraction per event or
        # rescale away a tiny residual before large opposite values cancel.
        total = 0
        for value in values:
            numerator, denominator = float(value).as_integer_ratio()
            total += numerator << (1074 - (denominator.bit_length() - 1))
        return float(Fraction(total, len(values) << 1074))


class AnalysisEngine:
    GATE_HISTORY_STEPS = 20
    GATE_HISTORY_BYTES = 2 * 1024**2

    def __init__(self):
        self.samples: dict[str, SampleRecord] = {}
        self.gates: list[GateSpec] = []
        self.revision = 0
        self.lock = threading.RLock()
        self._results = OrderedDict()
        self.workspace = None
        self.sample_groups: list[SampleGroupSpec] = []
        self.group_revision = 0
        self.gate_overrides: list[GateOverrideSpec] = []
        # Definitions only: never retain event arrays, result masks or source XML in history.
        self._gate_undo: list[bytes] = []
        self._gate_redo: list[bytes] = []

    def load(self, data: bytes, filename: str, origin="uploaded FCS"):
        if len(data) > MAX_FILE_BYTES:
            raise ValueError(f"Each FCS file must be {MAX_FILE_BYTES // 1024**2} MB or smaller.")
        digest = hashlib.sha256(data).hexdigest()
        for rec in self.samples.values():
            if rec.digest == digest:
                return rec.info()
        if len(self.samples) >= 24 or sum(r.size for r in self.samples.values()) + len(data) > MAX_TOTAL_BYTES:
            raise ValueError(f"Workspace limit: 24 samples / {MAX_TOTAL_BYTES // 1024**2} MB of FCS files. Remove samples before adding more.")
        filename = Path(filename.replace("\\", "/")).name
        s = load_fcs_sample(data, sample_id=digest, subsample=1000)
        if not s.event_count:
            raise ValueError("The FCS file contains no events.")
        if len(set(s.pnn_labels)) != len(s.pnn_labels):
            raise ValueError("Duplicate detector names are ambiguous. Rename channels before import.")
        rec = SampleRecord(s, filename, digest, len(data), origin)
        rec.compensation_error = prepare_embedded_compensation(s)
        if self.workspace and digest in self.workspace["bindings"] and self.workspace["mode"] == "reconstructed":
            from .bd_workspace import DivaWorkspace
            if self.workspace["compensation"] == "xml":
                rec.xml_compensation = DivaWorkspace.from_source(self.workspace["source"]).matrix(self.workspace["bindings"][digest])
                if not set(rec.xml_compensation.detectors).issubset(s.pnn_labels):
                    raise ValueError("Restored XML compensation detectors do not match this FCS file.")
        self.samples[rec.uid] = rec
        return rec.info()

    def record(self, uid):
        if uid not in self.samples:
            raise ValueError("Sample is no longer loaded. Upload it again.")
        return self.samples[uid]

    def remove_sample(self, uid):
        self.record(uid)
        del self.samples[uid]
        self._results.clear()

    def set_sample_groups(self, spec):
        if spec.revision != self.group_revision:
            raise ValueError("Sample groups changed. Refresh and review before saving again.")
        groups = [g.model_copy(deep=True) for g in spec.groups]
        if groups != self.sample_groups:
            self.sample_groups = groups
            self.group_revision += 1

    def validate_comparison_group(self, spec):
        if spec.sample_group is None:
            return
        group = next((g for g in self.sample_groups if g.name == spec.sample_group), None)
        hashes = [self.record(uid).digest for uid in spec.sample_ids]
        if (group is None or not group.source_hashes or len(set(hashes)) != len(hashes)
                or set(hashes) != set(group.source_hashes)):
            raise ValueError("Selected samples do not match the saved group. Load missing sources and apply the group again.")

    def events(self, rec, compensation):
        if compensation == "xml":
            if rec.xml_compensation is None:
                raise ValueError("No reviewed XML compensation is bound to this FCS hash. Import its XML and matching FCS first.")
            return rec.xml_compensation.apply(rec.sample)  # always source values, never FCS-compensated values
        if compensation == "fcs" and rec.sample.compensation is None:
            detail = f" {rec.compensation_error}" if rec.compensation_error else ""
            raise ValueError("No usable embedded spillover matrix in this sample." + detail +
                             " Use source values without additional compensation, or re-export a compatible matrix.")
        return rec.sample.get_events(source="comp" if compensation == "fcs" else "raw")

    def axis(self, rec, axis, compensation):
        if axis.channel not in rec.sample.pnn_labels:
            raise ValueError(f"Channel '{axis.channel}' is missing from {rec.filename}.")
        values = self.events(rec, compensation)[:, rec.sample.get_channel_index(axis.channel)]
        transform = axis.transform.build()
        return transform.apply(values.copy()) if transform else values

    def effective_gates(self, rec=None, gates=None, overrides=None):
        gates = self.gates if gates is None else gates
        overrides = self.gate_overrides if overrides is None else overrides
        geometry = {o.gate_name: o.geometry() for o in overrides if rec is not None and o.source_sha256 == rec.digest}
        return [g.model_copy(update=copy.deepcopy(geometry.get(g.name, {})), deep=True) for g in gates]

    def population_override_names(self, rec, population):
        by_name = {g.name: g for g in self.gates}
        required, pending = set(), [population]
        while pending:
            name = pending.pop()
            if name == "root" or name in required or name not in by_name:
                continue
            required.add(name)
            gate = by_name[name]
            pending.extend([gate.parent, *(gate.operands or [])])
        return [o.gate_name for o in self.gate_overrides if o.source_sha256 == rec.digest and o.gate_name in required]

    def population_template_sources(self, rec, population):
        names = set(self.population_override_names(rec, population))
        return {o.gate_name: o.template_source_sha256 for o in self.gate_overrides
                if o.source_sha256 == rec.digest and o.gate_name in names and o.template_source_sha256}

    def strategy(self, gates=None, rec=None, overrides=None):
        gates = self.effective_gates(rec, gates, overrides)
        strategy = fk.GatingStrategy()
        fcs_ref = "FCS"
        if rec is not None and rec.sample.compensation is not None and any(g.compensation == "fcs" for g in gates):
            # FlowKit's special FCS reference reparses against every inferred
            # fluorescent parameter. Reuse our reviewed detector subset instead,
            # and serialize that exact matrix for standalone GatingML replay.
            fcs_ref = "Aureka_FCS"
            strategy.add_comp_matrix(fcs_ref, rec.sample.compensation)
        if rec is not None and rec.xml_compensation is not None:
            strategy.add_comp_matrix("XML", rec.xml_compensation)
        paths = {"root": ("root",)}
        by_name = {}
        for i, spec in enumerate(gates):
            if spec.name in paths:
                raise ValueError(f"Duplicate population name: {spec.name}.")
            if spec.parent not in paths:
                raise ValueError(f"Parent '{spec.parent}' must appear before its children.")
            if spec.kind == "boolean":
                if any(ref not in by_name for ref in spec.operands):
                    raise ValueError("Boolean operands must be saved populations appearing earlier; forward, missing and cyclic references are not allowed.")
                if any(by_name[ref].parent != spec.parent for ref in spec.operands):
                    raise ValueError("Boolean operands must share the Boolean population's parent.")
                gate = fk.gates.BooleanGate(spec.name, spec.operation, [
                    {"ref": ref, "path": paths[ref][:-1], "complement": False} for ref in spec.operands])
                strategy.add_gate(gate, paths[spec.parent])
                paths[spec.name] = paths[spec.parent] + (spec.name,)
                by_name[spec.name] = spec
                continue
            dims = []
            for j, axis in enumerate((spec.x, spec.y)):
                if axis is None:
                    continue
                transform_id = None
                transform = axis.transform.build()
                if transform:
                    transform_id = f"transform_{i}_{j}"
                    strategy.add_transform(transform_id, transform)
                limits = (None, None)
                if spec.kind in {"rectangle", "range"}:
                    limits = spec.bounds[:2] if j == 0 else spec.bounds[2:]
                    if limits == (None, None):
                        continue  # an unbounded axis is omitted from this range gate
                dims.append(fk.Dimension(
                    axis.channel, compensation_ref={"fcs": fcs_ref, "xml": "XML", "raw": "uncompensated"}[spec.compensation],
                    transformation_ref=transform_id, range_min=limits[0], range_max=limits[1],
                ))
            if spec.kind == "ellipse":
                lo, hi, bottom, top = spec.bounds
                center = [lo/2+hi/2, bottom/2+top/2]
                covariance = np.diag([(hi/2-lo/2)**2, (top/2-bottom/2)**2]).tolist()
                gate = fk.gates.EllipsoidGate(spec.name, dims, center, covariance, 1.)
            else:
                gate = (fk.gates.RectangleGate(spec.name, dims) if spec.kind in {"rectangle", "range"}
                        else fk.gates.PolygonGate(spec.name, dims, spec.vertices))
            strategy.add_gate(gate, paths[spec.parent])
            paths[spec.name] = paths[spec.parent] + (spec.name,)
            by_name[spec.name] = spec
        return strategy

    def validate_sample(self, rec, gates=None):
        if self.workspace and self.workspace["mode"] == "reconstructed" and rec.digest not in self.workspace["bindings"]:
            raise ValueError("This FCS hash is not bound to the imported XML. Review a fresh XML import before applying its gates.")
        for spec in self.gates if gates is None else gates:
            if spec.kind == "boolean":
                continue  # referenced gates retain their own transforms/compensation
            for axis in (spec.x, spec.y):
                if axis is None:
                    continue
                if axis.channel not in rec.sample.pnn_labels:
                    raise ValueError(f"Gate '{spec.name}' needs missing channel '{axis.channel}'.")
            self.events(rec, spec.compensation)

    def results(self, rec):
        key = (rec.uid, self.revision)
        if key not in self._results:
            self.validate_sample(rec)
            self._results[key] = self.strategy(rec=rec).gate_sample(rec.sample) if self.gates else None
            while len(self._results) > 8:
                self._results.popitem(last=False)
        self._results.move_to_end(key)
        return self._results[key]

    def mask(self, rec, population):
        if population == "root":
            return np.ones(rec.sample.event_count, dtype=bool)
        if population not in {g.name for g in self.gates}:
            raise ValueError(f"Population '{population}' does not exist.")
        return self.results(rec).get_gate_membership(population)

    @staticmethod
    def _gate_snapshot(gates, overrides=()):
        return json.dumps({"gates": [g.model_dump() for g in gates],
                           "overrides": [o.model_dump() for o in overrides]}, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")

    def gate_history(self):
        return {"revision": self.revision, "undo": len(self._gate_undo), "redo": len(self._gate_redo),
                "max_steps": self.GATE_HISTORY_STEPS, "max_bytes": self.GATE_HISTORY_BYTES}

    def _trim_gate_history(self):
        while (len(self._gate_undo) + len(self._gate_redo) > self.GATE_HISTORY_STEPS or
               sum(map(len, self._gate_undo)) + sum(map(len, self._gate_redo)) > self.GATE_HISTORY_BYTES):
            # Discard the most distant undo first, then the most distant redo.
            (self._gate_undo if self._gate_undo else self._gate_redo).pop(0)

    def _check_gate_revision(self, revision):
        if revision != self.revision:
            raise ValueError("The gate strategy changed in another request. Refresh before editing or undoing.")

    def set_gates(self, gates, *, remember=False, overrides=None):
        self.strategy(gates)  # validate structure before mutation
        if overrides is None:
            names = {g.name for g in gates}
            overrides = [o for o in self.gate_overrides if o.gate_name in names] if remember else []
        if len(overrides) > 2400:
            raise ValueError("Workspace limit: 2400 sample gate overrides.")
        validate_gate_overrides(gates, overrides)
        if remember:
            if gates == self.gates and overrides == self.gate_overrides:
                return
            self._gate_undo.append(self._gate_snapshot(self.gates, self.gate_overrides))
            self._gate_redo.clear()
            self._trim_gate_history()
        else:
            # Source/compensation replacements and project/session resets are history barriers.
            self._gate_undo.clear()
            self._gate_redo.clear()
        self.gates = copy.deepcopy(gates)
        self.gate_overrides = copy.deepcopy(overrides)
        self.revision += 1
        self._results.clear()

    def edit_gate(self, name, edit, uid):
        self._check_gate_revision(edit.revision)
        original = next((g for g in self.gates if g.name == name), None)
        if original is None:
            raise ValueError("Population does not exist.")
        rec = self.record(uid)
        if edit.scope == "sample":
            if original.kind == "boolean" or edit.name.strip() != name or edit.operation is not None or edit.operands is not None:
                raise ValueError("A sample edit changes geometry only; names and Boolean definitions remain shared.")
            override = GateOverrideSpec(source_sha256=rec.digest, gate_name=name,
                                        bounds=edit.bounds, vertices=edit.vertices)
            key = (rec.digest, name)
            proposed = [override if (o.source_sha256, o.gate_name) == key else o for o in self.gate_overrides]
            if not any((o.source_sha256, o.gate_name) == key for o in self.gate_overrides):
                proposed.append(override)
            validate_gate_overrides(self.gates, proposed)
            self.validate_sample(rec)
            result = self.strategy(rec=rec, overrides=proposed).gate_sample(rec.sample)
            self.set_gates(self.gates, remember=True, overrides=proposed)
            return {"name": name, "count": int(result.get_gate_count(name)), "scope": "sample"}
        if original.kind == "polygon" and edit.bounds is not None:
            raise ValueError("A polygon edit requires vertices, not bounds.")
        if original.kind != "polygon" and edit.vertices is not None:
            raise ValueError("A rectangle or range edit requires bounds, not vertices.")
        replacement = GateSpec.model_validate(original.model_dump() | edit.model_dump(exclude={"revision", "scope"}, exclude_unset=True))
        proposed = []
        for gate in self.gates:
            changed = replacement if gate.name == name else gate
            updates = {}
            if changed.parent == name:
                updates["parent"] = replacement.name
            if changed.kind == "boolean":
                updates["operands"] = [replacement.name if ref == name else ref for ref in changed.operands]
            proposed.append(changed.model_copy(update=updates))
        overrides = [o.model_copy(update={"gate_name": replacement.name if o.gate_name == name else o.gate_name})
                     for o in self.gate_overrides]
        validate_gate_overrides(proposed, overrides)
        strategy = self.strategy(proposed, rec, overrides)
        self.validate_sample(rec, proposed)
        result = strategy.gate_sample(rec.sample)  # entire tree validated before committing any edit
        count = int(result.get_gate_count(replacement.name))
        self.set_gates(proposed, remember=True, overrides=overrides)
        return {"name": replacement.name, "count": count, "scope": "shared"}

    def reset_gate_override(self, name, uid, revision):
        self._check_gate_revision(revision)
        rec = self.record(uid)
        if name not in {g.name for g in self.gates}:
            raise ValueError("Population does not exist.")
        overrides = [o for o in self.gate_overrides if (o.source_sha256, o.gate_name) != (rec.digest, name)]
        self.validate_sample(rec)
        result = self.strategy(rec=rec, overrides=overrides).gate_sample(rec.sample)
        self.set_gates(self.gates, remember=True, overrides=overrides)
        return {"name": name, "count": int(result.get_gate_count(name)), "scope": "shared"}

    def _plan_gate_template(self, spec):
        self._check_gate_revision(spec.revision)
        if spec.group_revision != self.group_revision:
            raise ValueError("Sample groups changed. Refresh and review the template again.")
        source = self.record(spec.source_sample_id)
        self.validate_sample(source)
        root = next((g for g in self.gates if g.name == spec.gate_name), None)
        if root is None or root.kind == "boolean":
            raise ValueError("Choose a saved geometric gate as the template root.")
        group = next((g for g in self.sample_groups if g.name == spec.group_name), None)
        if group is None or not group.source_hashes:
            raise ValueError("Choose a nonempty saved sample group.")
        loaded = {r.digest: r for r in self.samples.values()}
        if any(h not in loaded for h in group.source_hashes):
            raise ValueError("Upload every exact FCS source in the group before applying a template.")
        targets = [loaded[h] for h in group.source_hashes if h != source.digest]
        if not targets:
            raise ValueError("Choose a group containing another loaded source.")
        selected = {root.name}
        if spec.include_children:
            for gate in self.gates:
                if gate.parent in selected:
                    selected.add(gate.name)
        definitions = [g for g in self.effective_gates(source) if g.name in selected and g.kind != "boolean"]
        proposed = {(o.source_sha256, o.gate_name): o.model_copy(deep=True) for o in self.gate_overrides}
        actions = {}
        for target in targets:
            actions[target.digest] = {"written": [], "preserved": [], "unchanged": []}
            for gate in definitions:
                key = (target.digest, gate.name)
                existing = proposed.get(key)
                if existing is not None and spec.policy == "preserve":
                    actions[target.digest]["preserved"].append(gate.name)
                    continue
                geometry = {"vertices": gate.vertices} if gate.kind == "polygon" else {"bounds": gate.bounds}
                override = GateOverrideSpec(source_sha256=target.digest, gate_name=gate.name,
                                            template_source_sha256=source.digest, **geometry)
                action = "unchanged" if existing == override else "written"
                actions[target.digest][action].append(gate.name)
                proposed[key] = override
        overrides = list(proposed.values())
        if len(overrides) > 2400:
            raise ValueError("Template would exceed the limit of 2400 sample gate overrides.")
        validate_gate_overrides(self.gates, overrides)
        rows = []
        for rec in targets:
            self.validate_sample(rec)
            before = self.results(rec)
            after = self.strategy(rec=rec, overrides=overrides).gate_sample(rec.sample)
            rows.append({"sample_id": rec.uid, "filename": rec.filename, "sha256": rec.digest,
                         **actions[rec.digest],
                         "before_count": int(before.get_gate_count(root.name)),
                         "after_count": int(after.get_gate_count(root.name)),
                         "populations": [{"name": g.name, "before_count": int(before.get_gate_count(g.name)),
                                          "after_count": int(after.get_gate_count(g.name))}
                                         for g in self.gates if g.name in selected]})
        plan = {"source": {"filename": source.filename, "sha256": source.digest},
                "group_name": group.name, "gate_name": root.name, "policy": spec.policy,
                "include_children": spec.include_children, "definitions": [g.model_dump() for g in definitions],
                "source_in_group_kept": source.digest in group.source_hashes, "targets": rows}
        binding = {"request": spec.model_dump(exclude={"review_sha256"}), "plan": plan,
                   "overrides": [o.model_dump() for o in overrides]}
        plan["review_sha256"] = hashlib.sha256(json.dumps(binding, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        return plan, overrides

    def preview_gate_template(self, spec):
        plan, _ = self._plan_gate_template(spec)
        return plan

    def apply_gate_template(self, spec):
        plan, overrides = self._plan_gate_template(spec)
        if plan["review_sha256"] != spec.review_sha256:
            raise ValueError("The reviewed template changed. Review the current targets and settings again.")
        self.set_gates(self.gates, overrides=overrides, remember=True)
        return {**plan, "applied": True, "gate_history": self.gate_history()}

    def navigate_gate_history(self, direction, revision):
        self._check_gate_revision(revision)
        if direction not in {"undo", "redo"}:
            raise ValueError("Choose undo or redo.")
        source, destination = ((self._gate_undo, self._gate_redo) if direction == "undo" else
                               (self._gate_redo, self._gate_undo))
        if not source:
            raise ValueError(f"No gate change to {direction}.")
        saved = json.loads(source[-1])
        gates = [GateSpec.model_validate(g) for g in saved["gates"]]
        overrides = [GateOverrideSpec.model_validate(o) for o in saved["overrides"]]
        self.strategy(gates)
        validate_gate_overrides(gates, overrides)
        destination.append(self._gate_snapshot(self.gates, self.gate_overrides))
        source.pop()
        self._trim_gate_history()
        self.gates = gates
        self.gate_overrides = overrides
        self.revision += 1
        self._results.clear()  # every sample and descendant must be recalculated on next read
        return self.gate_history()

    def add_gate(self, spec, uid):
        if len(self.gates) >= 100:
            raise ValueError("Workspace limit: 100 gates.")
        rec = self.record(uid)
        proposed = self.gates + [spec]
        strategy = self.strategy(proposed, rec)
        self.validate_sample(rec, proposed)
        result = strategy.gate_sample(rec.sample)
        count = int(result.get_gate_count(spec.name))
        self.set_gates(proposed, remember=True)
        return {"name": spec.name, "count": count}

    def delete_gate(self, name, revision=None):
        if revision is not None:
            self._check_gate_revision(revision)
        if name not in {g.name for g in self.gates}:
            raise ValueError("Population does not exist.")
        deleted = {name}
        for spec in self.gates:
            if spec.parent in deleted or any(ref in deleted for ref in spec.operands or []):
                deleted.add(spec.name)
        self.set_gates([g for g in self.gates if g.name not in deleted], remember=True)
        return sorted(deleted)

    def copy_gate(self, name, spec, uid):
        self._check_gate_revision(spec.revision)
        source = next((g for g in self.gates if g.name == name), None)
        if source is None:
            raise ValueError("Population does not exist.")
        selected = {name}
        if spec.include_children:
            for gate in self.gates:
                if gate.parent in selected:
                    selected.add(gate.name)
        if len(self.gates) + len(selected) > 100:
            raise ValueError("Copy would exceed the workspace limit of 100 gates.")
        used = {g.name for g in self.gates}
        root_name = spec.name.strip()
        if root_name in used:
            raise ValueError("Choose a new name for the copied population.")
        names = {name: root_name}
        used.add(root_name)
        for gate in self.gates:
            if gate.name not in selected or gate.name == name:
                continue
            n = 1
            while True:
                suffix = " copy" if n == 1 else f" copy {n}"
                candidate = gate.name[:80-len(suffix)] + suffix
                if candidate not in used:
                    break
                n += 1
            names[gate.name] = candidate
            used.add(candidate)
        copies = []
        for gate in self.gates:
            if gate.name not in selected:
                continue
            data = gate.model_dump() | {"name": names[gate.name],
                "parent": spec.parent if gate.name == name else names[gate.parent]}
            if gate.operands:
                data["operands"] = [names.get(ref, ref) for ref in gate.operands]
            copies.append(GateSpec.model_validate(data))
        proposed = self.gates + copies
        overrides = self.gate_overrides + [o.model_copy(update={"gate_name": names[o.gate_name]}, deep=True)
                                          for o in self.gate_overrides if o.gate_name in names]
        rec = self.record(uid)
        validate_gate_overrides(proposed, overrides)
        strategy = self.strategy(proposed, rec, overrides)
        self.validate_sample(rec, proposed)
        results = strategy.gate_sample(rec.sample)
        self.set_gates(proposed, remember=True, overrides=overrides)
        return {"name": root_name, "copied": [g.name for g in copies], "name_mapping": names,
                "count": int(results.get_gate_count(root_name))}

    def add_quadrants(self, spec):
        rec = self.record(spec.sample_id)
        e, b = spec.expression_threshold, spec.binding_threshold
        definitions = [
            ("E− B−", [None, e, None, b]), ("E+ B−", [e, None, None, b]),
            ("E− B+", [None, e, b, None]), ("E+ B+", [e, None, b, None]),
        ]
        added = [GateSpec(name=f"{spec.prefix} {name}", parent=spec.parent, kind="rectangle",
                          x=spec.x, y=spec.y, compensation=spec.compensation, bounds=bounds)
                 for name, bounds in definitions]
        added.append(GateSpec(name=f"{spec.prefix} Expression+", parent=spec.parent, kind="rectangle",
                              x=spec.x, y=spec.y, compensation=spec.compensation, bounds=[e, None, None, None]))
        proposed = self.gates + added
        if len(proposed) > 100:
            raise ValueError("Workspace limit: 100 gates.")
        strategy = self.strategy(proposed, rec)
        self.validate_sample(rec, proposed)
        result = strategy.gate_sample(rec.sample)
        self.set_gates(proposed, remember=True)
        return {"populations": [{"name": g.name, "count": int(result.get_gate_count(g.name))} for g in added]}

    def populations(self, rec):
        result = self.results(rec)
        rows = [{"name": "root", "label": "All events", "parent": None, "count": rec.sample.event_count,
                 "percent_total": 100.0, "percent_parent": 100.0, "depth": 0}]
        depths = {"root": 0}
        for g in self.gates:
            depths[g.name] = depths[g.parent] + 1
            rows.append({
                "name": g.name, "label": g.name, "parent": g.parent,
                "count": int(result.get_gate_count(g.name)),
                "percent_total": float(result.get_gate_absolute_percent(g.name)),
                "percent_parent": float(result.get_gate_relative_percent(g.name)), "depth": depths[g.name],
                "sample_override": any(o.source_sha256 == rec.digest and o.gate_name == g.name for o in self.gate_overrides),
            })
        return rows

    def plot_record(self, records, spec):
        """A calculation-time snapshot for figure provenance, without FCS events/XML bytes."""
        return {"schema": "aureka-flow-plot-analysis/v1", "gate_revision": self.revision,
                "analysis": spec.model_dump(),
                "sources": [{"source": rec.info(),
                             "effective_gates": [g.model_dump() for g in self.effective_gates(rec)],
                             "gate_template_sources": self.population_template_sources(rec, spec.population)}
                            for rec in records],
                "workspace_sha256": self.workspace["source"]["sha256"] if self.workspace else None,
                "event_identity": "zero_based_original_FCS_DATA_order",
                "notes": "Figure record only. Keep the project, original FCS and any referenced XML for analytical replay. "
                         "Source compensation history remains unverified; no additional compensation is applied for export."}

    def view(self, spec):
        rec = self.record(spec.sample_id)
        # Even at root, incompatible strategies are surfaced to the operator.
        populations = self.populations(rec)
        mask = self.mask(rec, spec.population)
        context_mask = None
        if spec.context_population is not None:
            ancestors, parent = set(), spec.population
            by_name = {g.name: g for g in self.gates}
            while parent != "root":
                parent = by_name[parent].parent
                ancestors.add(parent)
            if spec.context_population not in ancestors:
                raise ValueError("Backgating context must be a strict ancestor of the selected population.")
            context_mask = self.mask(rec, spec.context_population)
        x = self.axis(rec, spec.x, spec.compensation)
        if spec.plot_type == "histogram":
            finite = np.isfinite(x)
            values = x[mask & finite]
            context_values = x[context_mask & finite] if context_mask is not None else values
            if len(context_values):
                lo, hi = float(context_values.min()), float(context_values.max())
                if lo == hi:
                    lo, hi = lo - .5, hi + .5
            else:
                lo, hi = 0., 1.
            edges = np.linspace(lo, hi, spec.histogram_bins + 1)
            counts, _ = np.histogram(values, bins=edges)
            denominator = len(context_values)
            view = {
                "sample": rec.info(), "populations": populations, "population": spec.population,
                "plot_type": "histogram", "total_count": rec.sample.event_count,
                "population_count": int(mask.sum()), "display_count": len(values),
                "nonfinite_count": int((mask & ~finite).sum()),
                "median_x": finite_number(np.median(values)) if len(values) else None, "median_y": None,
                "histogram": {"edges": edges.tolist(), "centers": ((edges[:-1]+edges[1:])/2).tolist(),
                              "widths": np.diff(edges).tolist(), "counts": counts.tolist(),
                              "percent": (counts*100/denominator).tolist() if denominator else [0.]*spec.histogram_bins,
                              "finite_count": len(values), "normalization_count": denominator},
            }
            if context_mask is not None:
                context_counts, _ = np.histogram(context_values, bins=edges)
                view["context"] = {"population": spec.context_population, "population_count": int(context_mask.sum()),
                    "display_count": len(context_values), "nonfinite_count": int((context_mask & ~finite).sum()),
                    "histogram": {"counts": context_counts.tolist(), "percent": (context_counts*100/denominator).tolist()
                                  if denominator else [0.]*spec.histogram_bins}}
            view["plot_record"] = self.plot_record([rec], spec)
            return view
        y = self.axis(rec, spec.y, spec.compensation)
        finite = np.isfinite(x) & np.isfinite(y)
        indices = np.flatnonzero(mask & finite)
        if len(indices) > spec.max_points:
            indices = np.sort(np.random.default_rng(17).choice(indices, spec.max_points, replace=False))
        selected_x, selected_y = x[mask & np.isfinite(x)], y[mask & np.isfinite(y)]
        view = {
            "sample": rec.info(), "populations": populations, "population": spec.population,
            "total_count": rec.sample.event_count, "population_count": int(mask.sum()),
            "display_count": len(indices), "nonfinite_count": int((mask & ~finite).sum()),
            "x": x[indices].tolist(), "y": y[indices].tolist(), "event_indices": indices.tolist(),
            "median_x": finite_number(np.median(selected_x)) if len(selected_x) else None,
            "median_y": finite_number(np.median(selected_y)) if len(selected_y) else None,
        }
        if context_mask is not None:
            context_indices = np.flatnonzero(context_mask & finite)
            if len(context_indices) > spec.max_points:
                context_indices = np.sort(np.random.default_rng(19).choice(context_indices, spec.max_points, replace=False))
            view["context"] = {"population": spec.context_population, "population_count": int(context_mask.sum()),
                "display_count": len(context_indices), "nonfinite_count": int((context_mask & ~finite).sum()),
                "x": x[context_indices].tolist(), "y": y[context_indices].tolist(), "event_indices": context_indices.tolist()}
        view["plot_record"] = self.plot_record([rec], spec)
        return view

    def compare(self, spec):
        self.validate_comparison_group(spec)
        rows, distributions, all_x = [], [], []
        for uid in spec.sample_ids:
            rec = self.record(uid)
            row = {"sample": rec.filename, "sample_id": uid, "sha256": rec.digest,
                   "origin": rec.origin, "population": spec.population,
                   "sample_gate_overrides": json.dumps(self.population_override_names(rec, spec.population)),
                   "gate_template_sources": json.dumps(self.population_template_sources(rec, spec.population)),
                   "compensation": spec.compensation, "x_channel": spec.x.channel,
                   "x_transform": json.dumps(spec.x.transform.model_dump(), sort_keys=True),
                   "y_channel": spec.y.channel if spec.y else None,
                   "y_transform": json.dumps(spec.y.transform.model_dump(), sort_keys=True) if spec.y else None}
            try:
                mask = self.mask(rec, spec.population)
                # A root comparison still validates every applied gate for transparency.
                self.results(rec)
                x = self.axis(rec, spec.x, spec.compensation)[mask]
                y = self.axis(rec, spec.y, spec.compensation)[mask] if spec.y else np.array([])
                xf, yf = x[np.isfinite(x)], y[np.isfinite(y)]
                count = int(mask.sum())
                gate = next((g for g in self.gates if g.name == spec.population), None)
                parent_count = int(self.mask(rec, gate.parent).sum()) if gate else rec.sample.event_count
                row.update(count=count, total_events=rec.sample.event_count,
                           percent_total=100 * count / rec.sample.event_count,
                           percent_parent=100 * count / parent_count if parent_count else 0.0,
                           median_x=finite_number(np.median(xf)) if len(xf) else None,
                           median_y=finite_number(np.median(yf)) if len(yf) else None,
                           nonfinite_x=int((~np.isfinite(x)).sum()), nonfinite_y=int((~np.isfinite(y)).sum()), error="")
                histogram_values = xf if spec.histogram_axis == "x" else yf
                distributions.append((uid, rec.filename, histogram_values))
                if len(histogram_values):
                    all_x.append((float(histogram_values.min()), float(histogram_values.max())))
            except (ValueError, KeyError) as exc:
                row["error"] = str(exc)
            rows.append(row)
        histogram = []
        if all_x:
            lo, hi = min(x[0] for x in all_x), max(x[1] for x in all_x)
            if lo == hi:
                lo, hi = lo - .5, hi + .5
            edges = np.linspace(lo, hi, spec.histogram_bins + 1)
            centers = ((edges[:-1] + edges[1:]) / 2).tolist()
            for uid, label, values in distributions:
                counts, _ = np.histogram(values, bins=edges)
                histogram.append({"sample_id": uid, "sample": label, "x": centers, "edges": edges.tolist(),
                                  "counts": counts.tolist(), "finite_count": len(values),
                                  "percent": (counts * 100 / len(values)).tolist() if len(values) else [0.] * spec.histogram_bins,
                                  "modal": (counts * 100 / counts.max()).tolist() if counts.max() else [0.] * spec.histogram_bins})
        return {"rows": rows, "histograms": histogram,
                "plot_record": self.plot_record([self.record(r["sample_id"]) for r in rows if not r.get("error")], spec)}

    def population_table(self, spec):
        """All samples × all populations, retaining paths, denominators and source provenance."""
        self.validate_comparison_group(spec)
        rows = []
        for uid in spec.sample_ids:
            rec = self.record(uid)
            base = {"sample": rec.filename, "sample_id": uid, "sha256": rec.digest, "origin": rec.origin,
                    "compensation": spec.compensation, "x_channel": spec.x.channel,
                    "x_transform": json.dumps(spec.x.transform.model_dump(), sort_keys=True),
                    "y_channel": spec.y.channel if spec.y else None,
                    "y_transform": json.dumps(spec.y.transform.model_dump(), sort_keys=True) if spec.y else None}
            try:
                populations = self.populations(rec)
                x = self.axis(rec, spec.x, spec.compensation)
                y = self.axis(rec, spec.y, spec.compensation) if spec.y else None
                paths = {"root": "All events"}
                for population in populations:
                    name, parent = population["name"], population["parent"]
                    if parent:
                        paths[name] = paths[parent] + " / " + name
                    mask = self.mask(rec, name)
                    xf = x[mask & np.isfinite(x)]
                    yf = y[mask & np.isfinite(y)] if y is not None else np.array([])
                    rows.append({**base, "population": name, "parent": parent, "path": paths[name],
                        "sample_gate_overrides": json.dumps(self.population_override_names(rec, name)),
                        "gate_template_sources": json.dumps(self.population_template_sources(rec, name)),
                        "count": population["count"], "total_events": rec.sample.event_count,
                        "percent_total": population["percent_total"], "percent_parent": population["percent_parent"],
                        "median_x": finite_number(np.median(xf)) if len(xf) else None,
                        "median_y": finite_number(np.median(yf)) if len(yf) else None,
                        "nonfinite_x": int(mask.sum())-len(xf),
                        "nonfinite_y": int(mask.sum())-len(yf) if y is not None else 0, "error": "",
                        "mean_x": _finite_axis_mean(xf), "mean_y": _finite_axis_mean(yf),
                        "finite_x": len(xf), "finite_y": len(yf),
                        "intensity_statistics_space": "selected_axis_coordinates"})
            except (ValueError, KeyError) as exc:
                rows.append({**base, "population": None, "parent": None, "path": "", "error": str(exc)})
        return {"rows": rows}

    def project(self):
        return {
            "format": "aureka-flow-project", "schema_version": 8 if any(o.template_source_sha256 for o in self.gate_overrides) else 7 if self.gate_overrides else 6 if self.sample_groups else 5 if any(g.kind == "ellipse" for g in self.gates) else 4 if any(g.kind == "boolean" for g in self.gates) else 3 if self.workspace else 2 if any(g.kind == "range" for g in self.gates) else 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "software": {"aureka_flow": __version__, "flowkit": fk.__version__, "python": platform.python_version()},
            "samples": [{**rec.info(), "fcs_metadata": rec.sample.get_metadata()} for rec in self.samples.values()],
            "gates": [g.model_dump() for g in self.gates],
            **({"gate_overrides": [o.model_dump() for o in self.gate_overrides]} if self.gate_overrides else {}),
            **({"sample_groups": [g.model_dump() for g in self.sample_groups]} if self.sample_groups else {}),
            **({"workspace": copy.deepcopy(self.workspace)} if self.workspace else {}),
            "notes": "FCS event data are not embedded. Re-upload matching source files; SHA-256 identifies each source. "
                     "Gate coordinates retain their individual transforms and compensation modes. "
                     "Root means all parsed events; no automatic QC, singlet, or viability gates are applied. "
                     "FlowKit raw events include standard FCS gain/log/time preprocessing. "
                     "Fluorescence is assay-specific; no affinity or functional potency is inferred.",
        }

    def import_workspace(self, doc, worksheet, mode, compensation, acknowledged=False):
        from .bd_workspace import prepare_import
        if mode == "reconstructed" and not self.samples:
            raise ValueError("Load matching FCS files before reconstructing XML gates.")
        workspace, gates, matrices = prepare_import(self, doc, worksheet, mode, compensation, acknowledged)
        self.workspace = workspace
        for uid, rec in self.samples.items():
            rec.xml_compensation = matrices.get(uid)
        self.set_gates(gates)

    def restore_project(self, project):
        if project.workspace:
            from .bd_workspace import DivaWorkspace, prepare_import
            saved = project.workspace
            doc = DivaWorkspace.from_source(saved["source"])
            workspace, _, matrices = prepare_import(self, doc, saved["worksheet"], saved["mode"],
                                                    saved["compensation"], True, saved["bindings"])
        else:
            workspace, matrices = None, {}
            if any(g.compensation == "xml" for g in project.gates):
                raise ValueError("XML-compensated gates require their preserved workspace source and hash bindings.")
        self.strategy(project.gates)
        self.workspace = workspace
        for uid, rec in self.samples.items():
            rec.xml_compensation = matrices.get(uid)
        self.set_gates(project.gates, overrides=project.gate_overrides)
        self.sample_groups = [g.model_copy(deep=True) for g in project.sample_groups]
        self.group_revision += 1

    def gatingml(self, rec=None):
        """Use XML-safe IDs and retain human labels in a comment and project JSON."""
        if not self.gates:
            raise ValueError("Save at least one population before exporting GatingML.")
        if self.gate_overrides and rec is None:
            raise ValueError("Choose a source sample to export its effective gates with GatingML.")
        from lxml import etree
        mapping = {}
        for i, gate in enumerate(self.gates):
            slug = re.sub(r"[^A-Za-z0-9_]+", "_", gate.name).strip("_")[:50]
            mapping[gate.name] = f"g{i + 1:03d}_{slug or 'population'}"
        exported = [g.model_copy(update={"name": mapping[g.name], "parent": mapping.get(g.parent, "root"),
                                         "operands": [mapping[ref] for ref in g.operands] if g.operands else None})
                    for g in self.effective_gates(rec)]
        buffer = io.BytesIO()
        if any(g.compensation == "xml" for g in exported) and (rec is None or rec.xml_compensation is None):
            raise ValueError("Choose a hash-matched sample to export its XML compensation with GatingML.")
        # Geometry is already resolved before XML-safe renaming. Never re-match
        # human override names against the generated identifiers.
        fk.export_gatingml(self.strategy(exported, rec, overrides=[]), buffer)
        root = etree.fromstring(buffer.getvalue())
        labels = " Aureka population label to XML identifier:\n" + json.dumps(mapping, ensure_ascii=False, indent=2) + " "
        root.insert(0, etree.Comment(labels.replace("--", "- -")))
        if rec is not None and self.gate_overrides:
            provenance = json.dumps({"source_sha256": rec.digest,
                                     "sample_gate_overrides": [o.gate_name for o in self.gate_overrides if o.source_sha256 == rec.digest],
                                     "template_sources": {o.gate_name: o.template_source_sha256 for o in self.gate_overrides
                                                          if o.source_sha256 == rec.digest and o.template_source_sha256}}, ensure_ascii=False)
            root.insert(1, etree.Comment((" Effective sample strategy: " + provenance + " ").replace("--", "- -")))
        return etree.tostring(root, encoding="UTF-8", xml_declaration=True, pretty_print=True), mapping
