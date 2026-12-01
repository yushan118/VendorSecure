import { useCallback, useEffect, useState } from "react";
import { Alert, Box, Button, Chip, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from "@mui/material";
import { api } from "../api.js";
import { BandChip } from "../components.jsx";
import VendorDetail from "./VendorDetail.jsx";

export default function Queue({ role }) {
  const [rows, setRows] = useState([]);
  const [onlyNeedsAction, setOnlyNeedsAction] = useState(false);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try { setRows((await api.get(`/vendors/${onlyNeedsAction ? "?needs_action=1" : ""}`)).results); }
    catch (e) { setError(e.message); }
  }, [onlyNeedsAction]);

  useEffect(() => { load(); }, [load]);

  const waiting = rows.filter((r) => r.needs_action).length;
  return (
    <Box>
      <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 2, flexWrap: "wrap" }}>
        <Typography variant="h5" component="h2" sx={{ fontWeight: 700 }}>Vendor risk queue</Typography>
        <Box sx={{ flexGrow: 1 }} />
        <Chip label="All" color={onlyNeedsAction ? "default" : "primary"} onClick={() => setOnlyNeedsAction(false)} />
        <Chip label="Needs action" color={onlyNeedsAction ? "primary" : "default"} onClick={() => setOnlyNeedsAction(true)} />
      </Box>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {!onlyNeedsAction && waiting > 0 && <Alert severity="warning" sx={{ mb: 2 }}>{waiting} item(s) are waiting for an analyst decision.</Alert>}
      <TableContainer component={Paper}>
        <Table aria-label="Vendor risk queue">
          <TableHead>
            <TableRow>
              <TableCell>Vendor</TableCell><TableCell>Category</TableCell><TableCell>Risk score</TableCell>
              <TableCell>Active playbook</TableCell><TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((r) => (
              <TableRow key={r.id} hover onClick={() => setSelected(r.id)} sx={{ cursor: "pointer", bgcolor: r.needs_action ? "#FFFBF6" : undefined }}>
                <TableCell sx={{ fontWeight: 600 }}>{r.name}</TableCell>
                <TableCell>{r.category}</TableCell>
                <TableCell><BandChip band={r.band} score={r.score} /></TableCell>
                <TableCell sx={{ fontFamily: "monospace" }}>{r.playbook || "None"}</TableCell>
                <TableCell align="right">
                  <Button size="small" variant={r.needs_action ? "contained" : "outlined"} color={r.needs_action ? "error" : "primary"}
                    onClick={(e) => { e.stopPropagation(); setSelected(r.id); }}>
                    {r.needs_action && role === "analyst" ? "Approve action" : "Review"}
                  </Button>
                </TableCell>
              </TableRow>
            ))}
            {rows.length === 0 && <TableRow><TableCell colSpan={5}>No vendors to show.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </TableContainer>
      <VendorDetail vendorId={selected} role={role} onClose={() => setSelected(null)} onChanged={load} />
    </Box>
  );
}
