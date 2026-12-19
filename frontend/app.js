async function runInvestigation() {
  const btn = document.getElementById("runBtn");
  const statusMsg = document.getElementById("statusMsg");
  const scenario = document.getElementById("scenario").value;
  const results = document.getElementById("results");

  btn.disabled = true;
  statusMsg.textContent = "Collecting sanitized fingerprints, querying Amazon Bedrock, and running isolated Docker verification...";
  results.classList.add("hidden");

  try {
    const resp = await fetch("/api/investigate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    renderResults(data);
    statusMsg.textContent = `Investigation ${data.report_id} complete.`;
    results.classList.remove("hidden");
  } catch (err) {
    statusMsg.textContent = `Error: ${err.message}`;
  } finally {
    btn.disabled = false;
  }
}

function renderResults(data) {
  document.getElementById("summaryText").textContent = data.diagnosis.summary;
  document.getElementById("reportIdBadge").textContent = `Report: ${data.report_id}`;
  document.getElementById("aiSourceBadge").textContent = data.diagnosis.source || "AI";
  document.getElementById("s3Badge").textContent = data.s3_uri ? `S3: ${data.s3_uri}` : "S3: Not configured";
  document.getElementById("logsBox").textContent = (data.logs_analyzed || []).join("\n");

  const diffBody = document.getElementById("diffBody");
  diffBody.innerHTML = "";
  (data.diff.diffs || []).forEach((d) => {
    const policyClass = d.policy === "unexpected" ? "pill-red" : "pill-amber";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><code>${d.key}</code></td>
      <td>${d.category}</td>
      <td>${d.dev}</td>
      <td>${d.prod}</td>
      <td><span class="pill ${policyClass}">${d.policy.toUpperCase()}</span></td>
    `;
    diffBody.appendChild(row);
  });

  const verificationMap = {};
  (data.verification || []).forEach((v) => {
    verificationMap[v.hypothesis_id] = v;
  });

  const list = document.getElementById("hypothesesList");
  list.innerHTML = "";
  (data.diagnosis.hypotheses || []).forEach((h) => {
    const v = verificationMap[h.id] || { status: "SKIPPED", evidence: "Not executed." };
    const statusClass =
      v.status === "PASSED" ? "pill-green" : v.status === "FAILED" ? "pill-red" : "pill-neutral";
    const confClass =
      h.confidence === "HIGH" ? "pill-blue" : h.confidence === "MEDIUM" ? "pill-amber" : "pill-neutral";

    const card = document.createElement("div");
    card.className = "hyp-card";
    card.innerHTML = `
      <div class="hyp-header">
        <span class="hyp-title">${h.id}: ${h.title}</span>
        <div>
          <span class="pill ${confClass}">Confidence: ${h.confidence}</span>
          <span class="pill ${statusClass}">Docker Test: ${v.status}</span>
        </div>
      </div>
      <p class="hyp-reason">${h.reasoning} (Diff key: <code>${h.diff_key}</code>)</p>
      <div class="evidence-box"><strong>Sandbox Evidence:</strong> ${v.evidence}</div>
    `;
    list.appendChild(card);
  });
}
