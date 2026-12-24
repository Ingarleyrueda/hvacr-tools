(() => {
  const topic = document.querySelector("#id_topic");
  if (topic) {
    function updateScenario() {
      document.querySelectorAll("[data-scenario]").forEach(p => {
        p.hidden = p.dataset.scenario !== topic.value;
      });
    }
    topic.addEventListener("change", updateScenario);
    updateScenario();
  }
  const button = document.querySelector("#copy-assistant");
  const output = document.querySelector("#assistant-output");
  const status = document.querySelector("#copy-status");
  if (button && output && status) {
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(output.textContent.trim());
        status.textContent = "Texto copiado.";
      } catch (_) {
        status.textContent = "No fue posible copiar automáticamente. Selecciona el texto para copiarlo.";
      }
    });
  }
})();
