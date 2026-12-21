// Shared helpers for AlmaPark pages.
document.addEventListener('DOMContentLoaded', () => {
  // Submit a filter <select> as soon as it changes (no inline handlers, CSP-friendly).
  document.querySelectorAll('select.autosubmit').forEach((el) => {
    el.addEventListener('change', () => el.form.submit());
  });
});
