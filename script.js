const cartCount = document.querySelector('#cartCount');
const toast = document.querySelector('#toast');
let itemsInCart = 0;
let toastTimer;

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('show');
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove('show'), 2200);
}

document.querySelectorAll('.add-button').forEach((button) => {
  button.addEventListener('click', () => {
    itemsInCart += 1;
    cartCount.textContent = String(itemsInCart);
    document.querySelector('#cartButton').setAttribute('aria-label', `購物袋，${itemsInCart} 件商品`);
    showToast(`已將「${button.dataset.name}」加入購物袋`);
  });
});

document.querySelectorAll('.filter').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.filter').forEach((filter) => {
      const selected = filter === button;
      filter.classList.toggle('active', selected);
      filter.setAttribute('aria-pressed', String(selected));
    });
    document.querySelectorAll('.product-card').forEach((card) => {
      card.hidden = button.dataset.filter !== 'all' && card.dataset.category !== button.dataset.filter;
    });
  });
});

const menuButton = document.querySelector('#menuButton');
const mobileNav = document.querySelector('#mobileNav');
menuButton.addEventListener('click', () => {
  const isOpen = menuButton.getAttribute('aria-expanded') === 'true';
  menuButton.setAttribute('aria-expanded', String(!isOpen));
  mobileNav.hidden = isOpen;
});
mobileNav.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
  mobileNav.hidden = true;
  menuButton.setAttribute('aria-expanded', 'false');
}));

const searchDialog = document.querySelector('#searchDialog');
document.querySelector('#searchButton').addEventListener('click', () => searchDialog.showModal());
searchDialog.addEventListener('click', (event) => {
  if (event.target === searchDialog) searchDialog.close();
});

document.querySelector('#newsletterForm').addEventListener('submit', (event) => {
  event.preventDefault();
  const email = document.querySelector('#email');
  const message = document.querySelector('#formMessage');
  if (!email.validity.valid) {
    message.textContent = '請輸入有效的電子信箱。';
    email.focus();
    return;
  }
  message.textContent = '訂閱成功，謝謝你加入 Mori House！';
  event.currentTarget.reset();
});
