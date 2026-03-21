document.addEventListener('DOMContentLoaded', () => {
  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Navbar scroll state
  const navbar = document.querySelector('.navbar');
  const setNavScrolled = () => {
    if (!navbar) return;
    if (window.scrollY > 10) navbar.classList.add('scrolled');
    else navbar.classList.remove('scrolled');
  };
  setNavScrolled();
  window.addEventListener('scroll', setNavScrolled, { passive: true });

  // Reveal on scroll
  const reveals = Array.from(document.querySelectorAll('.reveal'));
  if (prefersReduced) {
    reveals.forEach(el => el.classList.add('show'));
  } else if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('show');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.14 });
    reveals.forEach(el => io.observe(el));
  } else {
    // Fallback
    reveals.forEach(el => el.classList.add('show'));
  }

  // Parallax (mouse + scroll) for elements with data-parallax
  if (!prefersReduced) {
    const parallaxEls = Array.from(document.querySelectorAll('[data-parallax]'));
    const state = { mx: 0, my: 0, sy: 0 };

    const applyParallax = () => {
      const cx = window.innerWidth / 2;
      const cy = window.innerHeight / 2;
      parallaxEls.forEach(el => {
        const factor = parseFloat(el.getAttribute('data-parallax')) || 0.05;
        const tx = (state.mx - cx) * factor;
        const ty = (state.my - cy) * factor + state.sy * factor * 0.2;
        el.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0)`;
      });
    };

    window.addEventListener('mousemove', (e) => {
      state.mx = e.clientX;
      state.my = e.clientY;
      window.requestAnimationFrame(applyParallax);
    }, { passive: true });

    window.addEventListener('scroll', () => {
      state.sy = window.scrollY;
      window.requestAnimationFrame(applyParallax);
    }, { passive: true });
  }
});








// Component templates
const sidebarHTML = `
<aside id="sidebar" class="sidebar glass-panel w-64 h-full fixed lg:relative z-40 transform -translate-x-full lg:translate-x-0 flex flex-col">
    <div class="p-6 flex items-center gap-3 border-b border-gray-200/20">
        <div class="w-10 h-10 rounded-full bg-gradient-to-br from-sage-600 to-sage-800 flex items-center justify-center text-white font-serif text-xl shadow-lg">V</div>
        <span class="font-serif text-2xl font-semibold text-sage-900 dark:text-white">Vitality</span>
    </div>
    <nav class="flex-1 overflow-y-auto py-6 px-4 space-y-2">
        <a href="dashboard.html" class="nav-item flex items-center gap-4 px-4 py-3 rounded-xl text-slate-600 dark:text-slate-300 hover:text-sage-600 dark:hover:text-sage-400">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z"/></svg>
            <span class="font-medium">Dashboard</span>
        </a>
        <a href="meal-planner.html" class="nav-item flex items-center gap-4 px-4 py-3 rounded-xl text-slate-700 dark:text-slate-200">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01"/></svg>
            <span>Diet Planner</span>
        </a>
        <a href="workouts.html" class="nav-item flex items-center gap-4 px-4 py-3 rounded-xl text-slate-600 dark:text-slate-300 hover:text-sage-600 dark:hover:text-sage-400">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
            <span>Workouts</span>
        </a>
        <a href="recipes.html" class="nav-item flex items-center gap-4 px-4 py-3 rounded-xl text-slate-600 dark:text-slate-300 hover:text-sage-600 dark:hover:text-sage-400">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg>
            <span>Recipes</span>
        </a>
        <a href="profile.html" class="nav-item flex items-center gap-4 px-4 py-3 rounded-xl text-slate-600 dark:text-slate-300 hover:text-sage-600 dark:hover:text-sage-400">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
            <span>Profile</span>
        </a>
    </nav>
    <div class="p-4 border-t border-gray-200/20">
        <div class="glass-panel rounded-2xl p-4 flex items-center gap-3 cursor-pointer hover:scale-105 transition-transform">
            <img src="https://i.pravatar.cc/150?img=12" alt="User" class="w-10 h-10 rounded-full border-2 border-white dark:border-slate-600">
            <div class="flex-1 min-w-0">
                <p class="text-sm font-semibold text-slate-800 dark:text-white truncate">Alex Johnson</p>
                <p class="text-xs text-slate-500 dark:text-slate-400 truncate">Free Plan</p>
            </div>
            <svg class="w-5 h-5 text-slate-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
        </div>
    </div>
</aside>
`;

const headerHTML = `
<header class="glass-panel sticky top-0 z-30 px-6 py-4 flex items-center justify-between">
    <div class="flex items-center gap-4">
        <button id="menuBtn" class="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors">
            <svg class="w-6 h-6 text-slate-700 dark:text-slate-200" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg>
        </button>
        <div>
            <h1 class="text-2xl font-serif font-semibold text-slate-800 dark:text-white" id="pageTitle"></h1>
            <p class="text-sm text-slate-500 dark:text-slate-400" id="currentDate"></p>
        </div>
    </div>
    <div class="flex items-center gap-6">
        <div class="theme-toggle" onclick="toggleTheme()" role="button" tabindex="0" aria-label="Toggle dark mode">
            <div class="theme-toggle-thumb">
                <svg class="w-4 h-4 text-yellow-500 dark:hidden" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z" clip-rule="evenodd"/></svg>
                <svg class="w-4 h-4 text-indigo-500 hidden dark:block" fill="currentColor" viewBox="0 0 20 20"><path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/></svg>
            </div>
        </div>
        <div class="relative">
            <button class="p-2 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors relative">
                <svg class="w-6 h-6 text-slate-600 dark:text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"/></svg>
                <span class="absolute top-1 right-1 w-2 h-2 bg-coral-500 rounded-full animate-pulse"></span>
            </button>
        </div>
    </div>
</header>
`;

// Initialize components
document.addEventListener('DOMContentLoaded', function() {
    // Insert sidebar
    const sidebarContainer = document.getElementById('sidebar-container');
    if (sidebarContainer) {
        sidebarContainer.innerHTML = sidebarHTML;
    }

    // Insert header
    const headerContainer = document.getElementById('header-container');
    if (headerContainer) {
        headerContainer.innerHTML = headerHTML;
    }

    // Set active nav item based on current page
    const currentPage = window.location.pathname;
    document.querySelectorAll('.nav-item').forEach(item => {
    if (item.getAttribute('href') === currentPage) {
        item.classList.add('active');
        }
    });


    // Update page title based on current page
    const pageTitles = {
    '/user_dashboard': 'Dashboard',
    '/meal_planner': 'Diet Planner',
    '/diet_planner': 'Diet Planner',
    '/workout': 'Workout',
    '/recipes': 'Recipes',
    '/profile': 'Profile'
    };

    const pageTitleElement = document.getElementById('pageTitle');
    if (pageTitleElement) {
        pageTitleElement.textContent = pageTitles[currentPage] || 'Dashboard';
    }

    // Initialize menu button after header is inserted
    const menuBtn = document.getElementById('menuBtn');
    const sidebar = document.getElementById('sidebar');
    if (menuBtn && sidebar) {
        menuBtn.addEventListener('click', () => {
            sidebar.classList.toggle('-translate-x-full');
        });
    }
});