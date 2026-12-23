# -*- coding: utf-8 -*-
"""
End-to-end smoke test for the default (Single BHE) workflow.

Drives app.py through Streamlit's AppTest harness: uploads the real
example environmental file, runs a short simulation, and checks it
completes without raising. This exercises the actual production code
path (widgets -> session_state -> pyCaRM objects -> Simulation.run()),
so it's the regression guard for pyCaRM API drift and for wiring
changes -- not a mock of it.

Kept to a handful of timesteps purely for test speed; correctness of
the physics is pyCaRM's own responsibility, not this app's.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
APP_PATH = ROOT / "app.py"
ENV_XLSX = ROOT / "input_env.xlsx"
SPACING_XLSX = ROOT / "spacing.xlsx"

N_STEPS_SMOKE = 5


def _find(elements, label_substring):
    matches = [e for e in elements if label_substring in (e.label or "")]
    assert matches, f"no element with label containing {label_substring!r}"
    return matches[0]


def test_single_bhe_default_run_completes():
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    assert not at.exception, f"initial render raised: {at.exception}"

    input_tab_bar = next(w for w in at.segmented_control if w.key == "input_tabs")
    assert input_tab_bar.value == "ground", "expected the Ground tab selected by default"
    assert input_tab_bar.options == [
        "1 Ground", "2 Borehole", "3 Fluid", "4 Environment", "5 Simulation",
        "6 Plant Schedule",
    ], "expected numbered input tab labels with no checkmarks on a fresh load, and " \
       "the Field Layout tab absent in Single BHE mode"

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()

    assert not at.exception, f"simulation run raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success), (
        "expected a 'Simulation complete!' success message"
    )

    # T_history is (n_steps + 1, n_bhes, n_mesh_nodes): +1 for the initial
    # condition, 1 borehole for the default Single BHE mode.
    T_history = at.session_state["T_history"]
    assert T_history.shape[0] == N_STEPS_SMOKE + 1, (
        f"unexpected T_history shape {T_history.shape} for {N_STEPS_SMOKE} steps"
    )
    assert T_history.shape[1] == 1, "expected a single borehole for Single BHE mode"


def test_multi_bhe_run_without_uploads_uses_example_files():
    """
    With nothing uploaded, the app falls back to the example input_env.xlsx
    and spacing.xlsx from the app folder (cfg_use_example_files, on by
    default). Unticking it brings back the "please upload" error.
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    at.radio(key="cfg_mode").set_value("Multi BHE — Parallel")
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render without uploads raised: {at.exception}"

    _find(at.button, "Run simulation").click()
    at.run()
    assert not at.exception, f"run on the example files raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success)
    assert at.session_state["T_history"].shape[1] == 9, (
        "expected the 9 boreholes of the example spacing.xlsx"
    )

    at.checkbox(key="cfg_use_example_files").set_value(False)
    at.run()
    _find(at.button, "Run simulation").click()
    at.run()
    assert any("upload the environmental data" in e.value for e in at.error)


def test_add_plant_schedule_period_keeps_tab_selected():
    """
    Regression test for the Plant Schedule "＋ Add period" bug: clicking it
    used to reset the input tab bar back to the first tab, because plain
    st.tabs() can reset on any widget-triggered rerun (most reliably here,
    since the click makes the Plant Schedule tab's own numbered/checkmark
    label change text). The tab bar is now a keyed st.segmented_control,
    whose selection lives in session_state under a stable key untouched by
    label changes.
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    assert not at.exception, f"initial render raised: {at.exception}"

    input_tab_bar = next(w for w in at.segmented_control if w.key == "input_tabs")
    input_tab_bar.set_value("plant_schedule")
    at.run()
    assert not at.exception, f"switching to Plant Schedule raised: {at.exception}"

    add_period = _find(at.button, "Add period")
    add_period.click()
    at.run()
    assert not at.exception, f"clicking Add period raised: {at.exception}"

    input_tab_bar = next(w for w in at.segmented_control if w.key == "input_tabs")
    assert input_tab_bar.value == "plant_schedule", (
        "adding a period should leave the user on the Plant Schedule tab"
    )
    assert len(at.session_state["plant_periods"][0]) == 1, (
        "expected the new period to be appended to circuit 0's periods"
    )


def _enable_heat_flux_with_one_period(at):
    """Switch the Plant Schedule tab to heat-flux mode and add one load period."""
    input_tab_bar = next(w for w in at.segmented_control if w.key == "input_tabs")
    input_tab_bar.set_value("plant_schedule")
    at.run()
    assert not at.exception, f"switching to Plant Schedule raised: {at.exception}"

    at.checkbox(key="heat_flux_enabled").set_value(True)
    at.run()
    assert not at.exception, f"enabling heat flux mode raised: {at.exception}"

    add_period = _find(at.button, "Add load period")
    add_period.click()
    at.run()
    assert not at.exception, f"adding a load period raised: {at.exception}"


def test_single_bhe_heat_flux_run_completes():
    """
    Regression test for the carm API-drift fix: Simulation(...) used to be
    called with a nonexistent heat_flux=True kwarg (plus bare Q_buildings/
    T_supply), which raised TypeError the moment heat-flux mode ran. It's
    now built as carm.HeatFluxMode(...) and passed as heat_flux_mode=....
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    assert not at.exception, f"initial render raised: {at.exception}"

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    _enable_heat_flux_with_one_period(at)

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()

    assert not at.exception, f"heat-flux-mode simulation run raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success), (
        "expected a 'Simulation complete!' success message"
    )
    assert at.session_state["simulation"].heat_flux is True, (
        "expected the Simulation to have been built with heat_flux_mode set"
    )


def test_multi_bhe_series_heat_flux_run_completes():
    """
    Regression test for the carm API-drift fix: Multi BHE — Series combined
    with heat-flux mode never populates simulation.Tf1 (only Tf1_groups),
    so the app used to leave Tf1_arr as None, and the Time series results
    tab (rendered unconditionally alongside the other result tabs) raised
    AttributeError on Tf1_arr.shape. The app now reads simulation.Tf1_groups
    for this mode combination.
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    assert not at.exception, f"initial render raised: {at.exception}"

    at.radio(key="cfg_mode").set_value("Multi BHE — Series")
    at.run()
    assert not at.exception, f"switching to Multi BHE — Series raised: {at.exception}"

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    field_uploader = _find(at.file_uploader, "Field layout")
    field_uploader.set_value((
        "spacing.xlsx",
        SPACING_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    _enable_heat_flux_with_one_period(at)

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()

    assert not at.exception, f"series heat-flux-mode simulation run raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success), (
        "expected a 'Simulation complete!' success message"
    )

    # 3 default series groups (0,1,2 / 3,4,5 / 6,7,8) over 9 BHEs.
    Tf1_arr = at.session_state["Tf1_arr"]
    assert Tf1_arr is not None, "expected Tf1_arr to be populated from simulation.Tf1_groups"
    assert Tf1_arr.shape == (3, N_STEPS_SMOKE), (
        f"expected Tf1_arr shaped (n_groups, n_steps), got {Tf1_arr.shape}"
    )


def test_multi_bhe_parallel_run_completes():
    """
    Multi BHE — Parallel was only ever exercised for its input-tab defaults
    (test_default_values.py) and never actually run — unlike Multi BHE —
    Series, which test_multi_bhe_series_heat_flux_run_completes drives
    end to end. This covers the parallel solver path (simulation.run(
    parallel=True)) and the per-BHE Borehole result tabs (render_borehole's
    n_bhes > 1 branch, untouched by every other test here since they all
    stay in Single BHE mode).
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    assert not at.exception, f"initial render raised: {at.exception}"

    at.radio(key="cfg_mode").set_value("Multi BHE — Parallel")
    at.run()
    assert not at.exception, f"switching to Multi BHE — Parallel raised: {at.exception}"

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    field_uploader = _find(at.file_uploader, "Field layout")
    field_uploader.set_value((
        "spacing.xlsx",
        SPACING_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()

    assert not at.exception, f"parallel simulation run raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success), (
        "expected a 'Simulation complete!' success message"
    )

    # 9 default field BHEs (FIELD_DEFAULTS["n_bhes"]), each its own circuit.
    T_history = at.session_state["T_history"]
    assert T_history.shape[1] == 9, (
        f"expected 9 boreholes for the default field, got shape {T_history.shape}"
    )

    # Load aggregation on (the default): the FLS cache is not passed, so
    # pyCaRM-BHE has nothing to ignore.
    simulation = at.session_state["simulation"]
    assert simulation.fls_aggregation is True
    assert simulation.fls_cache_dir is None


def test_helical_variable_grout_properties_run_renders_grout_tab():
    """
    Variable grout properties (soil-moisture/irrigation, Helical-only) were
    never run end to end: test_default_values.py only pins the checkbox's
    default value. This exercises the whole feature branch in app.py (the
    BoreholeGeometry(D_irrigation=..., perf_fraction=...) construction and
    the env_input.water_input schedule) and the Grout Properties result tab
    (render_grout_properties), which only appears when
    hasattr(simulation, "bh_p_varprops") — otherwise dead code as far as
    the test suite is concerned.
    """
    # cfg_D0 only picks up its pipe-type-specific default (D0_PIPE_TYPE_OVERRIDES)
    # on its first-ever render for the session (see test_default_values.py's
    # test_borehole_d0_override_for_helical_pipe_type) -- pre-seed pipe_type
    # instead of switching after an initial render on SingleUtube's D0.
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.session_state["cfg_pipe_type"] = "Helical"
    at.run()
    assert not at.exception, f"initial Helical render raised: {at.exception}"

    at.checkbox(key="cfg_vp_enabled").set_value(True)
    at.run()
    assert not at.exception, f"enabling variable grout properties raised: {at.exception}"

    add_period = _find(at.button, "Add irrigation period")
    add_period.click()
    at.run()
    assert not at.exception, f"adding an irrigation period raised: {at.exception}"

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()

    assert not at.exception, f"variable-grout-properties simulation run raised: {at.exception}"
    assert any("Simulation complete" in s.value for s in at.success), (
        "expected a 'Simulation complete!' success message"
    )

    result_tab_bar = next(w for w in at.segmented_control if w.key == "result_tabs")
    assert "Grout Properties" in result_tab_bar.options, (
        "expected the Grout Properties tab once simulation.bh_p_varprops exists"
    )

    # The Borehole tab's read-only Dw / Re_crit mirror carm's Helical formulas.
    props_b = at.session_state["props_b"]
    assert at.number_input(key="Dw_auto").value == round(props_b.Dw, 4)
    assert at.number_input(key="Re_crit_auto").value == round(props_b.Re_crit)


def test_results_ground_and_borehole_tabs_render():
    """
    Regression test for the merged Ground results tab (ground layer only,
    replacing the old Surface/Middle/Bottom three-tab row and dropping the
    sup/inf padding) and the per-BHE Borehole tab. render_tab_bar renders
    every result tab's body on every rerun regardless of which is visually
    active (see its docstring), so these widgets are checkable without
    switching tabs.
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()

    env_uploader = _find(at.file_uploader, "Environmental data")
    env_uploader.set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()

    run_button = _find(at.button, "Run simulation")
    run_button.click()
    at.run()
    assert not at.exception, f"simulation run raised: {at.exception}"

    result_tab_bar = next(w for w in at.segmented_control if w.key == "result_tabs")
    assert result_tab_bar.options == ["Ground", "Borehole", "Time series", "Ground Energy"], (
        "expected the three Ground sub-tabs collapsed into one, and Borehole "
        "kept as its own top-level tab"
    )

    ground_step = next(s for s in at.slider if s.key == "ground_step")
    assert ground_step.min == 1 and ground_step.max == N_STEPS_SMOKE

    ground_step.set_value(N_STEPS_SMOKE)
    at.run()
    assert not at.exception, f"moving the Ground timestep slider raised: {at.exception}"

    # Single BHE mode -> render_borehole skips the per-BHE tabs (key "bore_0").
    bore_qty = next(m for m in at.multiselect if m.key == "bore_0_qty")
    assert bore_qty.value == [
        "Shell (borehole wall)", "Core (grout)", "Fluid down", "Fluid up",
    ], "expected all SingleUtube quantities selected by default"


def test_low_memory_run_falls_back_to_disk_backed_history(monkeypatch):
    """
    pyCaRM-BHE >= 0.2.0 raises MemoryError before the first step when an
    in-RAM T_history would not fit. The app must not report that as a bad
    input: it reruns with history_path= so T_history is written to a .npy
    under results/, and the results still render.
    """
    import carm.simulation.solver as solver

    class _NoMemory:
        available = 0

    monkeypatch.setattr(solver.psutil, "virtual_memory", lambda: _NoMemory())

    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    _find(at.file_uploader, "Environmental data").set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.run()
    _find(at.button, "Run simulation").click()
    at.run()

    assert not at.exception, f"simulation run raised: {at.exception}"
    assert not at.error, f"expected no error message, got {[e.value for e in at.error]}"
    assert any("Simulation complete" in s.value for s in at.success)

    history_path = at.session_state["simulation"].history_path
    assert history_path is not None, "expected T_history to be written to disk"
    assert history_path.parent == ROOT / "results"
    assert history_path.is_file()
    assert any(str(history_path) in i.value for i in at.info), (
        "expected an info message telling the user where T_history was written"
    )
    assert at.session_state["T_history"].shape[0] == N_STEPS_SMOKE + 1

    # Best-effort cleanup: on Windows the AppTest runtime can keep the memmap
    # (and so the file) open past this point; results/ is gitignored anyway.
    try:
        history_path.unlink(missing_ok=True)
    except PermissionError:
        pass


def test_irregular_field_run_caches_fls_responses():
    """
    The FLS thermal interference model only runs for irregular multi-BHE
    layouts. With load aggregation off (full superposition) its responses
    are cached under results/fls_cache, so a rerun of the same field
    memory-maps them instead of recomputing.
    """
    at = AppTest.from_file(str(APP_PATH), default_timeout=120)
    at.run()
    at.radio(key="cfg_mode").set_value("Multi BHE — Parallel")
    at.run()
    at.selectbox(key="cfg_field_layout").set_value("irregular")
    _find(at.file_uploader, "Environmental data").set_value((
        "input_env.xlsx",
        ENV_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    _find(at.file_uploader, "Field layout").set_value((
        "spacing.xlsx",
        SPACING_XLSX.read_bytes(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ))
    at.number_input(key="cfg_n_steps").set_value(N_STEPS_SMOKE)
    at.checkbox(key="cfg_field_fls_aggregation").set_value(False)
    at.checkbox(key="cfg_field_fls_image").set_value(False)
    at.selectbox(key="cfg_field_fls_mode").set_value("continuous")
    at.run()
    assert not at.exception, f"render after upload raised: {at.exception}"

    for _ in range(2):  # the second run reads the cache the first one wrote
        _find(at.button, "Run simulation").click()
        at.run()
        assert not at.exception, f"irregular-field run raised: {at.exception}"
        assert any("Simulation complete" in s.value for s in at.success)

    simulation = at.session_state["simulation"]
    fls_cache_dir = ROOT / "results" / "fls_cache"
    assert simulation.fls_cache_dir == fls_cache_dir
    assert simulation.fls_aggregation is False
    assert simulation.fls_image is False
    assert simulation.fls_mode == "continuous"
    assert simulation.fls is not None, "expected the FLS model for an irregular field"
    assert list(fls_cache_dir.glob("fls_*.npy")), "expected a cached FLS response file"
