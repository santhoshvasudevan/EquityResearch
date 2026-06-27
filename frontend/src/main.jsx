import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Link, NavLink, Route, BrowserRouter as Router, Routes, useParams } from 'react-router-dom';
import { AlertTriangle, BarChart3, ExternalLink, Newspaper, RefreshCw, Search, Star, TrendingUp } from 'lucide-react';
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://marketintel.localhost:8171/api';

async function api(path, options) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) throw new Error(`API request failed: ${response.status}`);
  return response.json();
}

function useApi(path, fallback) {
  const [data, setData] = useState(fallback);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    setLoading(true);
    api(path)
      .then((result) => active && setData(result))
      .catch((err) => active && setError(err.message))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [path]);
  return { data, loading, error, setData };
}

function pct(value) {
  if (value === null || value === undefined) return 'n/a';
  return `${Number(value).toFixed(2)}%`;
}

function returnPct(value) {
  if (value === null || value === undefined) return '—';
  return `${(Number(value) * 100).toFixed(2)}%`;
}

function money(value) {
  if (value === null || value === undefined) return '—';
  return `$${Number(value).toFixed(2)}`;
}

function compactMoney(value) {
  if (value === null || value === undefined) return '—';
  return `$${Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 2 }).format(Number(value))}`;
}

function ratio(value) {
  if (value === null || value === undefined) return '—';
  return Number(value).toFixed(2);
}

function formatDate(value) {
  if (!value) return '—';
  return new Date(value).toLocaleString();
}

function isStale(value) {
  if (!value) return true;
  return Date.now() - new Date(value).getTime() > 24 * 60 * 60 * 1000;
}

function Shell() {
  return (
    <Router>
      <div className="app">
        <aside className="sidebar">
          <Link to="/" className="brand">
            <BarChart3 size={24} />
            <span>fintrack<br />market intel</span>
          </Link>
          <nav>
            <NavLink to="/"><TrendingUp size={18} />Dashboard</NavLink>
            <NavLink to="/indexes/SP500"><BarChart3 size={18} />S&P 500</NavLink>
            <NavLink to="/news"><Newspaper size={18} />News</NavLink>
            <NavLink to="/watchlist"><Star size={18} />Watchlist</NavLink>
          </nav>
        </aside>
        <main>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/indexes/SP500" element={<Constituents />} />
            <Route path="/stocks/:symbol" element={<StockDetail />} />
            <Route path="/news" element={<NewsPage />} />
            <Route path="/watchlist" element={<Watchlist />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

function State({ loading, error, children }) {
  if (loading) return <div className="state"><RefreshCw size={18} />Loading cached market intelligence...</div>;
  if (error) return <div className="state error">{error}</div>;
  return children;
}

function NewsCard({ article }) {
  const risky = article.information_type === 'SPECULATION';
  const analyst = article.information_type === 'ANALYST_VIEW';
  const legal = ['REGULATORY', 'LEGAL'].includes(article.information_type);
  return (
    <article className={`news-card ${risky ? 'speculation' : ''}`}>
      <div className="news-topline">
        <span className={`badge ${risky ? 'warning' : analyst ? 'analyst' : legal ? 'legal' : ''}`}>
          {risky ? 'Speculation / Not Confirmed' : analyst ? 'Analyst View' : article.information_type}
        </span>
        <span className="sentiment">{article.sentiment_label}</span>
      </div>
      <h3>{article.title}</h3>
      <p className="meta">{article.source_name} · {new Date(article.published_at).toLocaleString()}</p>
      <p>{article.summary}</p>
      <div className="news-footer">
        <span>{(article.related_tickers || []).join(', ') || 'Market-wide'}</span>
        <a href={article.url} target="_blank" rel="noreferrer">Open <ExternalLink size={14} /></a>
      </div>
    </article>
  );
}

function Dashboard() {
  const { data, loading, error } = useApi('/dashboard/', {});
  return (
    <State loading={loading} error={error}>
      <header className="page-header">
        <div>
          <p className="eyebrow">United States · USD · S&P 500</p>
          <h1>Market Intelligence Dashboard</h1>
        </div>
        <Link className="button" to="/indexes/SP500"><BarChart3 size={16} />Open table</Link>
      </header>

      <section className="metrics">
        <Metric label="Market" value={data.market} />
        <Metric label="Index" value={data.index} />
        <Metric label="Active Constituents" value={data.active_constituents ?? 0} />
        <Metric label="Metrics Refreshed" value={formatDate((data.metrics_coverage || {}).last_refreshed_at)} />
      </section>

      <section className="metrics">
        <Metric label="YTD Coverage" value={`${(data.metrics_coverage || {}).stocks_with_ytd_return ?? 0} stocks`} />
        <Metric label="P/E Coverage" value={`${(data.metrics_coverage || {}).stocks_with_pe_ratio ?? 0} stocks`} />
        <Metric label="Primary Provider" value={(data.provider_status || {}).marketdata_primary || 'fmp'} />
        <Metric label="Last Metrics Run" value={formatDate((data.provider_status || {}).last_successful_metrics_refresh)} />
      </section>

      <section>
        <SectionTitle title="Data Status" />
        <div className="status-panel">
          <Metric label="Primary Provider" value={(data.provider_status || {}).marketdata_primary || 'n/a'} />
          <Metric label="Fallbacks" value={((data.provider_status || {}).fallbacks || []).join(', ') || 'none'} />
          <Metric label="Last Metrics" value={formatDate((data.provider_status || {}).last_successful_metrics_refresh)} />
          <Metric label="Last Constituents" value={formatDate((data.provider_status || {}).last_constituent_refresh)} />
        </div>
        <SimpleList
          rows={((data.provider_status || {}).recent_provider_errors || []).map((e) => `${e.provider} · ${e.error_type}: ${e.message}`)}
          empty="No recent provider errors logged."
        />
      </section>

      <div className="grid two">
        <MetricTable title="Top 10 YTD Winners" rows={data.top_ytd_winners || []} valueKey="ytd_return" valueFormat={returnPct} />
        <MetricTable title="Top 10 YTD Losers" rows={data.top_ytd_losers || []} valueKey="ytd_return" valueFormat={returnPct} />
      </div>
      <div className="grid two">
        <MetricTable title="Lowest P/E Stocks" rows={data.lowest_pe_stocks || []} valueKey="pe_ratio" valueFormat={ratio} />
        <MetricTable title="Highest P/E Stocks" rows={data.highest_pe_stocks || []} valueKey="pe_ratio" valueFormat={ratio} />
      </div>

      <div className="grid two">
        <section>
          <SectionTitle title="Sector Distribution" />
          <ChartBox>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={data.sector_distribution || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="sector" hide />
                <YAxis allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartBox>
        </section>
        <section><SectionTitle title="MVP Scope" /><p className="empty">News, speculation, 3-year charts, and alerts are deferred. Current focus is cached S&P 500 YTD return and P/E ratio.</p></section>
      </div>
    </State>
  );
}

function MetricTable({ title, rows, valueKey, valueFormat }) {
  return (
    <section>
      <SectionTitle title={title} />
      <div className="table-wrap">
        <table>
          <tbody>{rows.map((row) => (
            <tr key={`${title}-${row.symbol}`}>
              <td><Link to={`/stocks/${row.symbol}`}>{row.symbol}</Link></td>
              <td>{row.name}</td>
              <td className={valueKey === 'ytd_return' && row[valueKey] >= 0 ? 'pos' : valueKey === 'ytd_return' ? 'neg' : ''}>{valueFormat(row[valueKey])}</td>
              <td>{ratio(row.pe_ratio)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </section>
  );
}

function Metric({ label, value, tone }) {
  return <div className={`metric ${tone || ''}`}><span>{label}</span><strong>{value}</strong></div>;
}

function SectionTitle({ title, icon }) {
  return <div className="section-title">{icon}<h2>{title}</h2></div>;
}

function ChartBox({ children }) {
  return <div className="chart-box">{children}</div>;
}

function SimpleList({ rows, empty }) {
  if (!rows.length) return <p className="empty">{empty}</p>;
  return <ul className="simple-list">{rows.map((row) => <li key={row}>{row}</li>)}</ul>;
}

function Constituents() {
  const [filters, setFilters] = useState({ sector: '', search: '', sort: 'ytd_return', order: 'desc' });
  const query = new URLSearchParams([...Object.entries(filters).filter(([, v]) => v), ['limit', '500']]).toString();
  const { data, loading, error } = useApi(`/indexes/SP500/metrics/${query ? `?${query}` : ''}`, { results: [] });
  const rows = data.results || [];
  const sectors = useMemo(() => Array.from(new Set(rows.map((row) => row.sector).filter(Boolean))).sort(), [rows]);
  return (
    <State loading={loading} error={error}>
      <header className="page-header"><div><p className="eyebrow">YTD return and P/E ratio</p><h1>S&P 500 Metrics</h1></div><strong>{data.count || 0} stocks</strong></header>
      <Filters filters={filters} setFilters={setFilters} sectors={sectors} />
      <div className="table-wrap">
        <table>
          <thead><tr><th>Ticker</th><th>Company</th><th>Sector</th><th>Industry</th><th>Latest Price</th><th>YTD Return</th><th>P/E Ratio</th><th>Market Cap</th><th>Last Refreshed</th></tr></thead>
          <tbody>{rows.map((row) => (
            <tr key={row.symbol} className={isStale(row.last_refreshed_at) ? 'stale' : ''}>
              <td><Link to={`/stocks/${row.symbol}`}>{row.symbol}</Link></td>
              <td>{row.name}</td>
              <td>{row.sector}</td>
              <td>{row.industry}</td>
              <td>{money(row.latest_price)}</td>
              <td className={row.ytd_return === null || row.ytd_return === undefined ? '' : row.ytd_return >= 0 ? 'pos' : 'neg'}>{returnPct(row.ytd_return)}</td>
              <td className={row.pe_ratio < 0 ? 'neg' : ''}>{ratio(row.pe_ratio)}</td>
              <td>{compactMoney(row.market_cap)}</td>
              <td>{formatDate(row.last_refreshed_at)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </State>
  );
}

function Filters({ filters, setFilters, sectors }) {
  const set = (key, value) => setFilters((current) => ({ ...current, [key]: value }));
  return (
    <div className="filters">
      <label><Search size={16} /><input placeholder="Ticker or company" value={filters.search} onChange={(e) => set('search', e.target.value)} /></label>
      <select value={filters.sector} onChange={(e) => set('sector', e.target.value)}>
        <option value="">All sectors</option>
        {sectors.map((sector) => <option key={sector}>{sector}</option>)}
      </select>
      <select value={filters.sort} onChange={(e) => set('sort', e.target.value)}>
        {['ytd_return', 'pe_ratio', 'market_cap', 'latest_price', 'symbol', 'name', 'last_refreshed_at'].map((type) => <option key={type}>{type}</option>)}
      </select>
      <select value={filters.order} onChange={(e) => set('order', e.target.value)}>
        <option value="desc">Descending</option>
        <option value="asc">Ascending</option>
      </select>
    </div>
  );
}

function StockDetail() {
  const { symbol } = useParams();
  const { data: stock, loading, error } = useApi(`/stocks/${symbol}/`, {});
  const { data: prices } = useApi(`/stocks/${symbol}/prices/?range=3Y`, []);
  return (
    <State loading={loading} error={error}>
      <header className="page-header">
        <div><p className="eyebrow">{stock.sector} · {stock.industry}</p><h1>{stock.symbol} · {stock.name}</h1></div>
        <strong>{money(stock.latest_price)}</strong>
      </header>
      <section className="metrics">
        <Metric label="Latest Price" value={money(stock.latest_price)} />
        <Metric label="YTD Return" value={returnPct(stock.ytd_return)} />
        <Metric label="P/E Ratio" value={ratio(stock.pe_ratio)} />
        <Metric label="Market Cap" value={compactMoney(stock.market_cap)} />
        <Metric label="Last Refreshed" value={formatDate(stock.last_refreshed_at)} />
        <Metric label="Source" value={stock.source || '—'} />
      </section>
      <section>
        <SectionTitle title="Price Chart" />
        {prices.length ? <ChartBox>
          <ResponsiveContainer width="100%" height={340}>
            <AreaChart data={prices}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" minTickGap={40} />
              <YAxis domain={['auto', 'auto']} />
              <Tooltip />
              <Area type="monotone" dataKey="adjusted_close" stroke="#0f766e" fill="#ccfbf1" />
            </AreaChart>
          </ResponsiveContainer>
        </ChartBox> : <p className="empty">Price chart is not loaded yet. Current MVP focuses on YTD return and P/E ratio.</p>}
      </section>
    </State>
  );
}

function NewsPage() {
  const [params, setParams] = useState({ information_type: '', sentiment: '', symbol: '' });
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
  const { data, loading, error } = useApi(`/news/top/${query ? `?${query}` : ''}`, []);
  return (
    <State loading={loading} error={error}>
      <header className="page-header"><div><p className="eyebrow">Evidence stream</p><h1>News</h1></div></header>
      <div className="filters">
        <select value={params.information_type} onChange={(e) => setParams({ ...params, information_type: e.target.value })}>
          <option value="">All news</option>
          {['MARKET_NEWS', 'CONFIRMED_COMPANY_EVENT', 'ANALYST_VIEW', 'SPECULATION', 'EARNINGS', 'REGULATORY', 'MACRO'].map((type) => <option key={type}>{type}</option>)}
        </select>
        <select value={params.sentiment} onChange={(e) => setParams({ ...params, sentiment: e.target.value })}>
          <option value="">All sentiment</option>
          {['POSITIVE', 'NEGATIVE', 'NEUTRAL'].map((type) => <option key={type}>{type}</option>)}
        </select>
        <input placeholder="Ticker" value={params.symbol} onChange={(e) => setParams({ ...params, symbol: e.target.value })} />
      </div>
      <div className="news-grid">{data.map((n) => <NewsCard key={n.url} article={n} />)}</div>
    </State>
  );
}

function Watchlist() {
  const { data, loading, error, setData } = useApi('/watchlist/', { items: [] });
  const [symbol, setSymbol] = useState('');
  async function update(method) {
    const result = await api('/watchlist/', { method, body: JSON.stringify({ symbol }) });
    setData(result);
    setSymbol('');
  }
  async function remove(itemSymbol) {
    const result = await api('/watchlist/', { method: 'DELETE', body: JSON.stringify({ symbol: itemSymbol }) });
    setData(result);
  }
  return (
    <State loading={loading} error={error}>
      <header className="page-header"><div><p className="eyebrow">Default list</p><h1>Watchlist</h1></div></header>
      <div className="filters">
        <input placeholder="Add ticker" value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())} />
        <button className="button" onClick={() => update('POST')}><Star size={16} />Add</button>
      </div>
      <div className="table-wrap"><table><tbody>{(data.items || []).map((item) => (
        <tr key={item.symbol}><td><Link to={`/stocks/${item.symbol}`}>{item.symbol}</Link></td><td>{item.name}</td><td>{item.sector}</td><td><button onClick={() => remove(item.symbol)}>Remove</button></td></tr>
      ))}</tbody></table></div>
    </State>
  );
}

createRoot(document.getElementById('root')).render(<Shell />);
