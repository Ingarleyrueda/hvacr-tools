(() => {
  const form = document.getElementById("assessment-form");
  if (form) {
    const sliders = [...form.querySelectorAll(".score-slider")];
    const update = () => {
      const scores = sliders.map(input => {
        const value = Number(input.value);
        document.getElementById(input.id + "-value").textContent = value;
        return {value, name: form.querySelector('label[for="' + input.id + '"]').textContent.replace(/:$/, "")};
      });
      const avg = Math.round(scores.reduce((sum, item) => sum + item.value, 0) / scores.length * 10) / 10;
      const status = avg < 4 ? "Crítico" : avg < 7 ? "En transición" : "Consolidación";
      document.getElementById("assessment-average").textContent = avg.toFixed(1) + " / 10";
      const badge = document.getElementById("assessment-status");
      badge.textContent = status;
      badge.className = "badge " + (avg < 4 ? "danger" : avg < 7 ? "warn" : "");
      const fill = document.getElementById("thermo-fill");
      fill.style.height = avg * 10 + "%";
      fill.style.backgroundColor = avg < 4 ? "#b23a3a" : avg < 7 ? "#c47c20" : "#2b7a4b";
      const priorities = scores.slice().sort((a, b) => a.value - b.value).slice(0, 2);
      const list = document.getElementById("assessment-priorities");
      list.replaceChildren(...priorities.map(item => {
        const li = document.createElement("li");
        li.textContent = item.name + ": " + item.value + "/10";
        return li;
      }));
      return {scores, avg, status, priorities};
    };
    form.addEventListener("input", update);
    form.addEventListener("reset", () => setTimeout(() => {
      sliders.forEach(input => { input.value = 5; });
      form.elements.commitment.value = "";
      update();
    }, 0));
    document.getElementById("copy-assessment").addEventListener("click", async () => {
      const result = update();
      const text = ["FUERA DE LA VAN · Termómetro Empresarial", form.elements.entrepreneur.value, form.elements.company.value, ...result.scores.map(s => s.name + ": " + s.value + "/10"), "Promedio: " + result.avg.toFixed(1) + "/10 — " + result.status, "Prioridades: " + result.priorities.map(s => s.name).join(", "), "Compromiso: " + form.elements.commitment.value].join("\n");
      try {
        await navigator.clipboard.writeText(text);
        document.getElementById("copy-status").textContent = "Diagnóstico copiado.";
      } catch {
        document.getElementById("copy-status").textContent = "No se pudo copiar. Puedes seleccionar los resultados manualmente.";
      }
    });
    update();
  }
  const quote = document.getElementById("quote-form");
  if (quote) {
    const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"});
    const update = () => {
      const names = ["materials", "hours", "hourly_cost", "other_costs", "margin"];
      const values = names.map(name => quote.elements[name].value === "" ? NaN : Number(quote.elements[name].value));
      const [materials, hours, hourly, other, margin] = values;
      const cost = Math.round((materials + hours * hourly + other) * 100) / 100;
      const valid = values.every(v => Number.isFinite(v) && v >= 0) && margin <= 95 && cost > 0;
      const price = valid ? Math.ceil((cost / (1 - margin / 100)) * 100 - 1e-7) / 100 : 0;
      for (const [id, value] of [["quote-price", price], ["quote-cost", cost], ["quote-profit", price - cost]]) {
        document.getElementById(id).textContent = valid ? money.format(value) : "—";
      }
      document.getElementById("cost-share").style.width = valid ? 100 - margin + "%" : "0%";
      document.getElementById("profit-share").style.width = valid ? margin + "%" : "0%";
    };
    quote.addEventListener("input", update);
    update();
  }
})();
