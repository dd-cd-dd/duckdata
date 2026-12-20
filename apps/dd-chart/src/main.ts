import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { fontsSettled } from "./font";
import { palette } from "./palette";

// The background of every figure, and the ink of the whole page; app.css mixes the neutrals from them.
const root = document.documentElement.style;
root.setProperty("--figure-background", palette.figure_background);
root.setProperty("--palette-ink", palette.font_color);

await fontsSettled();
mount(App, { target: document.body });
