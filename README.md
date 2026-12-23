# pyCaRMstudio

A [Streamlit](https://streamlit.io) web interface for [pyCaRM-BHE](https://github.com/BETALAB-team/pyCaRM) (CApacity Resistance Model), a Python library for simulating the transient thermal response of borehole heat exchanger (BHE) systems.

The app lets you configure a ground/borehole simulation through a set of input tabs, run it, and explore the results interactively — no scripting required.

## Features

- **Single or multi-borehole fields** — parallel or series connection modes
- **Pipe configurations** — single U-tube, double U-tube, coaxial, helical
- **Ground stratification** and time-variable grout properties (soil moisture / irrigation)
- **Two boundary-condition modes**: fixed inlet temperature/flow schedule (calendar-based or from file), or heat-flux mode driven by building load + heat pump performance
- **Environmental input** from an uploaded Excel file (external temperature, solar radiation)
- **Interactive results**: a ground-layer temperature heatmap (radius vs. depth, viridis),
  a per-borehole cross-section view (shell/core/fluid vs. depth), plus time series and
  energy balance plots — each with a timestep slider
- **Session persistence** — save/load the full input configuration as JSON

## Installation

```bash
git clone https://github.com/alessiotollin99/pyCaRMstudio.git
cd pyCaRMstudio

# install the app and its dependencies, including pyCaRM-BHE from PyPI
pip install .
```

## Usage

```bash
streamlit run app.py
```

This opens the app in your browser. From there:

1. Choose a simulation mode (single or multi-BHE) and pipe configuration in the sidebar.
2. Upload the required input files (environmental data, and field layout for multi-BHE runs).
   If you upload nothing, the example files `input_env.xlsx` and `spacing.xlsx` from the app
   folder are used. Untick **Use example files when nothing is uploaded** in the sidebar to
   turn that off.
3. Fill in the input tabs (Ground, Borehole, Fluid, Environment, Simulation, Field Layout, Plant Schedule).
4. Click **Run simulation** and inspect the results tabs — **Ground** (ground-layer temperature
   heatmap), **Borehole** (per-BHE cross-section, one tab per borehole), **Time series**, and
   **Ground Energy**. Both the Ground and Borehole views have a timestep slider, rendered with a
   viridis colorscale.

Requires Python 3.11+ and pyCaRM-BHE 0.4.0+. If the full temperature history (`T_history`) of
a run would not fit in RAM, the app writes it to a `.npy` file under `results/` instead and
shows its path in place of the download button.
For multi-BHE fields, the Field Layout tab has an **FLS thermal interference (advanced)**
section: load aggregation (on by default, faster on long runs), the FLS image source (on by
default) and the FLS method (`sqrt` or `continuous`).
With load aggregation off (exact full superposition), the FLS responses of irregular fields
are cached in `results/fls_cache/`, so rerunning the same field reuses them instead of
recomputing. With load aggregation on, the cache is not used. The cache is never pruned;
delete that folder to free the disk space.
Results can differ from runs made with earlier pyCaRM-BHE versions (see the pyCaRM-BHE
changelog):
- 0.2.0 adds the FLS image source by default, and 0.2.2 corrects the FLS `sqrt` receiver radius.
- 0.3.0 uses coiled-pipe convection correlations for the Helical pipe, and fixes the laminar
  Nusselt number of every pipe type. The Borehole tab shows the Helical curvature diameter
  `Dw` and critical Reynolds number `Re_crit`.
- 0.4.0 turns on FLS load aggregation by default; multi-BHE results change slightly (well
  below 1 % of the FLS penalty). Untick it in the Field Layout tab for the previous results.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

`tests/test_app_smoke.py` drives the app end-to-end through Streamlit's `AppTest`
harness (uploads the example environmental file, runs a short Single-BHE
simulation, checks it completes) — the main guard against pyCaRM-BHE API drift.
`tests/test_config_io.py` covers the config save/load round-trip.
`tests/test_default_values.py` pins every input tab's rendered default
against the centralized values in `defaults.py`.

## Project structure

| File | Purpose |
|---|---|
| `app.py` | Main entry point — page layout, simulation wiring, and run logic |
| `ui_inputs.py` | Input tab rendering (ground, borehole, fluid, environment, simulation, field, plant schedule) |
| `ui_results.py` | Results tab rendering (plots and tables) |
| `tab_progress.py` | Numbered, checkmark-when-filled progress indicator for the input tabs |
| `defaults.py` | Default parameter values |
| `config_io.py` | Save/load session configuration as JSON |

## License

[MIT](LICENSE)
