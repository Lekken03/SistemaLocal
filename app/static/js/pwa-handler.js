/**
 * Gestor de PWA e Instalación en Chrome, Android, Edge e iOS
 * Utiliza tanto el evento nativo beforeinstallprompt de Chrome
 * como la librería web component @khmyznikov/pwa-install
 */

let deferredInstallPrompt = null;

// 1. Registro del Service Worker
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' })
      .then((reg) => {
        console.log('[PWA] Service Worker registrado exitosamente en ámbito:', reg.scope);
      })
      .catch((err) => {
        console.warn('[PWA] Error al registrar Service Worker:', err);
      });
  });
}

// 2. Detección de si ya está instalada o ejecutándose como App
function isAppInstalled() {
  const isStandalone = window.matchMedia('(display-mode: standalone)').matches;
  const isIOSStandalone = window.navigator.standalone === true;
  return isStandalone || isIOSStandalone;
}

// 3. Inicialización cuando el DOM está listo
document.addEventListener('DOMContentLoaded', () => {
  const installBanner = document.getElementById('pwa-install-banner');
  const installNavBtn = document.getElementById('btn-install-nav');
  const installBannerBtn = document.getElementById('btn-install-banner');
  const closeBannerBtn = document.getElementById('btn-close-banner');
  const pwaComponent = document.getElementById('pwa-install-component');

  // Si ya está instalada, ocultamos cualquier botón de instalación
  if (isAppInstalled()) {
    console.log('[PWA] La aplicación ya está instalada y corriendo en modo Standalone');
    if (installBanner) installBanner.style.display = 'none';
    if (installNavBtn) installNavBtn.style.display = 'none';
    return;
  }

  // 4. Captura del evento beforeinstallprompt de Google Chrome y navegadores Chromium
  window.addEventListener('beforeinstallprompt', (e) => {
    console.log('[PWA] Evento beforeinstallprompt disparado por Chrome');
    // Prevenir el infobar automático por defecto de Chrome para mostrar nuestra UI personalizada
    e.preventDefault();
    deferredInstallPrompt = e;

    // Mostrar el botón en la barra de navegación y el banner flotante
    if (installNavBtn) installNavBtn.classList.remove('hidden');
    if (installBanner && !sessionStorage.getItem('pwa_banner_dismissed')) {
      installBanner.classList.remove('hidden');
      installBanner.classList.add('flex');
    }
  });

  // 5. Manejador de clic para activar la instalación nativa o la librería
  async function triggerInstall() {
    // Si tenemos el prompt de Chrome disponible
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      const { outcome } = await deferredInstallPrompt.userChoice;
      console.log(`[PWA] Elección del usuario: ${outcome}`);
      if (outcome === 'accepted') {
        if (installBanner) installBanner.classList.add('hidden');
        if (installNavBtn) installNavBtn.classList.add('hidden');
      }
      deferredInstallPrompt = null;
    } else if (pwaComponent && typeof pwaComponent.showDialog === 'function') {
      // Si estamos en un navegador donde beforeinstallprompt no está o en iOS,
      // usamos el diálogo de la librería @khmyznikov/pwa-install
      pwaComponent.showDialog(true);
    } else {
      // Guía rápida de respaldo si no hay prompt automático
      alert('Para instalar esta app:\n1. Toca los 3 puntos (⋮) o el botón compartir del navegador.\n2. Selecciona "Instalar aplicación" o "Agregar a pantalla de inicio".');
    }
  }

  // Asignar eventos de clic a los botones
  if (installNavBtn) {
    installNavBtn.addEventListener('click', triggerInstall);
  }

  if (installBannerBtn) {
    installBannerBtn.addEventListener('click', triggerInstall);
  }

  if (closeBannerBtn && installBanner) {
    closeBannerBtn.addEventListener('click', () => {
      installBanner.classList.add('hidden');
      installBanner.classList.remove('flex');
      sessionStorage.setItem('pwa_banner_dismissed', 'true');
    });
  }

  // 6. Detección del evento appinstalled (cuando el usuario completa la instalación)
  window.addEventListener('appinstalled', (evt) => {
    console.log('[PWA] ¡Aplicación instalada con éxito por el usuario!');
    if (installBanner) installBanner.classList.add('hidden');
    if (installNavBtn) installNavBtn.classList.add('hidden');
    
    // Toast de felicitaciones
    showToast('🎉 ¡Genial! Catálogo instalado como aplicación en tu dispositivo.');
  });
});

// Función auxiliar para mostrar notificaciones estilo Toast
function showToast(message) {
  const toast = document.createElement('div');
  toast.className = 'fixed bottom-20 left-1/2 -translate-x-1/2 bg-slate-900 text-white px-5 py-3 rounded-full shadow-2xl z-50 text-sm font-medium flex items-center space-x-2 border border-slate-700 animate-bounce';
  toast.innerHTML = `<span>${message}</span>`;
  document.body.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 4000);
}
