import { Chip } from "@mui/material";
import { BAND_COLOURS } from "./theme.js";

export function BandChip({ band, score }) {
  const c = BAND_COLOURS[band] || BAND_COLOURS.low;
  const label = `${score} ${band.charAt(0).toUpperCase()}${band.slice(1)}`;
  return <Chip label={label} size="small" sx={{ bgcolor: c.bg, color: c.fg, fontWeight: 700 }} />;
}

// Ledger-style trace: plain-language steps with time and type (US03, accountability by design).
export function Trace({ entries }) {
  const colour = { trigger: "#E2A85E", action: "#7FE3D3", hold: "#F4C95D", decision: "#9BD0FF" };
  return (
    <pre style={{ background: "#0D1526", color: "#E7ECF7", padding: 16, borderRadius: 8, fontSize: 13,
      whiteSpace: "pre-wrap", margin: 0, fontFamily: '"IBM Plex Mono","Liberation Mono",monospace' }}>
      {entries.map((e, i) => (
        <div key={i} style={{ marginBottom: 6 }}>
          <span style={{ color: "#8FA0C2" }}>{e.t.slice(11, 16)} </span>
          <span style={{ color: colour[e.type] || "#E7ECF7", fontWeight: 700 }}>{e.type.toUpperCase().padEnd(9)}</span>
          {e.desc}
        </div>
      ))}
    </pre>
  );
}
