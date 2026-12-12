(function(){
  const KEY = 'nurb_cart_v2';

  function loadCart(){
    try{
      const raw = localStorage.getItem(KEY);
      return raw ? JSON.parse(raw) : [];
    }catch(e){
      return [];
    }
  }

  function saveCart(cart){
    localStorage.setItem(KEY, JSON.stringify(cart));
  }

  function normalizeItem(data){
    const id = parseInt(data.productId, 10);
    const price = parseFloat(data.price);
    if (!Number.isFinite(id) || !Number.isFinite(price)) return null;
    return {
      product_id: id,
      name: String(data.name || ''),
      price: price,
      image: String(data.image || ''),
      qty: 1
    };
  }

  function addItem(item){
    const cart = loadCart();
    const found = cart.find(x => x.product_id === item.product_id);
    if (found) found.qty += 1;
    else cart.push(item);
    saveCart(cart);
    renderCart();
  }

  function setQty(productId, qty){
    const cart = loadCart();
    const found = cart.find(x => x.product_id === productId);
    if (!found) return;
    found.qty = qty;
    if (found.qty <= 0){
      const idx = cart.findIndex(x => x.product_id === productId);
      if (idx >= 0) cart.splice(idx, 1);
    }
    saveCart(cart);
    renderCart();
  }

  function removeItem(productId){
    const cart = loadCart().filter(x => x.product_id !== productId);
    saveCart(cart);
    renderCart();
  }

  function clearCart(){
    saveCart([]);
    renderCart();
  }

  function money(n){
    const v = Math.round(n);
    return v.toLocaleString('ru-RU') + ' ₽';
  }

  function getCsrf(){
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  async function placeOrder(){
    const msg = document.getElementById('cartMsg');
    const cart = loadCart();

    if (!cart.length){
      if (msg) msg.innerHTML = '<div class="warn">Корзина пуста.</div>';
      return;
    }

    const csrf = getCsrf();
    if (!csrf){
      if (msg) msg.innerHTML = '<div class="warn">CSRF-токен не найден. Обновите страницу.</div>';
      return;
    }

    // payload only product_id & quantity
    const items = cart.map(x => ({ product_id: x.product_id, quantity: x.qty }));

    try{
      if (msg) msg.innerHTML = '<div class="muted-note">Оформляем заказ...</div>';

      // Адрес берём из data-url кнопки (его подставляет Django: {% url 'order_place_local' %})
      const orderBtn = document.getElementById('cartOrder');
      const url = (orderBtn && orderBtn.dataset.url) || '/order/place-local/';

      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrf,          // заголовок, который проверяет CsrfViewMiddleware Django
          'Accept': 'application/json'
        },
        credentials: 'same-origin',
        body: JSON.stringify({ items })
      });

      if (res.status === 401) {
        const loginUrl = (orderBtn && orderBtn.dataset.loginUrl) || '/login/';
        if (msg) msg.innerHTML = '<div class="warn">Чтобы оформить заказ, нужно <a href="' + escapeHtml(loginUrl) + '">войти в аккаунт</a>.</div>';
        return;
      }

      const data = await res.json().catch(() => ({}));

      if (!res.ok || !data.ok){
        const text = data.message || 'Не удалось оформить заказ.';
        if (msg) msg.innerHTML = '<div class="warn">' + escapeHtml(text) + '</div>';
        return;
      }

      // success
      clearCart();
      if (msg) msg.innerHTML = '<div class="ok">Заказ оформлен! Перенаправляем в личный кабинет…</div>';
      if (data.redirect) {
        setTimeout(() => { window.location.href = data.redirect; }, 700);
      }
    }catch(e){
      if (msg) msg.innerHTML = '<div class="warn">Ошибка сети. Попробуйте ещё раз.</div>';
    }
  }

  function escapeHtml(str){
    return String(str).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
  }

  function renderCart(){
    const list = document.getElementById('cartList');
    const empty = document.getElementById('cartEmpty');
    const totalEl = document.getElementById('cartTotal');
    const clearBtn = document.getElementById('cartClear');
    const orderBtn = document.getElementById('cartOrder');

    // if no cart section on page, just keep storage
    if (!list || !empty || !totalEl) return;

    const cart = loadCart();
    list.innerHTML = '';

    if (cart.length === 0){
      empty.style.display = 'block';
      totalEl.textContent = 'Итого: 0 ₽';
      return;
    }

    empty.style.display = 'none';

    let total = 0;

    cart.forEach(item => {
      const sub = item.price * item.qty;
      total += sub;

      const row = document.createElement('div');
      row.className = 'cart-row';
      row.innerHTML = `
        <div class="cart-name">
          <b>${escapeHtml(item.name)}</b>
          <div class="cart-price">${money(item.price)} за шт.</div>
        </div>
        <div class="cart-qty">
          <button type="button" class="cart-qty-btn" data-act="minus" data-id="${item.product_id}">−</button>
          <input class="cart-qty-input" type="number" min="1" value="${item.qty}" data-id="${item.product_id}">
          <button type="button" class="cart-qty-btn" data-act="plus" data-id="${item.product_id}">+</button>
        </div>
        <div class="cart-sub">${money(sub)}</div>
        <button type="button" class="cart-remove" data-id="${item.product_id}">Удалить</button>
      `;
      list.appendChild(row);
    });

    totalEl.textContent = 'Итого: ' + money(total);

    // handlers
    list.querySelectorAll('.cart-remove').forEach(btn => {
      btn.addEventListener('click', () => removeItem(parseInt(btn.getAttribute('data-id'), 10)));
    });

    list.querySelectorAll('.cart-qty-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const id = parseInt(btn.getAttribute('data-id'), 10);
        const act = btn.getAttribute('data-act');
        const cart = loadCart();
        const found = cart.find(x => x.product_id === id);
        if (!found) return;
        const next = act === 'plus' ? found.qty + 1 : found.qty - 1;
        setQty(id, next);
      });
    });

    list.querySelectorAll('.cart-qty-input').forEach(inp => {
      inp.addEventListener('change', () => {
        const id = parseInt(inp.getAttribute('data-id'), 10);
        const v = parseInt(inp.value, 10);
        if (!Number.isFinite(v) || v <= 0) return;
        setQty(id, v);
      });
    });

    if (clearBtn) clearBtn.onclick = clearCart;
    if (orderBtn) orderBtn.onclick = placeOrder;
  }

  function initAddButtons(){
    document.querySelectorAll('.add-to-cart-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();

        const item = normalizeItem({
          productId: btn.getAttribute('data-product-id'),
          name: btn.getAttribute('data-name'),
          price: btn.getAttribute('data-price'),
          image: btn.getAttribute('data-image')
        });
        if (!item) return;
        addItem(item);
      });
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initAddButtons();
    renderCart();
  });
})();
