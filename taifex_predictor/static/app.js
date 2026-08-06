const $ = (id) => document.getElementById(id);
const percent = (value) => `${(value * 100).toFixed(1)}%`;
const points = (value) => Number(value).toLocaleString("zh-TW", { maximumFractionDigits: 2 });

$("run").addEventListener("click", async () => {
  const file = $("file").files[0];
  $("error").textContent = "";
  if (!file) { $("error").textContent = "請先選擇 CSV 檔案。"; return; }
  if (file.size > 2 * 1024 * 1024) { $("error").textContent = "檔案不得超過 2 MB。"; return; }
  const button = $("run");
  button.disabled = true; button.textContent = "分析中…";
  try {
    const response = await fetch("/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ csv: await file.text(), min_train: Number($("minTrain").value) }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "分析失敗");
    $("direction").textContent = data.direction;
    $("direction").className = data.direction === "看漲" ? "up" : "down";
    $("asOf").textContent = data.as_of_date;
    $("confidence").textContent = percent(data.confidence);
    $("confidenceBar").style.width = percent(data.confidence);
    $("accuracy").textContent = percent(data.accuracy);
    $("recent").textContent = percent(data.recent_accuracy);
    $("sampleCount").textContent = `${data.correct} / ${data.predictions} 次命中`;
    $("resistance").textContent = data.resistance_zone.map(points).join(" – ");
    $("support").textContent = data.support_zone.map(points).join(" – ");
    $("current").textContent = points(data.current_index);
    $("alerts").textContent = data.alerts.length ? data.alerts.join(" · ") : "目前未接近關鍵區";
    $("threshold").textContent = data.passed ? "✓ 完整回測已達 90% 驗收門檻" : "完整回測尚未達 90% 門檻；請勿將預測視為保證。";
    $("threshold").className = `notice ${data.passed ? "pass" : "warn"}`;
    $("results").classList.remove("hidden");
    $("results").scrollIntoView({ behavior: "smooth" });
  } catch (error) { $("error").textContent = error.message; }
  finally { button.disabled = false; button.innerHTML = "開始分析 <b>→</b>"; }
});
