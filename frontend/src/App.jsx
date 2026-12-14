
import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle,
  Clock,
  LayoutDashboard,
  Radio,
  Server,
  Wifi,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Search
} from "lucide-react";

import {
  getSummary,
  getIncidents,
  getSleepingCells,
  getHeatmap
} from "./services/api";

import "./App.css";

const CELLS_PER_PAGE = 12;

function App() {
  const [summary, setSummary] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [sleepingCells, setSleepingCells] = useState([]);
  const [heatmap, setHeatmap] = useState(null);

  const [searchTerm, setSearchTerm] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    try {
      setLoading(true);
      setError("");

      const [
        summaryData,
        incidentData,
        sleepingData,
        heatmapData
      ] = await Promise.all([
        getSummary(),
        getIncidents(),
        getSleepingCells(),
        getHeatmap()
      ]);

      setSummary(summaryData);
      setIncidents(incidentData.incidents);
      setSleepingCells(sleepingData.sleeping_cells);
      setHeatmap(heatmapData);

    } catch (err) {
      console.error(err);
      setError(
        "Unable to load dashboard data. Check whether the backend is running."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const formatDate = (value) => {
    return new Date(value).toLocaleString("en-IN", {
      dateStyle: "medium",
      timeStyle: "short"
    });
  };

  const filteredCells = heatmap
    ? heatmap.cells.filter((cell) =>
        cell.cell_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
        cell.site_id.toLowerCase().includes(searchTerm.toLowerCase())
      )
    : [];

  const totalPages = Math.max(
    1,
    Math.ceil(filteredCells.length / CELLS_PER_PAGE)
  );

  const startIndex = (currentPage - 1) * CELLS_PER_PAGE;

  const visibleCells = filteredCells.slice(
    startIndex,
    startIndex + CELLS_PER_PAGE
  );

  const handleSearch = (value) => {
    setSearchTerm(value);
    setCurrentPage(1);
  };

  if (loading) {
    return (
      <div className="loading-screen">
        <RefreshCw className="spin" size={28} />
        <p>Loading network data...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="error-screen">
        <AlertTriangle size={32} />
        <h2>Dashboard unavailable</h2>
        <p>{error}</p>
        <button onClick={loadDashboard}>Retry</button>
      </div>
    );
  }

  return (
    <div className="dashboard">

      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Radio size={23} />
          </div>
          <div>
            <h2>NightWatch</h2>
            <span>NETWORK OPERATIONS</span>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <div className="nav-item active">
          <LayoutDashboard size={19} />
          <span>Dashboard</span>
        </div>

        <div className="nav-item">
          <AlertTriangle size={19} />
          <span>Incidents</span>
        </div>

        <div className="nav-item">
          <Wifi size={19} />
          <span>Sleeping Cells</span>
        </div>

        <div className="nav-item">
          <Activity size={19} />
          <span>Network Traffic</span>
        </div>

        <div className="sidebar-footer">
          <div className="status-dot"></div>
          <div>
            <strong>System Online</strong>
            <span>Monitoring active</span>
          </div>
        </div>
      </aside>

      <main className="main-content">

        <header className="topbar">
          <div>
            <h1>Network Overview</h1>
            <p>Night Shift Handover / Operations Dashboard</p>
          </div>

          <div className="topbar-right">
            <span className="live-indicator">
              <span className="status-dot"></span>
              LIVE DATA
            </span>

            <button className="refresh-button" onClick={loadDashboard}>
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>
        </header>

        <section className="welcome-section">
          <div>
            <h2>Network Performance</h2>
            <p>Monitor incidents, cell availability and network health.</p>
          </div>

          <div className="reference-tag">
            HANDOVER REF: NOC-4319
          </div>
        </section>

        <section className="stats-grid">

          <StatCard
            title="Total Incidents"
            value={summary.total_incidents}
            subtitle="Detected network incidents"
            icon={<AlertTriangle />}
            color="blue"
          />

          <StatCard
            title="Unplanned Incidents"
            value={summary.unplanned_incidents}
            subtitle="Require attention"
            icon={<AlertTriangle />}
            color="red"
          />

          <StatCard
            title="Planned Incidents"
            value={summary.planned_incidents}
            subtitle="Within maintenance windows"
            icon={<CheckCircle />}
            color="green"
          />

          <StatCard
            title="Sleeping Cells"
            value={summary.sleeping_cell_suspects}
            subtitle="Potential sleeping-cell suspects"
            icon={<Radio />}
            color="orange"
          />

        </section>

        {/* NETWORK HEATMAP */}

        <section className="panel heatmap-panel">

          <div className="panel-header">
            <div>
              <h3>Network Availability Heatmap</h3>
              <p>Cell availability across the monitoring period</p>
            </div>

            <span className="panel-count">
              {heatmap.total_cells} Cells
            </span>
          </div>

          <div className="heatmap-summary">
            <span>
              <strong>{heatmap.total_intervals}</strong> time intervals
            </span>
            <span>
              <strong>{filteredCells.length}</strong> matching cells
            </span>
          </div>

          <div className="heatmap-legend">
            <span>
              <i className="heat-square available"></i>
              Available
            </span>
            <span>
              <i className="heat-square down"></i>
              Down
            </span>
            <span>
              <i className="heat-square missing"></i>
              Missing
            </span>
          </div>

          <div className="heatmap-search">
            <Search size={17} />
            <input
              type="text"
              placeholder="Search by cell ID or site ID..."
              value={searchTerm}
              onChange={(e) => handleSearch(e.target.value)}
            />
          </div>

          <div className="heatmap-scroll">

            <div className="heatmap-timeline">
              <div className="heatmap-cell-label">Cell / Site</div>

              <div className="timeline-labels">
                {Array.from(
                  { length: Math.ceil(heatmap.timestamps.length / 48) },
                  (_, index) => {
                    const timestamp = heatmap.timestamps[index * 48];

                    return (
                      <span key={index}>
                        {formatDate(timestamp)}
                      </span>
                    );
                  }
                )}
              </div>
            </div>

            {visibleCells.length > 0 ? (
              visibleCells.map((cell) => (
                <div className="heatmap-row" key={cell.cell_id}>

                  <div className="heatmap-cell-label">
                    <strong>{cell.cell_id}</strong>
                    <span>{cell.site_id}</span>
                  </div>

                  <div
                    className="heatmap-track"
                    style={{
                      "--interval-count": heatmap.total_intervals
                    }}
                  >
                    {cell.readings.split("").map((reading, index) => (
                      <span
                        key={index}
                        className={`heat-square ${
                          reading === "A"
                            ? "available"
                            : reading === "D"
                            ? "down"
                            : "missing"
                        }`}
                        title={`${cell.cell_id} | ${
                          heatmap.timestamps[index]
                        } | ${
                          reading === "A"
                            ? "Available"
                            : reading === "D"
                            ? "Down"
                            : "Missing reading"
                        }`}
                      />
                    ))}
                  </div>

                </div>
              ))
            ) : (
              <div className="empty-heatmap">
                No cells found for this search.
              </div>
            )}

          </div>

          <div className="heatmap-pagination">

            <span>
              Showing {filteredCells.length === 0 ? 0 : startIndex + 1}
              {" - "}
              {Math.min(startIndex + CELLS_PER_PAGE, filteredCells.length)}
              {" of "}
              {filteredCells.length} cells
            </span>

            <div>
              <button
                disabled={currentPage === 1}
                onClick={() => setCurrentPage((page) => page - 1)}
              >
                <ChevronLeft size={16} />
                Previous
              </button>

              <span>Page {currentPage} of {totalPages}</span>

              <button
                disabled={currentPage >= totalPages}
                onClick={() => setCurrentPage((page) => page + 1)}
              >
                Next
                <ChevronRight size={16} />
              </button>
            </div>

          </div>

        </section>

        {/* INCIDENTS AND SLEEPING CELLS */}

        <section className="content-grid">

          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>Incident Overview</h3>
                <p>Detected site-level incidents</p>
              </div>
              <span className="panel-count">{incidents.length} Total</span>
            </div>

            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Site ID</th>
                    <th>Cells</th>
                    <th>Start Time</th>
                    <th>Status</th>
                  </tr>
                </thead>

                <tbody>
                  {incidents.slice(0, 8).map((incident, index) => (
                    <tr key={index}>
                      <td className="primary-cell">{incident.site_id}</td>
                      <td>{incident.cell_ids.join(", ")}</td>
                      <td>{formatDate(incident.start_ist)}</td>
                      <td>
                        <span className={`status-badge ${incident.status}`}>
                          {incident.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>Sleeping Cell Alerts</h3>
                <p>Available cells with zero traffic</p>
              </div>
              <span className="panel-count">
                {sleepingCells.length} Alerts
              </span>
            </div>

            <div className="alert-list">
              {sleepingCells.slice(0, 8).map((cell, index) => (
                <div className="alert-item" key={index}>
                  <div className="alert-icon">
                    <Radio size={18} />
                  </div>

                  <div className="alert-details">
                    <strong>{cell.cell_id}</strong>
                    <span>Site: {cell.site_id}</span>
                    <span>
                      {cell.consecutive_zero_intervals} consecutive zero intervals
                    </span>
                    <span>
                      Expected: {cell.average_expected_day1_mb} MB / interval
                    </span>
                  </div>

                  <span className="alert-severity">ALERT</span>
                </div>
              ))}
            </div>
          </div>

        </section>

        <footer className="footer">
          <span>
            <Server size={14} /> Night Shift Handover System
          </span>
          <span>
            <Clock size={14} /> Data period: 7–8 December 2026
          </span>
        </footer>

      </main>
    </div>
  );
}


function StatCard({ title, value, subtitle, icon, color }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${color}`}>
        {icon}
      </div>

      <div className="stat-info">
        <span>{title}</span>
        <h2>{value}</h2>
        <p>{subtitle}</p>
      </div>
    </div>
  );
}

export default App;
