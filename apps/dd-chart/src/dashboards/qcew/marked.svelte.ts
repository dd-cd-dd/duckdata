import { palette } from "../../palette";

/**
 * The state the reader marked in the state pay chart, by two-digit FIPS code ("" for none). Every
 * chart of states or counties below it marks the same one.
 */
export const marked = $state({ state: "" });

/** Its colour in every chart that draws it in one: yellow, clear of both arms of the change ramp. */
export const MARKED = palette.categorical[1];
