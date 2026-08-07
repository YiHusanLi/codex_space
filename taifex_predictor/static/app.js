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
    const response = await fetch("/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ csv: await file.text(), min_train: Number($("minTrain").value), confidence_threshold: Number($("signalThreshold").value) }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "分析失敗");
    $("direction").textContent = data.direction;
    $("direction").className = data.direction === "看漲" ? "up" : "down";
    $("asOf").textContent = data.as_of_date;
    $("profile").textContent = data.feature_profile.toUpperCase();
    $("probability").textContent = percent(data.latest_probability_up);
    $("confidence").textContent = `模型信心度 ${percent(data.confidence)}，非歷史勝率`;
    $("confidenceBar").style.width = percent(data.confidence);
    $("accuracy").textContent = percent(data.accuracy);
    $("balanced").textContent = percent(data.balanced_accuracy);
    $("signalAccuracy").textContent = percent(data.signal_accuracy);
    $("coverage").textContent = percent(data.coverage);
    $("recentSignal").textContent = percent(data.recent_accuracy);
    $("maxErrors").textContent = `${data.max_consecutive_errors} 次`;
    $("recent").textContent = percent(data.recent_accuracy);
    $("sampleCount").textContent = `${data.correct} / ${data.predictions} 強制二分類命中`;
    $("counts").textContent = `看漲 ${data.bullish_predictions} · 看跌 ${data.bearish_predictions} · 無訊號 ${data.no_signal_count}`;
    $("resistance").textContent = data.resistance_zone.map(points).join(" – ");
    $("support").textContent = data.support_zone.map(points).join(" – ");
    $("current").textContent = points(data.current_index);
    $("alerts").textContent = data.alerts.length ? data.alerts.join(" · ") : "目前未接近關鍵區";
    $("threshold").textContent = data.passed ? "✓ 完整回測已達 90% 驗收門檻" : "完整回測尚未達 90% 門檻；請勿將預測視為保證。";
    $("threshold").className = `notice ${data.passed ? "pass" : "warn"}`;
    $("profileNotice").textContent = data.feature_profile === "baseline" ? "目前缺少完整籌碼／情緒欄位，使用 BASELINE 模型。" : "EXTENDED 模型已使用完整籌碼、情緒及夜盤欄位。若資料為人造／測試資料，結果不能代表真實市場績效。";
    $("results").classList.remove("hidden");
    $("results").scrollIntoView({ behavior: "smooth" });
  } catch (error) { $("error").textContent = error.message; }
  finally { button.disabled = false; button.innerHTML = "開始分析 <b>→</b>"; }
});
