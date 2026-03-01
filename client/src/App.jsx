import { useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:4000";
const BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

const PERIOD_OPTIONS = [
  { label: "7 dias", value: 7 },
  { label: "30 dias", value: 30 },
  { label: "90 dias", value: 90 },
  { label: "180 dias", value: 180 },
];

const PINK_COLORS = ["#ec4899", "#f472b6", "#f9a8d4", "#f43f5e", "#fb7185", "#ff8fab", "#ffb3c6", "#ffc2d1"];

const formatCurrency = (value) => BRL.format(Number(value || 0));
const formatDate = (value) => new Date(`${value}T00:00:00`).toLocaleDateString("pt-BR");

function getPhoneNumberFromUrl() {
  if (typeof window === "undefined") {
    return "";
  }
  const params = new URLSearchParams(window.location.search);
  return (params.get("phone_number") || "").trim();
}

async function fetchJson(path) {
  const response = await fetch(`${API_BASE_URL}${path}`);
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `Falha ao buscar ${path}`);
  }
  return response.json();
}

export default function App() {
  const [days, setDays] = useState(30);
  const [overview, setOverview] = useState(null);
  const [categories, setCategories] = useState(null);
  const [series, setSeries] = useState(null);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [phoneNumber] = useState(getPhoneNumberFromUrl());

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("days", String(days));
    params.set("phone_number", phoneNumber);
    return params.toString();
  }, [days, phoneNumber]);

  useEffect(() => {
    if (!phoneNumber) {
      setLoading(false);
      setOverview(null);
      setCategories(null);
      setSeries(null);
      setRecent([]);
      return;
    }

    let isActive = true;

    async function loadDashboard() {
      setLoading(true);
      setError("");
      try {
        const [overviewResult, categoryResult, seriesResult, recentResult] = await Promise.all([
          fetchJson(`/dashboard/overview?${queryString}`),
          fetchJson(`/dashboard/by-category?${queryString}`),
          fetchJson(`/dashboard/daily-series?${queryString}`),
          fetchJson(`/dashboard/recent?limit=12&phone_number=${encodeURIComponent(phoneNumber)}`),
        ]);

        if (!isActive) {
          return;
        }

        setOverview(overviewResult);
        setCategories(categoryResult);
        setSeries(seriesResult);
        setRecent(recentResult.expenses || []);
      } catch (err) {
        if (isActive) {
          setError(err.message);
        }
      } finally {
        if (isActive) {
          setLoading(false);
        }
      }
    }

    loadDashboard();
    return () => {
      isActive = false;
    };
  }, [queryString, phoneNumber]);

  const categoryRows = categories?.categories || [];
  const topCategories = categoryRows.slice(0, 6);
  const dailySeries = series?.series || [];
  const hasData = (overview?.totals?.transactions || 0) > 0;

  return (
    <div className="page">
      <div className="hero">
        <p className="hero-label">FinanZap Analytics</p>
        <h1>Seus gastos, agora com visao estrategica</h1>
        <p className="hero-subtitle">Painel em tempo real com estatisticas, categorias e tendencias.</p>
      </div>

      <section className="panel filters">
        <div className="field">
          <label htmlFor="period">Periodo</label>
          <select id="period" value={days} onChange={(event) => setDays(Number(event.target.value))} disabled={!phoneNumber}>
            {PERIOD_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Numero na URL</label>
          <div className="identity-box">{phoneNumber || "Nao informado"}</div>
        </div>
      </section>

      {!phoneNumber && (
        <div className="panel muted">
          Link invalido. Acesse com o parametro `?phone_number=5511999999999` na URL para carregar seus dados.
        </div>
      )}
      {error && <div className="panel alert">Nao foi possivel carregar o dashboard: {error}</div>}
      {loading && phoneNumber && <div className="panel muted">Carregando dados...</div>}

      {!loading && phoneNumber && !error && (
        <>
          <section className="kpi-grid">
            <article className="panel kpi">
              <span>Total no periodo</span>
              <strong>{formatCurrency(overview?.totals?.amount)}</strong>
            </article>
            <article className="panel kpi">
              <span>Transacoes</span>
              <strong>{overview?.totals?.transactions || 0}</strong>
            </article>
            <article className="panel kpi">
              <span>Media diaria</span>
              <strong>{formatCurrency(overview?.totals?.average_daily)}</strong>
            </article>
            <article className="panel kpi">
              <span>Variacao vs periodo anterior</span>
              <strong>{(overview?.totals?.vs_previous_period_percentage || 0).toFixed(2)}%</strong>
            </article>
            <article className="panel kpi">
              <span>Categoria lider</span>
              <strong>{overview?.top_category?.name || "Sem dados"}</strong>
            </article>
          </section>

          <section className="chart-grid">
            <article className="panel chart-card chart-wide">
              <h2>Evolucao diaria</h2>
              <ResponsiveContainer width="100%" height={320}>
                <AreaChart data={dailySeries}>
                  <defs>
                    <linearGradient id="areaPink" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#ec4899" stopOpacity={0.6} />
                      <stop offset="95%" stopColor="#ec4899" stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="4 4" stroke="#fbcfe8" />
                  <XAxis dataKey="date" tickFormatter={formatDate} stroke="#be185d" />
                  <YAxis stroke="#be185d" />
                  <Tooltip
                    formatter={(value) => formatCurrency(value)}
                    labelFormatter={(label) => `Data: ${formatDate(label)}`}
                    contentStyle={{ borderRadius: 14, border: "1px solid #f9a8d4" }}
                  />
                  <Area type="monotone" dataKey="amount" stroke="#db2777" fill="url(#areaPink)" strokeWidth={3} />
                </AreaChart>
              </ResponsiveContainer>
            </article>

            <article className="panel chart-card">
              <h2>Distribuicao por categoria</h2>
              {categoryRows.length === 0 ? (
                <p className="muted">Sem dados de categoria no periodo.</p>
              ) : (
                <ResponsiveContainer width="100%" height={320}>
                  <PieChart>
                    <Tooltip formatter={(value) => formatCurrency(value)} />
                    <Pie
                      data={categoryRows}
                      dataKey="amount"
                      nameKey="category"
                      innerRadius={56}
                      outerRadius={108}
                      paddingAngle={2}
                    >
                      {categoryRows.map((entry, index) => (
                        <Cell key={`${entry.category}-${index}`} fill={PINK_COLORS[index % PINK_COLORS.length]} />
                      ))}
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
              )}
            </article>

            <article className="panel chart-card">
              <h2>Top categorias</h2>
              {topCategories.length === 0 ? (
                <p className="muted">Sem dados suficientes para ranking.</p>
              ) : (
                <ResponsiveContainer width="100%" height={320}>
                  <BarChart data={topCategories} layout="vertical" margin={{ left: 16 }}>
                    <CartesianGrid strokeDasharray="4 4" stroke="#fbcfe8" />
                    <XAxis type="number" stroke="#be185d" tickFormatter={(value) => `R$ ${Number(value).toFixed(0)}`} />
                    <YAxis dataKey="category" type="category" stroke="#be185d" width={90} />
                    <Tooltip formatter={(value) => formatCurrency(value)} />
                    <Bar dataKey="amount" radius={[0, 8, 8, 0]}>
                      {topCategories.map((entry, index) => (
                        <Cell key={`${entry.category}-${index}`} fill={PINK_COLORS[index % PINK_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </article>
          </section>

          <section className="panel table-card">
            <div className="table-header">
              <h2>Ultimos lancamentos</h2>
              <span>{hasData ? `${recent.length} exibidos` : "sem movimentacao no periodo"}</span>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Data</th>
                    <th>Descricao</th>
                    <th>Categoria</th>
                    <th>Label</th>
                    <th>Valor</th>
                    <th>Origem</th>
                  </tr>
                </thead>
                <tbody>
                  {recent.map((item) => (
                    <tr key={item.id}>
                      <td>{formatDate(item.spent_at)}</td>
                      <td>{item.description}</td>
                      <td>{item.category}</td>
                      <td>{item.label_name || "-"}</td>
                      <td>{formatCurrency(item.amount)}</td>
                      <td>{item.source_type}</td>
                    </tr>
                  ))}
                  {recent.length === 0 && (
                    <tr>
                      <td colSpan={6} className="muted">
                        Nenhum lancamento encontrado.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
