(() => {
  const button = document.getElementById("worksheet-copy");
  const summary = document.getElementById("worksheet-summary");
  const status = document.getElementById("worksheet-copy-status");
  if (!button || !summary || !status) return;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText("FUERA DE LA VAN · Ignición HVAC/R\n" + summary.innerText);
      status.textContent = "Plan copiado.";
    } catch {
      status.textContent = "No se pudo copiar automáticamente. Selecciona el texto del plan para copiarlo.";
    }
  });
})();
