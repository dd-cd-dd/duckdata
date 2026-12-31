import { countryName } from "../data";
import { UK, groupBy, type Clients, type Tied } from "./load";

// The rows of the chart and of its table: a country each, whose dots stand in one order.

/** A country with fewer dots than this goes into the last row with the others. */
const LEAST = 3;

/**
 * The dots named in words, by LEI, the first to be named first: entities whose name as a client does
 * not give the parent away. Each was checked on 2026-12-30: the match, and a maintained record of
 * the parent. The names are the clients', shortened. TSB and Royal Mail are not to be named: GLEIF
 * is behind on who owns them, as the words under the table say.
 */
const LABELS: ReadonlyMap<string, string> = new Map([
  ["2138003TS48MQKF4BZ29", "Sky"],
  ["213800U2NC79HDGLZN36", "Costa"],
  ["213800CXN8LM8K6KSO69", "Turner & Townsend"],
  ["213800LXYGUXTTAINM18", "Worldpay"],
  ["213800NQJL1VZTN9LT76", "AvantiGas"],
  ["529900L2VE933OFI2F20", "Npower"],
  ["391200AOSWDN6RZYHH77", "Bauer Radio"],
  ["213800E8KX2VV9YDY362", "Gatwick Airport"],
  ["213800GDOZ69M2MH5M92", "Belfast International Airport"],
  ["213800DEH9V24XYGFR32", "Berendsen"],
  ["529900UXC0JKHW4Q8Z02", "Chivas Brothers"],
  ["529900201VGYOC11PH23", "BOC"],
  ["213800NL959TIJV5FK66", "Certas Energy"],
  ["635400WQNGBXSMPLKR56", "CPI Mortars"],
  ["2138009XPGT1SFZP6I32", "Northern Gas Networks"],
  ["2138001E66EELTE7Y904", "ARM Holdings"],
  ["213800XAVGIENUXICI65", "Lucozade Ribena Suntory"],
  ["21380085VKJ5NICZBA52", "Scottish Power"],
  ["21380063X6HBZ4L2WX83", "Bio Products Laboratory"],
  ["213800R9N5F2WRMGTR50", "Greene King"],
  ["213800U9PYCRT9ZUJ626", "Skyscanner"],
  ["529900AS3HNWEOOCB445", "Eddie Stobart"],
  ["213800VJJHJBS7YXS735", "Interconnector"],
  ["213800ANK59AYB612F23", "Intact Insurance"],
  ["5493009S3QNCIJJ2FU37", "Tetra Pak"],
  ["213800WSGIIZCXF1P572", "Jaguar Land Rover"],
  ["213800S19K36OUQLB824", "Accord Healthcare"],
  ["213800US9383EPR22Q63", "Metroline"],
  ["213800NB8G5VRT1DXC91", "London Metal Exchange"],
  ["2138009CAEGO41Q6HB61", "Aldermore Bank"],
  ["21380057TNFLXPXBIP34", "Ithaca Energy"],
  ["549300OQHYGBN8W1QP06", "World First"],
  ["2138004K8CA82CHUFA25", "British Sugar"],
  ["213800NISCV8CQI6LW27", "Virgin Money"],
  ["JPO68XMABX4DR21BNE65", "EE"],
  ["549300OLXJ4Y010LOT34", "Coutts"],
  ["213800PCGWGORUQKMI06", "ViiV Healthcare"],
]);

export interface CountryRow {
  /** The country's code, or "" for the small ones together. */
  readonly code: string;
  readonly name: string;
  /** Its entities: those named as clients lately first, and those named in words first in each part. */
  readonly dots: readonly Tied[];
  /** Its entities named in words, the first to be named first. */
  readonly labels: readonly { readonly dot: Tied; readonly client: string }[];
}

/** The rows: the United Kingdom, then the countries abroad with most dots, then the rest as one. */
export function rowsOf(clients: Clients): CountryRow[] {
  const order = [...LABELS.keys()];
  const rank = (t: Tied): number => (LABELS.has(t.lei) ? order.indexOf(t.lei) : order.length);
  const row = (code: string, name: string, entities: readonly Tied[]): CountryRow => ({
    code,
    name,
    dots: entities.toSorted(
      (a, b) =>
        Number(b.recent) - Number(a.recent) ||
        rank(a) - rank(b) ||
        a.parent.name.localeCompare(b.parent.name, "en-GB") ||
        a.clients[0].client.localeCompare(b.clients[0].client, "en-GB"),
    ),
    labels: entities
      .toSorted((a, b) => rank(a) - rank(b))
      .flatMap((dot) => {
        const client = LABELS.get(dot.lei);
        return client === undefined ? [] : [{ dot, client }];
      }),
  });
  const abroad = [...groupBy(clients.abroad, (t) => t.parent.country)]
    .map(([code, entities]) => row(code, countryName(code), entities))
    .toSorted((a, b) => b.dots.length - a.dots.length || a.name.localeCompare(b.name, "en-GB"));
  const small = abroad.filter((r) => r.dots.length < LEAST);
  return [
    row(UK, countryName(UK), clients.home),
    ...abroad.filter((r) => r.dots.length >= LEAST),
    ...(small.length === 0
      ? []
      : [
          row(
            "",
            `${String(small.length)} other countries`,
            small.flatMap((r) => r.dots),
          ),
        ]),
  ];
}
