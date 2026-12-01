import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography } from "@mui/material";
import { api } from "../api.js";

export default function AuditLog() {
  const [rows, setRows] = useState([]);
  const [filters, setFilters] = useState({ actor: "", action: "", date_from: "", date_to: "" });
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v)).toString();
    try { setRows((await api.get(`/audit-log/${qs ? `?${qs}` : ""}`)).results); } catch (e) { setError(e.message); }
  }, [filters]);

  useEffect(() => { load(); }, []); // initial load; later loads use the Apply button
  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.value });

  return (
    <Box>
      <Typography variant="h5" component="h2" sx={{ fontWeight: 700, mb: 2 }}>Audit log (read only)</Typography>
      <Box sx={{ display: "flex", gap: 2, mb: 2, flexWrap: "wrap" }}>
        <TextField label="Actor email" size="small" value={filters.actor} onChange={set("actor")} />
        <TextField label="Action" size="small" value={filters.action} onChange={set("action")} placeholder="e.g. playbook_approved" />
        <TextField label="From" type="date" size="small" InputLabelProps={{ shrink: true }} value={filters.date_from} onChange={set("date_from")} />
        <TextField label="To" type="date" size="small" InputLabelProps={{ shrink: true }} value={filters.date_to} onChange={set("date_to")} />
        <Button variant="contained" onClick={load}>Apply</Button>
      </Box>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      <TableContainer component={Paper}>
        <Table size="small" aria-label="Audit log">
          <TableHead><TableRow><TableCell>Time (UTC)</TableCell><TableCell>Actor</TableCell><TableCell>Action</TableCell><TableCell>Record</TableCell></TableRow></TableHead>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.id}>
                <TableCell>{r.created_at.replace("T", " ").slice(0, 19)}</TableCell><TableCell>{r.actor}</TableCell>
                <TableCell sx={{ fontFamily: "monospace" }}>{r.action}</TableCell><TableCell>{r.entity_type} {r.entity_id.slice(0, 8)}</TableCell>
              </TableRow>
            ))}
            {rows.length === 0 && <TableRow><TableCell colSpan={4}>No entries match.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  );
}
