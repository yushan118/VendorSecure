import { createTheme } from "@mui/material/styles";

// Colours follow the MIT207 prototype. Text/background pairs meet WCAG 2.2 AA contrast (NFR3).
export const BAND_COLOURS = {
  low: { fg: "#1B6B4A", bg: "#E7F5EE" },
  medium: { fg: "#245B8E", bg: "#E8F0F7" },
  high: { fg: "#8A5207", bg: "#FCF1E0" },
  critical: { fg: "#A12F1C", bg: "#FBEAE7" },
};

export default createTheme({
  palette: {
    primary: { main: "#101A2E" },
    secondary: { main: "#1F8C7E" },
    background: { default: "#F5F6FA" },
    text: { primary: "#101A2E", secondary: "#48536B" },
  },
  typography: { fontFamily: '"IBM Plex Sans","Liberation Sans",system-ui,sans-serif' },
  components: {
    MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { minHeight: 40, textTransform: "none", fontWeight: 600 } } },
    MuiIconButton: { styleOverrides: { root: { minWidth: 40, minHeight: 40 } } },
  },
});
