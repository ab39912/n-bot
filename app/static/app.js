const feed = document.querySelector('#feed');
const watchlistEl = document.querySelector('#watchlist');
const warning = document.querySelector('#source-warning');
let watchlist = JSON.parse(localStorage.getItem('nbot-watchlist') || 'null');
let currentFilter = 'all';
let currentMarket = 'US';
let newsOffset = 0;
let selectedChartSymbol = null;
const newsPageSize = 40;

const escapeHTML = (value = '') => value.replace(/[&<>'"]/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
const timeAgo = iso => {
  const seconds = Math.max(0, (Date.now() - new Date(iso)) / 1000);
  if (seconds < 3600) return `${Math.max(1, Math.floor(seconds / 60))}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
};
async function loadQuote(symbol) {
  const card = document.createElement('article'); card.className = 'quote'; card.dataset.symbol = symbol;
  card.innerHTML = `<div class="quote-top"><span class="quote-symbol">${escapeHTML(symbol)}</span><button class="remove" aria-label="Remove ${escapeHTML(symbol)}">×</button></div><div class="quote-loading">Loading quote…</div>`;
  watchlistEl.append(card);
  card.querySelector('.remove').onclick = () => removeTicker(symbol);
  try {
    const response = await fetch(`/api/stocks/${encodeURIComponent(symbol)}`);
    if (!response.ok) throw new Error();
    const quote = await response.json(); const direction = quote.change > 0 ? 'positive' : quote.change < 0 ? 'negative' : 'neutral';
    card.innerHTML = `<div class="quote-top"><span class="quote-symbol">${escapeHTML(symbol)}</span><button class="remove" aria-label="Remove ${escapeHTML(symbol)}">×</button></div><div class="quote-price">${quote.currency === 'INR' ? '₹' : '$'}${quote.price.toLocaleString()}</div><div class="change ${direction}">${quote.change >= 0 ? '+' : ''}${quote.change} · ${quote.change_percent >= 0 ? '+' : ''}${quote.change_percent}%</div><div class="change neutral">Delayed quote</div>`;
    card.querySelector('.remove').onclick = () => removeTicker(symbol);
  } catch { card.querySelector('.quote-loading').textContent = 'Quote unavailable'; }
}
function renderWatchlist() { watchlistEl.innerHTML = ''; watchlist.forEach(loadQuote); }
function saveWatchlist() { localStorage.setItem('nbot-watchlist', JSON.stringify(watchlist)); renderWatchlist(); if(currentFilter === 'watchlist') { loadNews(); loadMyStocks(); } }
function removeTicker(symbol) { watchlist = watchlist.filter(item => item !== symbol); saveWatchlist(); }

async function loadNews(append = false) {
  const loadMore = document.querySelector('#load-more');
  if (!append) { newsOffset = 0; feed.innerHTML = '<div class="loader">Gathering the latest stories…</div>'; }
  loadMore.hidden = true;
  const params = new URLSearchParams({limit: newsPageSize, offset: newsOffset});
  if (currentFilter === 'watchlist') params.set('symbols', watchlist.join(','));
  if (currentFilter === 'india') params.set('market', 'india');
  try {
    const response = await fetch(`/api/news?${params}`); if (!response.ok) throw new Error(); const data = await response.json();
    const failed = Object.keys(data.source_errors || {}); warning.hidden = failed.length === 0;
    warning.textContent = failed.length ? `Some publishers are temporarily unavailable: ${failed.join(', ')}. Showing the sources that responded.` : '';
    if (!data.articles.length && !append) { feed.innerHTML = '<div class="empty">No matching stories yet. Try “All news” or add more stocks.</div>'; return; }
    const cards = data.articles.map(article => `<article class="story"><div class="story-meta"><span>${escapeHTML(article.source)}${article.translated ? ' · Translated' : ''}</span><span>${timeAgo(article.published_at)}</span></div><h3>${escapeHTML(article.title)}</h3>${article.summary ? `<p class="story-summary">${escapeHTML(article.summary)}</p>` : ''}<div class="story-bottom"><div class="tags">${article.tickers.map(t => `<span class="tag">${escapeHTML(t)}</span>`).join('')}</div><a class="read" href="${escapeHTML(article.url)}" target="_blank" rel="noopener noreferrer">Read source ↗</a></div></article>`).join('');
    if (append) feed.insertAdjacentHTML('beforeend', cards); else feed.innerHTML = cards;
    newsOffset += data.articles.length;
    loadMore.hidden = data.articles.length < newsPageSize;
  } catch { feed.innerHTML = '<div class="empty">The briefing could not load. Check your connection and try again.</div>'; }
}

async function loadMovers() {
  const container = document.querySelector('#movers');
  container.innerHTML = '<div class="loader">Loading market movers…</div>';
  try {
    const response = await fetch(`/api/movers?market=${currentMarket}`); if (!response.ok) throw new Error();
    const data = await response.json();
    const panel = (title, rows, direction) => `<section class="mover-panel"><h3>${title}</h3>${rows.map(row => `<div class="mover-row"><div class="mover-name"><strong>${escapeHTML(row.display_symbol)}</strong><small>${escapeHTML(row.name)}</small></div><span class="mover-price">${row.currency === 'INR' ? '₹' : '$'}${row.price.toLocaleString()}</span><span class="mover-change ${direction}">${row.change_percent >= 0 ? '+' : ''}${row.change_percent}%</span></div>`).join('')}</section>`;
    container.innerHTML = panel('Top gainers', data.gainers, 'positive') + panel('Top losers', data.losers, 'negative');
  } catch { container.innerHTML = '<div class="empty">Market movers are temporarily unavailable.</div>'; }
}

function sparkline(values, direction) {
  if (!values || values.length < 2) return '';
  const min = Math.min(...values); const max = Math.max(...values); const range = max - min || 1;
  const points = values.map((value, index) => `${(index / (values.length - 1) * 100).toFixed(1)},${(66 - ((value - min) / range * 60)).toFixed(1)}`).join(' ');
  return `<svg class="sparkline ${direction}" viewBox="0 0 100 72" preserveAspectRatio="none" role="img" aria-label="30-day price chart"><line x1="0" y1="68" x2="100" y2="68"></line><polyline points="${points}"></polyline></svg>`;
}

async function loadMyStocks() {
  const container = document.querySelector('#movers');
  if (!watchlist.length) { container.innerHTML = '<div class="empty">Add a stock above to see its movement and chart.</div>'; return; }
  container.innerHTML = '<div class="loader">Loading your stocks…</div>';
  try {
    const response = await fetch(`/api/watchlist?symbols=${encodeURIComponent(watchlist.join(','))}`); if (!response.ok) throw new Error();
    const data = await response.json();
    if (!data.stocks.length) throw new Error();
    container.innerHTML = `<div class="watch-graphs">${data.stocks.map(stock => {
      const direction = stock.change_percent > 0 ? 'positive' : stock.change_percent < 0 ? 'negative' : 'neutral';
      const sign = stock.change_percent >= 0 ? '+' : '';
      return `<article class="stock-graph" data-symbol="${escapeHTML(stock.symbol)}" role="button" tabindex="0" aria-label="Open candlestick chart for ${escapeHTML(stock.display_symbol)}"><div class="graph-head"><span class="graph-symbol">${escapeHTML(stock.display_symbol)}</span><span class="mover-change ${direction}">${sign}${stock.change_percent}%</span></div><div class="graph-price">${stock.currency === 'INR' ? '₹' : '$'}${stock.price.toLocaleString()}</div>${sparkline(stock.history, direction)}</article>`;
    }).join('')}</div>`;
    container.querySelectorAll('.stock-graph').forEach(card => {
      card.onclick = () => openChart(card.dataset.symbol);
      card.onkeydown = event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openChart(card.dataset.symbol); } };
    });
  } catch { container.innerHTML = '<div class="empty">Your stock movements are temporarily unavailable.</div>'; }
}

function candleSVG(candles) {
  const width = 900, height = 430, left = 58, right = 18, top = 20, priceBottom = 310, volumeTop = 342, volumeBottom = 398;
  const lows = candles.map(item => item.low), highs = candles.map(item => item.high), volumes = candles.map(item => item.volume || 0);
  const minPrice = Math.min(...lows), maxPrice = Math.max(...highs), priceRange = maxPrice - minPrice || 1, maxVolume = Math.max(...volumes) || 1;
  const plotWidth = width - left - right, step = plotWidth / candles.length, bodyWidth = Math.max(1.2, Math.min(8, step * .62));
  const x = index => left + step * (index + .5);
  const y = value => top + (maxPrice - value) / priceRange * (priceBottom - top);
  const grid = Array.from({length:5}, (_, index) => {
    const ratio = index / 4, lineY = top + ratio * (priceBottom - top), value = maxPrice - ratio * priceRange;
    return `<line class="chart-grid" x1="${left}" y1="${lineY}" x2="${width-right}" y2="${lineY}"></line><text class="chart-axis-label" x="${left-7}" y="${lineY+4}" text-anchor="end">${value.toLocaleString(undefined,{maximumFractionDigits:2})}</text>`;
  }).join('');
  const bars = candles.map((item, index) => {
    const cx = x(index), openY = y(item.open), closeY = y(item.close), highY = y(item.high), lowY = y(item.low);
    const bodyY = Math.min(openY, closeY), bodyHeight = Math.max(1.2, Math.abs(closeY - openY));
    const klass = item.close >= item.open ? 'candle-up' : 'candle-down';
    const volumeHeight = item.volume / maxVolume * (volumeBottom - volumeTop);
    return `<g class="${klass}"><line class="candle-wick" x1="${cx}" y1="${highY}" x2="${cx}" y2="${lowY}"></line><rect class="candle-body" x="${cx-bodyWidth/2}" y="${bodyY}" width="${bodyWidth}" height="${bodyHeight}"></rect><rect class="volume-bar" x="${cx-bodyWidth/2}" y="${volumeBottom-volumeHeight}" width="${bodyWidth}" height="${volumeHeight}"></rect></g>`;
  }).join('');
  const labelIndexes = [...new Set([0, Math.floor((candles.length - 1) / 2), candles.length - 1])];
  const dates = labelIndexes.map(index => `<text class="chart-axis-label" x="${x(index)}" y="420" text-anchor="middle">${new Date(candles[index].date + 'T00:00:00').toLocaleDateString(undefined,{month:'short',day:'numeric',year:'2-digit'})}</text>`).join('');
  return `<svg class="candle-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Daily candlestick price chart">${grid}<line class="chart-grid" x1="${left}" y1="${volumeBottom}" x2="${width-right}" y2="${volumeBottom}"></line>${bars}${dates}</svg>`;
}

async function loadCandleChart(period = '3mo') {
  const chart = document.querySelector('#candle-chart');
  chart.innerHTML = '<div class="loader">Loading candlestick chart…</div>';
  try {
    const response = await fetch(`/api/stocks/${encodeURIComponent(selectedChartSymbol)}/candles?period=${period}`); if (!response.ok) throw new Error();
    const data = await response.json(); chart.innerHTML = candleSVG(data.candles);
  } catch { chart.innerHTML = '<div class="empty">Candlestick data is temporarily unavailable.</div>'; }
}

function openChart(symbol) {
  selectedChartSymbol = symbol;
  document.querySelector('#chart-title').textContent = symbol;
  document.querySelectorAll('.chart-ranges button').forEach(button => button.classList.toggle('active', button.dataset.period === '3mo'));
  const dialog = document.querySelector('#chart-dialog'); dialog.showModal(); loadCandleChart();
}

function setPulseMode(myStocks) {
  document.querySelector('#movers-title').textContent = myStocks ? 'My stocks' : 'Top movers';
  document.querySelector('#market-tabs').hidden = myStocks;
  document.querySelector('#pulse-note').textContent = myStocks
    ? 'Daily movement with the last 30 trading days shown below.'
    : 'Ranked by daily move within N-BOT’s tracked liquid large-cap universe.';
  if (myStocks) loadMyStocks(); else loadMovers();
}

document.querySelector('#ticker-form').addEventListener('submit', async event => {
  event.preventDefault();
  const input = document.querySelector('#ticker-input'); const market = document.querySelector('#ticker-market').value;
  const status = document.querySelector('#ticker-status'); const button = document.querySelector('#ticker-add');
  let symbol = input.value.trim().toUpperCase();
  if (market === 'IN' && symbol && !symbol.endsWith('.NS') && !symbol.endsWith('.BO')) symbol += '.NS';
  status.className = '';
  if (!/^[A-Z][A-Z0-9.-]{0,14}$/.test(symbol)) { status.textContent = 'Enter a valid ticker, such as AAPL or RELIANCE.'; status.className = 'error'; return; }
  if (watchlist.includes(symbol)) { status.textContent = `${symbol} is already in your stocks.`; return; }
  if (watchlist.length >= 12) { status.textContent = 'You can track up to 12 stocks.'; status.className = 'error'; return; }
  button.disabled = true; button.textContent = 'Checking…'; status.textContent = `Checking ${symbol}…`;
  try {
    const response = await fetch(`/api/watchlist?symbols=${encodeURIComponent(symbol)}`); const data = response.ok ? await response.json() : null;
    if (!data?.stocks?.length) throw new Error();
    watchlist.push(symbol); input.value = ''; status.textContent = `${symbol} added.`; saveWatchlist();
  } catch { status.textContent = `Could not find market data for ${symbol}. Check the ticker and market.`; status.className = 'error'; }
  finally { button.disabled = false; button.textContent = 'Add'; }
});
document.querySelectorAll('.filter').forEach(button => button.onclick = () => { document.querySelector('.filter.active').classList.remove('active'); button.classList.add('active'); currentFilter = button.dataset.filter; setPulseMode(currentFilter === 'watchlist'); loadNews(); });
document.querySelectorAll('.market-tab').forEach(button => button.onclick = () => { document.querySelector('.market-tab.active').classList.remove('active'); button.classList.add('active'); currentMarket = button.dataset.market; loadMovers(); });
document.querySelector('#load-more').onclick = () => loadNews(true);
document.querySelector('#chart-close').onclick = () => document.querySelector('#chart-dialog').close();
document.querySelector('#chart-dialog').onclick = event => { if (event.target === event.currentTarget) event.currentTarget.close(); };
document.querySelectorAll('.chart-ranges button').forEach(button => button.onclick = () => { document.querySelector('.chart-ranges button.active').classList.remove('active'); button.classList.add('active'); loadCandleChart(button.dataset.period); });

async function start() { const config = await fetch('/api/config').then(r => r.json()); if (!watchlist) watchlist = config.watchlist; renderWatchlist(); loadMovers(); loadNews(); }
start();
