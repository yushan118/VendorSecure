import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, FormControl, FormControlLabel, FormLabel, MenuItem, Paper, Radio, RadioGroup, TextField, Typography } from "@mui/material";
import { api } from "../api.js";

export default function VendorPortal() {
  const [a, setA] = useState(null);
  const [answers, setAnswers] = useState({});
  const [msg, setMsg] = useState(null);       // {severity, text}
  const [evType, setEvType] = useState("");
  const [expires, setExpires] = useState("");
  const [file, setFile] = useState(null);

  const load = useCallback(async () => {
    try { const d = await api.get("/me/assessment/"); setA(d); setAnswers(d.answers || {}); }
    catch (e) { setMsg({ severity: "error", text: e.message }); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const submitAnswers = async () => {
    setMsg(null);
    try {
      const r = await api.post(`/assessments/${a.id}/responses/`, { answers });
      setMsg({ severity: "success", text: `Submitted. ${r.controls_met} of ${r.controls_total} mandatory controls are marked Yes.` });
      load();
    } catch (e) { setMsg({ severity: "error", text: e.message }); }
  };

  const upload = async () => {
    setMsg(null);
    const form = new FormData();
    form.append("assessment_id", a.id);
    form.append("evidence_type", evType);
    if (expires) form.append("expires_on", expires);
    form.append("file", file);
    try { await api.upload("/evidence/", form); setMsg({ severity: "success", text: "Evidence uploaded." }); setFile(null); load(); }
    catch (e) { setMsg({ severity: "error", text: e.message }); }
  };

  if (!a) return msg ? <Alert severity={msg.severity}>{msg.text}</Alert> : <Typography>Loading</Typography>;
  const allAnswered = a.controls.every((c) => answers[c.key]);
  return (
    <Box>
      <Typography variant="h5" component="h2" sx={{ fontWeight: 700 }}>{a.vendor}: security assessment</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>Due {a.due_date}. Status: {a.status}.</Typography>
      {msg && <Alert severity={msg.severity} sx={{ mb: 2 }} role="alert">{msg.text}</Alert>}

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" component="h3" sx={{ mb: 1 }}>Mandatory controls</Typography>
        {a.controls.map((c) => (
          <FormControl key={c.key} sx={{ display: "block", mb: 1.5 }}>
            <FormLabel id={`l-${c.key}`}>{c.label}</FormLabel>
            <RadioGroup row aria-labelledby={`l-${c.key}`} value={answers[c.key] || ""} onChange={(e) => setAnswers({ ...answers, [c.key]: e.target.value })}>
              {["yes", "partial", "no"].map((v) => <FormControlLabel key={v} value={v} control={<Radio />} label={v.charAt(0).toUpperCase() + v.slice(1)} />)}
            </RadioGroup>
          </FormControl>
        ))}
        <Button variant="contained" disabled={!allAnswered} onClick={submitAnswers}>Submit answers</Button>
      </Paper>

      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" component="h3" sx={{ mb: 1 }}>Upload evidence</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>PDF, DOCX, XLSX, PNG or JPG, up to 10 MB.</Typography>
        <Box sx={{ display: "flex", gap: 2, flexWrap: "wrap", alignItems: "center" }}>
          <TextField select label="Evidence type" value={evType} onChange={(e) => setEvType(e.target.value)} size="small" sx={{ minWidth: 260 }}>
            {a.required_evidence.map((r) => <MenuItem key={r.key} value={r.key}>{r.label}</MenuItem>)}
          </TextField>
          <TextField label="Expiry date" type="date" size="small" InputLabelProps={{ shrink: true }} value={expires} onChange={(e) => setExpires(e.target.value)} />
          <Button component="label" variant="outlined">Choose file
            <input hidden type="file" accept=".pdf,.docx,.xlsx,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files[0] || null)} />
          </Button>
          <Typography variant="body2">{file ? file.name : "No file chosen"}</Typography>
          <Button variant="contained" disabled={!file || !evType} onClick={upload}>Upload</Button>
        </Box>
        {a.evidence.length > 0 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="subtitle2">Uploaded</Typography>
            {a.evidence.map((e) => <Typography key={e.id} variant="body2">{e.evidence_type.replace("_", " ")}{e.expires_on ? `, expires ${e.expires_on}` : ""}</Typography>)}
          </Box>
        )}
      </Paper>
    </Box>
  );
}
