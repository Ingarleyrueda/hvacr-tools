(() => {
  const form = document.getElementById("technical-guide-form");
  if (!form) return;
  const fields = [...form.querySelectorAll("[data-guide-check]")];
  const update = () => {
    const pending = fields.filter(field => field.value === "pending").length;
    const issues = fields.filter(field => field.value === "issue").length;
    document.getElementById("guide-reviewed").textContent = fields.length - pending;
    document.getElementById("guide-progress").value = fields.length - pending;
    document.getElementById("guide-issues").textContent = issues;
    document.getElementById("guide-pending").textContent = pending;
    const safety = form.elements.safety.value;
    document.getElementById("guide-stop").hidden = safety !== "yes";
    document.getElementById("guide-safety-message").textContent =
      safety === "yes" ? "Condición insegura indicada: no continúes." :
      safety === "no" ? "Sin condición insegura reportada; esto no garantiza seguridad." : "Seguridad aún no evaluada.";
  };
  form.addEventListener("change", update);
  update();
})();
