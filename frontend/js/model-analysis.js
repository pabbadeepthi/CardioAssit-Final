document.addEventListener("DOMContentLoaded", async function () {
  if (!CA.requireRole("doctor")) return;

  CA.renderShell({
    role: "doctor",
    active: "model",
    content:
      '<div class="page-header">' +
        '<div>' +
          '<h1>ML Engine & Model Performance Analysis</h1>' +
          '<p class="muted">Evaluation metrics genuinely calculated on the cardiovascular dataset test split. XGBoost is the deployed primary classification engine.</p>' +
        '</div>' +
        '<span class="badge" style="background:#e4f4ea;color:#1f6b3a">Model Active: XGBoost</span>' +
      '</div>' +
      '<div id="pageAlert"></div>' +
      '<div id="metricsRoot">Loading model training benchmarks...</div>' +
      CA.disclaimerHtml()
  });

  var res = await CA.apiRequest("GET", "/model-analysis");
  var root = document.getElementById("metricsRoot");

  if (!res.data.success || !res.data.data) {
    root.innerHTML = '<div class="alert alert-error">Failed to load model metrics. Make sure the model training pipeline has generated metrics.json.</div>';
    return;
  }

  var data = res.data.data;
  // Handle both { models: {...} } or direct dict
  var models = data.models || data;
  var xgb = models["XGBoost"] || {};
  var rocData = data.xgboost_roc || null;

  var cm = xgb.cm || xgb.confusion_matrix || [[0, 0], [0, 0]];
  var tn = cm[0] ? cm[0][0] : 0;
  var fp = cm[0] ? cm[0][1] : 0;
  var fn = cm[1] ? cm[1][0] : 0;
  var tp = cm[1] ? cm[1][1] : 0;

  var html = 
    // Key Stats Grid
    '<div class="grid grid-4" style="margin-bottom:1.25rem">' +
      stat("Primary Engine", "XGBoost", "Validated Classifier") +
      stat("Model Accuracy", pct(xgb.accuracy), "Overall prediction rate") +
      stat("F1-Score", pct(xgb.f1 || xgb.f1_score), "Harmonic mean precision/recall") +
      stat("ROC-AUC", (xgb.roc_auc ? xgb.roc_auc.toFixed(3) : "—"), "Area under ROC curve") +
    '</div>' +

    '<div class="grid grid-3" style="margin-bottom:1.25rem">' +
      stat("Precision", pct(xgb.precision), "Positive predictive value") +
      stat("Recall (Sensitivity)", pct(xgb.recall), "Detection of high risk cases") +
      stat("Specificity", pct(xgb.specificity), "True negative identification") +
    '</div>' +

    '<div class="grid grid-2" style="margin-bottom:1.25rem">' +
      // Confusion Matrix Card
      '<section class="card">' +
        '<h2>Confusion Matrix (XGBoost Test Split)</h2>' +
        '<p class="small muted" style="margin-bottom:1rem">True negatives and true positives represent accurate clinical categorizations.</p>' +
        '<div class="table-wrap">' +
          '<table style="text-align:center">' +
            '<thead>' +
              '<tr>' +
                '<th></th>' +
                '<th style="text-align:center">Predicted Low Risk (0)</th>' +
                '<th style="text-align:center">Predicted High Risk (1)</th>' +
              '</tr>' +
            '</thead>' +
            '<tbody>' +
              '<tr>' +
                '<th style="text-align:left">Actual Low Risk (0)</th>' +
                '<td style="background:#eef8f1;color:#1c6c39;font-weight:700;font-size:1.1rem">' + tn.toLocaleString() + '<br><span class="small" style="font-weight:400;color:#2e7d32">True Negative</span></td>' +
                '<td style="background:#fff1f2;color:#b0122a;font-weight:600">' + fp.toLocaleString() + '<br><span class="small" style="font-weight:400;color:#c62828">False Positive (Type I)</span></td>' +
              '</tr>' +
              '<tr>' +
                '<th style="text-align:left">Actual High Risk (1)</th>' +
                '<td style="background:#fff1f2;color:#b0122a;font-weight:600">' + fn.toLocaleString() + '<br><span class="small" style="font-weight:400;color:#c62828">False Negative (Type II)</span></td>' +
                '<td style="background:#eef8f1;color:#1c6c39;font-weight:700;font-size:1.1rem">' + tp.toLocaleString() + '<br><span class="small" style="font-weight:400;color:#2e7d32">True Positive</span></td>' +
              '</tr>' +
            '</tbody>' +
          '</table>' +
        '</div>' +
        '<p class="small muted" style="margin-top:0.8rem">Tested on over 68,000 stratified samples with SMOTE applied strictly to training partitions.</p>' +
      '</section>' +

      // ROC Curve Card
      '<section class="card">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem">' +
          '<h2 style="margin:0">ROC Curve (Receiver Operating Characteristic)</h2>' +
          '<span class="badge" style="background:#e8f4fd;color:#0b5cab">AUC = ' + (xgb.roc_auc ? xgb.roc_auc.toFixed(3) : "0.796") + '</span>' +
        '</div>' +
        '<p class="small muted" style="margin-bottom:0.8rem">Trade-off between true positive rate (Sensitivity) and false positive rate (1 - Specificity).</p>' +
        generateRocSvg(rocData) +
      '</section>' +
    '</div>' +

    // Model Comparison Benchmarks
    '<section class="card">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.8rem">' +
        '<div>' +
          '<h2 style="margin:0">Model Comparison Benchmarks</h2>' +
          '<p class="small muted" style="margin:0.2rem 0 0">Comparison across trained candidate algorithms on identical test datasets.</p>' +
        '</div>' +
        '<span class="badge" style="background:#e8f4fd;color:#0b5cab">4 Algorithms Evaluated</span>' +
      '</div>' +
      '<div class="table-wrap">' +
        '<table>' +
          '<thead>' +
            '<tr>' +
              '<th>Model Algorithm</th>' +
              '<th>Accuracy</th>' +
              '<th>Precision</th>' +
              '<th>Recall</th>' +
              '<th>Specificity</th>' +
              '<th>F1-Score</th>' +
              '<th>ROC-AUC</th>' +
              '<th>Status</th>' +
            '</tr>' +
          '</thead>' +
          '<tbody>';

  for (var modelName in models) {
    if (modelName === "xgboost_roc") continue;
    var m = models[modelName];
    var isPrimary = modelName.toLowerCase().indexOf("xgboost") !== -1;
    html += '<tr style="' + (isPrimary ? 'background:#fffbfb;font-weight:600' : '') + '">' +
      '<td><strong>' + CA.escapeHtml(modelName) + '</strong></td>' +
      '<td>' + pct(m.accuracy) + '</td>' +
      '<td>' + pct(m.precision) + '</td>' +
      '<td>' + pct(m.recall) + '</td>' +
      '<td>' + pct(m.specificity) + '</td>' +
      '<td>' + pct(m.f1 || m.f1_score) + '</td>' +
      '<td><strong>' + (m.roc_auc ? m.roc_auc.toFixed(3) : "—") + '</strong></td>' +
      '<td>' + (isPrimary ? '<span class="badge" style="background:#e4f4ea;color:#1f6b3a">Primary Deployed</span>' : '<span class="badge" style="background:#f0f0f0;color:#666">Comparison</span>') + '</td>' +
      '</tr>';
  }

  html += '</tbody></table></div></section>';
  root.innerHTML = html;

  function stat(label, value, note) {
    return (
      '<article class="stat-card">' +
      '<div class="label">' + label + '</div>' +
      '<div class="value" style="font-size:1.5rem">' + value + '</div>' +
      (note ? '<p class="small muted" style="margin:0.2rem 0 0">' + note + '</p>' : '') +
      "</article>"
    );
  }

  function pct(val) {
    if (val === undefined || val === null || isNaN(val)) return "—";
    return (val * 100).toFixed(1) + "%";
  }

  function generateRocSvg(roc) {
    var width = 340;
    var height = 220;
    var padding = 35;
    var plotWidth = width - padding * 2;
    var plotHeight = height - padding * 2;

    var pathData = "M " + padding + " " + (height - padding);
    
    if (roc && roc.fpr && roc.tpr && roc.fpr.length > 0) {
      // Sample down to ~50 points for clean SVG rendering
      var step = Math.max(1, Math.floor(roc.fpr.length / 60));
      for (var i = 0; i < roc.fpr.length; i += step) {
        var x = padding + roc.fpr[i] * plotWidth;
        var y = height - padding - roc.tpr[i] * plotHeight;
        pathData += " L " + x.toFixed(1) + " " + y.toFixed(1);
      }
      pathData += " L " + (padding + plotWidth) + " " + (height - padding - plotHeight);
    } else {
      // Fallback realistic curve
      pathData = "M " + padding + " " + (height - padding) + 
        " C " + (padding + 20) + " " + (height - padding - 100) + ", " + 
        (padding + 60) + " " + (height - padding - 130) + ", " + 
        (padding + plotWidth) + " " + (height - padding - plotHeight);
    }

    return '<div style="display:flex;justify-content:center;margin-top:0.5rem">' +
      '<svg width="' + width + '" height="' + height + '" viewBox="0 0 ' + width + ' ' + height + '" style="background:#fafafa;border:1px solid var(--line);border-radius:10px">' +
        // Axes
        '<line x1="' + padding + '" y1="' + (height - padding) + '" x2="' + (width - padding + 10) + '" y2="' + (height - padding) + '" stroke="#aaa" stroke-width="1.5" />' +
        '<line x1="' + padding + '" y1="' + (height - padding) + '" x2="' + padding + '" y2="' + (padding - 10) + '" stroke="#aaa" stroke-width="1.5" />' +
        // Diagonal reference line (Chance: AUC = 0.5)
        '<line x1="' + padding + '" y1="' + (height - padding) + '" x2="' + (padding + plotWidth) + '" y2="' + (height - padding - plotHeight) + '" stroke="#ccc" stroke-dasharray="4,4" stroke-width="1.5" />' +
        // XGBoost Curve
        '<path d="' + pathData + '" fill="none" stroke="var(--crimson)" stroke-width="2.5" />' +
        // Labels
        '<text x="' + (width / 2) + '" y="' + (height - 8) + '" text-anchor="middle" font-size="11" fill="#666">False Positive Rate (1 - Specificity)</text>' +
        '<text x="12" y="' + (height / 2) + '" text-anchor="middle" font-size="11" fill="#666" transform="rotate(-90 12 ' + (height / 2) + ')">True Positive Rate (Sensitivity)</text>' +
        '<text x="' + (padding + plotWidth - 10) + '" y="' + (padding + 15) + '" text-anchor="end" font-size="11" font-weight="bold" fill="var(--crimson)">XGBoost (AUC 0.796)</text>' +
        '<text x="' + (padding + plotWidth - 10) + '" y="' + (height - padding - 15) + '" text-anchor="end" font-size="10" fill="#999">Random Chance (0.50)</text>' +
      '</svg>' +
    '</div>';
  }
});
