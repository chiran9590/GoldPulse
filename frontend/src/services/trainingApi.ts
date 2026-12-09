
import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000",
  timeout: 15000,
});

export interface DatasetSummary {
  name: string;
  file: string;
  rows: number;
  feature_count: number;
  start_date: string;
  end_date: string;
  target_horizons: string[];
  split_method: string;
  validation_method: string;
}

export interface TestResult {
  horizon: "next_day" | "next_week";
  model: string;
  accuracy: number;
  balanced_accuracy: number;
  roc_auc: number;
  precision: number;
  recall: number;
  f1: number;
  confusion_matrix: number[][];
}

export interface ValidationResult {
  horizon: "next_day" | "next_week";
  model: string;
  cv_roc_auc: number;
  cv_roc_auc_std: number;
  cv_balanced_accuracy: number;
  cv_balanced_accuracy_std: number;
  train_roc_auc?: number;
  best_parameters: Record<string, string | number>;
  train_rows?: number;
  validation_folds?: number;
  gap?: number;
  best_epochs?: number;
  final_epoch?: number;
  final_validation_loss?: number;
}

export interface TrainingSummary {
  status: string;
  dataset: DatasetSummary;
  test_results: TestResult[];
  validation_results: ValidationResult[];
  evaluation_note: string;
}

export const getTrainingSummary = async (): Promise<TrainingSummary> => {
  const response = await API.get("/api/training/summary");
  return response.data;
};
