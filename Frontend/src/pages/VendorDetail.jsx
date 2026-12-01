import { useCallback, useEffect, useState } from "react";
import {
  Alert, Box, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, Drawer, FormControlLabel,
  IconButton, MenuItem, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography,
} from "@mui/material";
import { api } from "../api.js";
import { BandChip, Trace } from "../components.jsx";

const FACTOR_LABELS = {
  control_compliance: "Control compliance", evidence: "Evidence currency", timeliness: "Assessment timeliness",
  data_tier: "Data access tier", breach: "Validated breach",
};

export default function VendorDetail({ vendorId, role, onClose, onChanged }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [overriding, setOverriding] = useState(false);
  const [reason, setReason] = useState("");
  const [breachDialog, setBreachDialog] = useState(null);   // {mode: "report"} or {mode: "review", item}

  const load = useCallback(async () => {
    if (!vendorId) return;
    setError("");
    try { setData(await api.get(`/vendors/${vendorId}/`)); } catch (e) { setError(e.message); }
  }, [vendorId]);

  useEffect(() => { setData(null); setOverriding(false); setReason(""); load(); }, [load]);

  const decide = async (kind) => {
    setError("");
    try {
      await api.post(`/playbook-executions/${data.execution_id}/${kind}/`, kind === "override" ? { reason } : undefined);
      setOverriding(false); setReason("");
      await load(); onChanged();
    } catch (e) { setError(e.message); }
  };

  const isAnalyst = role === "analyst";
  const awaiting = data && data.needs_action;
  return (
    <Drawer anchor="right" open={Boolean(vendorId)} onClose={onClose} PaperProps={{ sx: { width: 520, maxWidth: "100%", p: 3 } }}>
      <Box sx={{ display: "flex", alignItems: "flex-start", mb: 2 }}>
        <Box sx={{ flexGrow: 1 }}>
          <Typography variant="h5" component="h2" sx={{ fontWeight: 700 }}>{data ? data.name : "Loading"}</Typography>
          {data && <Typography color="text.secondary">{data.category} · Tier {data.data_access_tier}</Typography>}
        </Box>
        <IconButton aria-label="Close panel" onClick={onClose}>✕</IconButton>
      </Box>
      {error && <Alert severity="error" sx={{ mb: 2 }} role="alert">{error}</Alert>}

      {data && (
        <>
          {awaiting && (
            <Alert severity="error" icon={false} sx={{ mb: 3, border: "1.5px solid #A12F1C" }}>
              <Typography sx={{ fontWeight: 700, mb: 0.5 }}>Action required</Typography>
              <Typography variant="body2" sx={{ mb: 1.5 }}>
                The {data.playbook} playbook is waiting for a decision. Approve to continue, or override if the trigger fired incorrectly.
              </Typography>
              {isAnalyst ? (
                <>
                  <Box sx={{ display: "flex", gap: 1 }}>
                    <Button variant="contained" color="error" fullWidth onClick={() => decide("approve")}>Approve escalation</Button>
                    <Button variant="outlined" color="error" fullWidth onClick={() => setOverriding((v) => !v)}>Override</Button>
                  </Box>
                  {overriding && (
                    <Box sx={{ mt: 1.5 }}>
                      <TextField label="Reason for override (required)" value={reason} onChange={(e) => setReason(e.target.value)}
                        multiline minRows={2} fullWidth />
                      <Button sx={{ mt: 1 }} variant="contained" color="primary" onClick={() => decide("override")}>Submit override</Button>
                    </Box>
                  )}
                </>
              ) : <Typography variant="body2">Only an analyst can approve or override.</Typography>}
            </Alert>
          )}

          <Typography variant="overline" color="text.secondary">Risk score</Typography>
          <Box sx={{ mb: 1 }}><BandChip band={data.band} score={data.score} /></Box>
          <Table size="small" sx={{ mb: 3 }} aria-label="Score breakdown">
            <TableHead><TableRow><TableCell>Factor</TableCell><TableCell>Points</TableCell><TableCell>Detail</TableCell></TableRow></TableHead>
            <TableBody>
              {Object.entries(data.breakdown).map(([k, f]) => (
                <TableRow key={k}><TableCell>{FACTOR_LABELS[k] || k}</TableCell><TableCell>{f.points} / {f.max}</TableCell><TableCell>{f.detail}</TableCell></TableRow>
              ))}
              <TableRow><TableCell sx={{ fontWeight: 700 }}>Total</TableCell><TableCell sx={{ fontWeight: 700 }}>{data.score} / 100</TableCell>
                <TableCell>Rule version {data.rule_version ?? "n/a"}</TableCell></TableRow>
            </TableBody>
          </Table>

          <Typography variant="overline" color="text.secondary">Playbook execution log</Typography>
          {data.executions.length === 0 && <Typography variant="body2" sx={{ mb: 3 }}>No playbook runs yet.</Typography>}
          {data.executions.slice(0, 2).map((ex) => (
            <Box key={ex.id} sx={{ mb: 2 }}>
              <Typography variant="body2" sx={{ mb: 0.5 }}>{ex.playbook}: {ex.status.replace("_", " ")}{ex.decision ? ` (${ex.decision})` : ""}</Typography>
              <Trace entries={ex.trace} />
            </Box>
          ))}

          <Box sx={{ display: "flex", alignItems: "center", mt: 2 }}>
            <Typography variant="overline" color="text.secondary" sx={{ flexGrow: 1 }}>Breach reports</Typography>
            {isAnalyst && <Button size="small" onClick={() => setBreachDialog({ mode: "report" })}>Add report</Button>}
          </Box>
          {data.breach_disclosures.length === 0 && <Typography variant="body2">None recorded.</Typography>}
          {data.breach_disclosures.map((b) => (
            <Box key={b.id} sx={{ display: "flex", alignItems: "center", gap: 1, py: 0.5 }}>
              <Typography variant="body2" sx={{ flexGrow: 1 }}>{b.reported_at}: {b.status.replace("_", " ")}</Typography>
              {isAnalyst && (b.status === "unverified" || b.status === "needs_info") &&
                <Button size="small" onClick={() => setBreachDialog({ mode: "review", item: b })}>Review</Button>}
            </Box>
          ))}
        </>
      )}
      <BreachDialog state={breachDialog} vendorId={vendorId} onClose={() => setBreachDialog(null)}
        onDone={async () => { setBreachDialog(null); await load(); onChanged(); }} />
    </Drawer>
  );
}

function BreachDialog({ state, vendorId, onClose, onDone }) {
  const [form, setForm] = useState({});
  const [error, setError] = useState("");
  useEffect(() => { setForm({ decision: "validated", basis: "", identity_confirmed: false, in_scope_and_recent: false }); setError(""); }, [state]);
  if (!state) return null;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const submit = async () => {
    setError("");
    try {
      if (state.mode === "report") await api.post("/breach-disclosures/", { vendor_id: vendorId, reported_at: form.reported_at, source_ref: form.source_ref || "" });
      else await api.patch(`/breach-disclosures/${state.item.id}/validate/`, form);
      onDone();
    } catch (e) {
      const failed = e.data && e.data.failed ? " " + e.data.failed.join(" ") : "";
      setError(e.message + failed);
    }
  };

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>{state.mode === "report" ? "Add breach report (starts as unverified)" : "Review breach report"}</DialogTitle>
      <DialogContent>
        {error && <Alert severity="error" sx={{ mb: 2 }} role="alert">{error}</Alert>}
        {state.mode === "report" ? (
          <>
            <TextField label="Report date" type="date" InputLabelProps={{ shrink: true }} fullWidth margin="normal" onChange={set("reported_at")} required />
            <TextField label="Source (URL or reference)" fullWidth margin="normal" onChange={set("source_ref")} />
          </>
        ) : (
          <>
            <TextField select label="Decision" value={form.decision} onChange={set("decision")} fullWidth margin="normal">
              <MenuItem value="validated">Validate</MenuItem><MenuItem value="rejected">Reject</MenuItem><MenuItem value="needs_info">Needs information</MenuItem>
            </TextField>
            {form.decision === "validated" && (
              <>
                <FormControlLabel control={<Checkbox checked={!!form.identity_confirmed} onChange={set("identity_confirmed")} />}
                  label="Vendor identity confirmed (legal name and domain match)" />
                <TextField select label="Evidence basis" value={form.basis} onChange={set("basis")} fullWidth margin="normal">
                  <MenuItem value="vendor_written_confirmation">Written vendor confirmation</MenuItem>
                  <MenuItem value="official_notice">Official or regulator notice</MenuItem>
                  <MenuItem value="two_independent_reports">Two independent reputable reports</MenuItem>
                </TextField>
                <FormControlLabel control={<Checkbox checked={!!form.in_scope_and_recent} onChange={set("in_scope_and_recent")} />}
                  label="Within the last 12 months and concerns the contracted service or data" />
              </>
            )}
            <TextField label={form.decision === "validated" ? "Note (optional)" : "Note (required)"} multiline minRows={2} fullWidth margin="normal" onChange={set("note")} />
          </>
        )}
      </DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button><Button variant="contained" onClick={submit}>Save</Button></DialogActions>
    </Dialog>
  );
}
