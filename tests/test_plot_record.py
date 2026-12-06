"""Calculation-time figure records retain effective geometry without XML/FCS bytes."""
import numpy as np
from aureka_flow.engine import ComparisonSpec, GateTemplateSpec, ViewSpec
from test_gate_templates import setup, apply
from test_analysis import fcs_bytes


def test_view_record_is_atomic_effective_defensive_and_preserves_full_events():
    e, ids, _ = setup()
    apply(e, GateTemplateSpec(revision=e.revision, group_revision=e.group_revision,
        source_sample_id=ids[0], gate_name="Cells", group_name="Treatment", policy="replace"))
    history=e.gate_history();expected=e.mask(e.record(ids[2]),"Child").copy()
    spec=ViewSpec(sample_id=ids[2],population="Child",x={"channel":"X"},y={"channel":"Y"},max_points=100)
    view=e.view(spec);record=view['plot_record'];source=record['sources'][0]
    assert record['gate_revision']==e.revision and record['analysis']==spec.model_dump()
    assert source['source']['sha256']==e.record(ids[2]).digest
    assert source['effective_gates'][0]['bounds']==(650,1000,None,None)
    assert source['gate_template_sources']['Cells']==e.record(ids[0]).digest
    assert view['population_count']==expected.sum() and view['display_count']==100
    source['effective_gates'][0]['bounds']=(0,1,None,None)
    np.testing.assert_array_equal(e.mask(e.record(ids[2]),'Child'),expected)
    assert e.gate_history()==history
    hist=e.view(spec.model_copy(update={'plot_type':'histogram'}))
    assert hist['plot_record']['analysis']['plot_type']=='histogram'
    assert sum(hist['histogram']['counts'])==expected.sum()


def test_comparison_record_excludes_incompatible_sources_and_retains_selected_spec():
    e, ids, _ = setup()
    bad=e.load(fcs_bytes([[1,2]],('A','B')),'incompatible.fcs')['id']
    spec=ComparisonSpec(sample_ids=ids[:2]+[bad],population='Child',x={'channel':'X'},histogram_axis='x')
    compared=e.compare(spec);record=compared['plot_record']
    assert [r['source']['id'] for r in record['sources']]==ids[:2]
    assert compared['rows'][-1]['error']
    assert record['analysis']==spec.model_dump()
    assert len(record['sources'][0]['effective_gates'])==3
    assert record['workspace_sha256'] is None
    assert record['event_identity']=='zero_based_original_FCS_DATA_order'
