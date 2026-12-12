import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  LogOut,
  Moon,
  Network,
  Search,
  ShieldCheck,
  Sun,
} from 'lucide-react';
import { SIDEBAR_SECTIONS } from '@/components/layout/navigation';
import { useAuthStore } from '@/stores/authStore';
import { cn } from '@/utils/cn';

export function AppShell() {
  const { user, theme, toggleTheme, logout, sidebarCollapsed, toggleSidebar } = useAuthStore();
  const [navSearch, setNavSearch] = useState('');
  const navigate = useNavigate();

  const org = user?.organization;
  const isLab = org?.environment_mode === 'lab' || org?.is_demo;

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex h-screen w-full overflow-hidden bg-background text-foreground">
      <aside
        className={cn(
          'flex flex-col border-r bg-card/80 backdrop-blur transition-all duration-200',
          sidebarCollapsed ? 'w-16' : 'w-64'
        )}
      >
        <div className="flex h-14 items-center justify-between border-b px-3">
          <Link to="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Network className="h-4 w-4" />
            </div>
            {!sidebarCollapsed && (
              <div className="truncate">
                <span className="text-sm font-bold tracking-tight">NetInfraX</span>
                <p className="text-[10px] text-muted-foreground">Enterprise NetOps</p>
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={toggleSidebar}
            className="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
            title={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'}
          >
            {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        {!sidebarCollapsed && (
          <div className="p-2.5">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
              <input
                value={navSearch}
                onChange={(e) => setNavSearch(e.target.value)}
                placeholder="Filter modules..."
                className="h-8 w-full rounded-md border bg-background pl-8 pr-2 text-xs placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-ring"
              />
            </div>
          </div>
        )}

        <nav className="flex-1 space-y-4 overflow-y-auto px-2 py-2">
          {SIDEBAR_SECTIONS.map((section) => {
            const visibleItems = section.items.filter((item) => {
              if (item.role && user?.role?.name !== item.role) return false;
              if (!navSearch.trim()) return true;
              return item.label.toLowerCase().includes(navSearch.toLowerCase());
            });
            if (visibleItems.length === 0) return null;

            return (
              <div key={section.title}>
                {!sidebarCollapsed && (
                  <p className="mb-1 px-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                    {section.title}
                  </p>
                )}
                <div className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        title={item.label}
                        className={({ isActive }) =>
                          cn(
                            'flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors',
                            isActive
                              ? 'bg-primary/15 text-primary'
                              : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                          )
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                        {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b bg-card/60 px-4 backdrop-blur">
          <div className="flex items-center gap-3 min-w-0">
            <div className="truncate">
              <span className="text-sm font-semibold">{org?.name || 'Platform Workspace'}</span>
            </div>
            {isLab ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-400">
                <FlaskConical className="h-3.5 w-3.5" />
                ISOLATED LAB / DEMO MODE
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-400">
                <ShieldCheck className="h-3.5 w-3.5" />
                PRODUCTION WORKSPACE
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex h-8 w-8 items-center justify-center rounded-md border bg-background text-muted-foreground hover:text-foreground"
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              to="/profile"
              className="hidden items-center gap-2 rounded-md border bg-background px-2.5 py-1 text-xs hover:bg-accent sm:flex"
            >
              <span className="font-medium">{user?.full_name}</span>
              <span className="rounded bg-primary/15 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                {user?.role?.display_name || user?.role?.name}
              </span>
            </Link>

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border px-2.5 text-xs text-muted-foreground hover:bg-destructive/15 hover:text-red-400"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-5">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
