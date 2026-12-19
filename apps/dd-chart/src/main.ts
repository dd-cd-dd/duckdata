import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { fontsSettled } from "./font";
import { palette } from "./palette";

// app.css mixes every neutral from these two.
const root = document.documentElement.style;
root.setProperty("--palette-page", palette.page_background);
root.setProperty("--palette-ink", palette.font_color);

await fontsSettled();
mount(App, { target: document.body });
