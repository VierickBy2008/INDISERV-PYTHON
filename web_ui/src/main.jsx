import React from "react";
import ReactDOM from "react-dom/client";
import "./index.css";
import App from "./App.jsx";
import I18nProvider from "./i18n/index.jsx";
import { callApi } from "./lib/bridge";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <I18nProvider
      onLocalePersist={(code) => callApi("set_language", code)}
      onColorModePersist={(mode) => callApi("set_color_mode", mode)}
    >
      <App />
    </I18nProvider>
  </React.StrictMode>
);
