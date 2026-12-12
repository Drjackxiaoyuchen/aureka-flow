"""Reproduce source-stability safeguards with temporary, explicitly synthetic FCS."""
import hashlib
import json
import os
import struct
import tempfile
from pathlib import Path
from unittest.mock import patch

from aureka_flow.workflows.core import core


def synthetic_fcs(gain=2):
    """Three explicit float32 values: gain 2 gives [15, 5, 10], median 10."""
    offset = 4096
    values = struct.pack('<3f', 30, 10, 20)
    end = offset + len(values) - 1
    pairs = [('$BYTEORD', '1,2,3,4'), ('$DATATYPE', 'F'), ('$MODE', 'L'),
             ('$PAR', '1'), ('$TOT', '3'), ('$BEGINDATA', str(offset)),
             ('$ENDDATA', str(end)), ('$NEXTDATA', '0'), ('$P1N', 'Signal-A'),
             ('$P1B', '32'), ('$P1R', '262144'), ('$P1E', '0,0'), ('$P1G', str(gain)),
             ('COM', 'SYNTHETIC source-stability reference; no laboratory data')]
    text = ('|' + '|'.join(p for pair in pairs for p in pair) + '|').encode('utf-8')
    header = b'FCS3.1    ' + ''.join(f'{n:8d}' for n in (58, 57+len(text), offset, end, 0, 0)).encode('ascii')
    return header + text + b' ' * (offset-len(header)-len(text)) + values


def verify():
    original, replacement = synthetic_fcs(2), synthetic_fcs(4)
    assert len(original) == len(replacement)
    config = {'schema_version': 'yeast-facs-analysis-config/v1', 'sample_id': 'synthetic-stability',
              'evidence_kind': 'synthetic', 'channels': ['Signal-A'],
              'compensation': {'state': 'uncompensated', 'reason': 'Explicit gain reference'}}
    checks = []
    with tempfile.TemporaryDirectory(prefix='aureka-stability-') as folder:
        source = Path(folder) / 'source-café.fcs'
        source.write_bytes(original)
        inspected = core.inspect_fcs(source)
        sample = core.analyze_fcs(source, config)['samples'][0]
        assert sample['source'] == inspected['source'] == {'basename': source.name, 'sha256': hashlib.sha256(original).hexdigest()}
        assert inspected['channels'][0]['gain'] == '2'
        assert sample['channels']['Signal-A']['median'] == 10
        assert sample['processing']['selected_event_ranges'] == [[0, 3]]
        read_header = core._read_header
        for mutation in ['overwrite', 'replace']:
            for operation in ['inspect', 'analyze']:
                source.write_bytes(original)
                before = source.stat()

                def change_after_metadata(path):
                    result = read_header(path)
                    if mutation == 'replace':
                        other = Path(folder) / 'replacement.fcs'
                        other.write_bytes(replacement)
                        os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
                        other.replace(source)
                    else:
                        source.write_bytes(replacement)
                        os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns+2_000_000_000))
                    return result

                with patch.object(core, '_read_header', side_effect=change_after_metadata):
                    try:
                        core.inspect_fcs(source) if operation == 'inspect' else core.analyze_fcs(source, config)
                    except ValueError as error:
                        assert 'input changed during inspection; result discarded' in str(error)
                        checks.append({'mutation': mutation, 'operation': operation, 'rejected': True})
                    else:
                        raise AssertionError('Mixed-source inspection was accepted')
                assert source.read_bytes() == replacement
    return {'evidence_kind': 'synthetic', 'stable_sha256': inspected['source']['sha256'],
            'stable_gain': '2', 'stable_median': 10, 'original_event_ranges': [[0, 3]],
            'changes_rejected': checks, 'scope': 'Best-effort filesystem detection, not atomic snapshot isolation'}


if __name__ == '__main__':
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
