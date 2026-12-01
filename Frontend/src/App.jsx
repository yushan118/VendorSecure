import { useCallback, useEffect, useState } from "react";
import { AppBar, Alert, Box, Button, Tab, Tabs, Toolbar, Typography } from "@mui/material";
import { setToken, setUnauthorizedHandler } from "./api.js";
import Login from "./pages/Login.jsx";
import Queue from "./pages/Queue.jsx";
import AuditLog from "./pages/AuditLog.jsx";
import VendorPortal from "./pages/VendorPortal.jsx";

export default function App() {
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState("queue");
  const [notice, setNotice] = useState("");

  const signOut = useCallback((message = "") => {
    setToken(null);
    setUser(null);
    setTab("queue");
    setNotice(message);
  }, []);

  useEffect(() => { setUnauthorizedHandler(() => signOut("Your session expired. Please sign in again.")); }, [signOut]);

  const handleLogin = (resp) => { setToken(resp.access); setUser(resp.user); setNotice(""); };

  if (!user) return <Login onLogin={handleLogin} notice={notice} />;

  const canSeeAudit = user.role === "ciso" || user.role === "admin";
  return (
    <Box>
      <AppBar position="static" color="primary">
        <Toolbar sx={{ gap: 2, flexWrap: "wrap" }}>
          <Typography variant="h6" component="h1" sx={{ fontWeight: 700 }}>VendorSecure</Typography>
          <Box sx={{ flexGrow: 1 }} />
          <Typography variant="body2">{user.email} ({user.role})</Typography>
          <Button color="inherit" onClick={() => signOut()}>Sign out</Button>
        </Toolbar>
      </AppBar>
      <Box sx={{ maxWidth: 1200, mx: "auto", p: 3 }}>
        {user.role === "vendor" ? (
          <VendorPortal />
        ) : (
          <>
            <Tabs value={tab} onChange={(_, v) => setTab(v)} aria-label="Sections" sx={{ mb: 2 }}>
              <Tab value="queue" label="Vendor queue" />
              {canSeeAudit && <Tab value="audit" label="Audit log" />}
            </Tabs>
            {notice && <Alert severity="info" sx={{ mb: 2 }}>{notice}</Alert>}
            {tab === "queue" && <Queue role={user.role} />}
            {tab === "audit" && canSeeAudit && <AuditLog />}
          </>
        )}
      </Box>
    </Box>
  );
}
