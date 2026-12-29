import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { TEXT, fontsSettled } from "./font";
import { palette } from "./palette";

// The background of every figure, its ink and the page's, each for a light and a dark system; app.css
// mixes the neutrals from them.
const root = document.documentElement.style;
const inks = `light-dark(${palette.font_color}, ${palette.dark.font_color})`;
root.setProperty(
  "--figure-background",
  `light-dark(${palette.figure_background}, ${palette.dark.figure_background})`,
);
root.setProperty("--palette-ink", inks);
root.setProperty("--page-ink", inks);
root.setProperty("--axis-title-size", `${String(TEXT.axisTitle)}px`);
root.setProperty("--tick-size", `${String(TEXT.tick)}px`);
root.setProperty("--mark-label-size", `${String(TEXT.markLabel)}px`);

await fontsSettled();
mount(App, { target: document.body });
