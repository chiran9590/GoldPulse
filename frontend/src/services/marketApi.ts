import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 15000,
});

export interface MarketDataState {
  status: string;
  as_of: string;
  source: string;
  age_seconds: number;
}

export interface GoldSpot {
  symbol: string;
  price: number;
  currency: string;
  unit: string;
  updated_at: string;
  data_state: MarketDataState;
  source: string;
}

export interface GoldCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  observations: number;
  expected_observations?: number;
  complete?: boolean;
}

export interface GoldCandlesResponse {
  symbol: string;
  interval: string;
  candles: GoldCandle[];
  count: number;
  source: string;
  data_state: MarketDataState;
  coverage_seconds: number;
}

export interface DXYSpot {
  symbol: string;
  name: string;
  price: number;
  currency: string;
  updated_at: string;
  data_state: MarketDataState;
  source: string;
}

export interface DXYCandlesResponse {
  symbol: string;
  interval: string;
  candles: GoldCandle[];
  count: number;
  source: string;
  data_state: MarketDataState;
  coverage_seconds: number;
}

export const getGoldSpot = async (): Promise<GoldSpot> => {
  const response = await API.get("/api/market/spot/xauusd");
  return response.data;
};

export const getGoldCandles = async (
  interval: 60 | 240,
  hours = 24
): Promise<GoldCandlesResponse> => {
  const response = await API.get("/api/market/candles/xauusd", {
    params: { interval, hours },
  });

  return response.data;
};

export const getDXYSpot = async (): Promise<DXYSpot> => {
  const response = await API.get("/api/market/spot/dxy");
  return response.data;
};

export const getDXYCandles = async (
  interval: 60 | 240,
  hours = 24
): Promise<DXYCandlesResponse> => {
  const response = await API.get("/api/market/candles/dxy", {
    params: { interval, hours },
  });

  return response.data;
};

export interface EconomicIndicator {
  key: string;
  name: string;
  series_id: string;
  unit: string;
  value: number | null;
  previous_value: number | null;
  change: number | null;
  observation_date: string | null;
  status: "available" | "unavailable" | "error";
  error?: string;
}

export interface EconomicIndicatorsResponse {
  source: string;
  indicators: EconomicIndicator[];
}

export const getEconomicIndicators =
  async (): Promise<EconomicIndicatorsResponse> => {
    const response = await API.get("/api/economic/indicators");
    return response.data;
  };

export interface EconomicObservation {
  time: string;
  value: number;
}

export interface EconomicHistoryResponse {
  key: string;
  name: string;
  series_id: string;
  unit: string;
  source: string;
  count: number;
  observations: EconomicObservation[];
}

export const getEconomicHistory = async (
  key: string,
  limit = 120
): Promise<EconomicHistoryResponse> => {
  const response = await API.get(`/api/economic/history/${key}`, {
    params: { limit },
  });

  return response.data;
};

export interface CpiInflationResponse {
  name: string;
  status: "available" | "unavailable";
  inflation_rate: number | null;
  current_cpi: number | null;
  previous_cpi: number | null;
  current_date: string | null;
  comparison_date: string | null;
  source: string;
  message?: string;
}

export const getCpiInflation = async (): Promise<CpiInflationResponse> => {
  const response = await API.get("/api/economic/inflation/cpi");
  return response.data;
};

export interface HorizonPrediction {
  horizon: string;
  description: string;
  model: string;
  direction: "UP" | "DOWN";
  probability_up: number;
  probability_down: number;
  imputed_features: string[];
  top_features: {
    feature: string;
    importance: number;
  }[];
}

export interface LatestPredictionsResponse {
  status: string;
  prediction_as_of: string;
  generated_at: string;
  market_data: {
    instrument: string;
    instrument_name: string;
    gold_close: number;
    dxy_close: number;
    source: string;
  };
  predictions: {
    next_day: HorizonPrediction;
    next_week: HorizonPrediction;
  };
  model_note: string;
}

export const getLatestPredictions =
  async (): Promise<LatestPredictionsResponse> => {
    const response = await API.get("/api/predictions/latest");
    return response.data;
  };

export interface PredictionRefreshStatus {
  status: "idle" | "running" | "success" | "failed" | "unknown";
  message: string;
  prediction_as_of?: string;
  generated_at?: string;
  last_attempt_at?: string;
  last_successful_at?: string | null;
  failed_at?: string;
  gold_close?: number;
  dxy_close?: number;
  macro_rows?: number;
  feature_rows?: number;
  news_status?: string;
  news_count?: number;
  news_fetched_at?: string;
  news_sources?: string[];
  news_error?: string | null;
}

export const startPredictionRefresh = async () => {
  const response = await API.post("/api/predictions/refresh");
  return response.data as PredictionRefreshStatus;
};

export const getPredictionRefreshStatus =
  async (): Promise<PredictionRefreshStatus> => {
    const response = await API.get("/api/predictions/refresh-status");
    return response.data;
  };

export interface HistoricalPatternMatch {
  rank: number;
  date: string;
  distance: number;
  cpi_staleness_days: number | null;
  unemployment_staleness_days: number | null;
  macro_freshness: "Fresh" | "Moderately stale" | "Stale" | "Unknown";
  historical_direction: "UP" | "DOWN";
  next_day_return_pct: number | null;
  next_week_return_pct: number | null;
}

export interface HistoricalHorizonAnalysis {
  description: string;
  match_count: number;
  up_count: number;
  down_count: number;
  up_frequency: number;
  average_return_pct: number | null;
  median_return_pct: number | null;
  distance_diagnostics: {
    average_match_distance: number | null;
    median_match_distance: number | null;
    worst_match_distance: number | null;
    relative_match_distance: number | null;
  };
  matches: HistoricalPatternMatch[];
}

export interface HistoricalPatternResponse {
  status: string;
  analysis_as_of: string;
  generated_at: string;
  instrument: string;
  instrument_name: string;
  historical_analysis: {
    "Next session": HistoricalHorizonAnalysis;
    "Next five sessions": HistoricalHorizonAnalysis;
  };
  disclaimer: string;
}

export const getLatestPatternAnalysis =
  async (): Promise<HistoricalPatternResponse> => {
    const response = await API.get("/api/patterns/latest");
    return response.data;
  };

export interface PatternRefreshStatus {
  status: "idle" | "running" | "success" | "failed";
  stage?: string;
  message: string;
  analysis_as_of?: string;
  generated_at?: string;
  last_attempt_at?: string;
  last_successful_at?: string | null;
  failed_at?: string;
}

export const startPatternRefresh = async () => {
  const response = await API.post("/api/patterns/refresh");
  return response.data as PatternRefreshStatus;
};

export const getPatternRefreshStatus =
  async (): Promise<PatternRefreshStatus> => {
    const response = await API.get("/api/patterns/refresh-status");
    return response.data;
  };
