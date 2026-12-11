// Static colour palettes shared by every dashboard: plain hex arrays for LayerChart's cRange or d3 scales.
// Add new palettes beside these, and reuse an existing one where it fits.

// Plotly's default "plotly" template, which its "presentation" template layers on without adding colours.
// Source: github.com/plotly/plotly.py plotly/package_data/templates/plotly.json
export const plotly = {
  // layout.colorway (px.colors.qualitative.Plotly)
  categorical: [
    "#636efa",
    "#ef553b",
    "#00cc96",
    "#ab63fa",
    "#ffa15a",
    "#19d3f3",
    "#ff6692",
    "#b6e880",
    "#ff97ff",
    "#fecb52",
  ],
  // colorscale.sequential: Plasma, evenly spaced, low to high
  sequential: [
    "#0d0887",
    "#46039f",
    "#7201a8",
    "#9c179e",
    "#bd3786",
    "#d8576b",
    "#ed7953",
    "#fb9f3a",
    "#fdca26",
    "#f0f921",
  ],
  // colorscale.diverging: PiYG, evenly spaced, neutral #f7f7f7 at the midpoint
  diverging: [
    "#8e0152",
    "#c51b7d",
    "#de77ae",
    "#f1b6da",
    "#fde0ef",
    "#f7f7f7",
    "#e6f5d0",
    "#b8e186",
    "#7fbc41",
    "#4d9221",
    "#276419",
  ],
} as const;
