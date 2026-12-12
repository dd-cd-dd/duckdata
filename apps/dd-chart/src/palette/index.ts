// Static palettes shared by every dashboard. Add new ones beside these; reuse one where it fits.

// Plotly's default template (its "presentation" template adds no colours): colorway, Plasma, PiYG.
// Source: github.com/plotly/plotly.py plotly/package_data/templates/plotly.json
export const plotly = {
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

export const plotlyGeo = { land: "#e5ecf6", subunit: "#ffffff" } as const;

// Neutral text and structure inks: the lake dashboard's text, axes, rules and surfaces.
export const ink = {
  primary: "#191919",
  secondary: "#666666",
  tinted: "#4d4d4d",
  axis: "#c2c2c2",
  hairline: "#e7e7e7",
  track: "#efefef",
  wash: "#f5f5f5",
  surface: "#ffffff",
  mixed: "#8c8c8c",
} as const;
