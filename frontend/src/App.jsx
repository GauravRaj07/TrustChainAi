
import React, { useEffect, useState } from "react";
import axios from "axios";

import {
  ShieldCheck,
  LayoutDashboard,
  Users,
  History,
  TrendingUp,
  AlertTriangle,
  CheckCircle,
  RefreshCw,
  Activity,
  Brain,
  ArrowUpRight,
  ArrowDownRight,
  Info,
  Zap,
  FileText,
  Plus,
  Search,
  Shield,
  GitBranch,
  ClipboardList,
  Eye,
  XCircle,
  Clock,
  Database
} from "lucide-react";

import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip
} from "recharts";

import "./App.css";

const API = "http://127.0.0.1:8000/api";

const FINANCIAL_CSV_TEMPLATE =
  "PAY_0,PAY_2,PAY_3,PAY_4,PAY_5,PAY_6,BILL_AMT1,BILL_AMT2,BILL_AMT3,BILL_AMT4,BILL_AMT5,BILL_AMT6,PAY_AMT1,PAY_AMT2,PAY_AMT3,PAY_AMT4,PAY_AMT5,PAY_AMT6";

function App() {
  // ==========================================
  // EXISTING PREDICTION STATE
  // ==========================================

  const [history, setHistory] = useState([]);
  const [showAllHistory, setShowAllHistory] = useState(false);
  const [showAllAudit, setShowAllAudit] = useState(false);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [financialFile, setFinancialFile] = useState(null);
  const [uploadMessage, setUploadMessage] = useState("");

  // BATCH SIMULATION STATE (results are not persisted as real feedback)
  const [batchFile, setBatchFile] = useState(null);
  const [batchLoading, setBatchLoading] = useState(false);
  const [batchResults, setBatchResults] = useState([]);
  const [batchMessage, setBatchMessage] = useState("");
  const [batchError, setBatchError] = useState("");

  const [form, setForm] = useState({
    LIMIT_BAL: 200000,
    EDUCATION: 2,
    MARRIAGE: 1,
    PAY_0: 0,
    PAY_2: 0,
    PAY_3: 0,
    PAY_4: 0,
    PAY_5: 0,
    PAY_6: 0,
    BILL_AMT1: 50000,
    BILL_AMT2: 45000,
    BILL_AMT3: 40000,
    BILL_AMT4: 35000,
    BILL_AMT5: 30000,
    BILL_AMT6: 25000,
    PAY_AMT1: 10000,
    PAY_AMT2: 10000,
    PAY_AMT3: 8000,
    PAY_AMT4: 7000,
    PAY_AMT5: 6000,
    PAY_AMT6: 5000
  });

  // ==========================================
  // TRUSTCHAIN CUSTOMER STATE
  // ==========================================

  const [customerId, setCustomerId] = useState("CUST002");

  const [evidenceList, setEvidenceList] = useState([]);
  const [conflictList, setConflictList] = useState([]);
  const [trustData, setTrustData] = useState(null);
  const [decisionTrace, setDecisionTrace] = useState(null);
  const [auditTrail, setAuditTrail] = useState([]);

  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [decisionLoading, setDecisionLoading] = useState(false);
  const [actionMessage, setActionMessage] = useState("");
  const [actionError, setActionError] = useState("");

  const [evidenceForm, setEvidenceForm] = useState({
    evidence_type: "Income Proof",
    description: "",
    source: "",
    reliability_score: 0.8,
    claim_key: "",
    claim_value: ""
  });

  // ==========================================
  // OUTCOME FEEDBACK & MODEL LEARNING STATE
  // ==========================================

  const [feedbackInputs, setFeedbackInputs] = useState({});
  const [feedbackNotes, setFeedbackNotes] = useState({});
  const [feedbackMetrics, setFeedbackMetrics] = useState(null);
  const [errorAnalysis, setErrorAnalysis] = useState(null);
  const [modelVersions, setModelVersions] = useState([]);
  const [learningLoading, setLearningLoading] = useState(false);
  const [retraining, setRetraining] = useState(false);
  const [retrainResult, setRetrainResult] = useState(null);
  const [feedbackMessage, setFeedbackMessage] = useState("");
  const [feedbackError, setFeedbackError] = useState("");
  const [reviewerName, setReviewerName] = useState("Project Reviewer");
  const [verificationNotes, setVerificationNotes] = useState({});

  // ==========================================
  // LOAD PREDICTION HISTORY
  // ==========================================

  const loadHistory = async () => {
    try {
      const response = await axios.get(`${API}/prediction/history`);
      setHistory(response.data.history || []);
    } catch (err) {
      setError("Unable to load prediction history. Check FastAPI.");
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  // ==========================================
  // OUTCOME FEEDBACK & MODEL LEARNING ACTIONS
  // ==========================================

  const loadLearningData = async () => {
    setLearningLoading(true);
    setFeedbackError("");

    try {
      const [metricsResponse, errorResponse, versionsResponse] = await Promise.all([
        axios.get(`${API}/prediction/feedback/metrics`),
        axios.get(`${API}/prediction/error-analysis`),
        axios.get(`${API}/prediction/model-versions`)
      ]);

      setFeedbackMetrics(metricsResponse.data || null);
      setErrorAnalysis(errorResponse.data || null);
      setModelVersions(versionsResponse.data?.versions || []);
    } catch (err) {
      setFeedbackError(
        err.response?.data?.detail ||
        "Unable to load model learning data. Check the backend endpoints."
      );
    } finally {
      setLearningLoading(false);
    }
  };

  useEffect(() => {
    loadLearningData();
  }, []);

  const submitOutcomeFeedback = async (item) => {
    const predictionId = item?._id;
    const actualOutcome = feedbackInputs[predictionId];

    if (!predictionId) {
      setFeedbackError("Prediction record ID is missing.");
      return;
    }

    if (actualOutcome === undefined || actualOutcome === "") {
      setFeedbackError("Select the actual outcome before submitting feedback.");
      return;
    }

    setFeedbackMessage("");
    setFeedbackError("");

    try {
      const response = await axios.post(`${API}/prediction/feedback`, {
        prediction_id: predictionId,
        actual_outcome: Number(actualOutcome),
        notes: feedbackNotes[predictionId] || ""
      });

      setFeedbackMessage(response.data?.message || "Outcome feedback submitted successfully.");
      await Promise.all([loadHistory(), loadLearningData()]);
    } catch (err) {
      setFeedbackError(
        err.response?.data?.detail || "Unable to submit outcome feedback."
      );
    }
  };

  const verifyOutcomeFeedback = async (item) => {
    const predictionId = item?._id;
    const note = (verificationNotes[predictionId] || "").trim();

    if (!predictionId) {
      setFeedbackError("Prediction record ID is missing.");
      return;
    }
    if (reviewerName.trim().length < 2) {
      setFeedbackError("Enter the reviewer name (at least 2 characters).");
      return;
    }
    if (note.length < 10) {
      setFeedbackError("Verification note must contain at least 10 characters.");
      return;
    }

    setFeedbackMessage("");
    setFeedbackError("");
    try {
      const response = await axios.post(
        `${API}/prediction/feedback/${predictionId}/verify`,
        { verified_by: reviewerName.trim(), verification_note: note }
      );
      setFeedbackMessage(response.data?.message || "Feedback review recorded.");
      await Promise.all([loadHistory(), loadLearningData()]);
    } catch (err) {
      setFeedbackError(err.response?.data?.detail || "Unable to record feedback review.");
    }
  };

  const triggerModelRetraining = async () => {
    setRetraining(true);
    setFeedbackMessage("");
    setFeedbackError("");
    setRetrainResult(null);

    try {
      const response = await axios.post(`${API}/prediction/retrain`);
      setRetrainResult(response.data?.retraining_result || response.data || null);
      setFeedbackMessage(response.data?.message || "Retraining request completed.");
      await loadLearningData();
    } catch (err) {
      setFeedbackError(
        err.response?.data?.detail || "Model retraining request failed."
      );
    } finally {
      setRetraining(false);
    }
  };

  const formatMetric = (value) => {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    const numeric = Number(value);
    return `${numeric <= 1 ? (numeric * 100).toFixed(2) : numeric.toFixed(2)}%`;
  };

  // These figures describe only outcomes submitted through this application.
  // They are not proof of independently verified or representative model performance.
  const submittedFeedbackCount = Number(feedbackMetrics?.total_feedback ?? 0);
  const verifiedFeedbackCount = Number(feedbackMetrics?.verified_feedback ?? 0);
  const hasFeedbackMetrics = submittedFeedbackCount > 0 && Boolean(feedbackMetrics?.metrics);
  const feedbackNeededForRetraining = Math.max(0, 100 - verifiedFeedbackCount);

  // ==========================================
  // PREDICTION FORM HANDLING
  // ==========================================

  const handleChange = (e) => {
    setForm({
      ...form,
      [e.target.name]: Number(e.target.value)
    });
  };

  // ==========================================
  // GENERATE PREDICTION FROM CSV / EXCEL UPLOAD
  // ==========================================

  const predict = async (e) => {
    e.preventDefault();

    if (!customerId.trim()) {
      setError("Please enter a customer ID.");
      return;
    }

    if (!financialFile) {
      setError("Please upload the customer's financial CSV or Excel file.");
      return;
    }

    setLoading(true);
    setError("");
    setUploadMessage("");
    setResult(null);

    try {
      const payload = new FormData();
      payload.append("customer_id", customerId.trim());
      payload.append("LIMIT_BAL", String(form.LIMIT_BAL));
      payload.append("EDUCATION", String(form.EDUCATION));
      payload.append("MARRIAGE", String(form.MARRIAGE));
      payload.append("file", financialFile);

      const response = await axios.post(
        `${API}/prediction/upload-predict`,
        payload
      );

      setResult(response.data.result);
      setUploadMessage(
        response.data.message || "Financial records processed successfully."
      );

      await loadHistory();
      await loadCustomerData();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === "string"
          ? detail
          : detail?.message
            ? `${detail.message}${detail.missing_columns?.length ? ` Missing: ${detail.missing_columns.join(", ")}` : ""}`
            : "Prediction failed. Please check the uploaded file and try again."
      );
    } finally {
      setLoading(false);
    }
  };

  // ==========================================
  // BATCH SIMULATION - NON-PERSISTENT
  // ==========================================

  const runBatchSimulation = async (e) => {
    e.preventDefault();
    if (!batchFile) {
      setBatchError("Please select a CSV or Excel file.");
      return;
    }
    setBatchLoading(true);
    setBatchError("");
    setBatchMessage("");
    setBatchResults([]);
    try {
      const payload = new FormData();
      payload.append("file", batchFile);
      const response = await axios.post(`${API}/prediction/batch-simulate`, payload);
      setBatchResults(response.data?.results || []);
      setBatchMessage(response.data?.message || "Batch simulation completed.");
    } catch (err) {
      const detail = err.response?.data?.detail;
      setBatchError(
        typeof detail === "string" ? detail :
        detail?.message || "Batch simulation failed. Check the required CSV columns."
      );
    } finally {
      setBatchLoading(false);
    }
  };

  const riskData = [
    {
      name: "Risk",
      value: result?.risk_score || 0
    },
    {
      name: "Remaining",
      value: 100 - (result?.risk_score || 0)
    }
  ];

  const fields = Object.keys(form);

  // ==========================================
  // SHAP EXPLAINABILITY
  // ==========================================

  const explainability = result?.explainability;
  const shapFeatures = explainability?.explanation || [];

  const maxImpact = Math.max(
    ...shapFeatures.map(item => Math.abs(item.impact || 0)),
    1
  );

  const getFeatureExplanation = (item) => {
    const feature = item.feature;
    const direction = item.direction;

    const featureNames = {
      PAY_0: "Most recent repayment status",
      PAY_2: "Repayment status two months ago",
      PAY_3: "Repayment status three months ago",
      PAY_4: "Repayment status four months ago",
      PAY_5: "Repayment status five months ago",
      PAY_6: "Repayment status six months ago",
      LIMIT_BAL: "Customer credit limit",
      EDUCATION: "Customer education category",
      MARRIAGE: "Customer marital category",
      BILL_AMT1: "Most recent bill amount",
      BILL_AMT2: "Previous bill amount",
      BILL_AMT3: "Bill amount from three months ago",
      BILL_AMT4: "Bill amount from four months ago",
      BILL_AMT5: "Bill amount from five months ago",
      BILL_AMT6: "Bill amount from six months ago",
      PAY_AMT1: "Most recent payment amount",
      PAY_AMT2: "Previous payment amount",
      PAY_AMT3: "Payment amount from three months ago",
      PAY_AMT4: "Payment amount from four months ago",
      PAY_AMT5: "Payment amount from five months ago",
      PAY_AMT6: "Payment amount from six months ago"
    };

    const name = featureNames[feature] || feature;

    if (direction === "Increases Default Risk") {
      return `${name} is pushing the model towards a higher default probability.`;
    }

    if (direction === "Reduces Default Risk") {
      return `${name} is pushing the model towards a lower default probability.`;
    }

    return `${name} has little contribution to this prediction.`;
  };

  // ==========================================
  // LOAD CUSTOMER EVIDENCE
  // ==========================================

  const loadEvidence = async () => {
    if (!customerId.trim()) return;

    setEvidenceLoading(true);
    setActionError("");

    try {
      const response = await axios.get(
        `${API}/evidence/customer/${encodeURIComponent(customerId)}`
      );

      setEvidenceList(response.data.evidence || []);
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to load evidence."
      );
    } finally {
      setEvidenceLoading(false);
    }
  };

  // ==========================================
  // LOAD TRUST SCORE
  // ==========================================

  const loadTrustScore = async () => {
    if (!customerId.trim()) return;

    setDecisionLoading(true);
    setActionError("");

    try {
      const response = await axios.get(
        `${API}/decision/trust-score/${encodeURIComponent(customerId)}`
      );

      setTrustData(response.data.decision);
    } catch (err) {
      setTrustData(null);
      setActionError(
        err.response?.data?.detail || "Unable to calculate trust score."
      );
    } finally {
      setDecisionLoading(false);
    }
  };

  // ==========================================
  // LOAD CUSTOMER CONFLICTS
  // ==========================================

  const loadConflicts = async () => {
    if (!customerId.trim()) return;

    try {
      const response = await axios.get(
        `${API}/evidence/customer/${encodeURIComponent(customerId)}/conflicts`
      );

      setConflictList(response.data.conflicts || []);
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to load conflicts."
      );
    }
  };

  // ==========================================
  // LOAD AUDIT TRAIL
  // ==========================================

  const loadAuditTrail = async () => {
    if (!customerId.trim()) return;

    try {
      const response = await axios.get(
        `${API}/decision/audit-trail/${encodeURIComponent(customerId)}`
      );

      setAuditTrail(response.data.audit_trail || []);
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to load audit trail."
      );
    }
  };

  // ==========================================
  // LOAD ALL CUSTOMER INFORMATION
  // ==========================================

  const loadCustomerData = async () => {
    if (!customerId.trim()) {
      setActionError("Please enter a customer ID.");
      return;
    }

    setActionMessage("");
    setActionError("");

    await Promise.all([
      loadEvidence(),
      loadTrustScore(),
      loadConflicts(),
      loadAuditTrail()
    ]);
  };

  // ==========================================
  // ADD NEW EVIDENCE
  // ==========================================

  const handleEvidenceChange = (e) => {
    const { name, value } = e.target;

    setEvidenceForm({
      ...evidenceForm,
      [name]: name === "reliability_score" ? Number(value) : value
    });
  };

  const addEvidence = async (e) => {
    e.preventDefault();

    if (!customerId.trim()) {
      setActionError("Please enter a customer ID.");
      return;
    }

    setEvidenceLoading(true);
    setActionMessage("");
    setActionError("");

    const payload = {
      customer_id: customerId.trim(),
      evidence_type: evidenceForm.evidence_type,
      description: evidenceForm.description,
      source: evidenceForm.source,
      reliability_score: evidenceForm.reliability_score,
      claim_key: evidenceForm.claim_key.trim() || null,
      claim_value: evidenceForm.claim_value.trim() || null
    };

    try {
      await axios.post(`${API}/evidence/add`, payload);

      setActionMessage("Evidence added successfully.");

      setEvidenceForm({
        evidence_type: "Income Proof",
        description: "",
        source: "",
        reliability_score: 0.8,
        claim_key: "",
        claim_value: ""
      });

      await loadEvidence();
      await loadAuditTrail();
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to add evidence."
      );
    } finally {
      setEvidenceLoading(false);
    }
  };

  // ==========================================
  // UPDATE EVIDENCE STATUS
  // ==========================================

  const updateEvidenceStatus = async (evidenceId, status) => {
    setActionMessage("");
    setActionError("");

    try {
      await axios.patch(
        `${API}/evidence/${evidenceId}/status`,
        { status }
      );

      setActionMessage(`Evidence status updated to ${status}.`);

      await loadCustomerData();
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to update evidence status."
      );
    }
  };

  // ==========================================
  // DETECT CONFLICTS
  // ==========================================

  const detectConflicts = async () => {
    if (!customerId.trim()) {
      setActionError("Please enter a customer ID.");
      return;
    }

    setDecisionLoading(true);
    setActionMessage("");
    setActionError("");

    try {
      const response = await axios.post(
        `${API}/evidence/customer/${encodeURIComponent(customerId)}/detect-conflicts`
      );

      setActionMessage(response.data.message || "Conflict detection completed.");

      await loadConflicts();
      await loadTrustScore();
      await loadAuditTrail();
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Conflict detection failed."
      );
    } finally {
      setDecisionLoading(false);
    }
  };

  // ==========================================
  // GENERATE DECISION TRACE
  // ==========================================

  const generateDecisionTrace = async () => {
    if (!customerId.trim()) {
      setActionError("Please enter a customer ID.");
      return;
    }

    setDecisionLoading(true);
    setActionMessage("");
    setActionError("");

    try {
      const response = await axios.post(
        `${API}/decision/decision-trace/${encodeURIComponent(customerId)}`
      );

      setDecisionTrace(response.data.decision_trace || null);
      setActionMessage("Decision trace generated and saved successfully.");

      await loadTrustScore();
      await loadAuditTrail();
    } catch (err) {
      setActionError(
        err.response?.data?.detail || "Unable to generate decision trace."
      );
    } finally {
      setDecisionLoading(false);
    }
  };

  // ==========================================
  // DASHBOARD UI
  // ==========================================

  return (
    <div className="app">

      {/* SIDEBAR */}

      <aside className="sidebar">
        <div className="brand">
          <ShieldCheck size={32} />
          <span>
            TrustChain<span className="accent">AI</span>
          </span>
        </div>

        <p className="nav-label">MAIN MENU</p>

        <a className="nav active" href="#dashboard">
          <LayoutDashboard />
          Dashboard
        </a>

        <a className="nav" href="#batch-simulation">
          <Database />
          Batch Simulation
        </a>

        <a className="nav" href="#evidence">
          <FileText />
          Evidence Management
        </a>

        <a className="nav" href="#trust">
          <Shield />
          Trust Score
        </a>

        <a className="nav" href="#conflicts">
          <AlertTriangle />
          Conflict Detection
        </a>

        <a className="nav" href="#decision">
          <GitBranch />
          Decision Trace
        </a>

        <a className="nav" href="#audit">
          <ClipboardList />
          Audit Trail
        </a>

        <a className="nav" href="#history">
          <History />
          Prediction History
        </a>

        <a className="nav" href="#feedback">
          <CheckCircle />
          Outcome Feedback
        </a>

        <a className="nav" href="#model-learning">
          <Brain />
          Model Learning
        </a>
      </aside>

      {/* MAIN CONTENT */}

      <main className="main" id="dashboard">

        {/* HEADER */}

        <header className="topbar">
          <div>
            <p className="muted">OVERVIEW / DASHBOARD</p>
            <h2>TrustChain AI Dashboard</h2>
          </div>

          <div className="status">
            <span />
            System Online
          </div>
        </header>

        {/* WELCOME BANNER */}

        <section className="welcome">
          <div>
            <h1 style={{ color: "#ffffff" }}>Welcome to TrustChain AI</h1>
            <p>
              Self-auditing AI decision engine with explainable predictions,
              evidence verification and transparent decisions.
            </p>
          </div>
          <ShieldCheck size={55} />
        </section>

        {/* DASHBOARD STATISTICS */}

        <section className="stats">
          <div className="stat-card">
            <Users />
            <p>Total Predictions</p>
            <h2>{history.length}</h2>
          </div>

          <div className="stat-card">
            <AlertTriangle />
            <p>High Risk Cases</p>
            <h2>
              {
                history.filter(
                  x => x.prediction?.risk_level === "High"
                ).length
              }
            </h2>
          </div>

          <div className="stat-card">
            <CheckCircle />
            <p>Low Risk Cases</p>
            <h2>
              {
                history.filter(
                  x => x.prediction?.risk_level === "Low"
                ).length
              }
            </h2>
          </div>

          <div className="stat-card">
            <Activity />
            <p>Medium Risk Cases</p>
            <h2>
              {
                history.filter(
                  x => x.prediction?.risk_level === "Medium"
                ).length
              }
            </h2>
          </div>
        </section>

        {/* CUSTOMER FORM AND PREDICTION RESULT */}

        <section className="content-grid">

          {/* CUSTOMER PROFILE AND FINANCIAL FILE UPLOAD */}

          <div className="panel">
            <h3>
              <Users size={20} />
              New Customer Assessment
            </h3>

            <p className="muted">
              Enter the customer's profile and upload their financial history
              to generate an explainable risk assessment.
            </p>

            <form onSubmit={predict}>
              <div className="form-section">
                <h4>Customer Information</h4>
                <div className="form-grid">
                  <label>
                    Customer ID
                    <input
                      type="text"
                      value={customerId}
                      onChange={(e) => setCustomerId(e.target.value)}
                      placeholder="Enter customer ID"
                      required
                    />
                  </label>

                  <label>
                    Credit Limit
                    <input
                      type="number"
                      name="LIMIT_BAL"
                      value={form.LIMIT_BAL}
                      onChange={handleChange}
                      min="0"
                      step="any"
                      required
                    />
                  </label>

                  <label>
                    Education Level
                    <select
                      name="EDUCATION"
                      value={form.EDUCATION}
                      onChange={handleChange}
                      required
                    >
                      <option value={1}>Graduate School</option>
                      <option value={2}>University</option>
                      <option value={3}>High School</option>
                      <option value={4}>Other</option>
                    </select>
                  </label>

                  <label>
                    Marital Status
                    <select
                      name="MARRIAGE"
                      value={form.MARRIAGE}
                      onChange={handleChange}
                      required
                    >
                      <option value={1}>Married</option>
                      <option value={2}>Single</option>
                      <option value={3}>Other</option>
                    </select>
                  </label>
                </div>
              </div>

              <div className="form-section" style={{ marginTop: "24px" }}>
                <h4>Financial History</h4>
                <p className="muted">
                  Upload a CSV or Excel file containing this customer's
                  repayment history, outstanding bills and payment amounts.
                </p>

                <label className="upload-field">
                  Financial Records (CSV / XLSX / XLS)
                  <input
                    type="file"
                    accept=".csv,.xlsx,.xls"
                    onChange={(e) => {
                      const selectedFile = e.target.files?.[0] || null;
                      setFinancialFile(selectedFile);
                      setError("");
                      setUploadMessage("");
                    }}
                    required
                  />
                </label>

                {financialFile && (
                  <div className="shap-note" style={{ marginTop: "12px" }}>
                    <FileText size={18} />
                    <p>
                      Selected file: <strong>{financialFile.name}</strong>
                      {" "}({(financialFile.size / 1024).toFixed(1)} KB)
                    </p>
                    <button
                      type="button"
                      className="refresh"
                      onClick={() => setFinancialFile(null)}
                    >
                      Remove
                    </button>
                  </div>
                )}

                <p className="muted" style={{ marginTop: "12px", fontSize: "13px" }}>
                  Use the template below. Keep the column headers unchanged and enter one customer's values in the second row.
                </p>

                <a
                  href={`data:text/csv;charset=utf-8,${encodeURIComponent(FINANCIAL_CSV_TEMPLATE)}`}
                  download="trustchain_financial_history_template.csv"
                  className="template-download"
                  style={{ display: "inline-flex", alignItems: "center", gap: "8px", marginTop: "8px" }}
                >
                  <FileText size={17} /> Download CSV Template
                </a>
              </div>

              <button
                className="predict-btn"
                disabled={loading}
                type="submit"
              >
                {loading ? "Analyzing Customer Records..." : "Generate AI Risk Assessment"}
                <TrendingUp size={18} />
              </button>
            </form>
          </div>

          {/* PREDICTION RESULT */}

          <div className="panel result-panel">
            <h3>
              <Activity size={20} />
              Prediction Result
            </h3>

            {!result ? (
              <div className="empty">
                <ShieldCheck size={55} />
                <h3>No Prediction Yet</h3>
                <p>
                  Upload customer financial records to analyze credit risk.
                </p>
              </div>
            ) : (
              <>
                <div className="chart">
                  <ResponsiveContainer width="100%" height={210}>
                    <PieChart>
                      <Pie
                        data={riskData}
                        dataKey="value"
                        innerRadius={65}
                        outerRadius={90}
                        startAngle={90}
                        endAngle={-270}
                      >
                        <Cell fill="#e45d68" />
                        <Cell fill="#27334a" />
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>

                  <div className="chart-label">
                    <h2>{result.risk_score}%</h2>
                    <p>Risk Score</p>
                  </div>
                </div>

                <div className={`risk-badge ${result.risk_level.toLowerCase()}`}>
                  {result.risk_level} Risk
                </div>

                <h2 className="prediction-text">
                  {result.prediction_label}
                </h2>

                <p className="muted">
                  Default probability: {result.default_probability}%
                </p>

                <p className="model-name">
                  Model: {result.model}
                </p>
              </>
            )}
          </div>
        </section>

        {uploadMessage && <p className="success-message">{uploadMessage}</p>}
        {error && <p className="error">{error}</p>}

        {/* BATCH SIMULATION - SEPARATE FROM SINGLE-CUSTOMER PREDICTION */}
        <section className="panel feature-panel" id="batch-simulation">
          <div className="history-heading">
            <div>
              <h3><Database size={22} /> Batch Simulation</h3>
              <p className="muted">Run multiple customer predictions together. Simulation results are not saved as real prediction history or feedback.</p>
            </div>
          </div>
          <form onSubmit={runBatchSimulation}>
            <div className="form-group">
              <label htmlFor="batch-csv-file">Upload Batch CSV / Excel File</label>
              <input
                id="batch-csv-file"
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={(e) => {
                  setBatchFile(e.target.files?.[0] || null);
                  setBatchResults([]);
                  setBatchMessage("");
                  setBatchError("");
                }}
              />
            </div>
            <p className="muted">Required: all 21 model feature columns. Optional: CUSTOMER_ID and ACTUAL_OUTCOME. Maximum 500 rows. ACTUAL_OUTCOME is displayed only as an unverified reference label.</p>
            <button className="predict-btn" type="submit" disabled={batchLoading || !batchFile}>
              {batchLoading ? "Running Batch Simulation..." : "Run Batch Simulation"}
              <Activity size={18} />
            </button>
          </form>
          {batchMessage && <p className="success-message">{batchMessage}</p>}
          {batchError && <p className="error">{batchError}</p>}
          {batchResults.length > 0 && (
            <>
              <div className="stats" style={{ marginTop: "20px" }}>
                <div className="stat-card"><Users /><p>Processed</p><h2>{batchResults.length}</h2></div>
                <div className="stat-card"><AlertTriangle /><p>High Risk</p><h2>{batchResults.filter(x => String(x.risk_level).toLowerCase() === "high").length}</h2></div>
                <div className="stat-card"><Activity /><p>Medium Risk</p><h2>{batchResults.filter(x => String(x.risk_level).toLowerCase() === "medium").length}</h2></div>
                <div className="stat-card"><CheckCircle /><p>Low Risk</p><h2>{batchResults.filter(x => String(x.risk_level).toLowerCase() === "low").length}</h2></div>
              </div>
              <h4>Batch Prediction Results</h4>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Customer ID</th><th>Predicted Outcome</th><th>Default Probability</th><th>Risk Level</th><th>Reference Label</th></tr></thead>
                  <tbody>
                    {batchResults.map((item, index) => (
                      <tr key={`${item.customer_id}-${index}`}>
                        <td>{item.customer_id}</td>
                        <td>{item.predicted_class === 1 ? "Default" : item.predicted_class === 0 ? "No Default" : item.prediction_label}</td>
                        <td>{item.default_probability !== null && item.default_probability !== undefined ? `${item.default_probability}%` : "—"}</td>
                        <td>{item.risk_level || "—"}</td>
                        <td>{item.reference_label}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="shap-note"><Info size={18} /><p>Simulation only. These results are not written to prediction_history or feedback. Synthetic reference labels are not verified outcomes and cannot trigger model retraining.</p></div>
            </>
          )}
        </section>

        {/* SHAP EXPLAINABILITY */}

        {result && (
          <section className="panel explainability-panel">
            <div className="history-heading">
              <div>
                <h3>
                  <Brain size={22} />
                  AI Explainability – SHAP Analysis
                </h3>

                <p className="muted">
                  Understand which customer features influenced the prediction.
                </p>
              </div>

              <div className="status">
                <span />
                {explainability?.available ? "SHAP Active" : "SHAP Unavailable"}
              </div>
            </div>

            {explainability?.available && shapFeatures.length > 0 ? (
              <>
                <div className="shap-summary">
                  <div className="shap-summary-icon">
                    <Zap size={25} />
                  </div>

                  <div>
                    <h4>Prediction Explanation</h4>
                    <p>
                      SHAP identifies how individual input features
                      influence the model's default probability.
                      Negative contributions push the prediction
                      lower, while positive contributions push it higher.
                    </p>
                  </div>
                </div>

                <div className="shap-feature-heading">
                  <h4>Top 5 Contributing Features</h4>
                  <span>Method: {explainability.method}</span>
                </div>

                <div className="shap-list">
                  {shapFeatures.map((item, index) => {
                    const isPositive = item.impact > 0;

                    const width = Math.max(
                      (Math.abs(item.impact) / maxImpact) * 100,
                      2
                    );

                    return (
                      <div
                        className="shap-item"
                        key={`${item.feature}-${index}`}
                      >
                        <div className="shap-item-top">
                          <div className="shap-feature-name">
                            <span className="shap-rank">
                              #{index + 1}
                            </span>

                            <div>
                              <strong>{item.feature}</strong>
                              <p>{getFeatureExplanation(item)}</p>
                            </div>
                          </div>

                          <div className={`shap-impact ${isPositive ? "positive" : "negative"}`}>
                            {isPositive
                              ? <ArrowUpRight size={17} />
                              : <ArrowDownRight size={17} />
                            }
                            {item.impact > 0 ? "+" : ""}
                            {item.impact} pp
                          </div>
                        </div>

                        <div className="shap-bar-track">
                          <div
                            className={`shap-bar ${isPositive ? "positive-bar" : "negative-bar"}`}
                            style={{ width: `${width}%` }}
                          />
                        </div>

                        <p className="shap-direction">
                          {item.direction}
                        </p>
                      </div>
                    );
                  })}
                </div>

                <div className="shap-legend">
                  <div>
                    <span className="legend-dot positive-dot" />
                    Increases Default Risk
                  </div>

                  <div>
                    <span className="legend-dot negative-dot" />
                    Reduces Default Risk
                  </div>
                </div>

                <div className="shap-note">
                  <Info size={18} />
                  <p>
                    SHAP impact is expressed in percentage points
                    of the model output. It explains the model's
                    prediction, not a causal relationship.
                  </p>
                </div>
              </>
            ) : (
              <div className="empty shap-empty">
                <AlertTriangle size={42} />
                <h3>SHAP Explanation Unavailable</h3>
                <p>
                  {explainability?.message ||
                    "The explanation could not be generated."}
                </p>
                <p>The credit risk prediction is still available.</p>
              </div>
            )}
          </section>
        )}

        {/* ==========================================
            CUSTOMER WORKSPACE
        ========================================== */}

        <section className="panel customer-workspace">
          <h3>
            <Users size={21} />
            Customer Decision Workspace
          </h3>

          <p className="muted">
            Enter a customer ID to manage evidence, review trust score,
            inspect conflicts and generate an auditable decision.
          </p>

          <div className="customer-search">
            <label htmlFor="customerId">Customer ID</label>

            <input
              id="customerId"
              type="text"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              placeholder="Example: CUST002"
            />

            <button
              type="button"
              className="predict-btn"
              onClick={loadCustomerData}
              disabled={evidenceLoading || decisionLoading}
            >
              <Search size={17} />
              Load Customer Data
            </button>
          </div>

          {actionMessage && (
            <p className="success-message">{actionMessage}</p>
          )}

          {actionError && (
            <p className="error">{actionError}</p>
          )}
        </section>

        {/* ==========================================
            EVIDENCE MANAGEMENT
        ========================================== */}

        <section className="panel feature-panel" id="evidence">
          <div className="history-heading">
            <div>
              <h3>
                <FileText size={21} />
                Evidence Management
              </h3>

              <p className="muted">
                Add customer evidence and manage its verification status.
              </p>
            </div>

            <span className="feature-count">
              {evidenceList.length} Records
            </span>
          </div>

          <form onSubmit={addEvidence} className="evidence-form">
            <div className="form-grid">
              <label>
                Evidence Type
                <select
                  name="evidence_type"
                  value={evidenceForm.evidence_type}
                  onChange={handleEvidenceChange}
                >
                  <option>Income Proof</option>
                  <option>Identity Proof</option>
                  <option>Address Proof</option>
                  <option>Bank Statement</option>
                  <option>Employment Proof</option>
                  <option>Other</option>
                </select>
              </label>

              <label>
                Source
                <input
                  name="source"
                  value={evidenceForm.source}
                  onChange={handleEvidenceChange}
                  placeholder="Example: Bank Statement"
                  required
                />
              </label>

              <label>
                Description
                <input
                  name="description"
                  value={evidenceForm.description}
                  onChange={handleEvidenceChange}
                  placeholder="Describe the evidence"
                  required
                />
              </label>

              <label>
                Reliability Score (0–1)
                <input
                  name="reliability_score"
                  type="number"
                  min="0"
                  max="1"
                  step="0.01"
                  value={evidenceForm.reliability_score}
                  onChange={handleEvidenceChange}
                  required
                />
              </label>

              <label>
                Claim Key (for conflict detection)
                <input
                  name="claim_key"
                  value={evidenceForm.claim_key}
                  onChange={handleEvidenceChange}
                  placeholder="Example: monthly_income"
                />
              </label>

              <label>
                Claim Value
                <input
                  name="claim_value"
                  value={evidenceForm.claim_value}
                  onChange={handleEvidenceChange}
                  placeholder="Example: 50000"
                />
              </label>
            </div>

            <button
              type="submit"
              className="predict-btn"
              disabled={evidenceLoading}
            >
              <Plus size={17} />
              {evidenceLoading ? "Adding..." : "Add Evidence"}
            </button>
          </form>

          <div className="history-heading evidence-list-heading">
            <h4>Customer Evidence Records</h4>

            <button
              className="refresh"
              type="button"
              onClick={loadEvidence}
            >
              <RefreshCw size={15} />
              Refresh
            </button>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Evidence Type</th>
                  <th>Source</th>
                  <th>Claim</th>
                  <th>Reliability</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {evidenceList.map((item) => (
                  <tr key={item._id}>
                    <td>
                      <strong>{item.evidence_type}</strong>
                      <small className="table-subtext">
                        {item.description}
                      </small>
                    </td>

                    <td>{item.source}</td>

                    <td>
                      {item.claim_key
                        ? `${item.claim_key}: ${item.claim_value || ""}`
                        : "—"}
                    </td>

                    <td>
                      {item.reliability_score}
                    </td>

                    <td>
                      <span className={`risk-badge ${item.status?.toLowerCase()}`}>
                        {item.status}
                      </span>
                    </td>

                    <td>
                      <div className="table-actions">
                        {item.status !== "Verified" && (
                          <button
                            type="button"
                            className="small-action verify-action"
                            onClick={() => updateEvidenceStatus(item._id, "Verified")}
                          >
                            <CheckCircle size={14} />
                            Verify
                          </button>
                        )}

                        {item.status !== "Rejected" && (
                          <button
                            type="button"
                            className="small-action reject-action"
                            onClick={() => updateEvidenceStatus(item._id, "Rejected")}
                          >
                            <XCircle size={14} />
                            Reject
                          </button>
                        )}

                        {item.status !== "Pending" && (
                          <button
                            type="button"
                            className="small-action pending-action"
                            onClick={() => updateEvidenceStatus(item._id, "Pending")}
                          >
                            <Clock size={14} />
                            Pending
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}

                {evidenceList.length === 0 && (
                  <tr>
                    <td colSpan="6">
                      No evidence loaded. Enter a customer ID and click Load Customer Data.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* ==========================================
            TRUST SCORE
        ========================================== */}

        <section className="panel feature-panel" id="trust">
          <div className="history-heading">
            <div>
              <h3>
                <Shield size={21} />
                Customer Trust Score
              </h3>

              <p className="muted">
                Trust score calculated from verified evidence,
                pending records and open conflicts.
              </p>
            </div>

            <button
              type="button"
              className="refresh"
              onClick={loadTrustScore}
            >
              <RefreshCw size={15} />
              Refresh Score
            </button>
          </div>

          {trustData ? (
            <div className="trust-score-content">
              <div className="trust-score-circle">
                <h2>{trustData.trust_score}</h2>
                <p>out of 100</p>
              </div>

              <div className="trust-details">
                <span className={`risk-badge ${trustData.trust_level?.toLowerCase()}`}>
                  {trustData.trust_level} Trust
                </span>

                <div className="trust-metrics">
                  <div>
                    <strong>{trustData.verified_evidence}</strong>
                    <span>Verified Evidence</span>
                  </div>

                  <div>
                    <strong>{trustData.pending_evidence}</strong>
                    <span>Pending Evidence</span>
                  </div>

                  <div>
                    <strong>{trustData.rejected_evidence}</strong>
                    <span>Rejected Evidence</span>
                  </div>

                  <div>
                    <strong>{trustData.open_conflicts}</strong>
                    <span>Open Conflicts</span>
                  </div>

                  <div>
                    <strong>{trustData.conflict_penalty}</strong>
                    <span>Conflict Penalty</span>
                  </div>
                </div>

                <p className="muted">{trustData.message}</p>
              </div>
            </div>
          ) : (
            <div className="empty">
              <ShieldCheck size={40} />
              <h3>No Trust Score Loaded</h3>
              <p>Load customer data to calculate the trust score.</p>
            </div>
          )}
        </section>

        {/* ==========================================
            CONFLICT DETECTION
        ========================================== */}

        <section className="panel feature-panel" id="conflicts">
          <div className="history-heading">
            <div>
              <h3>
                <AlertTriangle size={21} />
                Conflict Detection Engine
              </h3>

              <p className="muted">
                Identify inconsistent claims from verified evidence sources.
              </p>
            </div>

            <button
              type="button"
              className="predict-btn conflict-button"
              onClick={detectConflicts}
              disabled={decisionLoading}
            >
              <Search size={16} />
              {decisionLoading ? "Analyzing..." : "Detect Conflicts"}
            </button>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Claim Key</th>
                  <th>Conflicting Values</th>
                  <th>Severity</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {conflictList.map((item) => (
                  <tr key={item._id}>
                    <td>{item.claim_key}</td>

                    <td>
                      {(item.conflicting_values || []).map((value, index) => (
                        <div key={index} className="conflict-value">
                          <strong>{value.value}</strong>
                          <small>{value.source}</small>
                        </div>
                      ))}
                    </td>

                    <td>
                      <span className={`risk-badge ${item.severity?.toLowerCase()}`}>
                        {item.severity}
                      </span>
                    </td>

                    <td>{item.status}</td>
                  </tr>
                ))}

                {conflictList.length === 0 && (
                  <tr>
                    <td colSpan="4">
                      No conflicts loaded for this customer.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <button
            type="button"
            className="refresh"
            onClick={loadConflicts}
          >
            <RefreshCw size={15} />
            Refresh Conflicts
          </button>
        </section>

        {/* ==========================================
            DECISION TRACE
        ========================================== */}

        <section className="panel feature-panel" id="decision">
          <div className="history-heading">
            <div>
              <h3>
                <GitBranch size={21} />
                Explainable Decision Trace
              </h3>

              <p className="muted">
                Generate a machine-readable record of evidence,
                conflicts, trust score and decision reasoning.
              </p>
            </div>

            <button
              type="button"
              className="predict-btn"
              onClick={generateDecisionTrace}
              disabled={decisionLoading}
            >
              <Zap size={16} />
              {decisionLoading ? "Generating..." : "Generate Decision Trace"}
            </button>
          </div>

          <style>{`
            .decision-trace-content { display: flex; flex-direction: column; gap: 18px; }
            .decision-trace-content h4 { margin: 22px 0 4px; padding-bottom: 10px; border-bottom: 1px solid #eadfce; text-align: left; font-size: 17px; line-height: 1.4; color: #38291f; }
            .decision-trace-content .decision-summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 8px 0 10px; }
            .decision-trace-content .decision-summary-grid > div { min-width: 0; display: flex; flex-direction: column; align-items: flex-start; gap: 8px; padding: 16px; border: 1px solid #eadfce; border-radius: 13px; background: #fffaf3; }
            .decision-trace-content .decision-summary-grid span { color: #806b59; font-size: 13px; line-height: 1.4; }
            .decision-trace-content .decision-summary-grid strong { color: #38291f; font-size: 16px; line-height: 1.45; overflow-wrap: anywhere; }
            .decision-trace-content > .muted { line-height: 1.65; }
            .provenance-graph-wrap { width: 100%; overflow-x: auto; padding: 14px; border: 1px solid #eadfce; border-radius: 14px; background: #fffaf3; }
            .provenance-graph { display: block; min-width: 720px; width: 100%; height: auto; }
            .provenance-legend { display: flex; flex-wrap: wrap; gap: 16px; margin: 12px 2px 2px; color: #806b59; font-size: 13px; }
            .provenance-legend span { display: inline-flex; align-items: center; gap: 7px; }
            .provenance-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
            .trace-stat-note { padding: 13px 15px; border: 1px solid #eadfce; border-radius: 12px; background: #f6efe5; color: #725e4d; line-height: 1.6; }
            .trace-json { margin-top: 6px; }
            @media (max-width: 700px) { .decision-trace-content .decision-summary-grid { grid-template-columns: 1fr; } }
          `}</style>

          {decisionTrace ? (
            <div className="decision-trace-content">
              <div className="decision-summary-grid">
                <div>
                  <span>Trust Score</span>
                  <strong>{decisionTrace.trust_score}/100</strong>
                </div>

                <div>
                  <span>Trust Level</span>
                  <strong>{decisionTrace.trust_level}</strong>
                </div>

                <div>
                  <span>Recommendation</span>
                  <strong>{decisionTrace.recommendation}</strong>
                </div>
              </div>

              <h4>Evidence Summary</h4>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Evidence Type</th>
                      <th>Source</th>
                      <th>Reliability</th>
                      <th>Status</th>
                      <th>Claim</th>
                    </tr>
                  </thead>

                  <tbody>
                    {(decisionTrace.evidence_summary || []).map((item) => (
                      <tr key={item.evidence_id}>
                        <td>{item.evidence_type}</td>
                        <td>{item.source}</td>
                        <td>{item.reliability_score}</td>
                        <td>{item.status}</td>
                        <td>
                          {item.claim_key
                            ? `${item.claim_key}: ${item.claim_value || ""}`
                            : "—"}
                        </td>
                      </tr>
                    ))}

                    {(!decisionTrace.evidence_summary ||
                      decisionTrace.evidence_summary.length === 0) && (
                      <tr>
                        <td colSpan="5">No evidence records found.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>

              {/* LINKED MODEL PREDICTION */}
              <h4>Linked Model Prediction</h4>
              {decisionTrace.prediction ? (
                <div className="decision-summary-grid">
                  <div>
                    <span>Prediction</span>
                    <strong>{decisionTrace.prediction.prediction_label || (Number(decisionTrace.prediction.predicted_class) === 1 ? "Default Predicted" : "No Default Predicted")}</strong>
                  </div>
                  <div>
                    <span>Default Probability</span>
                    <strong>{decisionTrace.prediction.default_probability ?? "—"}%</strong>
                  </div>
                  <div>
                    <span>Risk Level</span>
                    <strong>{decisionTrace.prediction.risk_level || "—"}</strong>
                  </div>
                  <div>
                    <span>Model</span>
                    <strong>{decisionTrace.prediction.model_name || "—"}</strong>
                  </div>
                  <div>
                    <span>Model Version</span>
                    <strong>{decisionTrace.prediction.model_version || "Not recorded"}</strong>
                  </div>
                  <div>
                    <span>Prediction ID</span>
                    <strong>{decisionTrace.prediction.prediction_id || "—"}</strong>
                  </div>
                </div>
              ) : (
                <p className="muted">No prediction is linked to this customer yet.</p>
              )}

              {/* MISSING INFORMATION */}
              <h4>Missing Information & Evidence Gaps</h4>
              {(decisionTrace.missing_information || []).length > 0 ? (
                <div className="reasoning-list">
                  {decisionTrace.missing_information.map((item, index) => (
                    <div className="reasoning-item" key={`${item.item || "gap"}-${index}`}>
                      <AlertTriangle size={17} />
                      <span><strong>{item.item || "Information gap"}:</strong> {item.reason || "Additional information is required."}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="muted">No missing information was identified in the submitted evidence fields.</p>
              )}
              <p className="muted">
                {decisionTrace.evidence_completeness_scope || "Completeness checks cover submitted evidence fields only; required document types must be configured separately."}
              </p>

              {/* EVIDENCE PROVENANCE GRAPH */}
              <h4>Evidence Provenance Graph</h4>
              {decisionTrace.evidence_graph ? (
                <>
                  <p className="muted">
                    Follow each evidence record to the claim it supports and any conflict it contributes to. Scroll horizontally on smaller screens.
                  </p>
                  {(() => {
                    const graphNodes = decisionTrace.evidence_graph.nodes || [];
                    const graphEdges = decisionTrace.evidence_graph.edges || [];
                    const evidenceNodes = graphNodes.filter((node) => node.type === "evidence");
                    const claimNodes = graphNodes.filter((node) => node.type === "claim");
                    const conflictNodes = graphNodes.filter((node) => node.type === "conflict");
                    const positioned = {};
                    const rowY = (index) => 70 + index * 88;
                    evidenceNodes.forEach((node, index) => { positioned[node.id] = { x: 135, y: rowY(index) }; });
                    claimNodes.forEach((node, index) => { positioned[node.id] = { x: 400, y: rowY(index) }; });
                    conflictNodes.forEach((node, index) => { positioned[node.id] = { x: 665, y: rowY(index) }; });
                    const graphHeight = Math.max(220, Math.max(evidenceNodes.length, claimNodes.length, conflictNodes.length, 1) * 88 + 100);
                    const label = (value, max = 25) => {
                      const text = String(value ?? "");
                      return text.length > max ? `${text.slice(0, max - 1)}…` : text;
                    };
                    const nodeStyle = (type) => type === "evidence"
                      ? { fill: "#efe1cf", stroke: "#9a7658" }
                      : type === "claim"
                        ? { fill: "#e3ebdf", stroke: "#66805d" }
                        : { fill: "#f8e1df", stroke: "#c66b63" };
                    return (
                      <>
                        <div className="provenance-graph-wrap">
                          <svg className="provenance-graph" viewBox={`0 0 800 ${graphHeight}`} role="img" aria-label="Evidence provenance node and relationship graph">
                            <text x="135" y="25" textAnchor="middle" fontSize="13" fontWeight="700" fill="#806b59">EVIDENCE</text>
                            <text x="400" y="25" textAnchor="middle" fontSize="13" fontWeight="700" fill="#806b59">CLAIMS</text>
                            <text x="665" y="25" textAnchor="middle" fontSize="13" fontWeight="700" fill="#806b59">CONFLICTS</text>
                            {graphEdges.map((edge, index) => {
                              const from = positioned[edge.from];
                              const to = positioned[edge.to];
                              if (!from || !to) return null;
                              return <g key={`edge-${index}`}>
                                <line x1={from.x + 82} y1={from.y} x2={to.x - 82} y2={to.y} stroke={edge.relationship === "contributes_to_conflict" ? "#c66b63" : "#8b9c79"} strokeWidth="2.5" />
                                <circle cx={(from.x + to.x) / 2} cy={(from.y + to.y) / 2} r="3.5" fill={edge.relationship === "contributes_to_conflict" ? "#c66b63" : "#8b9c79"} />
                              </g>;
                            })}
                            {graphNodes.map((node) => {
                              const point = positioned[node.id];
                              if (!point) return null;
                              const colors = nodeStyle(node.type);
                              return <g key={node.id}>
                                <rect x={point.x - 82} y={point.y - 25} width="164" height="50" rx="11" fill={colors.fill} stroke={colors.stroke} strokeWidth="1.5" />
                                <text x={point.x} y={point.y - 3} textAnchor="middle" fontSize="12" fontWeight="700" fill="#38291f">{label(node.label || node.type, 23)}</text>
                                <text x={point.x} y={point.y + 13} textAnchor="middle" fontSize="10" fill="#725e4d">{label(node.source || node.status || node.severity || node.type, 25)}</text>
                              </g>;
                            })}
                            {graphNodes.length === 0 && <text x="400" y="120" textAnchor="middle" fontSize="14" fill="#806b59">No graph nodes available</text>}
                          </svg>
                          <div className="provenance-legend">
                            <span><i className="provenance-dot" style={{ background: "#9a7658" }} /> Evidence record</span>
                            <span><i className="provenance-dot" style={{ background: "#66805d" }} /> Claim</span>
                            <span><i className="provenance-dot" style={{ background: "#c66b63" }} /> Conflict</span>
                          </div>
                        </div>
                        <div className="table-wrap">
                          <table>
                            <thead><tr><th>From</th><th>Relationship</th><th>To</th><th>Claim Value</th></tr></thead>
                            <tbody>
                              {graphEdges.map((edge, index) => (
                                <tr key={`${edge.from}-${edge.to}-${index}`}>
                                  <td>{(graphNodes.find((node) => node.id === edge.from)?.label) || edge.from}</td>
                                  <td>{(edge.relationship || "—").replaceAll("_", " ")}</td>
                                  <td>{(graphNodes.find((node) => node.id === edge.to)?.label) || edge.to}</td>
                                  <td>{edge.claim_value ?? "—"}</td>
                                </tr>
                              ))}
                              {graphEdges.length === 0 && <tr><td colSpan="4">No provenance relationships are available.</td></tr>}
                            </tbody>
                          </table>
                        </div>
                      </>
                    );
                  })()}
                </>
              ) : (
                <p className="muted">Evidence graph data is not present in this decision trace.</p>
              )}

              {/* OUTCOME FEEDBACK SUMMARY */}
              <h4>Outcome Feedback & Confidence Monitoring</h4>
              {decisionTrace.feedback_summary ? (
                <>
                  <div className="decision-summary-grid">
                    <div>
                      <span>Submitted Feedback Records</span>
                      <strong>{decisionTrace.feedback_summary.records ?? 0}</strong>
                    </div>
                    <div>
                      <span>Observed Accuracy</span>
                      <strong>{decisionTrace.feedback_summary.observed_accuracy == null ? "—" : `${decisionTrace.feedback_summary.observed_accuracy}%`}</strong>
                    </div>
                    <div>
                      <span>Human-Reviewed Outcomes</span>
                      <strong>{decisionTrace.feedback_summary.verified_records ?? 0}</strong>
                    </div>
                    <div>
                      <span>Human-Reviewed Accuracy</span>
                      <strong>{decisionTrace.feedback_summary.verified_accuracy == null ? "—" : `${decisionTrace.feedback_summary.verified_accuracy}%`}</strong>
                    </div>
                    <div>
                      <span>Decision Confidence</span>
                      <strong>{decisionTrace.feedback_summary.decision_confidence == null ? "Not calibrated yet" : `${decisionTrace.feedback_summary.decision_confidence}%`}</strong>
                    </div>
                    <div>
                      <span>Confidence Adjustment Applied</span>
                      <strong>{decisionTrace.feedback_summary.confidence_adjustment_applied ? "Yes" : "No"}</strong>
                    </div>
                  </div>
                  <div className="shap-note trace-stat-note">
                    <Info size={18} />
                    <p>{decisionTrace.feedback_summary.note || "Feedback is reported for monitoring. No model confidence adjustment is applied."}</p>
                  </div>
                </>
              ) : (
                <p className="muted">No feedback summary is available in this trace.</p>
              )}

              <h4>Decision Reasoning</h4>

              <div className="reasoning-list">
                {(decisionTrace.reasoning || []).map((reason, index) => (
                  <div className="reasoning-item" key={index}>
                    <CheckCircle size={17} />
                    <span>{reason}</span>
                  </div>
                ))}
              </div>

              <h4>Conflict Summary</h4>

              {(decisionTrace.conflict_summary || []).length > 0 ? (
                (decisionTrace.conflict_summary || []).map((item) => (
                  <div className="conflict-summary-item" key={item.conflict_id}>
                    <strong>{item.claim_key}</strong>
                    <span>{item.severity} Severity</span>

                    {(item.conflicting_values || []).map((value, index) => (
                      <p key={index}>
                        {value.value} — {value.source}
                      </p>
                    ))}
                  </div>
                ))
              ) : (
                <p className="muted">No conflicts recorded in this trace.</p>
              )}

              <p className="model-name">
                Generated at: {decisionTrace.generated_at}
              </p>

              <details className="trace-json">
                <summary>View Machine-Readable Decision Trace (JSON)</summary>
                <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxHeight: "420px", overflowY: "auto" }}>
                  {JSON.stringify(decisionTrace, null, 2)}
                </pre>
              </details>
            </div>
          ) : (
            <div className="empty">
              <GitBranch size={40} />
              <h3>No Decision Trace Generated</h3>
              <p>
                Generate a trace to see the complete decision reasoning.
              </p>
            </div>
          )}
        </section>

        {/* ==========================================
            AUDIT TRAIL
        ========================================== */}

        <section className="panel feature-panel" id="audit">
          <div className="history-heading">
            <div>
              <h3>
                <ClipboardList size={21} />
                Immutable-Style Audit Trail
              </h3>

              <p className="muted">
                Chronological record of evidence and decision activities.
              </p>
            </div>

            <button
              type="button"
              className="refresh"
              onClick={loadAuditTrail}
            >
              <RefreshCw size={15} />
              Refresh Audit
            </button>
          </div>

          <div className="audit-timeline">
            {(showAllAudit ? auditTrail : auditTrail.slice(0, 4)).map((item) => (
              <div className="audit-event" key={item._id}>
                <div className="audit-event-icon">
                  <Database size={17} />
                </div>

                <div className="audit-event-details">
                  <strong>{item.action?.replaceAll("_", " ")}</strong>

                  <p>
                    {item.new_status
                      ? `Evidence status changed to ${item.new_status}`
                      : item.recommendation
                        ? `Recommendation: ${item.recommendation}`
                        : item.severity
                          ? `Conflict severity: ${item.severity}`
                          : "Customer activity recorded"}
                  </p>

                  <small>
                    {item.timestamp
                      ? new Date(item.timestamp).toLocaleString()
                      : "Timestamp unavailable"}
                  </small>
                </div>
              </div>
            ))}

            {auditTrail.length === 0 && (
              <div className="empty">
                <ClipboardList size={40} />
                <h3>No Audit Events Loaded</h3>
                <p>Load customer data to view the audit trail.</p>
              </div>
            )}
          </div>

          {auditTrail.length > 4 && (
            <div className="history-view-more">
              <button
                type="button"
                className="refresh"
                onClick={() => setShowAllAudit((current) => !current)}
                aria-expanded={showAllAudit}
              >
                {showAllAudit
                  ? "Show less"
                  : `View all ${auditTrail.length} activities`}
                {showAllAudit ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
              </button>
            </div>
          )}
        </section>

        {/* ==========================================
            PREDICTION HISTORY
        ========================================== */}

        <section className="panel history-panel" id="history">
          <div className="history-heading">
            <div>
              <h3>
                <History size={20} />
                Recent Prediction History
              </h3>

              <p className="muted">
                Records retrieved from MongoDB.
              </p>
            </div>

            <button
              className="refresh"
              onClick={loadHistory}
              type="button"
            >
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Record ID</th>
                  <th>Credit Limit</th>
                  <th>Prediction</th>
                  <th>Risk Score</th>
                  <th>Risk Level</th>
                  <th>Actual Outcome</th>
                  <th>Feedback</th>
                </tr>
              </thead>

              <tbody>
                {(showAllHistory ? history : history.slice(0, 4)).map((item) => (
                  <tr key={item._id}>
                    <td>{item._id?.slice(-8)}</td>
                    <td>{item.customer_data?.LIMIT_BAL}</td>
                    <td>{item.prediction?.prediction_label}</td>
                    <td>{item.prediction?.risk_score}%</td>
                    <td>{item.prediction?.risk_level}</td>
                    <td>
                      {item.actual_outcome !== undefined && item.actual_outcome !== null
                        ? (Number(item.actual_outcome) === 1 ? "Default" : "No Default")
                        : (
                          <select
                            value={feedbackInputs[item._id] ?? ""}
                            onChange={(e) => setFeedbackInputs((current) => ({
                              ...current,
                              [item._id]: e.target.value
                            }))}
                            aria-label={`Actual outcome for ${item._id}`}
                          >
                            <option value="">Select outcome</option>
                            <option value="1">Default</option>
                            <option value="0">No Default</option>
                          </select>
                        )}
                    </td>
                    <td>
                      {item.actual_outcome !== undefined && item.actual_outcome !== null ? (
                        item.feedback_verified ? (
                          <span className="risk-badge verified">Human-reviewed</span>
                        ) : (
                          <div className="table-actions" style={{ minWidth: "220px" }}>
                            <span className="risk-badge recorded">Submitted · Unreviewed</span>
                            <input
                              type="text"
                              placeholder="Reviewer note (min 10 chars)"
                              value={verificationNotes[item._id] || ""}
                              onChange={(e) => setVerificationNotes((current) => ({ ...current, [item._id]: e.target.value }))}
                              aria-label={`Verification note for ${item._id}`}
                            />
                            <button type="button" className="small-action verify-action" onClick={() => verifyOutcomeFeedback(item)}>Review & Verify</button>
                          </div>
                        )
                      ) : (
                        <div className="table-actions">
                          <input
                            type="text"
                            placeholder="Optional note"
                            value={feedbackNotes[item._id] || ""}
                            onChange={(e) => setFeedbackNotes((current) => ({ ...current, [item._id]: e.target.value }))}
                            aria-label={`Feedback note for ${item._id}`}
                          />
                          <button type="button" className="small-action verify-action" onClick={() => submitOutcomeFeedback(item)}>Submit</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}

                {history.length === 0 && (
                  <tr>
                    <td colSpan="7">No records found.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {history.length > 4 && (
            <div className="history-view-more">
              <button
                type="button"
                className="refresh"
                onClick={() => setShowAllHistory((current) => !current)}
                aria-expanded={showAllHistory}
              >
                {showAllHistory
                  ? "Show less"
                  : `View all ${history.length} records`}
                {showAllHistory ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
              </button>
            </div>
          )}
        </section>

        {/* ==========================================
            OUTCOME FEEDBACK & MODEL PERFORMANCE
        ========================================== */}

        <section className="panel feature-panel" id="feedback">
          <div className="history-heading">
            <div>
              <h3><CheckCircle size={21} /> Outcome Feedback & Performance</h3>
              <p className="muted">
                Compare predictions with actual outcomes, then record a human review. In-app review is not independent third-party verification.
              </p>
            </div>
            <button type="button" className="refresh" onClick={loadLearningData} disabled={learningLoading}>
              <RefreshCw size={15} /> {learningLoading ? "Refreshing..." : "Refresh Metrics"}
            </button>
          </div>

          {feedbackMessage && <p className="success-message">{feedbackMessage}</p>}
          {feedbackError && <p className="error">{feedbackError}</p>}

          <div className="form-group" style={{ maxWidth: "420px", marginBottom: "18px" }}>
            <label htmlFor="feedback-reviewer-name">Reviewer Name</label>
            <input id="feedback-reviewer-name" type="text" value={reviewerName} onChange={(e) => setReviewerName(e.target.value)} placeholder="Enter reviewer name" />
          </div>

          <div className="stats">
            <div className="stat-card">
              <Activity />
              <p>Submitted Feedback</p>
              <h2>{submittedFeedbackCount}</h2>
            </div>
            <div className="stat-card">
              <ShieldCheck />
              <p>Human-Reviewed</p>
              <h2>{verifiedFeedbackCount}</h2>
            </div>
            <div className="stat-card">
              <CheckCircle />
              <p>Observed Accuracy</p>
              <h2>{hasFeedbackMetrics ? formatMetric(feedbackMetrics.metrics.accuracy) : "—"}</h2>
            </div>
            <div className="stat-card">
              <TrendingUp />
              <p>Observed Precision</p>
              <h2>{hasFeedbackMetrics ? formatMetric(feedbackMetrics.metrics.precision) : "—"}</h2>
            </div>
            <div className="stat-card">
              <AlertTriangle />
              <p>Observed Error Rate</p>
              <h2>{hasFeedbackMetrics ? formatMetric(feedbackMetrics.metrics.error_rate) : "—"}</h2>
            </div>
          </div>

          <div className="shap-note">
            <Info size={18} />
            <p>
              {submittedFeedbackCount === 0
                ? "No outcome feedback has been submitted yet. Metrics will appear after feedback is recorded."
                : `These metrics are calculated from ${submittedFeedbackCount} submitted outcome record${submittedFeedbackCount === 1 ? "" : "s"} only. ${submittedFeedbackCount < 10 ? "This is a very small sample, so the displayed percentages are preliminary and should not be treated as reliable model performance." : "The figures are descriptive of these submitted records and may not represent performance on future customers."} Outcomes are not independently verified by this interface.`}
            </p>
          </div>

          <h4>Feedback Confusion Matrix</h4>
          <div className="table-wrap">
            <table>
              <thead><tr><th>True Positive</th><th>False Positive</th><th>True Negative</th><th>False Negative</th></tr></thead>
              <tbody><tr>
                <td>{feedbackMetrics?.confusion_matrix?.true_positive ?? 0}</td>
                <td>{feedbackMetrics?.confusion_matrix?.false_positive ?? 0}</td>
                <td>{feedbackMetrics?.confusion_matrix?.true_negative ?? 0}</td>
                <td>{feedbackMetrics?.confusion_matrix?.false_negative ?? 0}</td>
              </tr></tbody>
            </table>
          </div>
        </section>

        {/* ==========================================
            ERROR ANALYSIS
        ========================================== */}

        <section className="panel feature-panel" id="error-analysis">
          <div className="history-heading">
            <div>
              <h3><AlertTriangle size={21} /> Prediction Error Analysis</h3>
              <p className="muted">Review incorrect predictions using submitted outcome feedback.</p>
            </div>
            <button type="button" className="refresh" onClick={loadLearningData} disabled={learningLoading}>
              <RefreshCw size={15} /> Refresh Analysis
            </button>
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Total Feedback</th><th>Correct Predictions</th><th>Incorrect Predictions</th><th>False Positives</th><th>False Negatives</th><th>Analysis Status</th></tr></thead>
              <tbody><tr>
                <td>{errorAnalysis?.total_feedback ?? 0}</td>
                <td>{errorAnalysis?.correct_predictions ?? 0}</td>
                <td>{errorAnalysis?.incorrect_predictions ?? 0}</td>
                <td>{errorAnalysis?.false_positive ?? 0}</td>
                <td>{errorAnalysis?.false_negative ?? 0}</td>
                <td>{errorAnalysis?.message || "No error analysis loaded."}</td>
              </tr></tbody>
            </table>
          </div>
        </section>

        {/* ==========================================
            MODEL RETRAINING & VERSION HISTORY
        ========================================== */}

        <section className="panel feature-panel" id="model-learning">
          <div className="history-heading">
            <div>
              <h3><Brain size={21} /> Model Learning & Version History</h3>
              <p className="muted">A candidate model is evaluated before promotion. Retraining requires at least 100 valid human-reviewed outcome records.</p>
            </div>
            <button type="button" className="predict-btn" onClick={triggerModelRetraining} disabled={retraining}>
              <RefreshCw size={16} /> {retraining ? "Retraining..." : "Trigger Model Retraining"}
            </button>
          </div>

          <div className="shap-note">
            <Info size={18} />
            <p>
              {verifiedFeedbackCount < 100
                ? `${verifiedFeedbackCount} valid human-reviewed record${verifiedFeedbackCount === 1 ? "" : "s"} currently available. At least ${feedbackNeededForRetraining} more are needed to reach the 100-record threshold. The backend also validates linked prediction snapshots and requires both outcome classes.`
                : "The human-reviewed feedback count has reached 100. The backend will still validate every linked record and both outcome classes before training."}
            </p>
          </div>

          {retrainResult && (
            <div className="shap-note">
              <Info size={18} />
              <p>{retrainResult.message || retrainResult.status || JSON.stringify(retrainResult)}</p>
            </div>
          )}

          <div className="history-heading evidence-list-heading">
            <h4>Saved Model Versions</h4>
            <button type="button" className="refresh" onClick={loadLearningData} disabled={learningLoading}>
              <RefreshCw size={15} /> Refresh Versions
            </button>
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Version</th><th>Model</th><th>Created At</th><th>Performance / Status</th></tr></thead>
              <tbody>
                {modelVersions.map((version, index) => (
                  <tr key={version._id || version.version || index}>
                    <td>{version.version || version.model_version || `Version ${index + 1}`}</td>
                    <td>{version.model_name || version.model || "Credit Risk Model"}</td>
                    <td>{version.created_at ? new Date(version.created_at).toLocaleString() : "—"}</td>
                    <td>
                      {version.candidate_metrics?.roc_auc !== undefined
                        ? `ROC-AUC: ${formatMetric(version.candidate_metrics.roc_auc)} · ${version.status || "Evaluated"}`
                        : version.status || "Saved"}
                    </td>
                  </tr>
                ))}
                {modelVersions.length === 0 && <tr><td colSpan="4">No model versions recorded yet. A version may appear after successful retraining.</td></tr>}
              </tbody>
            </table>
          </div>
        </section>

        {/* FOOTER */}

        <footer>
          TrustChain AI © 2026
        </footer>

      </main>
    </div>
  );
}

export default App;
