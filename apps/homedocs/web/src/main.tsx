// SPDX-License-Identifier: AGPL-3.0-or-later
import "@home/design/base.css";
import "./app.css";
import { applyTheme, savedTheme } from "@home/design";
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";

applyTheme(savedTheme("HomeDocs"));
createRoot(document.getElementById("root")!).render(<App />);
