document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (event) => {
      const message = form.dataset.confirm || 'Confirma esta operação?';
      if (!window.confirm(message)) event.preventDefault();
    });
  });

  const menuButton = document.querySelector('[data-menu-toggle]');
  if (menuButton) {
    menuButton.addEventListener('click', () => document.body.classList.toggle('menu-open'));
  }

  const employeeSelect = document.querySelector('[data-employee-select]');
  if (employeeSelect) {
    const updateEmployeeHint = () => {
      const option = employeeSelect.options[employeeSelect.selectedIndex];
      const hint = document.querySelector('[data-employee-hint]');
      if (!hint || !option || !option.value) return;
      hint.textContent = `Salário: ${option.dataset.salary} | Jornada: ${option.dataset.hours}h | Dependentes: ${option.dataset.dependents}`;
    };
    employeeSelect.addEventListener('change', updateEmployeeHint);
    updateEmployeeHint();
  }

  const reductionMode = document.querySelector('[data-reduction-mode]');
  if (reductionMode) {
    const toggle = () => {
      document.querySelectorAll('[data-mode-fields]').forEach((element) => {
        element.hidden = element.dataset.modeFields !== reductionMode.value;
      });
    };
    reductionMode.addEventListener('change', toggle);
    toggle();
  }
});
