document.addEventListener("DOMContentLoaded", () => {
  // Mobile navbar toggle
  const navToggle = document.querySelector("[data-nav-toggle]");
  const navCollapse = document.querySelector("[data-nav-collapse]");
  if (navToggle && navCollapse) {
    navToggle.addEventListener("click", () => {
      navCollapse.classList.toggle("open");
    });
  }

  // Dismissible alerts
  document.querySelectorAll("[data-alert-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const alert = btn.closest(".alert");
      if (alert) alert.remove();
    });
  });

  // Role-specific fields on Registration page
  const roleInputs = document.querySelectorAll('input[name="role"]');
  const studentFields = document.querySelector("[data-role-panel='student']");
  const companyFields = document.querySelector("[data-role-panel='company']");
  const toggleRoleFields = () => {
    const selected = document.querySelector('input[name="role"]:checked');
    const role = selected ? selected.value : "student";
    if (studentFields) studentFields.style.display = role === "student" ? "grid" : "none";
    if (companyFields) companyFields.style.display = role === "company" ? "grid" : "none";
  };
  if (roleInputs.length) {
    roleInputs.forEach((input) => input.addEventListener("change", toggleRoleFields));
    toggleRoleFields();
  }

  // Quick demo login credential autofill buttons
  document.querySelectorAll("[data-demo-user]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const userField = document.querySelector('input[name="username"]');
      const passField = document.querySelector('input[name="password"]');
      if (userField && passField) {
        userField.value = btn.dataset.demoUser;
        passField.value = btn.dataset.demoPass;
        userField.focus();
      }
    });
  });

  // Live filter inside checkbox skill pickers
  document.querySelectorAll("[data-skill-filter]").forEach((searchInput) => {
    const targetId = searchInput.dataset.skillFilter;
    const container = document.getElementById(targetId);
    if (!container) return;
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim().toLowerCase();
      container.querySelectorAll("li, div").forEach((item) => {
        const label = item.textContent.toLowerCase();
        item.style.display = !q || label.includes(q) ? "" : "none";
      });
    });
  });
});
