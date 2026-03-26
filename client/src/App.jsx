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

const THEME_OPTIONS = [
  {
    value: "rose",
    label: "Rosa",
    colors: {
      accent50: "#fff8fb",
      accent100: "#fdeef5",
      accent200: "#f7d9e8",
      accent300: "#efb8d3",
      accent500: "#d970a7",
      accent600: "#c25791",
      accent700: "#9f3f72",
      ink900: "#432132",
      ink700: "#6b4055",
      border: "rgba(217, 112, 167, 0.16)",
      shadow: "rgba(67, 33, 50, 0.05)",
      heroStart: "#fff8fb",
      heroMid: "#fbeef4",
      heroEnd: "#f6e1eb",
      gradientA: "rgba(247, 217, 232, 0.34)",
      gradientB: "rgba(253, 238, 245, 0.8)",
      chartPalette: ["#d970a7", "#e693bc", "#efb8d3", "#c25791", "#e7a8c8", "#f1c7dd", "#f6ddeb", "#fbeef4"],
    },
  },
  {
    value: "ocean",
    label: "Azul",
    colors: {
      accent50: "#eef9ff",
      accent100: "#d9f1ff",
      accent200: "#b7e5ff",
      accent300: "#80d4ff",
      accent500: "#0ea5e9",
      accent600: "#0284c7",
      accent700: "#0369a1",
      ink900: "#082f49",
      ink700: "#0c4a6e",
      border: "rgba(14, 165, 233, 0.22)",
      shadow: "rgba(14, 165, 233, 0.1)",
      heroStart: "#d8f1ff",
      heroMid: "#bae6fd",
      heroEnd: "#7dd3fc",
      gradientA: "rgba(186, 230, 253, 0.7)",
      gradientB: "rgba(224, 242, 254, 0.95)",
      chartPalette: ["#0ea5e9", "#38bdf8", "#7dd3fc", "#0284c7", "#06b6d4", "#67e8f9", "#93c5fd", "#bae6fd"],
    },
  },
  {
    value: "forest",
    label: "Verde",
    colors: {
      accent50: "#f1fdf5",
      accent100: "#dcfce7",
      accent200: "#bbf7d0",
      accent300: "#86efac",
      accent500: "#22c55e",
      accent600: "#16a34a",
      accent700: "#15803d",
      ink900: "#14532d",
      ink700: "#166534",
      border: "rgba(34, 197, 94, 0.22)",
      shadow: "rgba(34, 197, 94, 0.1)",
      heroStart: "#dcfce7",
      heroMid: "#bbf7d0",
      heroEnd: "#86efac",
      gradientA: "rgba(187, 247, 208, 0.72)",
      gradientB: "rgba(220, 252, 231, 0.95)",
      chartPalette: ["#22c55e", "#4ade80", "#86efac", "#16a34a", "#84cc16", "#bef264", "#bbf7d0", "#dcfce7"],
    },
  },
];

const formatCurrency = (value) => BRL.format(Number(value || 0));
const formatDate = (value) => new Date(`${value}T00:00:00`).toLocaleDateString("pt-BR");
const formatSourceType = (value) => {
  const labels = {
    text: "Texto",
    audio: "Audio",
    image: "Imagem",
    document: "Documento",
    video: "Video",
  };
  return labels[value] || value || "Nao informado";
};
const formatMonthLabel = (value) => {
  if (!value) {
    return "Todos os meses";
  }
  const [year, month] = value.split("-");
  return new Date(Number(year), Number(month) - 1, 1).toLocaleDateString("pt-BR", {
    month: "long",
    year: "numeric",
  });
};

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
  const [theme, setTheme] = useState("rose");
  const [overview, setOverview] = useState(null);
  const [categories, setCategories] = useState(null);
  const [series, setSeries] = useState(null);
  const [expensesData, setExpensesData] = useState({ expenses: [], available_months: [], selected_month: "", count: 0, total_amount: 0 });
  const [selectedMonth, setSelectedMonth] = useState("");
  const [selectedLabel, setSelectedLabel] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [phoneNumber] = useState(getPhoneNumberFromUrl());

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("days", String(days));
    params.set("phone_number", phoneNumber);
    return params.toString();
  }, [days, phoneNumber]);

  const expensesQueryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("phone_number", phoneNumber);
    if (selectedMonth) {
      params.set("month", selectedMonth);
    }
    return params.toString();
  }, [phoneNumber, selectedMonth]);

  useEffect(() => {
    if (!phoneNumber) {
      setLoading(false);
      setOverview(null);
      setCategories(null);
      setSeries(null);
      setExpensesData({ expenses: [], available_months: [], selected_month: "", count: 0, total_amount: 0 });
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
          fetchJson(`/dashboard/expenses?${expensesQueryString}`),
        ]);

        if (!isActive) {
          return;
        }

        setOverview(overviewResult);
        setCategories(categoryResult);
        setSeries(seriesResult);
        setExpensesData(recentResult);
        if (!selectedMonth && recentResult.selected_month) {
          setSelectedMonth(recentResult.selected_month);
        }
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
  }, [queryString, phoneNumber, expensesQueryString, selectedMonth]);

  const categoryRows = categories?.categories || [];
  const topCategories = categoryRows.slice(0, 6);
  const dailySeries = series?.series || [];
  const currentTheme = THEME_OPTIONS.find((option) => option.value === theme) || THEME_OPTIONS[0];
  const chartColors = currentTheme.colors.chartPalette;
  const themeStyle = {
    "--accent-50": currentTheme.colors.accent50,
    "--accent-100": currentTheme.colors.accent100,
    "--accent-200": currentTheme.colors.accent200,
    "--accent-300": currentTheme.colors.accent300,
    "--accent-500": currentTheme.colors.accent500,
    "--accent-600": currentTheme.colors.accent600,
    "--accent-700": currentTheme.colors.accent700,
    "--ink-900": currentTheme.colors.ink900,
    "--ink-700": currentTheme.colors.ink700,
    "--border": currentTheme.colors.border,
    "--shadow": currentTheme.colors.shadow,
    "--hero-start": currentTheme.colors.heroStart,
    "--hero-mid": currentTheme.colors.heroMid,
    "--hero-end": currentTheme.colors.heroEnd,
    "--gradient-a": currentTheme.colors.gradientA,
    "--gradient-b": currentTheme.colors.gradientB,
  };
  const expenses = expensesData?.expenses || [];
  const availableMonths = expensesData?.available_months || [];
  const availableLabels = useMemo(
    () =>
      Array.from(new Set(expenses.map((item) => item.label_name).filter(Boolean))).sort((left, right) =>
        left.localeCompare(right, "pt-BR")
      ),
    [expenses]
  );
  const filteredExpenses = useMemo(
    () => expenses.filter((item) => !selectedLabel || item.label_name === selectedLabel),
    [expenses, selectedLabel]
  );
  const selectedMonthLabel = formatMonthLabel(expensesData?.selected_month || selectedMonth);
  const filteredTotalAmount = filteredExpenses.reduce((total, item) => total + Number(item.amount || 0), 0);
  const averageExpense = filteredExpenses.length > 0 ? filteredTotalAmount / filteredExpenses.length : 0;
  const uniqueCategories = new Set(filteredExpenses.map((item) => item.category)).size;

  useEffect(() => {
    if (selectedLabel && !availableLabels.includes(selectedLabel)) {
      setSelectedLabel("");
    }
  }, [availableLabels, selectedLabel]);

  const groupedExpenses = useMemo(() => {
    const groups = [];

    filteredExpenses.forEach((item) => {
      const lastGroup = groups[groups.length - 1];
      if (!lastGroup || lastGroup.date !== item.spent_at) {
        groups.push({
          date: item.spent_at,
          total: item.amount,
          items: [item],
        });
        return;
      }

      lastGroup.total += item.amount;
      lastGroup.items.push(item);
    });

    return groups;
  }, [filteredExpenses]);

  return (
    <div className="page" style={themeStyle}>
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
        <div className="field">
          <label htmlFor="theme">Tema principal</label>
          <select id="theme" value={theme} onChange={(event) => setTheme(event.target.value)}>
            {THEME_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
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
                      <stop offset="5%" stopColor={chartColors[0]} stopOpacity={0.6} />
                      <stop offset="95%" stopColor={chartColors[0]} stopOpacity={0.05} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="4 4" stroke="var(--accent-200)" />
                  <XAxis dataKey="date" tickFormatter={formatDate} stroke="var(--accent-700)" />
                  <YAxis stroke="var(--accent-700)" />
                  <Tooltip
                    formatter={(value) => formatCurrency(value)}
                    labelFormatter={(label) => `Data: ${formatDate(label)}`}
                    contentStyle={{ borderRadius: 14, border: "1px solid var(--accent-300)" }}
                  />
                  <Area type="monotone" dataKey="amount" stroke={chartColors[0]} fill="url(#areaPink)" strokeWidth={3} />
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
                        <Cell key={`${entry.category}-${index}`} fill={chartColors[index % chartColors.length]} />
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
                    <CartesianGrid strokeDasharray="4 4" stroke="var(--accent-200)" />
                    <XAxis type="number" stroke="var(--accent-700)" tickFormatter={(value) => `R$ ${Number(value).toFixed(0)}`} />
                    <YAxis dataKey="category" type="category" stroke="var(--accent-700)" width={90} />
                    <Tooltip formatter={(value) => formatCurrency(value)} />
                    <Bar dataKey="amount" radius={[0, 8, 8, 0]}>
                      {topCategories.map((entry, index) => (
                        <Cell key={`${entry.category}-${index}`} fill={chartColors[index % chartColors.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </article>
          </section>

          <section className="expenses-layout">
            <aside className="panel expense-summary-card">
              <div className="expense-summary-header">
                <div>
                  <p className="section-eyebrow">Extrato completo</p>
                  <h2>Lancamentos do mes</h2>
                </div>
                <span className="month-badge">{selectedMonthLabel}</span>
              </div>

              <div className="field">
                <label htmlFor="month">Mes exibido</label>
                <select
                  id="month"
                  value={selectedMonth}
                  onChange={(event) => setSelectedMonth(event.target.value)}
                  disabled={!phoneNumber || availableMonths.length === 0}
                >
                  {availableMonths.length === 0 && <option value="">Sem meses disponiveis</option>}
                  {availableMonths.map((month) => (
                    <option key={month} value={month}>
                      {formatMonthLabel(month)}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field">
                <label htmlFor="label-filter">Filtrar por label</label>
                <select
                  id="label-filter"
                  value={selectedLabel}
                  onChange={(event) => setSelectedLabel(event.target.value)}
                  disabled={availableLabels.length === 0}
                >
                  <option value="">Todas as labels</option>
                  {availableLabels.map((label) => (
                    <option key={label} value={label}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="expense-stat-grid">
                <article className="expense-stat">
                  <span>Total exibido</span>
                  <strong>{formatCurrency(filteredTotalAmount)}</strong>
                </article>
                <article className="expense-stat">
                  <span>Lancamentos exibidos</span>
                  <strong>{filteredExpenses.length}</strong>
                </article>
                <article className="expense-stat">
                  <span>Ticket medio</span>
                  <strong>{formatCurrency(averageExpense)}</strong>
                </article>
                <article className="expense-stat">
                  <span>Categorias</span>
                  <strong>{uniqueCategories}</strong>
                </article>
              </div>

              <p className="expense-summary-note">
                Navegue por um mes por vez e refine a lista por label. Os lancamentos aparecem agrupados por dia para facilitar conferencia e leitura rapida.
              </p>
            </aside>

            <section className="panel expense-feed-card">
              <div className="expense-feed-header">
                <div>
                  <p className="section-eyebrow">Timeline financeira</p>
                  <h2>Todos os lancamentos</h2>
                </div>
                <span>{filteredExpenses.length > 0 ? `${filteredExpenses.length} itens encontrados` : "Sem movimentacao no periodo"}</span>
              </div>

              {groupedExpenses.length === 0 ? (
                <div className="empty-expenses">
                  <strong>Nenhum lancamento encontrado</strong>
                  <p>Ajuste o filtro de label ou selecione outro mes para visualizar despesas registradas.</p>
                </div>
              ) : (
                <div className="expense-groups">
                  {groupedExpenses.map((group) => (
                    <section key={group.date} className="expense-group">
                      <div className="expense-group-header">
                        <div>
                          <h3>{formatDate(group.date)}</h3>
                          <span>{group.items.length} lancamento(s)</span>
                        </div>
                        <strong>{formatCurrency(group.total)}</strong>
                      </div>

                      <div className="expense-list">
                        {group.items.map((item) => (
                          <article key={item.id} className="expense-item">
                            <div className="expense-main">
                              <div className="expense-copy">
                                <strong>{item.description}</strong>
                                <div className="expense-meta">
                                  <span className="pill pill-category">{item.category}</span>
                                  {item.label_name && <span className="pill pill-label">{item.label_name}</span>}
                                  <span className="pill pill-source">{formatSourceType(item.source_type)}</span>
                                </div>
                              </div>
                              <div className="expense-value">
                                <strong>{formatCurrency(item.amount)}</strong>
                                <span>gasto registrado</span>
                              </div>
                            </div>
                          </article>
                        ))}
                      </div>
                    </section>
                  ))}
                </div>
              )}
            </section>
          </section>
        </>
      )}
    </div>
  );
}
