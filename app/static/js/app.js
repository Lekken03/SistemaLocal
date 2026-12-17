/**
 * Catálogo Web - Lógica de Carrito, Filtros y Pedidos por WhatsApp (Multimoneda COP • USD • VES)
 */

// Estado del Carrito persistido en localStorage
const CART_STORAGE_KEY = 'catalogoweb_cart_v2';
let cart = JSON.parse(localStorage.getItem(CART_STORAGE_KEY)) || [];

// Tasas activas desde el objeto global inyectado por Flask
function getRates() {
  return window.EXCHANGE_RATES || { usd_rate: 3800.0, ves_rate: 105.55, bcv_rate: 36.50 };
}

// Convertir COP a USD y VES
function convertCOP(amountCop) {
  const rates = getRates();
  const cop = parseFloat(amountCop) || 0;
  const usd = rates.usd_rate > 0 ? (cop / rates.usd_rate) : 0;
  const ves = rates.ves_rate > 0 ? (cop / rates.ves_rate) : 0;

  return {
    cop: cop,
    usd: usd,
    ves: ves,
    copFmt: new Intl.NumberFormat('es-CO').format(cop) + ' COP',
    usdFmt: '$' + usd.toFixed(2) + ' USD',
    vesFmt: new Intl.NumberFormat('es-VE', { maximumFractionDigits: 0 }).format(ves) + ' VES'
  };
}

// Guardar carrito
function saveCart() {
  localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
  updateCartUI();
}

// Actualizar contadores y badges del carrito
function updateCartUI() {
  const totalItems = cart.reduce((sum, item) => sum + item.quantity, 0);
  const totalCop = cart.reduce((sum, item) => sum + (item.price * item.quantity), 0);
  const conv = convertCOP(totalCop);

  // Actualizar badges
  const badges = document.querySelectorAll('.cart-count-badge');
  badges.forEach(b => {
    b.textContent = totalItems;
    if (totalItems > 0) {
      b.classList.remove('hidden');
    } else {
      b.classList.add('hidden');
    }
  });

  // Elementos del Drawer
  const cartList = document.getElementById('cart-items-container');
  const cartEmpty = document.getElementById('cart-empty-state');
  const cartFooter = document.getElementById('cart-footer');
  const cartTotalDisplay = document.getElementById('cart-total-display');
  const cartTotalUsdDisplay = document.getElementById('cart-total-usd-display');
  const cartTotalVesDisplay = document.getElementById('cart-total-ves-display');

  if (!cartList) return;

  if (cart.length === 0) {
    if (cartEmpty) cartEmpty.classList.remove('hidden');
    if (cartList) cartList.classList.add('hidden');
    if (cartFooter) cartFooter.classList.add('hidden');
  } else {
    if (cartEmpty) cartEmpty.classList.add('hidden');
    if (cartList) {
      cartList.classList.remove('hidden');
      cartList.innerHTML = cart.map(item => {
        const itemConv = convertCOP(item.price * item.quantity);
        return `
          <div class="flex items-center justify-between p-3 bg-white rounded-xl border border-slate-100 shadow-sm transition hover:shadow-md">
            <img src="${item.image_url || '/static/icons/icon-192.png'}" alt="${item.name}" class="w-14 h-14 object-cover rounded-lg">
            <div class="flex-1 ml-3">
              <h4 class="text-xs sm:text-sm font-semibold text-slate-800 line-clamp-1">${item.name}</h4>
              <p class="text-xs font-bold text-indigo-700">${itemConv.copFmt}</p>
              <div class="flex items-center space-x-1.5 text-[10px] text-slate-500 font-semibold mt-0.5">
                <span class="text-emerald-700">${itemConv.usdFmt}</span>
                <span>•</span>
                <span class="text-blue-700">${itemConv.vesFmt}</span>
              </div>
              <div class="flex items-center space-x-2 mt-1.5">
                <button onclick="changeQuantity(${item.id}, -1)" class="w-6 h-6 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center justify-center font-bold text-xs">-</button>
                <span class="text-xs font-semibold px-2">${item.quantity}</span>
                <button onclick="changeQuantity(${item.id}, 1)" class="w-6 h-6 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center justify-center font-bold text-xs">+</button>
              </div>
            </div>
            <button onclick="removeFromCart(${item.id})" class="text-slate-400 hover:text-red-500 p-2 transition" title="Eliminar">
              <i class="fas fa-trash-alt text-xs sm:text-sm"></i>
            </button>
          </div>
        `;
      }).join('');
    }

    if (cartFooter) cartFooter.classList.remove('hidden');
    if (cartTotalDisplay) cartTotalDisplay.textContent = conv.copFmt;
    if (cartTotalUsdDisplay) cartTotalUsdDisplay.textContent = `Equivalente: ${conv.usdFmt}`;
    if (cartTotalVesDisplay) cartTotalVesDisplay.textContent = `En Bolívares: ${conv.vesFmt}`;
  }
}

// Agregar producto al carrito
function addToCart(product) {
  const existing = cart.find(item => item.id === product.id);
  if (existing) {
    existing.quantity += 1;
  } else {
    cart.push({
      id: product.id,
      name: product.name,
      price: parseFloat(product.price),
      image_url: product.image_url,
      quantity: 1
    });
  }
  saveCart();
  showQuickToast(`🛒 ¡${product.name} agregado al carrito!`);
}

// Cambiar cantidad
function changeQuantity(id, delta) {
  const item = cart.find(i => i.id === id);
  if (item) {
    item.quantity += delta;
    if (item.quantity <= 0) {
      removeFromCart(id);
      return;
    }
    saveCart();
  }
}

// Eliminar producto del carrito
function removeFromCart(id) {
  cart = cart.filter(item => item.id !== id);
  saveCart();
}

// Vaciar carrito
function clearCart() {
  if (confirm('¿Deseas vaciar todo el carrito?')) {
    cart = [];
    saveCart();
  }
}

// Abrir y cerrar Drawer del Carrito
function toggleCartDrawer() {
  const drawer = document.getElementById('cart-drawer');
  const overlay = document.getElementById('cart-overlay');
  if (drawer && overlay) {
    drawer.classList.toggle('translate-x-full');
    overlay.classList.toggle('hidden');
  }
}

// Modal de Detalle de Producto Multimoneda
function openProductModal(product) {
  const modal = document.getElementById('product-detail-modal');
  if (!modal) return;

  const conv = convertCOP(product.price);

  document.getElementById('modal-img').src = product.image_url || '/static/icons/icon-192.png';
  document.getElementById('modal-title').textContent = product.name;
  document.getElementById('modal-category').textContent = product.category;
  document.getElementById('modal-description').textContent = product.description || 'Sin descripción detallada.';
  document.getElementById('modal-price').textContent = conv.copFmt;
  document.getElementById('modal-usd-price').textContent = `Dólares: ${conv.usdFmt}`;
  document.getElementById('modal-ves-price').textContent = `Bolívares: ${conv.vesFmt}`;

  const originalPriceEl = document.getElementById('modal-original-price');
  if (product.original_price && parseFloat(product.original_price) > parseFloat(product.price)) {
    const origConv = convertCOP(product.original_price);
    originalPriceEl.textContent = origConv.copFmt;
    originalPriceEl.classList.remove('hidden');
  } else {
    originalPriceEl.classList.add('hidden');
  }

  const badgeEl = document.getElementById('modal-badge');
  if (product.badge) {
    badgeEl.textContent = product.badge;
    badgeEl.classList.remove('hidden');
  } else {
    badgeEl.classList.add('hidden');
  }

  // Configurar botón de agregar al carrito dentro del modal
  const addBtn = document.getElementById('modal-add-btn');
  addBtn.onclick = () => {
    addToCart(product);
    closeProductModal();
  };

  // Botón para consultar por WhatsApp con desglose multimoneda
  const waBtn = document.getElementById('modal-wa-btn');
  waBtn.onclick = () => {
    const waNumber = window.STORE_CONFIG?.whatsapp || '';
    const storeName = window.STORE_CONFIG?.store_name || '';
    const text = `Hola *${storeName}*, me interesa consultar sobre este producto:\n\n` +
                 `📦 *${product.name}*\n` +
                 `💰 Precios: ${conv.copFmt} | ${conv.usdFmt} | ${conv.vesFmt}\n\n` +
                 `¿Tienen disponibilidad y cómo es el proceso de entrega?`;
    window.open(`https://wa.me/${waNumber}?text=${encodeURIComponent(text)}`, '_blank');
  };

  modal.classList.remove('hidden');
}

function closeProductModal() {
  const modal = document.getElementById('product-detail-modal');
  if (modal) modal.classList.add('hidden');
}

// Enviar pedido completo por WhatsApp con datos de cliente, productos y total en moneda base
function checkoutWhatsApp() {
  if (cart.length === 0) return;

  const clientName = document.getElementById('client-name')?.value.trim();
  const clientDoc = document.getElementById('client-doc')?.value.trim();

  if (!clientName) {
    alert('Por favor, ingresa tu nombre para el pedido.');
    document.getElementById('client-name')?.focus();
    return;
  }

  const storeName = window.STORE_CONFIG?.store_name || 'NovaStore';
  const waNumber = window.STORE_CONFIG?.whatsapp || '';

  const totalCop = cart.reduce((sum, item) => sum + (item.price * item.quantity), 0);
  const totalCopFmt = new Intl.NumberFormat('es-CO').format(totalCop) + ' COP';

  let message = `🛒 *NUEVO PEDIDO DESDE EL CATÁLOGO*\n`;
  message += `Hola *${storeName}*, quiero realizar el siguiente pedido:\n\n`;

  message += `👤 *Datos del Cliente:*\n`;
  message += `• *Nombre:* ${clientName}\n`;
  if (clientDoc) {
    message += `• *Cédula / Documento:* ${clientDoc}\n`;
  }

  message += `\n━━━━━━━━━━━━━━━━━━━━━\n`;
  message += `📦 *Detalle del Pedido:*\n`;

  cart.forEach(item => {
    const itemSubtotal = item.price * item.quantity;
    const subtotalFmt = new Intl.NumberFormat('es-CO').format(itemSubtotal) + ' COP';
    message += `▪️ *${item.quantity}x* ${item.name} - ${subtotalFmt}\n`;
  });

  message += `━━━━━━━━━━━━━━━━━━━━━\n`;
  message += `💰 *TOTAL A PAGAR:*\n`;
  message += `🇨🇴 *${totalCopFmt}*\n\n`;
  message += `Quedo a la espera de su confirmación para proceder con el pago. ¡Muchas gracias!`;

  const url = `https://wa.me/${waNumber}?text=${encodeURIComponent(message)}`;
  window.open(url, '_blank');
}

// Búsqueda en tiempo real y filtrado de categorías en catálogo
function initCatalogFilters() {
  const searchInput = document.getElementById('catalog-search-input');
  const productCards = document.querySelectorAll('.product-card');

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      const query = e.target.value.toLowerCase().trim();
      let visibleCount = 0;

      productCards.forEach(card => {
        const name = card.getAttribute('data-name')?.toLowerCase() || '';
        const desc = card.getAttribute('data-desc')?.toLowerCase() || '';
        const cat = card.getAttribute('data-category')?.toLowerCase() || '';

        const matches = name.includes(query) || desc.includes(query) || cat.includes(query);
        if (matches) {
          card.classList.remove('hidden');
          visibleCount++;
        } else {
          card.classList.add('hidden');
        }
      });

      const noResults = document.getElementById('no-search-results');
      if (noResults) {
        if (visibleCount === 0) {
          noResults.classList.remove('hidden');
        } else {
          noResults.classList.add('hidden');
        }
      }
    });
  }
}

// Notificación Toast rápida
function showQuickToast(msg) {
  const toast = document.createElement('div');
  toast.className = 'fixed bottom-6 right-6 bg-slate-900/95 text-white px-4 py-3 rounded-xl shadow-xl z-50 text-xs sm:text-sm font-semibold flex items-center space-x-2 border border-slate-700 animate-fade-in';
  toast.innerHTML = `<span>${msg}</span>`;
  document.body.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 2800);
}

// Inicializar al cargar
document.addEventListener('DOMContentLoaded', () => {
  updateCartUI();
  initCatalogFilters();
});
