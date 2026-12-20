import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { fontsSettled } from "./font";
import { palette } from "./palette";

// The ground and the ink of every chart; app.css mixes the neutrals from them.
const root = document.documentElement.style;
root.setProperty("--palette-ground", palette.chart_background);
root.setProperty("--palette-ink", palette.font_color);

await fontsSettled();
mount(App, { target: document.body });
