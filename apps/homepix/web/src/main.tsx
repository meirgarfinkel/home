// SPDX-License-Identifier: AGPL-3.0-or-later
import "@home/design/base.css";
import "./app.css";
import { applyTheme, savedTheme } from "@home/design";
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import { stopPageZoom } from "./pageZoom.ts";

applyTheme(savedTheme("HomePix"));
stopPageZoom(document);
createRoot(document.getElementById("root")!).render(<App />);
