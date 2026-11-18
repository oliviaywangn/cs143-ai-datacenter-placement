"""Headless Streamlit interactions; same model functions as CLI."""
from pathlib import Path
import json
import pytest
from streamlit.testing.v1 import AppTest
from county_siting.config import load_config
from county_siting.data import load_inputs
from county_siting.cost import costs


def widget(items,label):
    return next(x for x in items if x.label==label)


def test_dashboard_baseline_parity_and_controls():
    at=AppTest.from_file(Path('county_siting/dashboard.py').resolve(),default_timeout=60).run()
    assert not at.exception
    c=load_config();d,_=load_inputs(c);expected=costs(d,c).nsmallest(1,'cost_rank').iloc[0]
    assert next(m.value for m in at.metric if m.label=='Leading county')==expected.county_name
    assert next(m.value for m in at.metric if m.label=='Comparable counties')=='254'
    widget(at.slider,'PUE').set_value(1.4).run()
    assert not at.exception
    expected=costs(d,{**c,'pue':1.4}).nsmallest(1,'cost_rank').iloc[0]
    assert next(m.value for m in at.metric if m.label=='Its modeled annual cost')==f'${expected.annual_cost_usd_year/1e6:.2f} million'
    widget(at.selectbox,'Land mode').select('lease').run()
    assert not at.exception
    assert next(m.value for m in at.metric if m.label=='Comparable counties')=='212'
    widget(at.selectbox,'Water accounting').select('harmonized').run()
    assert not at.exception
    widget(at.checkbox,'Broader objectives').check().run()
    assert not at.exception
    widget(at.number_input,'Cost weight (%)').set_value(0)
    widget(at.number_input,'Hazard weight (%)').set_value(0)
    widget(at.number_input,'Climate weight (%)').set_value(0)
    widget(at.number_input,'Water_Shortage weight (%)').set_value(0).run()
    assert not at.exception
    assert any('sum to one' in e.value for e in at.error)


def test_scenario_selection_changes_map_rankings_and_clears():
    at=AppTest.from_file(Path('county_siting/dashboard.py').resolve(),default_timeout=60).run()
    widget(at.button,'equal_nonproximity').click().run()
    assert not at.exception
    assert next(m.value for m in at.metric if m.label=='Leading county')=='Parmer County'
    assert next(m.value for m in at.metric if m.label=='Its modeled annual cost')=='$78.98 million'
    chart=json.loads(at.get('plotly_chart')[0].proto.spec)
    assert 'equal_nonproximity' in chart['layout']['title']['text']
    assert 'annual modeled cost' in chart['layout']['title']['text']
    assert chart['data'][-1]['text']==['Parmer County']
    widget(at.radio,'Map colors').set_value('Weighted preference penalty').run()
    chart=json.loads(at.get('plotly_chart')[0].proto.spec)
    assert 'weighted preference penalty' in chart['layout']['title']['text']
    widget(at.button,'cost_priority').click().run()
    assert next(m.value for m in at.metric if m.label=='Leading county')=='Sherman County'
    widget(at.button,'Use sidebar settings').click().run()
    assert next(m.value for m in at.metric if m.label=='Leading county')=='Carson County'
    assert not at.exception
