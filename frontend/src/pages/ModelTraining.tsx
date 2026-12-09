
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Database,
  BrainCircuit,
  RefreshCw,
  CalendarDays,
  Layers3,
  Target,
  Activity,
  AlertCircle,
  ChevronDown,
} from "lucide-react";

import {
  getTrainingSummary,
  type TrainingSummary,
  type TestResult,
  type ValidationResult,
} from "../services/trainingApi";

const MODEL_NAMES: Record<string, string> = {
  majority_baseline: "Majority Baseline",
  random_forest: "Random Forest",
  xgboost: "XGBoost",
  adaboost: "AdaBoost",
  lstm: "LSTM",
};

const HORIZONS = [
  { value: "next_day", label: "Next Trading Day" },
  { value: "next_week", label: "Next 5 Trading Sessions" },
] as const;

type Horizon = (typeof HORIZONS)[number]["value"];

function percent(value: number) {
  return `${(value * 100).toFixed(2)}%`;
}

function metric(value: number) {
  return value.toFixed(4);
}

function dateLabel(value: string) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
}: {
  title: string;
  value: string;
  subtitle: string;
  icon: typeof Database;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-400">{title}</p>
        <Icon size={19} className="text-emerald-400" />
      </div>
      <p className="mt-4 text-2xl font-bold text-white">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
    </div>
  );
}

function PerformanceBar({
  label,
  value,
}: {
  label: string;
  value: number;
}) {
  return (
    <div>
      <div className="mb-2 flex justify-between text-sm">
        <span className="text-slate-400">{label}</span>
        <span className="font-semibold text-white">{percent(value)}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-700">
        <div
          className="h-full rounded-full bg-emerald-400"
          style={{ width: `${Math.max(0, Math.min(value * 100, 100))}%` }}
        />
      </div>
    </div>
  );
}

function TestPerformanceTable({
  results,
}: {
  results: TestResult[];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[650px] text-left text-sm">
        <thead>
          <tr className="border-b border-slate-800 text-xs uppercase text-slate-500">
            <th className="px-4 py-3">Model</th>
            <th className="px-4 py-3">Accuracy</th>
            <th className="px-4 py-3">Balanced Accuracy</th>
            <th className="px-4 py-3">ROC-AUC</th>
            <th className="px-4 py-3">F1 Score</th>
          </tr>
        </thead>
        <tbody>
          {results.map((result) => (
            <tr
              key={result.model}
              className="border-b border-slate-800/70 last:border-0"
            >
              <td className="px-4 py-4 font-medium text-white">
                {MODEL_NAMES[result.model] || result.model}
              </td>
              <td className="px-4 py-4 text-slate-300">
                {percent(result.accuracy)}
              </td>
              <td className="px-4 py-4 text-slate-300">
                {percent(result.balanced_accuracy)}
              </td>
              <td className="px-4 py-4 text-slate-300">
                {metric(result.roc_auc)}
              </td>
              <td className="px-4 py-4 text-slate-300">
                {percent(result.f1)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ValidationSection({
  results,
}: {
  results: ValidationResult[];
}) {
  return (
    <div className="space-y-4">
      {results.map((result) => (
        <div
          key={result.model}
          className="rounded-lg border border-slate-800 bg-slate-900/50 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h4 className="font-semibold text-white">
              {MODEL_NAMES[result.model] || result.model}
            </h4>
            <span className="text-xs text-slate-500">
              {result.validation_folds
                ? `${result.validation_folds}-fold time-series CV`
                : "Time-series validation"}
            </span>
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <div>
              <p className="text-xs text-slate-500">CV ROC-AUC</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {metric(result.cv_roc_auc)}
              </p>
              <p className="text-xs text-slate-500">
                ± {metric(result.cv_roc_auc_std)}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">CV Balanced Accuracy</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {percent(result.cv_balanced_accuracy)}
              </p>
              <p className="text-xs text-slate-500">
                ± {percent(result.cv_balanced_accuracy_std)}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Training ROC-AUC</p>
              <p className="mt-1 text-lg font-semibold text-white">
                {result.train_roc_auc !== undefined
                  ? metric(result.train_roc_auc)
                  : "N/A"}
              </p>
              {result.train_rows !== undefined && (
                <p className="text-xs text-slate-500">
                  {result.train_rows.toLocaleString("en-IN")} training rows
                </p>
              )}
            </div>
          </div>

          <details className="mt-4 border-t border-slate-800 pt-3">
            <summary className="flex cursor-pointer list-none items-center justify-between text-sm text-slate-400">
              Best hyperparameters
              <ChevronDown size={16} />
            </summary>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {Object.entries(result.best_parameters || {}).map(
                ([key, value]) => (
                  <div
                    key={key}
                    className="rounded bg-slate-800/70 px-3 py-2"
                  >
                    <p className="break-all text-xs text-slate-500">
                      {key.replace(/^model__/, "")}
                    </p>
                    <p className="mt-1 break-all text-sm text-slate-200">
                      {String(value)}
                    </p>
                  </div>
                )
              )}
            </div>
          </details>
        </div>
      ))}
    </div>
  );
}

export default function ModelTraining() {
  const [data, setData] = useState<TrainingSummary | null>(null);
  const [horizon, setHorizon] = useState<Horizon>("next_day");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadSummary = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const result = await getTrainingSummary();
      setData(result);
    } catch (err) {
      console.error("Training summary API error:", err);
      setError("Unable to load model training results. Check the backend and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const testResults = useMemo(
    () =>
      data?.test_results.filter((item) => item.horizon === horizon) || [],
    [data, horizon]
  );

  const validationResults = useMemo(
    () =>
      data?.validation_results.filter((item) => item.horizon === horizon) || [],
    [data, horizon]
  );

  const bestAccuracy = useMemo(
    () =>
      testResults
        .filter((item) => item.model !== "majority_baseline")
        .sort((a, b) => b.accuracy - a.accuracy)[0],
    [testResults]
  );

  if (loading && !data) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center text-slate-400">
        <RefreshCw size={30} className="mb-4 animate-spin text-emerald-400" />
        <p>Loading model evaluation results...</p>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-[#101A2A] p-8 text-center">
        <AlertCircle className="mx-auto mb-3 text-red-400" size={32} />
        <h2 className="font-semibold text-white">Training data unavailable</h2>
        <p className="mt-2 text-sm text-slate-400">{error}</p>
        <button
          onClick={loadSummary}
          className="mt-5 rounded-lg bg-emerald-500 px-5 py-2 text-sm font-semibold text-slate-950"
        >
          Try Again
        </button>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-3">
            <BrainCircuit className="text-emerald-400" size={29} />
            <h1 className="text-2xl font-bold text-white">Model Training</h1>
          </div>
          <p className="mt-2 text-sm text-slate-400">
            Historical datasets, model tuning and performance evaluation.
          </p>
        </div>

        <button
          onClick={loadSummary}
          disabled={loading}
          className="flex items-center justify-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
          Refresh results
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-500/20 bg-amber-500/10 p-3 text-sm text-amber-300">
          Refresh failed. Showing the previously loaded results.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Dataset Rows"
          value={data.dataset.rows.toLocaleString("en-IN")}
          subtitle="Historical observations"
          icon={Database}
        />
        <MetricCard
          title="Input Features"
          value={String(data.dataset.feature_count)}
          subtitle="Engineered model features"
          icon={Layers3}
        />
        <MetricCard
          title="Models Evaluated"
          value="4"
          subtitle="RF · XGBoost · AdaBoost · LSTM"
          icon={BrainCircuit}
        />
        <MetricCard
          title="Forecast Horizons"
          value="2"
          subtitle="Next day and next 5 sessions"
          icon={Target}
        />
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="flex items-center gap-2">
          <CalendarDays size={19} className="text-emerald-400" />
          <h2 className="font-semibold text-white">Dataset Information</h2>
        </div>

        <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-xs text-slate-500">Dataset</p>
            <p className="mt-1 text-sm font-medium text-white">
              {data.dataset.name}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Start Date</p>
            <p className="mt-1 text-sm font-medium text-white">
              {dateLabel(data.dataset.start_date)}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Latest Date</p>
            <p className="mt-1 text-sm font-medium text-white">
              {dateLabel(data.dataset.end_date)}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Source File</p>
            <p className="mt-1 break-all text-sm font-medium text-white">
              {data.dataset.file}
            </p>
          </div>
        </div>

        <div className="mt-5 grid gap-3 border-t border-slate-800 pt-4 sm:grid-cols-2">
          <div>
            <p className="text-xs text-slate-500">Data split</p>
            <p className="mt-1 text-sm text-slate-300">
              {data.dataset.split_method}
            </p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Validation</p>
            <p className="mt-1 text-sm text-slate-300">
              {data.dataset.validation_method}
            </p>
          </div>
        </div>
      </div>

      <div>
        <h2 className="mb-4 text-lg font-semibold text-white">
          Model Performance Comparison
        </h2>

        <div className="mb-4 flex flex-wrap gap-2">
          {HORIZONS.map((item) => (
            <button
              key={item.value}
              onClick={() => setHorizon(item.value)}
              className={`rounded-lg px-4 py-2 text-sm font-medium transition ${
                horizon === item.value
                  ? "bg-emerald-500 text-slate-950"
                  : "border border-slate-700 text-slate-400 hover:bg-slate-800"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold text-white">Final Test Results</h3>
              <p className="mt-1 text-xs text-slate-500">
                Performance on the chronologically reserved final 20%.
              </p>
            </div>
            {bestAccuracy && (
              <div className="rounded-lg bg-emerald-500/10 px-3 py-2">
                <p className="text-xs text-emerald-400">
                  Highest test accuracy
                </p>
                <p className="mt-1 text-sm font-semibold text-white">
                  {MODEL_NAMES[bestAccuracy.model]} · {percent(bestAccuracy.accuracy)}
                </p>
              </div>
            )}
          </div>

          <TestPerformanceTable results={testResults} />

          <div className="mt-6 grid gap-5 lg:grid-cols-2">
            <div>
              <h4 className="mb-4 text-sm font-semibold text-white">
                Accuracy by Model
              </h4>
              <div className="space-y-4">
                {testResults.map((item) => (
                  <PerformanceBar
                    key={item.model}
                    label={MODEL_NAMES[item.model] || item.model}
                    value={item.accuracy}
                  />
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-4 text-sm font-semibold text-white">
                ROC-AUC by Model
              </h4>
              <div className="space-y-4">
                {testResults.map((item) => (
                  <PerformanceBar
                    key={item.model}
                    label={MODEL_NAMES[item.model] || item.model}
                    value={item.roc_auc}
                  />
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#101A2A] p-5">
        <div className="mb-5 flex items-center gap-2">
          <Activity size={19} className="text-purple-400" />
          <div>
            <h2 className="font-semibold text-white">
              Hyperparameter Tuning & Cross-Validation
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Validation results from the development data, separate from final test results.
            </p>
          </div>
        </div>

        <ValidationSection results={validationResults} />
      </div>

      <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
        <h3 className="font-semibold text-amber-300">
          Evaluation Limitations
        </h3>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          {data.evaluation_note}
        </p>
        <p className="mt-2 text-sm leading-6 text-slate-400">
          Accuracy alone can be misleading when a model strongly favors one
          direction. Review balanced accuracy and ROC-AUC alongside accuracy
          when comparing models.
        </p>
      </div>
    </div>
  );
}
