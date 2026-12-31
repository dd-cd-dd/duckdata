/** One of the groups the section offers. */
export interface GroupChoice {
  readonly id: string;
  /** The name of its button. */
  readonly label: string;
  /** The LEI of the entity at its head. */
  readonly head: string;
  /**
   * Its hubs worth a name in the drawing, most telling first, the head always the first: LEI and a
   * short form of the name in names.ts. "{n}" is how many entities are directly under it.
   */
  readonly names: readonly (readonly [lei: string, name: string])[];
  /** The short name of the entity at the end of its longest chain. */
  readonly deepest: readonly [lei: string, name: string];
}

// Six groups that differ in shape. They were chosen by hand from the publish of 2026-12-30: how each
// is drawn, and every number said of it, comes from the lake.
export const GROUPS = [
  {
    id: "standard-chartered",
    label: "Standard Chartered",
    head: "U4LOSYZ7YG4W3S5F2G91",
    names: [
      ["U4LOSYZ7YG4W3S5F2G91", "Standard Chartered PLC"],
      ["RILFO74KP1CM8P6PCT96", "Standard Chartered Bank"],
      ["549300UK08VZ74VVTM54", "Marina Leasing: {n} shipping companies"],
      ["549300H0573M4OZK5T30", "SC Ventures"],
      ["X5AV1MBDXGRPX5UGMX13", "Bank (Hong Kong)"],
      ["549300N7Q0L1X2GE5967", "Holdings (Africa)"],
      ["984500D52HFU4C89E639", "Funds VCC"],
      ["549300JTJBG2QBI8KD48", "Bank Malaysia"],
    ],
    deepest: ["549300QAYFK0267GSJ26", "Sky Harmony Holdings"],
  },
  {
    id: "siemens",
    label: "Siemens",
    head: "W38RGI023J3WT1HWRP32",
    names: [
      ["W38RGI023J3WT1HWRP32", "Siemens AG"],
      ["529900QBVWXMWANH7H45", "Siemens Healthineers"],
      ["529900K7OT8W30JJ6420", "Siemens Fonds Invest"],
      ["335800HJQJFZ3CJLJ709", "Siemens Ltd, India"],
      ["549300UH7BVBKD5YOZ81", "Grupo Siemens, Mexico"],
      ["549300IIO4TTC5QH7V41", "Siemens Industry, US"],
    ],
    deepest: ["549300II9ZNGPORK2W30", "Siemens Healthcare Diagnostics"],
  },
  {
    id: "bank-of-america",
    label: "Bank of America",
    head: "9DJT3UXIJIZJI4WXO774",
    names: [
      ["9DJT3UXIJIZJI4WXO774", "Bank of America Corporation"],
      ["B4TYDEB6GKMZO031MB27", "Bank of America, N.A.: {n} directly under it"],
      ["5493006EKCCSLNE7N577", "Rock Creek Group"],
      ["549300J8H1BYG1YAFY05", "Merrill Lynch International"],
      ["5493006I8II6SWXO0J54", "Countrywide Financial"],
      ["KICLUKNX9RFGEJXSJP27", "NB Holdings"],
    ],
    deepest: ["54930028LXFKB4GR0K72", "Riga Fund"],
  },
  {
    id: "berkshire-hathaway",
    label: "Berkshire Hathaway",
    head: "5493000C01ZX7D35SD85",
    names: [
      ["5493000C01ZX7D35SD85", "Berkshire Hathaway Inc."],
      ["0XOOAY5P5J7Q734SEC89", "Precision Castparts"],
      ["549300JD0S5IZJE9LY15", "Berkshire Hathaway Energy"],
      ["25490048BWQX1WZUAN47", "National Indemnity"],
      ["2138009J99K1RG6E5925", "Northern Powergrid"],
      ["391200QTD6VW5OOK0Z35", "General Reinsurance AG"],
      ["549300JTFZLQ1WTTF509", "BHE Renewables"],
      ["549300CROC666420D051", "Shaw Industries"],
      ["894500Q2LWHBQ5J6NL54", "IMC"],
      ["5493002GITVYZ5SCYG09", "Richline Group"],
    ],
    deepest: ["213800MP2MAHFMJB4438", "Northern Electric Finance"],
  },
  {
    id: "legal-and-general",
    label: "Legal & General",
    head: "213800JH9QQWHLO99821",
    names: [
      ["213800JH9QQWHLO99821", "Legal & General Group PLC"],
      ["213800FCHCNERLM1G641", "Assurance (Pensions Management)"],
      ["213800HPABKMZWEIP107", "UCITS ETF PLC"],
      ["213800DT2WNEKA1D6624", "LGIM (Ireland) Risk Management"],
      ["549300AJXEFOY444EO24", "Unit Trust Managers"],
      ["2138006W11LXEOWV1F46", "L&G ICAV"],
      ["2138002648S3UIVMGO89", "L&G SICAV"],
      ["213800B6FLPJHQJ9N688", "Multi-Index Funds"],
    ],
    deepest: ["21380017N1VVS6LC7V69", "Future World Global Opportunities"],
  },
  {
    id: "carne",
    label: "Carne, a fund manager",
    head: "529900EDAVMMWRBDGI31",
    names: [
      ["529900EDAVMMWRBDGI31", "Carne Global Fund Managers"],
      ["529900Z4KHHLU1O6Q459", "iCapital"],
      ["529900DSTHW0P3WHHQ48", "S64 AltoFlex IV"],
      ["549300MY95YB1HVJW417", "Athora Lux Invest"],
      ["222100EISQG6K3T66A98", "Matthews Asia"],
      ["5493006ABEDTBBJXLU40", "Redwheel"],
      ["2138008LDQ13234VTC52", "Columbia Threadneedle"],
      ["549300JE1UVY3LOXWX14", "Swiss Re Funds"],
      ["254900RR7YURI37JNS56", "Apollo"],
    ],
    deepest: ["21380012XH3WOKJOYQ92", "CT (Lux) Sustainable Opportunities"],
  },
] as const satisfies readonly GroupChoice[];
export type GroupId = (typeof GROUPS)[number]["id"];
