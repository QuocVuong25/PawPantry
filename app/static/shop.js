document.addEventListener('click', function (event) {
  const button = event.target.closest('.quantity-step');
  if (!button) return;

  const input = button.parentElement.querySelector('input[type="number"]');
  if (!input) return;

  const min = Number(input.min) || 1;
  const max = Number(input.max) || 99;
  const value = Number(input.value) || min;
  input.value = Math.max(min, Math.min(max, value + Number(button.dataset.step)));
  input.dispatchEvent(new Event('change', { bubbles: true }));
});

document.addEventListener('input', function (event) {
  if (!event.target.matches('.cart-quantity')) return;
  const input = event.target;
  const min = Number(input.min) || 0;
  const max = Number(input.max) || 99;
  const value = Number(input.value);
  if (Number.isFinite(value)) input.value = Math.max(min, Math.min(max, value));
});
