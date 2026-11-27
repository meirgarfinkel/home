// SPDX-License-Identifier: Apache-2.0
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../src/base.css";
import { StylePage } from "./StylePage.tsx";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <StylePage />
  </StrictMode>,
);
