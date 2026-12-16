"""Full-population axis means and explicit per-axis finite denominators."""
import csv
import io
import json
import zipfile
from fractions import Fraction
from itertools import permutations

import flowio
import numpy as np
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec, TransformSpec, ViewSpec
from aureka_flow.sessions import SessionStore


def workspace(values):
    data = np.asarray(values, dtype=float)
    if data.ndim == 1:
        data = data[:, None]
    buf = io.BytesIO()
    flowio.create_fcs(buf, data.ravel().tolist(), ['X', 'Y'][:data.shape[1]])
    engine = AnalysisEngine();uid = engine.load(buf.getvalue(), 'synthetic.fcs')['id']
    return engine, uid


def rows(engine, uid, x=None, y=None):
    return engine.population_table(ComparisonSpec(sample_ids=[uid], x=x or AxisSpec(channel='X'), y=y))['rows']


def test_means_use_each_axis_finite_population_not_pairwise_plot_or_parent():
    engine, uid = workspace([[0, 2], [2, 4], [10, 6], [30, 8]])
    x, y = AxisSpec(channel='X'), AxisSpec(channel='Y')
    # Controlled measured DATA, distinct from preprocessing metadata validation.
    values = engine.events(engine.record(uid), 'raw')
    values[0, 0] = np.nan;values[3, 1] = np.inf
    expected_values = values.copy()
    engine.add_gate(GateSpec(name='Child', kind='range', x=x, bounds=[1, 100, None, None]), uid)
    revision = engine.revision;digest = engine.record(uid).digest
    root, child = rows(engine, uid, x, y)
    assert root['count'] == 4 and root['finite_x'] == root['finite_y'] == 3
    assert root['mean_x'] == pytest.approx(14) and root['mean_y'] == pytest.approx(4)
    assert root['median_x'] == 10 and root['nonfinite_x'] == root['nonfinite_y'] == 1
    assert child['count'] == 3 and child['finite_x'] == 3 and child['finite_y'] == 2
    assert child['mean_x'] == pytest.approx(14) and child['mean_y'] == pytest.approx(5)
    assert child['percent_parent'] == child['percent_total'] == 75
    assert all(r['intensity_statistics_space'] == 'selected_axis_coordinates' for r in (root, child))
    assert root['sha256'] == child['sha256'] == digest and engine.revision == revision
    np.testing.assert_array_equal(engine.events(engine.record(uid), 'raw'), expected_values)


def test_empty_all_nonfinite_and_absent_y_have_explicit_empty_summaries():
    engine, uid = workspace([1, 2])
    engine.events(engine.record(uid), 'raw')[:, 0] = [np.nan, np.inf]
    engine.add_gate(GateSpec(name='Empty', kind='range', x=AxisSpec(channel='X'),
                            bounds=[10, 20, None, None]), uid)
    root, empty = rows(engine, uid)
    assert root['count'] == 2 and root['finite_x'] == 0 and root['nonfinite_x'] == 2
    assert root['mean_x'] is None and empty['mean_x'] is None and empty['finite_x'] == 0
    assert empty['count'] == 0
    assert all(r['mean_y'] is None and r['finite_y'] == 0 and r['y_channel'] is None for r in (root, empty))


@pytest.mark.parametrize('kind', ['linear', 'asinh'])
def test_mean_is_of_selected_coordinates_not_transform_of_raw_mean(kind):
    values = np.array([-4., 0., 1., 100.])
    engine, uid = workspace(values)
    x = AxisSpec(channel='X', transform=TransformSpec(kind=kind, t=256, m=2, a=0))
    coordinates = values if kind == 'linear' else np.arcsinh(values * np.sinh(2 * np.log(10)) / 256) / (2 * np.log(10))
    row = rows(engine, uid, x)[0]
    assert row['mean_x'] == pytest.approx(sum(coordinates) / 4)
    assert row['finite_x'] == 4 and row['median_x'] == pytest.approx(np.median(coordinates))
    assert json.loads(row['x_transform']) == x.transform.model_dump()
    if kind == 'asinh':
        transformed_raw_mean = np.arcsinh(values.mean() * np.sinh(2 * np.log(10)) / 256) / (2 * np.log(10))
        assert abs(row['mean_x'] - transformed_raw_mean) > .01


def test_mean_and_denominator_use_all_events_above_the_display_cap():
    values = np.arange(60000, dtype=float)
    engine, uid = workspace(values);x = AxisSpec(channel='X')
    view = engine.view(ViewSpec(sample_id=uid, x=x, y=x, max_points=100))
    row = rows(engine, uid, x)[0]
    assert view['display_count'] == 100
    assert row['finite_x'] == row['count'] == 60000
    assert row['mean_x'] == pytest.approx((59999 + 0) / 2)
    assert row['sha256'] == view['sample']['sha256']


def test_mean_retains_explicit_compensation_and_source_identity():
    values = np.array([[1., 2.], [3., 4.], [8., 16.]])
    buf = io.BytesIO()
    flowio.create_fcs(buf, values.ravel().tolist(), ['X', 'Y'],
                      metadata_dict={'$SPILLOVER': '2,X,Y,1,0.1,0.2,1'})
    engine = AnalysisEngine();uid = engine.load(buf.getvalue(), 'synthetic-spillover.fcs')['id']
    expected = np.linalg.solve(np.array([[1., .1], [.2, 1.]]).T, values.T).T
    spec = ComparisonSpec(sample_ids=[uid], x=AxisSpec(channel='X'), y=AxisSpec(channel='Y'), compensation='fcs')
    row = engine.population_table(spec)['rows'][0]
    assert row['mean_x'] == pytest.approx(sum(expected[:, 0]) / 3)
    assert row['mean_y'] == pytest.approx(sum(expected[:, 1]) / 3)
    assert row['finite_x'] == row['finite_y'] == row['count'] == 3
    assert row['compensation'] == 'fcs' and row['sha256'] == engine.record(uid).digest
    np.testing.assert_allclose(engine.events(engine.record(uid), 'raw'), values)


@pytest.mark.parametrize('values,expected', [
    ([np.finfo(float).max, np.finfo(float).max], np.finfo(float).max),
    ([np.finfo(float).max, -np.finfo(float).max], 0.),
    ([np.nextafter(0., 1.), np.nextafter(0., 1.)], np.nextafter(0., 1.)),
    ([0., 0.], 0.),
])
def test_mean_does_not_overflow_a_finite_result_or_erase_subnormal_values(values, expected):
    engine, uid = workspace([1, 2])
    engine.events(engine.record(uid), 'raw')[:, 0] = values
    # Existing median arithmetic is outside this change's scope.
    with np.errstate(over='ignore'):
        row = rows(engine, uid)[0]
    assert row['mean_x'] == expected and row['finite_x'] == 2


def test_means_and_units_survive_api_csv_and_analysis_bundle(monkeypatch):
    engine, uid = workspace([-4, 0, 1, 11])
    digest = engine.record(uid).digest
    monkeypatch.setattr(server, 'sessions', SessionStore(factory=lambda: engine))
    spec = {'sample_ids': [uid], 'x': {'channel': 'X'}}
    with TestClient(server.app) as client:
        response = client.post('/api/population-table', json=spec)
        assert response.status_code == 200
        row = response.json()['rows'][0]
        assert row['mean_x'] == pytest.approx(2) and row['finite_x'] == 4 and row['sha256'] == digest
        response = client.post('/api/export/population-table', json=spec)
        assert response.status_code == 200
        csv_row = next(csv.DictReader(io.StringIO(response.text)))
        assert list(csv_row).index('mean_x') > list(csv_row).index('error')
        assert float(csv_row['mean_x']) == pytest.approx(2) and int(csv_row['finite_x']) == 4
        assert csv_row['mean_y'] == '' and csv_row['intensity_statistics_space'] == 'selected_axis_coordinates'
        response = client.post('/api/export/bundle?include_population_table=true&include_events=false', json=spec)
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            packed = next(csv.DictReader(io.StringIO(archive.read('all-populations.csv').decode())))
            assert packed == csv_row
            assert json.loads(archive.read('manifest.json'))['all_populations_included']


@pytest.mark.parametrize('values', [
    [1e16, 1., -1e16, 1.], [1e308, 1., -1e308],
    [np.finfo(float).max]*2+[-np.finfo(float).max]*2+[1e-300],
    [-np.finfo(float).max]*2+[np.finfo(float).max]*2+[-1e-300],
    [np.finfo(float).max]*2+[-np.finfo(float).max]*2+[4*np.nextafter(0.,1.)],
    [np.nextafter(0.,1.),2*np.nextafter(0.,1.),3*np.nextafter(0.,1.)],
])
def test_means_retain_small_residuals_against_exact_float_input_reference(values):
    engine,uid=workspace(np.zeros(len(values)))
    engine.events(engine.record(uid),'raw')[:,0]=values
    expected=float(sum((Fraction.from_float(float(v)) for v in values),Fraction())/len(values))
    with np.errstate(over='ignore'):
        row=rows(engine,uid)[0]
    assert row['mean_x']==expected and row['finite_x']==len(values)


def test_cancellation_mean_is_stable_under_source_event_permutations():
    engine,uid=workspace([0,0,0,0]);data=engine.events(engine.record(uid),'raw')
    for order in set(permutations([1e16,1.,-1e16,1.])):
        data[:,0]=order
        assert rows(engine,uid)[0]['mean_x']==.5


def test_actual_float32_source_cancellation_uses_full_population_not_display():
    values=np.tile([2.**60,1.,-2.**60,1.],16384)
    engine,uid=workspace(values);digest=engine.record(uid).digest
    view=engine.view(ViewSpec(sample_id=uid,x=AxisSpec(channel='X'),y=AxisSpec(channel='X'),max_points=100))
    row=rows(engine,uid)[0]
    assert view['display_count']==100 and row['count']==row['finite_x']==65536
    assert row['mean_x']==.5 and row['sha256']==digest


def test_cancellation_reference_survives_http_csv_and_zip(monkeypatch):
    engine,uid=workspace([2.**60,1.,-2.**60,1.])
    monkeypatch.setattr(server,'sessions',SessionStore(factory=lambda:engine))
    spec={'sample_ids':[uid],'x':{'channel':'X'}}
    with TestClient(server.app) as client:
        row=client.post('/api/population-table',json=spec).json()['rows'][0]
        assert row['mean_x']==.5 and row['finite_x']==4
        csv_row=next(csv.DictReader(io.StringIO(client.post('/api/export/population-table',json=spec).text)))
        assert float(csv_row['mean_x'])==.5 and int(csv_row['finite_x'])==4
        packed=client.post('/api/export/bundle?include_population_table=true&include_events=false',json=spec)
        with zipfile.ZipFile(io.BytesIO(packed.content)) as archive:
            assert next(csv.DictReader(io.StringIO(archive.read('all-populations.csv').decode('utf-8'))))==csv_row
