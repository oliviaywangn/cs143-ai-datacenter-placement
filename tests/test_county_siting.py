import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from county_siting.config import load_config,variant,resolve
from county_siting.data import load_inputs,boolean,read_source,sha
from county_siting.cost import costs,energy,crf,convert_cpi,rank_with_ties
from county_siting.objectives import reference,normalize,score,pareto,OBJECTIVES
from county_siting.analysis import fractional_top,robust,stability,descriptive,PRIORITIES


@pytest.fixture(scope="module")
def cfg():return load_config()


@pytest.fixture(scope="module")
def data(cfg):return load_inputs(cfg)[0]


@pytest.fixture(scope="module")
def ref(data,cfg):return reference(data,cfg)


def test_actual_keys_years_and_immutability(data,cfg):
    before={p:sha(resolve(p)) for p in cfg['sources'].values()}
    d,a=load_inputs(cfg)
    assert len(d)==254 and d.county_fips.nunique()==254
    assert d.county_fips.str.fullmatch(r'48\d{3}').all()
    assert d['method'].eq('extrapolated').all()
    assert a['source_electricity_reconciliation'].startswith('passed')
    assert before=={p:sha(resolve(p)) for p in before}


def test_boolean_parser():
    assert boolean(pd.Series(['False','true','0','1'])).tolist()==[False,True,False,True]
    with pytest.raises(ValueError):boolean(pd.Series(['unknown']))


def test_invalid_fips(tmp_path):
    path=tmp_path/'bad.csv';path.write_text('county_fips\n4801\n')
    with pytest.raises(ValueError):read_source(path)


def test_duplicate_keys_rejected(tmp_path,cfg,data):
    p=tmp_path/'duplicate.csv';pd.concat([data.iloc[:1],data.iloc[:1]]).to_csv(p,index=False)
    c=variant(cfg);c['sources']=dict(c['sources'],electricity=str(p))
    with pytest.raises(ValueError,match='Duplicate'):load_inputs(c)


def test_year_mismatch(cfg):
    with pytest.raises(ValueError,match='matching-year'):load_inputs(variant(cfg,year=2024))


def test_missing_join_retains_identity(tmp_path,cfg):
    weather=pd.read_csv(resolve(cfg['sources']['weather'])).iloc[1:]
    p=tmp_path/'weather.csv';weather.to_csv(p,index=False)
    c=variant(cfg);c['sources']=dict(c['sources'],weather=str(p))
    d,a=load_inputs(c)
    assert len(d)==254 and len(a['sources']['weather']['missing_keys'])==1


def test_energy_pue_once_and_water(cfg):
    e=energy(cfg)
    assert e['it_energy_mwh']==876000
    assert e['facility_energy_mwh']==1138800
    assert e['water_liters']==438000000
    assert e['water_kgal']==pytest.approx(115707.35893,rel=1e-9)
    assert energy(variant(cfg,pue=1.4))['water_liters']==e['water_liters']
    assert energy(variant(cfg,year=2024))['hours']==8784
    assert energy(variant(cfg,utilization=.75))['it_energy_mwh']==657000


def test_synthetic_electricity_50(data,cfg):
    d=data.iloc[:1].copy();d['proxy_price_min_usd_per_mwh']=50;d['proxy_price_max_usd_per_mwh']=50
    f=costs(d,cfg)
    assert f.electricity_cost_usd_year.iloc[0]==56940000


def test_endpoint_source_reconciliation(data,cfg):
    f=costs(data,variant(cfg,pue=1,price_lambda=0))
    np.testing.assert_allclose(f.electricity_cost_usd_year,data.proxy_annual_expenditure_min_100mw_usd,atol=.02)
    f=costs(data,variant(cfg,price_lambda=1))
    np.testing.assert_allclose(f.electricity_cost_usd_year,data.proxy_annual_expenditure_max_100mw_usd*1.3,atol=.02)


def test_crf_and_land(data,cfg):
    assert crf(0,20)==.05
    assert crf(.05,20)==pytest.approx(.08024258719)
    a=costs(data,cfg);b=costs(data,variant(cfg,land_mode='lease'))
    np.testing.assert_allclose(a.land_cost_usd_year,a.land_acquisition_usd*crf(.05,20))
    np.testing.assert_allclose(b.land_cost_usd_year,200*data.rent_pasture_usd_per_acre,equal_nan=True)
    assert b.included.sum()==212
    assert a.included.sum()==254


def test_sum_and_missing_monetary(data,cfg):
    f=costs(data,cfg)
    np.testing.assert_allclose(f.annual_cost_usd_year,f.electricity_cost_usd_year+f.water_cost_usd_year+f.land_cost_usd_year)
    d=data.iloc[:1].copy();d['price_per_kgal']=np.nan
    f=costs(d,cfg)
    assert pd.isna(f.annual_cost_usd_year.iloc[0]) and not f.included.iloc[0]
    g=costs(d,variant(cfg,include_water=False))
    assert g.included.iloc[0] and 'excluding_water' in g.cost_basis.iloc[0]


def test_cpi_direction_and_incomplete_year():
    cpi={'2024':313.689,'2025':321.943}
    assert convert_cpi(100,2024,2025,cpi)>100
    assert convert_cpi(100,2025,2024,cpi)<100
    with pytest.raises(ValueError):convert_cpi(100,2026,2025,cpi)


def test_harmonized_subset(data,cfg):
    f=costs(data,variant(cfg,water_mode='harmonized'))
    assert f.included.sum()==64
    assert f.loc[f.included,'price_year'].astype(str).eq('2024').all()


@pytest.mark.parametrize('changes',[{'weights':[0,0,0,0,0]},{'weights':[-1,1,1,0,0]},{'pue':.9},{'wue':-1},{'rate':-.1},{'utilization':0}])
def test_bad_configuration(cfg,changes):
    with pytest.raises(ValueError):variant(cfg,**changes)


def test_normalize_fixed_constant_and_percentiles():
    r={'lower':0,'upper':100,'distribution':[0,0,50,100]}
    np.testing.assert_allclose(normalize([25,75],r),[.25,.75])
    np.testing.assert_allclose(normalize([0,50],r,'percentile'),[.25,.625])
    assert normalize([5],{'lower':5,'upper':5,'distribution':[5]})[0]==.5
    assert np.isnan(normalize([np.nan],r)[0])
    with pytest.raises(ValueError,match='envelope'):normalize([101],r)


def test_filter_does_not_renormalize(data,cfg,ref):
    a=score(data,cfg,ref);b=score(data,variant(cfg,exclude_fallback=True),ref)
    np.testing.assert_allclose(a.cost_penalty,b.cost_penalty)
    assert ref['version']==b.normalization_version.iloc[0]


def test_hazard_policies_and_climate(data,cfg,ref):
    a=score(data,variant(cfg,hazard_set='six',hazard_missing_penalty=0),ref)
    b=score(data,variant(cfg,hazard_set='six',hazard_missing_penalty=1),ref)
    np.testing.assert_allclose(b.hazard_penalty-a.hazard_penalty,a.hazard_missing_count/6)
    t=score(data,variant(cfg,humidity_share=.5),ref)
    assert t.climate_penalty.between(0,1).all()
    with pytest.raises(ValueError):score(data,variant(cfg,hazard_weights=[1,1]),ref)


def test_proximity_and_contributions(data,cfg,ref):
    a=score(data,variant(cfg,weights=PRIORITIES['proximity_emphasis']),ref)
    b=score(data,variant(cfg,weights=PRIORITIES['proximity_emphasis'],proximity='avoidance'),ref)
    np.testing.assert_allclose(a.proximity_penalty+b.proximity_penalty,1)
    np.testing.assert_allclose(a.total_penalty,a[[k+'_contribution' for k in OBJECTIVES]].sum(axis=1))
    winner=a.loc[a.suitability_rank.eq(1)]
    assert winner.total_penalty.min()==a.total_penalty.min()


def test_ties_and_fractional_selection():
    np.testing.assert_allclose(rank_with_ties([1,1,3]),[1,1,3])
    np.testing.assert_allclose(rank_with_ties([1,1,3],method='average'),[1.5,1.5,3])
    np.testing.assert_allclose(fractional_top([1,2,2,4],2),[1,.5,.5,0])
    assert fractional_top([np.nan],10).sum()==0


def test_pareto_equal_and_dominance():
    assert pareto([[1,1],[1,1],[2,2],[0,3]]).tolist()==[True,True,False,True]


def test_robust_hand_example():
    labels=pd.DataFrame({'county_fips':['48001','48003','48005']})
    # Best per scenario [1,2]; worst regrets [8,7,8], minimax value [10,8,9].
    x=np.array([[1,10],[8,8],[9,2]])
    r=robust(x,labels,'test','USD/year')
    assert r.worst_case_selected.tolist()==[False,True,False]
    assert r.minimax_regret_selected.tolist()==[False,True,False]
    assert r.worst_regret.tolist()==[8,7,8]  # best per scenario is [1,2]


def test_simulation_reproducible(data,cfg,ref):
    c=variant(cfg,simulations=100)
    f=score(data,c,ref);a,w=stability(f,c);b,v=stability(f,c)
    pd.testing.assert_frame_equal(a,b);pd.testing.assert_frame_equal(w,v)
    assert a.win_share.sum()==pytest.approx(1)
    assert a.top10_share.sum()==pytest.approx(10)
    assert w.proximity.eq(0).all()


def test_weight_change_and_normalization_example():
    # Different cost preference reverses the winner.
    m=np.array([[0,.9],[1,0]])
    assert (m@np.array([.9,.1])).argmin()==0
    assert (m@np.array([.1,.9])).argmin()==1
    # Large outlier compresses linear cost gaps, whereas ranks preserve ordering gaps.
    ref={'lower':0,'upper':1000,'distribution':[0,10,1000]}
    linear=normalize([0,10,1000],ref)
    percentile=normalize([0,10,1000],ref,'percentile')
    other=np.array([.15,0,1])
    assert (.5*linear+.5*other).argmin()==1
    assert (.5*percentile+.5*other).argmin()==0


def test_validation_no_label_leakage(data,cfg,ref):
    a=descriptive(data,cfg,ref)
    modified=data.copy()
    modified['dist_nearest_mapped_km']=data.dist_nearest_mapped_km.iloc[::-1].to_numpy()
    b=descriptive(modified,cfg,ref)
    pd.testing.assert_frame_equal(a,b)


def test_geometries_cover_counties(data,cfg):
    import geopandas as gpd
    path=resolve(cfg['reference'])/'texas_counties_2025.geojson'
    if not path.exists():pytest.skip('Run prepare-data to verify polygons')
    g=gpd.read_file(path)
    assert len(g)==254 and set(g.GEOID)==set(data.county_fips)
    assert g.geometry.is_valid.all()


def test_all_baseline_objectives_finite(data,cfg,ref):
    b=score(data,cfg,ref)
    assert len(b)==254 and b.score_included.all()
    assert np.isfinite(b[[k+'_penalty' for k in OBJECTIVES]].to_numpy()).all()


def test_missing_water_and_objective_reduction(tmp_path,cfg):
    c=variant(cfg,include_water=False)
    c['sources']=dict(c['sources'],water=str(tmp_path/'missing.csv'))
    d,a=load_inputs(c)
    r=reference(d,c)
    f=score(d,c,r)
    assert len(f)==254 and f.included.all()
    assert f.objective_scope.str.contains('reduced_without_water_shortage').all()
    assert f.weight_water_shortage.eq(0).all()
    np.testing.assert_allclose(f[[k+'_contribution' for k in OBJECTIVES]].sum(axis=1),f.total_penalty)


def test_empty_filter_and_exported_filters(data,cfg):
    f=costs(data,variant(cfg,observed_water_only=True,exclude_single_utility=True))
    assert not f.loc[f.included,'price_imputed'].any()
    assert not f.loc[f.included,'proxy_single_priced_utility'].any()
    d=data.copy();d['proxy_state_fallback_used']=True
    f=costs(d,variant(cfg,exclude_fallback=True))
    assert not f.included.any() and f.cost_rank.isna().all()


def test_scenario_weight_winner_table(data,cfg,ref):
    from county_siting.analysis import scenario_summary
    summary=scenario_summary(data,cfg,ref).set_index('Scenario')
    assert len(summary)==15
    assert summary.loc['cost_only','Cost (%)']==100
    assert summary.loc['cost_only','Best county']=='Carson County'
    assert summary.loc['equal_nonproximity','Best county']=='Parmer County'
    assert summary.loc['proximity_emphasis','Proximity (%)']==30
    np.testing.assert_allclose(summary[[k for k in summary if k.endswith('(%)')]].sum(axis=1),100)
