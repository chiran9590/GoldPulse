
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import MainLayout from "./layout/MainLayout";

import Dashboard from "./pages/Dashboard";
import LiveMarketsPage from "./pages/LiveMarketsPage";
import EconomicFactors from "./pages/EconomicFactors";
import GlobalNews from "./pages/GlobalNews";
import MarketInsightsPage from "./pages/MarketInsightsPage";
import Predictions from "./pages/Predictions";
import HistoricalPatterns from "./pages/HistoricalPatterns";
import XAUUSD from "./pages/XAUUSD";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/markets" element={<LiveMarketsPage />} />
          <Route path="/factors" element={<EconomicFactors />} />
          <Route path="/news" element={<GlobalNews />} />
          <Route path="/insights" element={<MarketInsightsPage />} />
          <Route path="/predictions" element={<Predictions />} />
          <Route path="/patterns" element={<HistoricalPatterns />} />
          <Route path="/xauusd" element={<XAUUSD />} />
          <Route path="/training" element={<Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
