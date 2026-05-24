const appState = {
  state: null,
  selectedTower: 1,
  theme: localStorage.getItem("theme") || "paper",
  nashSearch: null,
  nashFrame: 0,
  nashAnimationTimer: null,
  paretoSearch: null,
  paretoFrame: 0,
  paretoAnimationTimer: null,
  payoffMatrix: null,
  payoffHighlights: null,
  liveUpdateIds: {
    tower: 0,
    scenario: 0,
  },
};

const qs = (selector) => document.querySelector(selector);
const qsa = (selector) => [...document.querySelectorAll(selector)];
const theoryTopics = [
  { page: "overview", label: "Overview" },
  { page: "metrics", label: "Metrics" },
  { page: "game_setup", label: "Game Setup" },
  { page: "utility", label: "Utility" },
  { page: "payoff", label: "Payoff Matrix" },
  { page: "nash_algorithm", label: "Nash" },
  { page: "pareto_algorithm", label: "Pareto" },
  { page: "weighted_scalarization", label: "Weighted Sum" },
  { page: "dominant", label: "Dominant" },
  { page: "manual", label: "Manual" },
];

function debounce(callback, delay = 180) {
  let timeoutId = null;
  return (...args) => {
    window.clearTimeout(timeoutId);
    timeoutId = window.setTimeout(() => callback(...args), delay);
  };
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function plot(id, figure) {
  Plotly.react(id, figure.data, figure.layout, { responsive: true, displaylogo: false }).then((plotDiv) => {
    if (id === "mapPlot") installMapInteractions(plotDiv);
  });
}

async function refresh() {
  const data = await api(`/api/state?theme=${appState.theme}`);
  appState.state = data;
  renderState(data);
}

async function postLiveUpdate(scope, path, payload) {
  const updateId = ++appState.liveUpdateIds[scope];
  await api(path, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (updateId === appState.liveUpdateIds[scope]) {
    await refresh();
  }
}

function renderState(data) {
  const scenario = data.scenario;
  qs("#scenarioName").textContent = scenario.name;
  qs("#scenarioMeta").textContent = `${scenario.towers.length} towers, ${scenario.users.length} users, ${Math.round(scenario.map_width)} x ${Math.round(scenario.map_height)} map`;
  qs("#totalUtility").textContent = data.total_utility.toFixed(2);
  qs("#coverageRatio").textContent = `${Math.round(data.coverage_ratio * 100)}%`;
  qs("#meanInterference").textContent = data.mean_interference.toFixed(4);
  qs("#gameMode").textContent = scenario.cooperative ? "Cooperative" : "Non-cooperative";
  qs("#iterationStatus").textContent = `Iteration ${data.iteration}`;
  qs("#equilibriumStatus").textContent = data.nash?.is_equilibrium ? "Stable" : "Searching";

  populateTowerSelect(scenario.towers);
  populateMatrixTowerPicker(scenario.towers);
  populateNashMatrixSelectors(scenario.towers);
  populateParetoMatrixSelectors(scenario.towers);
  renderTowerInspector();
  syncScenarioForm(scenario);
  plot("mapPlot", data.figures.map);
  if (qs("#heatmapPlot")) plot("heatmapPlot", data.figures.heatmap);
}

function populateNashMatrixSelectors(towers) {
  const rowSelect = qs("#rowTowerSelect");
  const colSelect = qs("#colTowerSelect");
  const previousRow = rowSelect.value;
  const previousCol = colSelect.value;
  const options = towers.map((tower) => `<option value="${tower.id}">Tower ${tower.id}</option>`).join("");
  rowSelect.innerHTML = options;
  colSelect.innerHTML = options;
  rowSelect.value = towers.some((tower) => String(tower.id) === previousRow) ? previousRow : String(towers[0]?.id || 1);
  colSelect.value = towers.some((tower) => String(tower.id) === previousCol) ? previousCol : String(towers[1]?.id || towers[0]?.id || 1);
  if (rowSelect.value === colSelect.value && towers.length > 1) {
    colSelect.value = String(towers.find((tower) => String(tower.id) !== rowSelect.value).id);
  }
}

function populateParetoMatrixSelectors(towers) {
  const rowSelect = qs("#paretoRowTowerSelect");
  const colSelect = qs("#paretoColTowerSelect");
  const previousRow = rowSelect.value;
  const previousCol = colSelect.value;
  const options = towers.map((tower) => `<option value="${tower.id}">Tower ${tower.id}</option>`).join("");
  rowSelect.innerHTML = options;
  colSelect.innerHTML = options;
  rowSelect.value = towers.some((tower) => String(tower.id) === previousRow) ? previousRow : String(towers[0]?.id || 1);
  colSelect.value = towers.some((tower) => String(tower.id) === previousCol) ? previousCol : String(towers[1]?.id || towers[0]?.id || 1);
  if (rowSelect.value === colSelect.value && towers.length > 1) {
    colSelect.value = String(towers.find((tower) => String(tower.id) !== rowSelect.value).id);
  }
}

function populateMatrixTowerPicker(towers) {
  const picker = qs("#matrixTowerPicker");
  const selected = new Set(qsa("#matrixTowerPicker input:checked").map((input) => Number(input.value)));
  const active = selected.size ? selected : new Set(towers.slice(0, 2).map((tower) => tower.id));
  picker.innerHTML = towers.map((tower) => `
    <label class="check tower-check">
      <input type="checkbox" value="${tower.id}" ${active.has(tower.id) ? "checked" : ""} />
      Tower ${tower.id}
    </label>
  `).join("");
}

function populateTowerSelect(towers) {
  const select = qs("#towerSelect");
  const current = String(appState.selectedTower);
  select.innerHTML = towers.map((tower) => `<option value="${tower.id}">Tower ${tower.id}</option>`).join("");
  select.value = towers.some((tower) => String(tower.id) === current) ? current : String(towers[0]?.id || 1);
  appState.selectedTower = Number(select.value);
}

function selectedTower() {
  return appState.state.scenario.towers.find((tower) => tower.id === appState.selectedTower);
}

function renderTowerInspector() {
  const tower = selectedTower();
  if (!tower) return;
  qs("#towerStats").innerHTML = [
    ["Utility", tower.utility.toFixed(2)],
    ["Capacity", `${tower.capacity.toFixed(2)} Mbps`],
    ["SINR", tower.sinr.toFixed(4)],
    ["Interference", tower.interference.toFixed(4)],
    ["Energy", tower.energy.toFixed(2)],
    ["Connected Users", tower.connected_users.length],
    ["Coverage Radius", `${tower.radius.toFixed(1)} m`],
    ["Strategy", `P ${tower.power.toFixed(1)}, B ${tower.bandwidth.toFixed(1)}, C ${tower.channel}`],
  ].map(([label, value]) => `<div><span>${label}</span><strong>${value}</strong></div>`).join("");
  qs("#powerInput").value = tower.power;
  qs("#bandwidthInput").value = tower.bandwidth;
  qs("#radiusInput").value = tower.radius;
  qs("#channelInput").value = tower.channel;
}

function syncScenarioForm(scenario) {
  qs("#nameInput").value = scenario.name;
  qs("#noiseInput").value = scenario.noise;
  qs("#interferenceInput").value = scenario.interference_coefficient;
  qs("#alphaInput").value = scenario.alpha;
  qs("#betaInput").value = scenario.beta;
  qs("#gammaInput").value = scenario.gamma;
  qs("#coopInput").checked = scenario.cooperative;
}

function installTabs() {
  qsa(".tab").forEach((button) => {
    button.addEventListener("click", () => {
      qsa(".tab").forEach((tab) => tab.classList.remove("active"));
      qsa(".panel").forEach((panel) => panel.classList.remove("active"));
      button.classList.add("active");
      qs(`#${button.dataset.tab}`).classList.add("active");
      setTimeout(() => window.dispatchEvent(new Event("resize")), 30);
    });
  });
}

function activateAnalyticsDetail(detailId) {
  qsa(".analytics-subtab").forEach((button) => {
    button.classList.toggle("active", button.dataset.analyticsTab === detailId);
  });
  qsa(".analytics-detail").forEach((panel) => {
    panel.classList.toggle("active", panel.id === detailId);
  });
}

function installAnalyticsTabs() {
  qsa(".analytics-subtab").forEach((button) => {
    button.addEventListener("click", () => {
      activateAnalyticsDetail(button.dataset.analyticsTab);
    });
  });
}

function installControls() {
  const scheduleTowerUpdate = debounce(applyTowerParameters, 120);
  const scheduleScenarioUpdate = debounce(applyScenario, 220);

  qs("#towerSelect").addEventListener("change", (event) => {
    appState.selectedTower = Number(event.target.value);
    renderTowerInspector();
  });

  ["#powerInput", "#bandwidthInput"].forEach((selector) => {
    qs(selector).addEventListener("input", scheduleTowerUpdate);
  });
  qs("#channelInput").addEventListener("change", applyTowerParameters);
  qs("#applyTowerBtn").addEventListener("click", applyTowerParameters);

  qs("#resetBtn").addEventListener("click", randomize);
  ["#nameInput", "#noiseInput", "#interferenceInput", "#alphaInput", "#betaInput", "#gammaInput"].forEach((selector) => {
    qs(selector).addEventListener("input", scheduleScenarioUpdate);
  });
  qs("#coopInput").addEventListener("change", applyScenario);
  qs("#applyScenarioBtn").addEventListener("click", applyScenario);
  qs("#saveBtn").addEventListener("click", async () => {
    const result = await api("/api/save", { method: "POST" });
    qs("#analyticsOutput").textContent = JSON.stringify(result, null, 2);
    await loadScenarioList();
  });
  qs("#loadListBtn").addEventListener("click", loadScenarioList);
  qs("#paretoBtn").addEventListener("click", loadParetoMatrixSearch);
  qs("#dominantBtn").addEventListener("click", loadDominantStrategies);
  qs("#nashMatrixBtn").addEventListener("click", loadNashMatrixSearch);
  qs("#applyProfileBtn").addEventListener("click", applySelectedTopologyProfile);
  qs("#showNashProfileBtn").addEventListener("click", showNashTopologyProfile);
  qs("#showParetoProfileBtn").addEventListener("click", showParetoTopologyProfile);
  qs("#nashPlayBtn").addEventListener("click", playNashAnimation);
  qs("#nashPauseBtn").addEventListener("click", pauseNashAnimation);
  qs("#nashRestartBtn").addEventListener("click", restartNashAnimation);
  qs("#nashFrameInput").addEventListener("input", (event) => {
    pauseNashAnimation();
    showNashFrame(Number(event.target.value));
  });
  qs("#paretoPlayBtn").addEventListener("click", playParetoAnimation);
  qs("#paretoPauseBtn").addEventListener("click", pauseParetoAnimation);
  qs("#paretoRestartBtn").addEventListener("click", restartParetoAnimation);
  qs("#paretoFrameInput").addEventListener("input", (event) => {
    pauseParetoAnimation();
    showParetoFrame(Number(event.target.value));
  });
  qs("#weightedScalBtn").addEventListener("click", loadWeightedScalarization);
  qs("#weightedRunBtn").addEventListener("click", runWeightedScalarization);
}

function installMapInteractions(plotDiv) {
  if (plotDiv.dataset.mapReady) return;
  plotDiv.dataset.mapReady = "true";
  let dragging = null;

  plotDiv.on("plotly_click", (event) => {
    const point = event.points?.[0];
    if (point?.customdata) {
      appState.selectedTower = Number(point.customdata);
      qs("#towerSelect").value = String(appState.selectedTower);
      renderTowerInspector();
    }
  });

  plotDiv.addEventListener("pointerdown", (event) => {
    const nearest = nearestTowerFromPointer(plotDiv, event);
    if (!nearest || nearest.distance > 28) return;
    dragging = nearest.tower;
    appState.selectedTower = nearest.tower.id;
    plotDiv.setPointerCapture(event.pointerId);
    plotDiv.style.cursor = "grabbing";
  });

  plotDiv.addEventListener("pointermove", (event) => {
    if (!dragging) return;
    const point = pointerToData(plotDiv, event);
    if (!point) return;
    qs("#scenarioMeta").textContent = `Dragging Tower ${dragging.id} to (${point.x.toFixed(0)}, ${point.y.toFixed(0)})`;
  });

  plotDiv.addEventListener("pointerup", async (event) => {
    if (!dragging) return;
    const tower = dragging;
    dragging = null;
    plotDiv.style.cursor = "";
    const point = pointerToData(plotDiv, event);
    if (!point) return;
    await api(`/api/towers/${tower.id}`, {
      method: "POST",
      body: JSON.stringify({ x: point.x, y: point.y }),
    });
    await refresh();
  });
}

function pointerToData(plotDiv, event) {
  const rect = plotDiv.getBoundingClientRect();
  const xaxis = plotDiv._fullLayout?.xaxis;
  const yaxis = plotDiv._fullLayout?.yaxis;
  if (!xaxis || !yaxis) return null;
  const px = event.clientX - rect.left - xaxis._offset;
  const py = event.clientY - rect.top - yaxis._offset;
  return {
    x: Math.max(0, Math.min(appState.state.scenario.map_width, xaxis.p2l(px))),
    y: Math.max(0, Math.min(appState.state.scenario.map_height, yaxis.p2l(py))),
  };
}

function dataToPixel(plotDiv, tower) {
  const xaxis = plotDiv._fullLayout?.xaxis;
  const yaxis = plotDiv._fullLayout?.yaxis;
  if (!xaxis || !yaxis) return null;
  return { x: xaxis.l2p(tower.x) + xaxis._offset, y: yaxis.l2p(tower.y) + yaxis._offset };
}

function nearestTowerFromPointer(plotDiv, event) {
  const rect = plotDiv.getBoundingClientRect();
  const px = event.clientX - rect.left;
  const py = event.clientY - rect.top;
  return appState.state.scenario.towers
    .map((tower) => {
      const point = dataToPixel(plotDiv, tower);
      const distance = point ? Math.hypot(px - point.x, py - point.y) : Infinity;
      return { tower, distance };
    })
    .sort((a, b) => a.distance - b.distance)[0];
}

async function randomize() {
  await api("/api/random", {
    method: "POST",
    body: JSON.stringify({
      towers: Number(qs("#randomTowers").value),
      users: Number(qs("#randomUsers").value),
      width: Number(qs("#randomWidth").value),
      height: Number(qs("#randomHeight").value),
      seed: Math.floor(Math.random() * 100000),
    }),
  });
  await refresh();
}

async function applyTowerParameters() {
  await postLiveUpdate("tower", `/api/towers/${appState.selectedTower}`, {
    power: Number(qs("#powerInput").value),
    bandwidth: Number(qs("#bandwidthInput").value),
    channel: Number(qs("#channelInput").value),
  });
}

async function applyScenario() {
  const numberFromInput = (selector) => {
    const value = qs(selector).value;
    return value === "" ? null : Number(value);
  };
  const payload = {
    name: qs("#nameInput").value,
    noise: numberFromInput("#noiseInput"),
    interference_coefficient: numberFromInput("#interferenceInput"),
    alpha: numberFromInput("#alphaInput"),
    beta: numberFromInput("#betaInput"),
    gamma: numberFromInput("#gammaInput"),
    cooperative: qs("#coopInput").checked,
  };
  await postLiveUpdate("scenario", "/api/scenario", Object.fromEntries(
    Object.entries(payload).filter(([, value]) => value !== null && !Number.isNaN(value))
  ));
}

async function loadScenarioList() {
  const scenarios = await api("/api/scenarios");
  qs("#scenarioList").innerHTML = scenarios.map((scenario) => `
    <article>
      <strong>${scenario.name}</strong>
      <span>Updated ${scenario.updated_at}</span>
      <button data-load="${scenario.name}">Load</button>
    </article>
  `).join("") || "<p>No saved scenarios yet.</p>";
  qsa("[data-load]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/load/${encodeURIComponent(button.dataset.load)}`, { method: "POST" });
      await refresh();
    });
  });
}

async function loadMatrix({ preserveOutput = false } = {}) {
  const towerIds = qsa("#matrixTowerPicker input:checked").map((input) => input.value);
  if (towerIds.length < 2) {
    qs("#payoffTable").innerHTML = "<p>Select at least two towers to build a payoff table.</p>";
    appState.payoffMatrix = null;
    renderTopologyProfilePicker();
    return;
  }
  const strategyCount = Number(qs("#strategyCountInput").value);
  const result = await api(`/api/payoff-matrix?tower_ids=${towerIds.join(",")}&strategies_per_tower=${strategyCount}`);
  appState.payoffMatrix = result;
  renderPayoffTable(result);
  renderTopologyProfilePicker();
  if (!preserveOutput) {
    qs("#analyticsOutput").textContent = `${result.message} Profiles shown: ${result.profiles.length}${result.truncated ? " (truncated)" : ""}.`;
  }
}

function topologyProfileLabel(profile) {
  const players = Object.keys(profile.strategies);
  const strategies = players.map((player) => `${player} ${profile.strategies[player].label}`).join(" / ");
  const highlight = profileHighlight(profile);
  return `Profile ${profile.profile}${highlight ? ` - ${highlight.label}` : ""} - ${strategies}`;
}

function renderTopologyProfilePicker() {
  const select = qs("#topologyProfileSelect");
  if (!select) return;
  const profiles = appState.payoffMatrix?.profiles || [];
  select.innerHTML = profiles.length
    ? profiles.map((profile, index) => `<option value="${index}">${topologyProfileLabel(profile)}</option>`).join("")
    : "<option value=\"\">No profiles</option>";
  select.disabled = profiles.length === 0;
  qs("#applyProfileBtn").disabled = profiles.length === 0;
  qs("#showNashProfileBtn").disabled = profiles.length === 0;
  qs("#showParetoProfileBtn").disabled = profiles.length === 0;
  select.removeEventListener("change", displaySelectedProfileParameters);
  select.addEventListener("change", displaySelectedProfileParameters);
  displaySelectedProfileParameters();
}

function displaySelectedProfileParameters() {
  const select = qs("#topologyProfileSelect");
  const container = qs("#profileParametersContainer");
  if (!select || !container) return;
  
  const index = Number(select.value);
  const profiles = appState.payoffMatrix?.profiles || [];
  
  if (!profiles[index]) {
    container.innerHTML = '<div class="profile-parameters-empty">Select a profile to view parameters</div>';
    return;
  }
  
  const profile = profiles[index];
  let html = '';
  
  for (const [player, strategy] of Object.entries(profile.strategies)) {
    html += `
      <div class="profile-tower">
        <div class="profile-tower-header">${player}</div>
        <div class="profile-tower-params">
          <div class="profile-param">
            <span class="profile-param-label">Power:</span>
            <span class="profile-param-value">${Number(strategy.power).toFixed(1)} W</span>
          </div>
          <div class="profile-param">
            <span class="profile-param-label">Bandwidth:</span>
            <span class="profile-param-value">${Number(strategy.bandwidth).toFixed(0)} MHz</span>
          </div>
          <div class="profile-param">
            <span class="profile-param-label">Channel:</span>
            <span class="profile-param-value">${strategy.channel}</span>
          </div>
          ${strategy.label ? `<div class="profile-param">
            <span class="profile-param-label">Strategy:</span>
            <span class="profile-param-value">${strategy.label}</span>
          </div>` : ''}
        </div>
      </div>
    `;
  }
  
  container.innerHTML = html;
}

async function applyTopologyProfile(profile) {
  if (!profile) return;
  for (const [player, strategy] of Object.entries(profile.strategies)) {
    const towerId = Number(player.replace("T", ""));
    await api(`/api/towers/${towerId}`, {
      method: "POST",
      body: JSON.stringify({
        power: Number(strategy.power),
        bandwidth: Number(strategy.bandwidth),
        channel: Number(strategy.channel),
      }),
    });
  }
  await refresh();
  qsa(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === "topology"));
  qsa(".panel").forEach((panel) => panel.classList.toggle("active", panel.id === "topology"));
  qs("#analyticsOutput").textContent = `Topology showing profile ${profile.profile}.`;
  setTimeout(() => window.dispatchEvent(new Event("resize")), 30);
}

async function applySelectedTopologyProfile() {
  const index = Number(qs("#topologyProfileSelect").value);
  const profile = appState.payoffMatrix?.profiles?.[index];
  await applyTopologyProfile(profile);
}

async function showNashTopologyProfile() {
  if (!appState.payoffHighlights || appState.payoffHighlights.algorithm !== "nash") {
    await loadNashMatrixSearch({ activate: false });
  }
  const profile = findTopologyProfileByLabel("Nash equilibrium");
  if (profile) {
    await applyTopologyProfile(profile);
  } else {
    qs("#analyticsOutput").textContent = "No Nash profile is available for the current tower pair.";
  }
}

async function showParetoTopologyProfile() {
  if (!appState.payoffHighlights || appState.payoffHighlights.algorithm !== "pareto") {
    await loadParetoMatrixSearch({ activate: false });
  }
  const profile = findTopologyProfileByLabel("Pareto efficient");
  if (profile) {
    await applyTopologyProfile(profile);
  } else {
    qs("#analyticsOutput").textContent = "No Pareto profile is available for the current tower pair.";
  }
}

function findTopologyProfileByLabel(label) {
  const profiles = appState.payoffMatrix?.profiles || [];
  const index = profiles.findIndex((profile) => profileHighlight(profile)?.label === label);
  if (index >= 0) {
    qs("#topologyProfileSelect").value = String(index);
    return profiles[index];
  }
  return null;
}

async function loadParetoMatrixSearch({ activate = true } = {}) {
  if (activate) activateAnalyticsDetail("paretoDetail");
  const rowTower = Number(qs("#paretoRowTowerSelect").value);
  const colTower = Number(qs("#paretoColTowerSelect").value);
  if (rowTower === colTower) {
    qs("#paretoMatrix").innerHTML = "<p>Select two different towers for a Pareto matrix.</p>";
    qs("#paretoTrace").innerHTML = "";
    appState.payoffHighlights = null;
    await loadMatrix({ preserveOutput: true });
    return;
  }
  const strategyCount = Number(qs("#strategyCountInput").value);
  const result = await api(`/api/pareto-matrix-search?row_tower=${rowTower}&col_tower=${colTower}&strategies_per_tower=${strategyCount}`);
  pauseParetoAnimation();
  appState.paretoSearch = result;
  appState.paretoFrame = 0;
  appState.payoffHighlights = buildPayoffHighlightLookup(result, "pareto");
  qs("#paretoFrameInput").max = String(Math.max(result.trace.length - 1, 0));
  qs("#paretoFrameInput").value = "0";
  renderParetoMatrix(result, 0);
  qs("#analyticsOutput").textContent = `${result.message} Pareto cells: ${result.pareto_cells.length}. Dominated cells: ${result.dominated_cells.length}.`;
  await loadMatrix({ preserveOutput: true });
}

async function loadDominantStrategies() {
  const towerIds = qsa("#matrixTowerPicker input:checked").map((input) => input.value);
  if (towerIds.length < 2) {
    qs("#analyticsOutput").textContent = "Select at least two towers to evaluate dominant strategies.";
    return;
  }
  const strategyCount = Number(qs("#strategyCountInput").value);
  const result = await api(`/api/dominant-strategies?tower_ids=${towerIds.join(",")}&strategies_per_tower=${strategyCount}`);
  appState.payoffHighlights = buildDominantHighlightLookup(result);
  const dominantCount = result.results.reduce((total, item) => total + item.dominant_strategies.length, 0);
  qs("#analyticsOutput").textContent = dominantCount
    ? `${result.message} Dominant strategies found: ${dominantCount}.`
    : `${result.message} No dominant strategies found for the selected towers.`;
  await loadMatrix({ preserveOutput: true });
}

async function loadWeightedScalarization() {
  activateAnalyticsDetail("weightedScalDetail");
  const numWeights = Number(qs("#numWeightsInput").value);
  qs("#weightedResults").innerHTML = "<p>Loading...</p>";
  try {
    const result = await api(`/api/weighted-scalarization?num_weights=${numWeights}&theme=${appState.theme}`);
    displayWeightedScalarizationResults(result);
  } catch (error) {
    qs("#weightedResults").innerHTML = `<p style="color:var(--danger)">Error: ${error.message}</p>`;
  }
}

function displayWeightedScalarizationResults(result) {
  if (!result?.frontier || result.frontier.length === 0) {
    qs("#weightedResults").innerHTML = "<p>No frontier points generated.</p>";
    return;
  }
  if (result.figure) plot("weightedParetoPlot", result.figure);
  const html = result.frontier.map((point, idx) => `
    <div class="result-card">
      <h4>Point ${idx + 1}</h4>
      <p><strong>Total Utility:</strong> ${point.total_utility.toFixed(3)}</p>
      <p><strong>Weighted Utility:</strong> ${point.weighted_utility.toFixed(3)}</p>
      <p><strong>Tower Utilities:</strong> ${point.utilities.map(u => u.toFixed(2)).join(", ")}</p>
      <p><strong>Weights:</strong> ${point.weights.map(w => w.toFixed(3)).join(", ")}</p>
      <p><strong>Status:</strong> ${point.efficient ? "Pareto efficient" : "Dominated"}</p>
      <details>
        <summary>Strategy</summary>
        <pre>${JSON.stringify(point.strategy, null, 2)}</pre>
      </details>
    </div>
  `).join("");
  qs("#weightedResults").innerHTML = html;
  const efficientCount = result.efficient_count ?? result.frontier.filter((point) => point.efficient).length;
  qs("#analyticsOutput").textContent = `${result.description || "Generated weighted-sum frontier."} Points: ${result.frontier.length}. Pareto efficient: ${efficientCount}.`;
}

async function runWeightedScalarization() {
  await loadWeightedScalarization();
}

function payoffHighlightKey(rowPlayer, rowStrategy, colPlayer, colStrategy) {
  return `${rowPlayer}:${rowStrategy.label}|${colPlayer}:${colStrategy.label}`;
}

function buildPayoffHighlightLookup(result, algorithm) {
  if (!result?.players?.length || !result?.strategies) return null;
  const rowPlayer = `T${result.players[0]}`;
  const colPlayer = `T${result.players[1]}`;
  const rowStrategies = result.strategies[rowPlayer] || [];
  const colStrategies = result.strategies[colPlayer] || [];
  const lookup = {
    algorithm,
    rowPlayer,
    colPlayer,
    rows: new Map(),
  };

  const addCell = (cell, status) => {
    const rowStrategy = rowStrategies[cell.row];
    const colStrategy = colStrategies[cell.col];
    if (!rowStrategy || !colStrategy) return;
    lookup.rows.set(payoffHighlightKey(rowPlayer, rowStrategy, colPlayer, colStrategy), status);
  };

  if (algorithm === "nash") {
    result.matrix.forEach((row) => {
      row.forEach((cell) => {
        const rowBest = result.best_rows_by_col[cell.col]?.includes(cell.row);
        const colBest = result.best_cols_by_row[cell.row]?.includes(cell.col);
        if (rowBest || colBest) {
          const label = rowBest && colBest ? "Nash equilibrium" : "Best response";
          const className = rowBest && colBest ? "payoff-row-nash" : "payoff-row-best";
          addCell(cell, { className, label });
        }
      });
    });
    result.nash_cells.forEach((cell) => addCell(cell, { className: "payoff-row-nash", label: "Nash equilibrium" }));
  }

  if (algorithm === "pareto") {
    result.dominated_cells.forEach((cell) => addCell(cell, { className: "payoff-row-dominated", label: "Dominated" }));
    result.pareto_cells.forEach((cell) => addCell(cell, { className: "payoff-row-pareto", label: "Pareto efficient" }));
  }

  return lookup;
}

function buildDominantHighlightLookup(result) {
  if (!result?.players?.length || !result?.results?.length) return null;
  const dominantByPlayer = new Map();
  result.results.forEach((item) => {
    const strategies = item.dominant_strategies.map((strategy) => strategy.label);
    if (strategies.length) dominantByPlayer.set(`T${item.tower_id}`, new Set(strategies));
  });
  if (!dominantByPlayer.size) return null;
  return {
    algorithm: "dominant",
    dominantByPlayer,
  };
}

function profileHighlight(profile) {
  const highlights = appState.payoffHighlights;
  if (!highlights) return null;
  if (highlights.algorithm === "dominant") {
    const dominantPlayers = Object.entries(profile.strategies)
      .filter(([player, strategy]) => highlights.dominantByPlayer.get(player)?.has(strategy.label))
      .map(([player, strategy]) => `${player} ${strategy.label}`);
    if (!dominantPlayers.length) return null;
    return {
      className: "payoff-row-dominant",
      label: dominantPlayers.length === 1 ? `Dominant: ${dominantPlayers[0]}` : `Dominant: ${dominantPlayers.length}`,
    };
  }
  const rowStrategy = profile.strategies[highlights.rowPlayer];
  const colStrategy = profile.strategies[highlights.colPlayer];
  if (!rowStrategy || !colStrategy) return null;
  const key = payoffHighlightKey(highlights.rowPlayer, rowStrategy, highlights.colPlayer, colStrategy);
  return highlights.rows.get(key) || null;
}

function resultBadge(label) {
  return `<span class="cell-badge">${label}</span>`;
}

function renderPayoffTable(result) {
  const players = result.players.map((id) => `T${id}`);
  if (!result.profiles.length) {
    qs("#payoffTable").innerHTML = `<p>${result.message || "No payoff profiles available."}</p>`;
    return;
  }
  const rows = result.profiles.map((profile) => {
    const highlight = profileHighlight(profile);
    const strategyCells = players.map((player) => {
      const strategy = profile.strategies[player];
      return `<td><strong>${strategy.label}</strong><span>P ${strategy.power}, B ${strategy.bandwidth}, C ${strategy.channel}</span></td>`;
    }).join("");
    const utilityCells = players.map((player) => `<td>${profile.utilities[player].toFixed(3)}</td>`).join("");
    return `
      <tr class="${highlight?.className || ""}">
        <td>${profile.profile}</td>
        <td>${highlight ? `<span class="result-badge">${highlight.label}</span>` : "<span class=\"result-empty\">-</span>"}</td>
        ${strategyCells}
        ${utilityCells}
        <td>${profile.system_utility.toFixed(3)}</td>
      </tr>
    `;
  }).join("");
  qs("#payoffTable").innerHTML = `
    <table>
      <thead>
        <tr>
          <th>Profile</th>
          <th>Result</th>
          ${players.map((player) => `<th>${player} Strategy</th>`).join("")}
          ${players.map((player) => `<th>${player} Utility</th>`).join("")}
          <th>Subset Utility</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table>
  `;
}

async function loadNashMatrixSearch({ activate = true } = {}) {
  if (activate) activateAnalyticsDetail("nashDetail");
  const rowTower = Number(qs("#rowTowerSelect").value);
  const colTower = Number(qs("#colTowerSelect").value);
  if (rowTower === colTower) {
    qs("#nashMatrix").innerHTML = "<p>Select two different towers for a two-player payoff matrix.</p>";
    qs("#nashTrace").innerHTML = "";
    appState.payoffHighlights = null;
    await loadMatrix({ preserveOutput: true });
    return;
  }
  const strategyCount = Number(qs("#strategyCountInput").value);
  const steps = Number(qs("#nashStepsInput").value);
  const result = await api(`/api/nash-matrix-search?row_tower=${rowTower}&col_tower=${colTower}&strategies_per_tower=${strategyCount}&steps=${steps}`);
  pauseNashAnimation();
  appState.nashSearch = result;
  appState.nashFrame = 0;
  appState.payoffHighlights = buildPayoffHighlightLookup(result, "nash");
  qs("#nashFrameInput").max = String(Math.max(result.trace.length - 1, 0));
  qs("#nashFrameInput").value = "0";
  renderNashMatrix(result, 0);
  qs("#analyticsOutput").textContent = `${result.message} Trace length: ${result.trace.length}. Nash cells: ${result.nash_cells.length}.`;
  await loadMatrix({ preserveOutput: true });
}

function renderNashMatrix(result, frameIndex = result.trace.length - 1) {
  if (!result.matrix.length) {
    qs("#nashMatrix").innerHTML = `<p>${result.message || "No matrix available."}</p>`;
    qs("#nashTrace").innerHTML = "";
    qs("#nashFrameStatus").textContent = "Iteration 0 of 0";
    return;
  }
  const frame = Math.max(0, Math.min(frameIndex, result.trace.length - 1));
  const rowPlayer = `T${result.players[0]}`;
  const colPlayer = `T${result.players[1]}`;
  const rowStrategies = result.strategies[rowPlayer];
  const colStrategies = result.strategies[colPlayer];
  const visibleTrace = result.trace.slice(0, frame + 1);
  const visited = new Set(visibleTrace.map((item) => `${item.row},${item.col}`));
  const current = visibleTrace[visibleTrace.length - 1];
  const candidateBest = current?.candidate_best ? `${current.candidate_best.row},${current.candidate_best.col}` : null;
  const nash = new Set(result.nash_cells.map((cell) => `${cell.row},${cell.col}`));

  const header = `
    <div class="matrix-cell matrix-corner">
      <strong>${rowPlayer}</strong>
      <span>rows</span>
      <strong>${colPlayer}</strong>
      <span>columns</span>
    </div>
    ${colStrategies.map((strategy, index) => `
      <div class="matrix-cell matrix-axis">
        <strong>C${index + 1}: ${strategy.label}</strong>
        <span>P ${Number(strategy.power).toFixed(1)}, B ${Number(strategy.bandwidth).toFixed(1)}, Ch ${strategy.channel}</span>
      </div>
    `).join("")}
  `;
  const rows = result.matrix.map((row, rowIndex) => `
    <div class="matrix-cell matrix-axis">
      <strong>R${rowIndex + 1}: ${rowStrategies[rowIndex].label}</strong>
      <span>P ${Number(rowStrategies[rowIndex].power).toFixed(1)}, B ${Number(rowStrategies[rowIndex].bandwidth).toFixed(1)}, Ch ${rowStrategies[rowIndex].channel}</span>
    </div>
    ${row.map((cell) => {
      const key = `${cell.row},${cell.col}`;
      const classes = ["matrix-cell", "payoff-cell"];
      const badges = [];
      if (visited.has(key)) classes.push("visited");
      if (candidateBest === key) classes.push("candidate-best");
      if (current && current.row === cell.row && current.col === cell.col) classes.push("current");
      if (nash.has(key)) {
        classes.push("nash");
        badges.push("Nash");
      }
      if (result.best_rows_by_col[cell.col].includes(cell.row)) {
        classes.push("row-best");
        if (!nash.has(key)) badges.push("Row best");
      }
      if (result.best_cols_by_row[cell.row].includes(cell.col)) {
        classes.push("col-best");
        if (!nash.has(key)) badges.push("Column best");
      }
      return `
        <div class="${classes.join(" ")}">
          ${badges.map(resultBadge).join("")}
          <strong>(${cell.row_utility.toFixed(2)}, ${cell.col_utility.toFixed(2)})</strong>
          <span>${rowPlayer}, ${colPlayer}</span>
          <small>System ${cell.system_utility.toFixed(2)}</small>
        </div>
      `;
    }).join("")}
  `).join("");
  qs("#nashMatrix").style.gridTemplateColumns = `minmax(170px, 1.15fr) repeat(${colStrategies.length}, minmax(150px, 1fr))`;
  qs("#nashMatrix").innerHTML = header + rows;
  qs("#nashTrace").innerHTML = result.trace.map((item, index) => `
    <article class="${[
      item.is_nash ? "nash-step" : "",
      item.event ? `${item.event}-step` : "",
      index === frame ? "active-step" : "",
      index > frame ? "future-step" : "",
    ].filter(Boolean).join(" ")}">
      <strong>Iteration ${item.step}</strong>
      <em>${item.event || "step"} ${item.actor ? `by ${item.actor}` : ""}</em>
      <span>${item.description}</span>
      <small>Cell R${item.row + 1}, C${item.col + 1} gives (${item.utilities.row_utility.toFixed(2)}, ${item.utilities.col_utility.toFixed(2)})</small>
    </article>
  `).join("");
  qs("#nashFrameInput").value = String(frame);
  qs("#nashFrameStatus").textContent = `Iteration ${frame} of ${result.trace.length - 1}`;
  appState.nashFrame = frame;
}

function showNashFrame(frame) {
  if (!appState.nashSearch) return;
  renderNashMatrix(appState.nashSearch, frame);
}

function playNashAnimation() {
  if (!appState.nashSearch || appState.nashSearch.trace.length === 0) return;
  pauseNashAnimation();
  if (appState.nashFrame >= appState.nashSearch.trace.length - 1) {
    showNashFrame(0);
  }
  appState.nashAnimationTimer = window.setInterval(() => {
    const nextFrame = appState.nashFrame + 1;
    if (nextFrame >= appState.nashSearch.trace.length) {
      pauseNashAnimation();
      return;
    }
    showNashFrame(nextFrame);
  }, 900);
}

function pauseNashAnimation() {
  if (appState.nashAnimationTimer) {
    window.clearInterval(appState.nashAnimationTimer);
    appState.nashAnimationTimer = null;
  }
}

function restartNashAnimation() {
  pauseNashAnimation();
  showNashFrame(0);
}

function renderParetoMatrix(result, frameIndex = result.trace.length - 1) {
  if (!result.matrix.length) {
    qs("#paretoMatrix").innerHTML = `<p>${result.message || "No matrix available."}</p>`;
    qs("#paretoTrace").innerHTML = "";
    qs("#paretoFrameStatus").textContent = "Step 0 of 0";
    return;
  }
  const frame = Math.max(0, Math.min(frameIndex, result.trace.length - 1));
  const rowPlayer = `T${result.players[0]}`;
  const colPlayer = `T${result.players[1]}`;
  const rowStrategies = result.strategies[rowPlayer];
  const colStrategies = result.strategies[colPlayer];
  const visibleTrace = result.trace.slice(0, frame + 1);
  const current = visibleTrace[visibleTrace.length - 1];
  const dominated = new Set(
    result.dominated_cells
      .filter((cell) => visibleTrace.some((item) => item.event === "dominated" && item.row === cell.row && item.col === cell.col))
      .map((cell) => `${cell.row},${cell.col}`)
  );
  const finalFrame = frame === result.trace.length - 1;
  const pareto = finalFrame ? new Set(result.pareto_cells.map((cell) => `${cell.row},${cell.col}`)) : new Set();
  const candidateKey = current ? `${current.row},${current.col}` : null;
  const challengerKey = current?.compare_row !== undefined ? `${current.compare_row},${current.compare_col}` : null;

  const header = `
    <div class="matrix-cell matrix-corner">
      <strong>${rowPlayer}</strong>
      <span>rows</span>
      <strong>${colPlayer}</strong>
      <span>columns</span>
    </div>
    ${colStrategies.map((strategy, index) => `
      <div class="matrix-cell matrix-axis">
        <strong>C${index + 1}: ${strategy.label}</strong>
        <span>P ${Number(strategy.power).toFixed(1)}, B ${Number(strategy.bandwidth).toFixed(1)}, Ch ${strategy.channel}</span>
      </div>
    `).join("")}
  `;
  const rows = result.matrix.map((row, rowIndex) => `
    <div class="matrix-cell matrix-axis">
      <strong>R${rowIndex + 1}: ${rowStrategies[rowIndex].label}</strong>
      <span>P ${Number(rowStrategies[rowIndex].power).toFixed(1)}, B ${Number(rowStrategies[rowIndex].bandwidth).toFixed(1)}, Ch ${rowStrategies[rowIndex].channel}</span>
    </div>
    ${row.map((cell) => {
      const key = `${cell.row},${cell.col}`;
      const classes = ["matrix-cell", "payoff-cell"];
      const badges = [];
      if (candidateKey === key) classes.push("current");
      if (challengerKey === key) classes.push("challenger-cell");
      if (dominated.has(key)) {
        classes.push("dominated-cell");
        badges.push("Dominated");
      }
      if (pareto.has(key)) {
        classes.push("pareto-cell");
        badges.push("Pareto");
      }
      return `
        <div class="${classes.join(" ")}">
          ${badges.map(resultBadge).join("")}
          <strong>(${cell.row_utility.toFixed(2)}, ${cell.col_utility.toFixed(2)})</strong>
          <span>${rowPlayer}, ${colPlayer}</span>
          <small>System ${cell.system_utility.toFixed(2)}</small>
        </div>
      `;
    }).join("")}
  `).join("");
  qs("#paretoMatrix").style.gridTemplateColumns = `minmax(170px, 1.15fr) repeat(${colStrategies.length}, minmax(150px, 1fr))`;
  qs("#paretoMatrix").innerHTML = header + rows;
  qs("#paretoTrace").innerHTML = result.trace.map((item, index) => `
    <article class="${[
      item.event ? `${item.event}-step` : "",
      index === frame ? "active-step" : "",
      index > frame ? "future-step" : "",
    ].filter(Boolean).join(" ")}">
      <strong>Step ${item.step}</strong>
      <em>${item.event || "step"}</em>
      <span>${item.description}</span>
      ${item.challenger ? `<small>Compare (${item.candidate.row_utility.toFixed(2)}, ${item.candidate.col_utility.toFixed(2)}) with (${item.challenger.row_utility.toFixed(2)}, ${item.challenger.col_utility.toFixed(2)})</small>` : ""}
    </article>
  `).join("");
  qs("#paretoFrameInput").value = String(frame);
  qs("#paretoFrameStatus").textContent = `Step ${frame} of ${result.trace.length - 1}`;
  appState.paretoFrame = frame;
}

function showParetoFrame(frame) {
  if (!appState.paretoSearch) return;
  renderParetoMatrix(appState.paretoSearch, frame);
}

function playParetoAnimation() {
  if (!appState.paretoSearch || appState.paretoSearch.trace.length === 0) return;
  pauseParetoAnimation();
  if (appState.paretoFrame >= appState.paretoSearch.trace.length - 1) {
    showParetoFrame(0);
  }
  appState.paretoAnimationTimer = window.setInterval(() => {
    const nextFrame = appState.paretoFrame + 1;
    if (nextFrame >= appState.paretoSearch.trace.length) {
      pauseParetoAnimation();
      return;
    }
    showParetoFrame(nextFrame);
  }, 650);
}

function pauseParetoAnimation() {
  if (appState.paretoAnimationTimer) {
    window.clearInterval(appState.paretoAnimationTimer);
    appState.paretoAnimationTimer = null;
  }
}

function restartParetoAnimation() {
  pauseParetoAnimation();
  showParetoFrame(0);
}

function installThemes() {
  document.body.dataset.theme = appState.theme;
  qsa(".palette").forEach((button) => {
    button.classList.toggle("active", button.dataset.theme === appState.theme);
    button.addEventListener("click", async () => {
      appState.theme = button.dataset.theme;
      localStorage.setItem("theme", appState.theme);
      document.body.dataset.theme = appState.theme;
      qsa(".palette").forEach((palette) => palette.classList.toggle("active", palette === button));
      await refresh();
      await loadParetoMatrixSearch({ activate: false });
    });
  });
}

function renderMarkdownWithMath(markdown) {
  const mathSegments = [];
  const protectedMarkdown = markdown.replace(/\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)/g, (match) => {
    const token = `MATHSEGMENT${mathSegments.length}TOKEN`;
    mathSegments.push(match);
    return token;
  });
  let html = marked.parse(protectedMarkdown);
  mathSegments.forEach((math, index) => {
    html = html.replaceAll(`MATHSEGMENT${index}TOKEN`, math);
  });
  return html;
}

function renderDerivations(derivation) {
  const labels = {
    sinr: "SINR",
    capacity: "Capacity",
    utility: "Utility",
    du_dp: "Marginal utility by power",
    du_di: "Marginal utility by interference",
  };
  qs("#derivationOutput").innerHTML = Object.entries(derivation).map(([key, value]) => `
    <article>
      <strong>${labels[key] || key}</strong>
      <div>\\[${value}\\]</div>
    </article>
  `).join("");
}

function installTheoryTabs() {
  qs("#theoryTabs").innerHTML = theoryTopics.map((topic, index) => `
    <button class="theory-tab ${index === 0 ? "active" : ""}" data-theory-page="${topic.page}" type="button">${topic.label}</button>
  `).join("");
  qsa(".theory-tab").forEach((button) => {
    button.addEventListener("click", async () => {
      qsa(".theory-tab").forEach((tab) => tab.classList.toggle("active", tab === button));
      await loadTheory(button.dataset.theoryPage);
    });
  });
}

async function loadTheory(page = "overview") {
  const data = await api(`/api/theory/${page}`);
  qs("#theoryContent").innerHTML = renderMarkdownWithMath(data.markdown);
  renderDerivations(data.derivation);
  if (window.MathJax?.typesetPromise) {
    window.MathJax.typesetClear?.([qs("#theoryContent"), qs("#derivationOutput")]);
    await window.MathJax.typesetPromise([qs("#theoryContent"), qs("#derivationOutput")]);
  }
}

window.addEventListener("DOMContentLoaded", async () => {
  installTabs();
  installAnalyticsTabs();
  installControls();
  installThemes();
  installTheoryTabs();
  await refresh();
  await loadTheory();
  await loadScenarioList();
  await loadMatrix();
  await loadNashMatrixSearch({ activate: false });
  await loadParetoMatrixSearch({ activate: false });
});
