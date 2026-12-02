const message = document.getElementById('message');

function showDeal() {
  message.textContent = "Today's deal: 20% off all kitchen items.";
}

function subscribe() {
  message.textContent = 'Thanks! You are subscribed to our newsletter.';
}

function toggleCart(button) {
  const open = document.body.classList.toggle('cart-open');
  button.setAttribute('aria-pressed', String(open));
  button.setAttribute('aria-label', open ? 'Close cart' : 'Open cart');
  message.textContent = open ? 'Your cart is empty.' : '';
}

document.getElementById('signup').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target;
  const error = document.getElementById('form-error');
  const fields = [...form.querySelectorAll('input')];
  fields.forEach((field) => field.setAttribute('aria-invalid', String(!field.checkValidity())));
  const invalid = fields.find((field) => !field.checkValidity());
  if (invalid) {
    error.textContent = invalid.type === 'email'
      ? 'Please enter a valid email address.'
      : 'Please choose a password with at least 8 characters.';
    error.hidden = false;
    invalid.focus();
    return;
  }
  error.hidden = true;
  form.replaceWith(Object.assign(document.createElement('p'), {
    textContent: 'Welcome to ShopLite! Your account is ready.',
    role: 'status',
  }));
});
