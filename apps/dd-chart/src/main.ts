import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { TEXT, fontsSettled } from "./font";
import { palette } from "./palette";

// The background of every figure, and the ink of the whole page; app.css mixes the neutrals from them.
const root = document.documentElement.style;
root.setProperty("--figure-background", palette.figure_background);
root.setProperty("--palette-ink", palette.font_color);
root.setProperty("--axis-title-size", `${String(TEXT.axisTitle)}px`);
root.setProperty("--tick-size", `${String(TEXT.tick)}px`);
root.setProperty("--mark-label-size", `${String(TEXT.markLabel)}px`);

await fontsSettled();
mount(App, { target: document.body });
