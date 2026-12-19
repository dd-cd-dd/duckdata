import { mount } from "svelte";
import App from "./App.svelte";
import "./app.css";
import { fontsSettled } from "./font";

await fontsSettled();
mount(App, { target: document.body });
