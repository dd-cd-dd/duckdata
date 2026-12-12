/**
 * The state the reader follows, by state_fips ("" for none): one choice, set by either chart that
 * has a "Follow a state" menu and kept by both.
 */
export const follow = $state({ fips: "" });
