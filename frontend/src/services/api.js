/**
 * API Service for Swing Trade Analyzer
 * Connects to Flask backend on port 5001
 *
 * v2.0: Added fundamentals endpoint for rich fundamental data
 * v2.1: Added TradingView screener endpoints for batch scanning
 * v2.2: Added Support & Resistance endpoint
 * v2.3: Added Validation Engine endpoints (Day 17)
 * v2.4: Added Cache Management endpoints (Day 29)
 * v2.5: Added Pattern Detection endpoint (Day 44)
 * v2.6: Added Fear & Greed Index endpoint (Day 44 - v4.5 Categorical Assessment)
 * v2.7: Added Earnings Calendar endpoint (Day 49 - v4.10)
 * v2.8: Added Sector Rotation endpoint (Day 58 - v4.19)
 */

const API_BASE_URL = 'http://localhost:5001/api';

/**
 * Fetch stock data for a given ticker
 * Returns price history, basic info, and volume data
 */
export async function fetchStockData(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/stock/${ticker.toUpperCase()}`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch ${ticker}`);
    }
    
    const data = await response.json();
    
    // Transform data for frontend consumption
    // NOTE: fundamentals are NOT included here (SRP).
    // Single source of truth: /api/fundamentals/ via DataProvider.
    return {
      ticker: data.ticker,
      name: data.name,
      sector: data.sector,
      industry: data.industry,
      currentPrice: data.currentPrice,
      price52wAgo: data.price52wAgo,
      price13wAgo: data.price13wAgo,
      fiftyTwoWeekHigh: data.fiftyTwoWeekHigh,
      fiftyTwoWeekLow: data.fiftyTwoWeekLow,
      avgVolume: data.avgVolume,
      avgVolume10d: data.avgVolume10d,
      quoteType: data.quoteType ?? null,  // Day 123: 'ETF' / 'EQUITY' (yfinance); null if the info provider lacks it
      // Day 126 (Data Sources tab): identity. This object is rebuilt field by field (Golden Rule 30), so each one is listed.
      exchange: data.exchange ?? null,               // Yahoo's own name: 'Toronto', 'Cboe CA', 'NYSEArca'
      currency: data.currency ?? null,               // 'USD' / 'CAD'
      instrumentClass: data.instrumentClass ?? null, // 'Stock' | 'ETF' | 'Leveraged ETF' | 'CDR' | 'Unknown' (inferred)
      classBasis: data.classBasis ?? null,           // why: "ETF with '3X' in the name"
      priceHistory: data.priceHistory,
      dataPoints: data.dataPoints,
      oldestDate: data.oldestDate,
      newestDate: data.newestDate,
      // Day 135: this object is rebuilt field by field (Golden Rule 30). Without this line the saved-prices facts never reach the page.
      priceFreshness: data.priceFreshness ?? null,
      // Day 135: {integrity, tracking} header notes (Golden Rule 30: listed here or they never reach the page)
      dataNotes: data.dataNotes ?? null
    };
    
  } catch (error) {
    console.error('Error fetching stock data:', error);
    throw error;
  }
}

/**
 * Fetch rich fundamental data for scoring
 * Uses multi-source providers (Finnhub, AlphaVantage, yfinance) with fallback chain
 * 
 * Returns:
 * - ROE, ROIC, ROA
 * - EPS Growth, Revenue Growth
 * - Debt/Equity, Profit Margins
 */
export async function fetchFundamentals(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/fundamentals/${ticker.toUpperCase()}`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch fundamentals for ${ticker}`);
    }
    
    const data = await response.json();
    
    // Return normalized fundamental data
    return {
      source: data.source,
      ticker: data.ticker,
      roe: data.roe,
      roic: data.roic,
      roa: data.roa,
      epsGrowth: data.epsGrowth,
      revenueGrowth: data.revenueGrowth,
      debtToEquity: data.debtToEquity,
      profitMargin: data.profitMargin,
      operatingMargin: data.operatingMargin,
      pegRatio: data.pegRatio,
      pe: data.pe,
      forwardPe: data.forwardPe,
      marketCap: data.marketCap,
      beta: data.beta,
      dividendYield: data.dividendYield,
      fieldSources: data._field_sources || null,  // Day 123: which provider gave each field (basis differs)
      timestamp: data.timestamp
    };
    
  } catch (error) {
    console.error('Error fetching fundamentals:', error);
    // Return null to indicate failure - caller can handle gracefully
    return null;
  }
}

/**
 * Fetch SPY data for relative strength calculations
 */
export async function fetchSPYData() {
  try {
    const response = await fetch(`${API_BASE_URL}/market/spy`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to fetch SPY data');
    }
    
    // Day 124: pass-through, not a field whitelist (Golden Rule 30/47), so `trend`
    // (Market backdrop card) arrives. Every reader uses named keys.
    const data = await response.json();
    return { ...data, sma50Declining: data.sma50Declining || false };  // Day 57: early bear indicator

  } catch (error) {
    console.error('Error fetching SPY data:', error);
    throw error;
  }
}

/**
 * Day 124 (redesign Step 7): trend facts for one market index (SPY or QQQ),
 * completed bars only. Throws on failure; callers decide how to isolate it.
 */
export async function fetchIndexTrend(ticker) {
  const response = await fetch(`${API_BASE_URL}/market/index/${ticker}`);
  if (!response.ok) {
    let message = `Failed to fetch ${ticker} trend (HTTP ${response.status})`;
    try {
      const body = await response.json();
      if (body?.error) message = body.error;
    } catch (_) { /* non-JSON error body: keep the status message */ }
    throw new Error(message);
  }
  return response.json();
}

/**
 * Fetch VIX data for risk assessment
 */
export async function fetchVIXData() {
  try {
    const response = await fetch(`${API_BASE_URL}/market/vix`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to fetch VIX data');
    }
    
    const data = await response.json();
    
    return {
      ticker: data.ticker,
      current: data.current,
      regime: data.regime,
      isRisky: data.isRisky
    };
    
  } catch (error) {
    console.error('Error fetching VIX data:', error);
    // Return null VIX — let assessRiskMacro() handle missing data honestly
    // instead of pretending VIX is 20 (normal).
    return {
      ticker: 'VIX',
      current: null,
      regime: 'unknown',
      isRisky: null,
      fallback: true
    };
  }
}

/**
 * Check backend health
 * v4.14: Multi-Source Data Provider status
 */
export async function checkBackendHealth() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);

    if (!response.ok) {
      return { healthy: false, error: 'Backend not responding' };
    }

    const data = await response.json();

    return {
      healthy: data.status === 'healthy',
      version: data.version,
      dataProviderAvailable: data.data_provider_available || false,
      providers: data.providers || null,
      tradingviewAvailable: data.tradingview_available,
      srEngineAvailable: data.sr_engine_available,
      cacheSize: data.cache_size,
      timestamp: data.timestamp
    };

  } catch (error) {
    return { healthy: false, error: error.message };
  }
}

/**
 * Fetch all data needed for analysis
 * Combines stock, fundamentals, SPY, and VIX in parallel
 */
export async function fetchAnalysisData(ticker) {
  try {
    // Fetch all data in parallel for speed
    const [stockData, fundamentals, spyData, vixData] = await Promise.all([
      fetchStockData(ticker),
      fetchFundamentals(ticker),
      fetchSPYData(),
      fetchVIXData()
    ]);
    
    // Attach fundamentals to stock data (single source: /api/fundamentals/)
    if (fundamentals) {
      stockData.fundamentals = {
        ...fundamentals,
        enriched: true,
        enrichedSource: fundamentals.source
      };
    } else {
      // Fundamentals fetch failed — mark explicitly so scoring engine
      // returns dataQuality: 'unavailable' instead of scoring null fields.
      stockData.fundamentals = {
        dataQuality: 'unavailable',
        enriched: false
      };
    }

    return {
      stock: stockData,
      spy: spyData,
      vix: vixData,
      fundamentals: fundamentals
    };
    
  } catch (error) {
    console.error('Error fetching analysis data:', error);
    throw error;
  }
}

// ============================================
// TRADINGVIEW SCREENER ENDPOINTS (Day 11/12)
// ============================================

/**
 * Fetch available scanning strategies
 * Returns list of strategies with descriptions
 */
export async function fetchScanStrategies() {
  try {
    const response = await fetch(`${API_BASE_URL}/scan/strategies`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to fetch scan strategies');
    }
    
    const data = await response.json();
    
    return {
      tradingviewAvailable: data.tradingview_available,
      strategies: data.strategies,
      notes: data.notes
    };
    
  } catch (error) {
    console.error('Error fetching scan strategies:', error);
    throw error;
  }
}

/**
 * Scan for swing trade candidates using TradingView screener
 * 
 * @param {string} strategy - 'reddit', 'minervini', 'momentum', 'value', 'best'
 * @param {number} limit - max results (default 50, max 100)
 * @param {string} marketIndex - 'all', 'sp500', 'nasdaq100', 'dow30'
 * @returns {object} - { strategy, marketIndex, totalMatches, returned, candidates[] }
 */
export async function fetchScanResults(strategy = 'reddit', limit = 50, marketIndex = 'all') {
  try {
    const response = await fetch(
      `${API_BASE_URL}/scan/tradingview?strategy=${strategy}&limit=${limit}&market_index=${marketIndex}`
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to scan for candidates');
    }

    const data = await response.json();

    return {
      strategy: data.strategy,
      marketIndex: data.marketIndex,
      totalMatches: data.totalMatches,
      returned: data.returned,
      limit: data.limit,
      timestamp: data.timestamp,
      candidates: data.candidates || []
    };
    
  } catch (error) {
    console.error('Error scanning for candidates:', error);
    throw error;
  }
}

/**
 * Batch breakout status for scan results (Day 81, Breakout Enhancement Plan Task 2.2)
 * One request for up to 20 tickers instead of one request per row.
 *
 * @param {string[]} tickers - up to 20 ticker symbols
 * @returns {object} - { results: { TICKER: { status, humanAction, breakoutLevel, rvol, asOfDate, source } | { error } }, requested }
 */
export async function fetchBreakoutBatch(tickers) {
  try {
    const response = await fetch(`${API_BASE_URL}/breakout/batch`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tickers }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to fetch breakout batch');
    }

    return await response.json();

  } catch (error) {
    console.error('Error fetching breakout batch:', error);
    throw error;
  }
}

/**
 * Single-ticker breakout status for the Analyze Stock page (Day 82; simple rules Day 125).
 * @param {string} ticker
 * @returns {object} - { status, humanAction, asOfDate, currentPrice, breakoutLevel, pctFromLevel,
 *   breakoutDate, breakoutAge, rvol, ... } or { error } (Day 125: a failure is
 *   returned as { error } so the card can say so, never null/hidden)
 */
export async function fetchBreakout(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/breakout/${ticker.toUpperCase()}`);
    if (!response.ok) {
      let msg = `HTTP ${response.status}`;
      try { const body = await response.json(); msg = body.message || body.error || msg; } catch (_) { /* non-JSON body */ }
      return { error: msg };
    }
    return await response.json();
  } catch (error) {
    console.error('Error fetching breakout status:', error);
    return { error: 'backend not reachable' };
  }
}

// ============================================
// SUPPORT & RESISTANCE ENDPOINT (Day 14)
// ============================================

/**
 * Fetch Support & Resistance levels for a ticker
 * 
 * Returns:
 * Day 126: served by the simple S&R engine (backend/simple_sr.py). BREAKING for the old fields:
 * levelScores, mtf, resistanceProjected, supportProjected, pivotSelection and tradeViability are
 * no longer sent (they remain on ?engine=legacy only).
 * - support: nearest-first zone edges below price (each zone's HIGH, the Buy price, unless meta.entryBasis is 'last_close_inside_zone' (then suggestedEntry is the last completed close))
 * - resistance: nearest-first zone edges above price (each zone's LOW, the Target)
 * - method: 'simple'
 * - suggestedEntry: Nearest support (entry point)
 * - suggestedStop: support − 2×ATR; null when ATR is unavailable (Day 123)
 * - suggestedTarget: Nearest resistance (profit target)
 * - riskReward: Risk/Reward ratio
 * - meta: levelsPrice (the last completed close the zones are placed around, Day 140; currentPrice stays live), ATR, zones [{low, high, mid, swings, side, insideZone, nearest, lastSwingDate}], nearHigh52w,
 *   high52w, confirmedThrough, proximityFilter, engine; plus ADX/RSI/volume/candle fields
 */
export async function fetchSupportResistance(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/sr/${ticker.toUpperCase()}`);
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch S&R for ${ticker}`);
    }
    
    const data = await response.json();
    
    return {
      ticker: data.ticker,
      currentPrice: data.currentPrice,
      volume: data.volume,  // Day 85: today's raw volume, added for watchlist scans
      change: data.change,  // Day 85: day change %, added for watchlist scans
      method: data.method,
      support: data.support || [],
      resistance: data.resistance || [],
      allSupport: data.allSupport || [],      // Day 26: Include all historical support levels
      allResistance: data.allResistance || [], // Day 26: Include all historical resistance levels
      suggestedEntry: data.suggestedEntry,
      suggestedStop: data.suggestedStop,
      suggestedTarget: data.suggestedTarget,
      riskReward: data.riskReward,
      dataPoints: data.dataPoints,
      timestamp: data.timestamp,
      meta: data.meta || {}
    };
    
  } catch (error) {
    console.error('Error fetching S&R:', error);
    return null;
  }
}

/**
 * Fetch analysis data WITH Support & Resistance + Pattern Detection + Fear & Greed + Earnings
 * Enhanced version that includes S&R levels, patterns, sentiment, and earnings in parallel
 * v4.5: Added Fear & Greed Index for categorical assessment
 * v4.10: Added Earnings Calendar for event risk warning
 */
export async function fetchFullAnalysisData(ticker) {
  try {
    const [stockData, fundamentals, spyData, vixData, srData, patterns, fearGreed, earnings, sectorData, freshness, qqqData] = await Promise.all([
      fetchStockData(ticker),
      fetchFundamentals(ticker),
      fetchSPYData(),
      fetchVIXData(),
      fetchSupportResistance(ticker),
      fetchPatterns(ticker),
      fetchFearGreed(),
      fetchEarnings(ticker),
      fetchSectorRotation().catch(err => {
        // Day 94: fetchSectorRotation() now throws (so the Sectors tab can show
        // a visible error banner instead of failing silently) — but a sector-data
        // failure shouldn't take down the whole Analyze page, so isolate it here.
        console.error('Error fetching sector rotation:', err);
        return null;
      }),  // Day 58: Fetch sector rotation (cached per trading day)
      fetchDataFreshness(ticker),  // Day 59: Data freshness for UI meter
      // Day 124: Nasdaq-100 for the Market backdrop card. Isolated so a QQQ failure
      // shows "couldn't load" on that row instead of failing the page (Golden Rule 32).
      fetchIndexTrend('QQQ').catch(err => {
        console.error('Error fetching QQQ trend:', err);
        return { error: err.message };
      }),
    ]);

    // Attach fundamentals to stock data (single source: /api/fundamentals/)
    if (fundamentals) {
      stockData.fundamentals = {
        ...fundamentals,
        enriched: true,
        enrichedSource: fundamentals.source
      };
    } else {
      // Fundamentals fetch failed — mark explicitly so scoring engine
      // returns dataQuality: 'unavailable' instead of scoring null fields.
      stockData.fundamentals = {
        dataQuality: 'unavailable',
        enriched: false
      };
    }

    return {
      stock: stockData,
      spy: spyData,
      qqq: qqqData,  // Day 124: { ticker, trend } or { error }
      vix: vixData,
      fundamentals: fundamentals,
      sr: srData,
      patterns: patterns,
      fearGreed: fearGreed,
      earnings: earnings,
      sectorRotation: sectorData,  // Day 58: Sector rotation data
      freshness: freshness,  // Day 59: Data freshness for UI meter
    };

  } catch (error) {
    console.error('Error fetching full analysis data:', error);
    throw error;
  }
}

// ============================================ 
// VALIDATION ENGINE ENDPOINTS (Day 17)
// ============================================

// ============================================
// CACHE MANAGEMENT (Day 29)
// ============================================

/**
 * Clear backend cache to ensure fresh data
 * Use at start of session or when data seems stale
 *
 * @returns {object} - { success, message, cleared_count }
 */
export async function clearBackendCache() {
  try {
    const response = await fetch(`${API_BASE_URL}/cache/clear`, {
      method: 'POST'
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to clear cache');
    }

    return await response.json();

  } catch (error) {
    console.error('Error clearing cache:', error);
    throw error;
  }
}

/**
 * Clear only the market_cache table (Sector Rotation, Sub-Industry Watch,
 * SRPS Pullback Screener, Market Phase) — the Sectors tab's own scoped
 * refresh, so it doesn't have to pay the cost of wiping every ticker's
 * OHLCV/fundamentals cache the way the full "Refresh Session" button does.
 *
 * @returns {object} - { status, message, cache }
 */
export async function clearMarketCache() {
  try {
    const response = await fetch(`${API_BASE_URL}/cache/clear?type=market`, {
      method: 'POST'
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to clear market cache');
    }

    return await response.json();

  } catch (error) {
    console.error('Error clearing market cache:', error);
    throw error;
  }
}

/**
 * Get cache status
 * @returns {object} - { cache_size, ttl_seconds }
 */
export async function getCacheStatus() {
  try {
    const response = await fetch(`${API_BASE_URL}/cache/status`);

    if (!response.ok) {
      return { cache_size: 0, error: 'Failed to get cache status' };
    }

    return await response.json();

  } catch (error) {
    console.error('Error getting cache status:', error);
    return { cache_size: 0, error: error.message };
  }
}

// ============================================
// DATA PROVENANCE (Day 38)
// ============================================

/**
 * Fetch data source provenance for a ticker
 * Shows where each data point comes from, cache status, and calculation formulas
 *
 * @param {string} ticker - Stock ticker symbol
 * @returns {object} - Provenance info with sources, cache status, and formulas
 */
export async function fetchDataProvenance(ticker) {
  // Day 126: returns {error} on failure instead of null, so the Data Sources tab can say what went wrong and offer Retry
  // (a null used to render as a blank section). Callers must treat a result with `.error` as a failure.
  try {
    const response = await fetch(`${API_BASE_URL}/provenance/${ticker.toUpperCase()}`);

    if (!response.ok) {
      let reason = `HTTP ${response.status}`;
      try { reason = (await response.json()).error || reason; } catch (e) { /* body was not JSON */ }
      return { error: `Failed to fetch provenance for ${ticker}: ${reason}` };
    }

    return await response.json();

  } catch (error) {
    console.error('Error fetching data provenance:', error);
    return { error: `Could not reach the backend: ${error.message}` };
  }
}

/**
 * Which provider serves which market, as TESTED (backend/reference/provider_coverage.json, dated).
 * Returns the file's JSON, or {error} so the tab can say the table is unavailable.
 */
export async function fetchProviderCoverage() {
  try {
    const response = await fetch(`${API_BASE_URL}/data-sources/coverage`);
    if (!response.ok) {
      let reason = `HTTP ${response.status}`;
      try { reason = (await response.json()).error || reason; } catch (e) { /* not JSON */ }
      return { error: reason };
    }
    return await response.json();
  } catch (error) {
    console.error('Error fetching provider coverage:', error);
    return { error: error.message };
  }
}

// ============================================
// PATTERN DETECTION (Day 44 - v4.2)
// ============================================

/**
 * Fetch pattern detection results for a ticker
 * Detects VCP, Cup & Handle, and Flat Base patterns
 * Also includes Minervini's Trend Template check
 *
 * @param {string} ticker - Stock ticker symbol
 * @returns {object} - Pattern detection results
 */
export async function fetchPatterns(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/patterns/${ticker.toUpperCase()}`);

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch patterns for ${ticker}`);
    }

    const data = await response.json();

    return {
      ticker: data.ticker,
      dataPoints: data.data_points,
      analysisDate: data.analysis_date,
      patterns: {
        vcp: data.patterns.vcp,
        cupHandle: data.patterns.cup_handle,
        flatBase: data.patterns.flat_base
      },
      summary: {
        patternsDetected: data.summary.patterns_detected,
        count: data.summary.count,
        bestPattern: data.summary.best_pattern,
        bestConfidence: data.summary.best_confidence
      },
      trendTemplate: data.trend_template
    };

  } catch (error) {
    console.error('Error fetching patterns:', error);
    return null;
  }
}

// ============================================
// FEAR & GREED INDEX (Day 44 - v4.5 Categorical Assessment)
// ============================================

/**
 * Fetch CNN Fear & Greed Index for sentiment assessment
 * Part of v4.5 Categorical Assessment System
 *
 * @returns {object} - Fear & Greed data with value, rating, assessment
 */
export async function fetchFearGreed() {
  try {
    const response = await fetch(`${API_BASE_URL}/fear-greed`);

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to fetch Fear & Greed Index');
    }

    const data = await response.json();

    return {
      value: data.value,
      rating: data.rating,
      assessment: data.assessment,
      timestamp: data.timestamp,
      previousClose: data.previousClose,
      source: data.source,
      error: data.error || null,
      fallback: data.fallback || false  // Day 61: Preserve fallback flag for honest UI display
    };

  } catch (error) {
    console.error('Error fetching Fear & Greed Index:', error);
    // Return null — let categorical assessment handle "no data" honestly
    // instead of pretending we have neutral sentiment.
    // assessSentiment() checks for null and returns gray "Neutral" with
    // "data unavailable" reason, which is the honest answer.
    return null;
  }
}

// ============================================
// EARNINGS CALENDAR (Day 49 - v4.10)
// ============================================

/**
 * Fetch earnings calendar for a ticker
 * Warns about upcoming earnings to avoid event/gap risk
 * Part of v4.10 Earnings Calendar Warning
 *
 * @param {string} ticker - Stock ticker symbol
 * @param {number} days - Warning window in days (default 7)
 * @returns {object} - Earnings info with warning if applicable
 */
/** Day 123: the app's earnings warning window, shared with the Fundamentals card copy. */
export const EARNINGS_WARNING_DAYS = 7;

export async function fetchEarnings(ticker, days = EARNINGS_WARNING_DAYS) {
  try {
    const response = await fetch(`${API_BASE_URL}/earnings/${ticker.toUpperCase()}?days=${days}`);

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || `Failed to fetch earnings for ${ticker}`);
    }

    const data = await response.json();

    return {
      ticker: data.ticker,
      hasUpcoming: data.has_upcoming,
      earningsDate: data.earnings_date,
      daysUntil: data.days_until,
      warning: data.warning,
      recommendation: data.recommendation,
      source: data.source
    };

  } catch (error) {
    console.error('Error fetching earnings:', error);
    // Return safe default on error
    return {
      ticker: ticker,
      hasUpcoming: null,  // Day 61: null = "unknown/error", false = "confirmed no earnings"
      earningsDate: null,
      daysUntil: null,
      warning: null,
      recommendation: 'Could not fetch earnings data',
      source: null,
      error: error.message
    };
  }
}

// ============================================
// DATA FRESHNESS (Day 59 - v4.20 Cache Audit)
// ============================================

/**
 * Fetch data freshness metadata for UI Freshness Meter
 * Returns cache age/status for all data sources (OHLCV, fundamentals, SPY, VIX, sectors)
 *
 * @param {string} ticker - Optional ticker for ticker-specific freshness
 * @returns {object} - { sources: [{ name, status, ageMinutes, cachedAt }], timestamp }
 */
export async function fetchDataFreshness(ticker = '') {
  try {
    const url = ticker
      ? `${API_BASE_URL}/data/freshness?ticker=${ticker.toUpperCase()}`
      : `${API_BASE_URL}/data/freshness`;
    const response = await fetch(url);

    if (!response.ok) {
      return null;
    }

    return await response.json();

  } catch (error) {
    console.error('Error fetching data freshness:', error);
    return null;
  }
}

// ============================================
// SECTOR ROTATION (Day 58 - v4.19)
// ============================================

/**
 * Fetch sector rotation data for all 11 SPDR sector ETFs
 * Returns RS ratio vs SPY and RRG quadrant classification
 *
 * @returns {object} - { sectors[], mapping, sectorCount, timestamp }
 */
export async function fetchSectorRotation() {
  const response = await fetch(`${API_BASE_URL}/sectors/rotation`);

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch sector rotation data');
  }

  // Day 107 audit fix (Golden Rule 30, root cause): this was the ORIGINAL
  // whitelist-reconstruction offender the rule is named after — it had
  // already silently dropped fields twice before (size_rotation/size_signal
  // Day 67, macro_alignment Day 92), each "fixed" by extending the whitelist
  // rather than switching to pass-through. Every sibling function added since
  // (fetchSubIndustryRotation, fetchSrpsPullbackScreen,
  // fetchSubIndustryPullbackScreen) correctly returns response.json()
  // directly, citing GR30 — this function was left un-migrated. Switched to
  // match; a field like `cached` (already used elsewhere, e.g.
  // MarketPhaseBanner.jsx) was silently unavailable to this tab until now.
  return response.json();
}

/**
 * Fetch Sub-Industry Watch data (Day 100+) — RS ratio/momentum/quadrant for
 * 21 sub-industry theme-cluster proxy ETFs, one level below the 11 broad
 * GICS sectors fetchSectorRotation() above already covers. Separate endpoint
 * (own cache, own loading lifecycle in SectorRotationTab.jsx) since it's a
 * slower ~22-ticker fetch that most sessions won't need every time —
 * pass-through, not a whitelisted reconstruction, so a future backend field
 * addition doesn't get silently dropped here (Golden Rule 30).
 *
 * @returns {object} - { clusters[], clusterCount, noProxyClusters, timestamp, period }
 */
export async function fetchSubIndustryRotation() {
  const response = await fetch(`${API_BASE_URL}/sectors/sub-industry`);

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch sub-industry rotation data');
  }

  return response.json();
}

/**
 * Fetch the SRPS (Sector Rotation Pullback System) discretionary screener
 * (Day 102) — NOT a forward-test track. SRPS's mechanical rule set failed
 * its own pre-registered backtest bar (34.1% win rate vs. required >45%,
 * PF 1.177 vs. required >1.2), so it was never built as an automated
 * track; this endpoint repurposes the same rule logic as a pure
 * informational screen for manual judgment. Pass-through, not a
 * whitelisted reconstruction (Golden Rule 30).
 *
 * @returns {object} - { regimeOk, regimeMessage, spyClose, spySma200,
 *   improvingSectorCount, sectors[], disclaimer, timestamp }
 */
export async function fetchSrpsPullbackScreen() {
  const response = await fetch(`${API_BASE_URL}/sectors/pullback-screen`);

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch SRPS pullback screen');
  }

  return response.json();
}

/**
 * Fetch the SRPS pullback screener applied to the 21 Sub-Industry Watch
 * theme clusters instead of the 11 broad GICS sectors (user-requested
 * extension). Same rule logic, same non-forward-test/informational status
 * as fetchSrpsPullbackScreen() above — this universe has NOT been
 * separately backtested, see the endpoint's own disclaimer field.
 * Pass-through, not a whitelisted reconstruction (Golden Rule 30).
 *
 * @returns {object} - { regimeOk, regimeMessage, spyClose, spySma200,
 *   improvingClusterCount, clustersCappedFrom, clusters[], disclaimer, timestamp }
 */
export async function fetchSubIndustryPullbackScreen() {
  const response = await fetch(`${API_BASE_URL}/sectors/sub-industry-pullback-screen`);

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to fetch sub-industry pullback screen');
  }

  return response.json();
}

// ─── Context Tab API functions (Day 62, v4.24) ────────────────────────────────

/**
 * Fetch aggregated context data (cycles + econ + news) for a ticker.
 */
export async function fetchContextFull(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/context/${ticker.toUpperCase()}`);
    if (!response.ok) throw new Error(`Context fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching context:', error);
    return null;
  }
}

/**
 * Fetch news sentiment + short interest for a ticker.
 */
export async function fetchContextNews(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/news/${ticker.toUpperCase()}`);
    if (!response.ok) throw new Error(`News fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching news:', error);
    return null;
  }
}

/**
 * Fetch 6 calendar/yield cycle cards.
 */
export async function fetchCycles() {
  try {
    const response = await fetch(`${API_BASE_URL}/cycles`);
    if (!response.ok) throw new Error(`Cycles fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching cycles:', error);
    return null;
  }
}

/**
 * Fetch 4 economic indicator cards.
 */
export async function fetchEcon() {
  try {
    const response = await fetch(`${API_BASE_URL}/econ`);
    if (!response.ok) throw new Error(`Econ fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching econ:', error);
    return null;
  }
}

/**
 * N4: Fetch market phase synthesis (Bull Rally/Late Bull/Distribution/
 * Correction/Recovery) from SPY trend + VIX level, with breadth/sector
 * context. Purely informational — zero impact on verdict/scoring.
 */
export async function fetchMarketPhase() {
  try {
    const response = await fetch(`${API_BASE_URL}/market/phase`);
    if (!response.ok) throw new Error(`Market phase fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching market phase:', error);
    return null;
  }
}

/**
 * Day 87: Fetch the automated paper-trading engine's ledger status
 * (backend/paper_trading/) — open/closed counts + stats per system, last
 * run date. Separate from the manual Forward Test tab's localStorage.
 */
export async function fetchPaperTradingStatus() {
  try {
    const response = await fetch(`${API_BASE_URL}/paper-trading/status`);
    if (!response.ok) throw new Error(`Paper trading status fetch failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching paper trading status:', error);
    return null;
  }
}

/**
 * Day 87: Manually force-run the daily paper trading job — for catching up
 * after a missed scheduled run. Can take 10-30+ seconds.
 */
export async function triggerPaperTradingRun() {
  const response = await fetch(`${API_BASE_URL}/paper-trading/trigger`, { method: 'POST' });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.error || `Trigger failed: ${response.status}`);
  }
  return response.json();
}

/**
 * Tier 3A: Fetch mean-reversion signal for a single ticker.
 * Returns RSI(2), 200 SMA, entry/stop/target, conditions.
 */
export async function fetchMRSignal(ticker) {
  // Day 123: never return a bare null — the MR card must be able to tell
  // "couldn't check" (with the reason) from "no signal".
  try {
    const response = await fetch(`${API_BASE_URL}/mr/signal/${ticker.toUpperCase()}`);
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      const reason = body?.error || `server returned ${response.status}`;
      console.error('Error fetching MR signal:', reason);
      return { error: reason, reason, signal: false };
    }
    return body ?? { error: 'empty response', reason: 'empty response', signal: false };
  } catch (error) {
    console.error('Error fetching MR signal:', error);
    return { error: error.message, reason: "couldn't reach the server", signal: false };
  }
}

/**
 * Tier 3A: Scan universe for mean-reversion signals (RSI(2) < 10 + above 200 SMA).
 * @param {string[]} [tickers] - Optional custom ticker list (comma-separated string)
 */
export async function fetchMRScan(tickers) {
  try {
    const params = tickers ? `?tickers=${tickers}` : '';
    const response = await fetch(`${API_BASE_URL}/mr/scan${params}`);
    if (!response.ok) throw new Error(`MR scan failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching MR scan:', error);
    return null;
  }
}

/**
 * Day 75: Value investing analysis (Buffett/Graham/Lynch/Damodaran/Greenblatt).
 * Phase 1: ROIC, ROE, Graham Number, FCF Yield, P/E, PEG/PEGY.
 * Fetched on-demand when Value tab is opened — not part of parallel analyze fetch.
 */
export async function fetchValueData(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/value/${ticker.toUpperCase()}`);
    if (!response.ok) throw new Error(`Value analysis failed: ${response.status}`);
    return response.json();
  } catch (error) {
    console.error('Error fetching value data:', error);
    return null;
  }
}


/**
 * Day 126: display-only live price (GET /api/quote/<ticker>). Always resolves
 * with the backend's answer ({available:false, reason} on failure); a network
 * error resolves to the same shape so the page can say "unavailable".
 * An aborted call rejects with AbortError so the caller can ignore it.
 */
export async function fetchLiveQuote(ticker, signal) {
  try {
    const response = await fetch(`${API_BASE_URL}/quote/${encodeURIComponent(ticker.toUpperCase())}`, { signal });
    if (!response.ok) return { available: false, reason: `server error ${response.status}`, ticker: ticker.toUpperCase() };
    return await response.json();
  } catch (error) {
    if (error && error.name === 'AbortError') throw error;
    console.warn(`[STA] live quote ${ticker}: ${error.message}`);
    return { available: false, reason: 'cannot reach the server', ticker: ticker.toUpperCase() };
  }
}

/**
 * Leveraged Fund Check (Day 137, plan LEVERAGED_FUND_CHECK_PLAN_DAY137.md). GET /api/leveraged/<ticker>.
 * Returns the payload WHOLE (a field list here would drop new backend fields, the Day 135 api.js lesson) or `{error}` on failure.
 * `{applicable: false}` means the ticker is not a mapped leveraged fund: callers show nothing.
 */
export async function fetchLeveragedCheck(ticker) {
  try {
    const response = await fetch(`${API_BASE_URL}/leveraged/${encodeURIComponent(String(ticker || '').toUpperCase())}`);
    if (!response.ok) {
      let reason = `HTTP ${response.status}`;
      try { reason = (await response.json()).error || reason; } catch (e) { /* body was not JSON */ }
      return { error: `Leveraged check failed: ${reason}` };
    }
    return await response.json();
  } catch (error) {
    console.error('Error fetching leveraged check:', error);
    return { error: `Leveraged check failed: ${error.message}` };
  }
}
