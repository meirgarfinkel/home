// SPDX-License-Identifier: AGPL-3.0-or-later
import "@home/design/base.css";
import "./app.css";
import { applyTheme } from "@home/design";
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import { savedTheme } from "./theme.ts";

applyTheme(savedTheme());
createRoot(document.getElementById("root")!).render(<App />);
