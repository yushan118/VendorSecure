import { useState } from "react";
import { Alert, Box, Button, Paper, TextField, Typography } from "@mui/material";
import { api } from "../api.js";

export default function Login({ onLogin, notice }) {
  const [step, setStep] = useState("password");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [mfaToken, setMfaToken] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (step === "password") {
        const resp = await api.post("/auth/login/", { email, password });
        if (resp.mfa_required) { setMfaToken(resp.mfa_token); setStep("code"); }
        else onLogin(resp);
      } else {
        onLogin(await api.post("/auth/mfa/verify/", { mfa_token: mfaToken, code }));
      }
    } catch (e) {
      setError(e.message);
      if (step === "code" && e.status === 401 && /expired/i.test(e.message)) setStep("password");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", bgcolor: "primary.main", p: 2 }}>
      <Paper component="form" onSubmit={submit} sx={{ width: 400, maxWidth: "100%", p: 4 }}>
        <Typography variant="h5" component="h1" sx={{ fontWeight: 700, mb: 0.5 }}>VendorSecure</Typography>
        <Typography color="text.secondary" sx={{ mb: 3 }}>
          {step === "password" ? "Sign in to your workspace" : "Enter the 6-digit code from your authenticator app"}
        </Typography>
        {notice && <Alert severity="info" sx={{ mb: 2 }}>{notice}</Alert>}
        {error && <Alert severity="error" sx={{ mb: 2 }} role="alert">{error}</Alert>}
        {step === "password" ? (
          <>
            <TextField label="Work email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              autoComplete="username" required fullWidth margin="normal" />
            <TextField label="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password" required fullWidth margin="normal" />
          </>
        ) : (
          <TextField label="Authentication code" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            inputProps={{ inputMode: "numeric", maxLength: 6, autoComplete: "one-time-code" }}
            required fullWidth margin="normal" autoFocus />
        )}
        <Button type="submit" variant="contained" fullWidth disabled={busy} sx={{ mt: 2 }}>
          {step === "password" ? "Continue" : "Verify and sign in"}
        </Button>
      </Paper>
    </Box>
  );
}
