"""Review source metadata without inferring an instrument's export processing."""
import flowkit as fk
import numpy as np


def _embedded_matrix(value, sample):
    """Parse FCS spill text literally; its detector list defines the subset/order."""
    fields = value.split(",")
    count = int(fields[0])
    if count < 1 or count > len(sample.fluoro_indices) or len(fields) != 1 + count + count * count:
        raise ValueError("Embedded spillover needs N unique detector labels and exactly N x N values.")
    detectors = fields[1:1 + count]
    if len(set(detectors)) != count:
        raise ValueError("Embedded spillover detector labels must be unique.")
    eligible = {sample.pnn_labels[i]: i for i in sample.fluoro_indices}
    if any(detector not in eligible for detector in detectors):
        raise ValueError("Embedded spillover labels must exactly match eligible FCS detector names (PnN). "
                         "Stain aliases, case changes, missing and scatter/Time parameters are not remapped.")
    matrix = np.asarray(fields[1 + count:], dtype=float).reshape(count, count)
    if not np.isfinite(matrix).all():
        raise ValueError("Embedded spillover contains non-finite values. Re-export a finite matrix.")
    stains = [sample.pns_labels[eligible[detector]] for detector in detectors]
    # Matrix.apply uses exact detector indices against source events and leaves
    # all unlisted parameters alone. Do not mark omitted channels as null.
    return fk.Matrix(matrix, detectors, stains)


def prepare_embedded_compensation(sample):
    """Accept one unambiguous finite matrix; keep source values on failure."""
    values = [sample.metadata[key] for key in ("spillover", "spill") if sample.metadata.get(key)]
    if not values:
        return None
    try:
        matrices = [_embedded_matrix(value, sample) for value in values]
        for matrix in matrices[1:]:
            first = matrices[0]
            if set(matrix.detectors) != set(first.detectors):
                raise ValueError("Conflicting SPILL and SPILLOVER detector subsets. Re-export one verified matrix.")
            order = [matrix.detectors.index(detector) for detector in first.detectors]
            if not np.array_equal(first.matrix, matrix.matrix[np.ix_(order, order)]):
                raise ValueError("Conflicting SPILL and SPILLOVER matrices. Re-export one verified matrix.")
        sample.apply_compensation(matrices[0])
    except Exception as exc:
        return str(exc)
    return None


def import_review(sample, compensation_error):
    metadata = sample.get_metadata()
    keywords = [key for key in ("spillover", "spill") if metadata.get(key)]
    return {
        "source_reported": {key: metadata.get(key) for key in ("cyt", "creator", "date", "btim", "etim", "timestep")},
        "embedded_matrix_keywords": keywords,
        "embedded_matrix_status": "unusable" if compensation_error else "usable" if sample.compensation is not None else "missing",
        "embedded_matrix_detectors": list(sample.compensation.detectors) if sample.compensation is not None else [],
        "embedded_matrix_excluded_parameters": [label for label in sample.pnn_labels
            if label not in sample.compensation.detectors] if sample.compensation is not None else [],
        "source_compensation_state": "unverified",
        "review_note": "An embedded matrix does not establish whether the source values were already compensated or unmixed. "
                       "Confirm the export settings before applying additional compensation. "
                       "Only listed detectors receive the added compensation; excluded parameters are preserved. "
                       "Source values include standard FCS gain/log/time preprocessing.",
    }
