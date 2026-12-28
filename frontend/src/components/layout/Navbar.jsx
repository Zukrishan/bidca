/**
 * Navbar - site header (default export; no props). Reads auth from useAuth().
 * Desktop: logo, search (navigates to /auctions?q=), Browse / How it works / Sell,
 * signed in: notifications bell (unread dot/count from GET /notifications?limit=1), watchlist, avatar menu
 * (Dashboard, Seller, Settings, Admin for role admin, Sign out); signed out: Sign in / Create account.
 * Both layouts carry the night/light theme button.
 * Phones (< md): logo + bell + menu button opening a sheet with search and all links.
 */
import React, { useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import axios from "axios";
import { Bell, Heart, Menu, Search, LayoutDashboard, Store, Settings, ShieldCheck, LogOut } from "lucide-react";
import { useAuth, API } from "../../App";
import Logo from "../bidca/Logo";
import Avatar from "../bidca/Avatar";
import ThemeToggle from "../bidca/ThemeToggle";
import { Sheet, SheetContent, SheetTitle, SheetClose } from "../ui/sheet";

const linkCls = ({ isActive }) =>
  `text-[16px] font-medium text-ink decoration-2 underline-offset-[6px] hover:text-ink hover:underline ${isActive ? "underline" : ""}`;

function SearchBox({ value, onChange, onSubmit, className = "", height = "h-11" }) {
  return (
    <form onSubmit={onSubmit} role="search" className={`flex items-center gap-2.5 rounded-md border border-line-strong bg-card focus-within:border-ink px-4 ${height} ${className}`}>
      <Search size={18} strokeWidth={2} className="flex-none text-ink-3" aria-hidden="true" />
      <input
        type="search"
        aria-label="Search listings"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Search guitars, cameras, watches…"
        className="min-w-0 flex-1 border-0 bg-transparent text-[16px] outline-none placeholder:text-ink-3"
        data-testid="navbar-search"
      />
    </form>
  );
}

export default function Navbar() {
  const { user, logout, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [q, setQ] = useState("");
  const [unread, setUnread] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!isAuthenticated) { setUnread(0); return undefined; }
    let alive = true;
    axios.get(`${API}/notifications?limit=1`)
      .then(({ data }) => { if (alive) setUnread(data.unread_count || 0); })
      .catch(() => {});
    return () => { alive = false; };
  }, [isAuthenticated, location.pathname]);

  useEffect(() => {
    setMenuOpen(false);
    setSheetOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!menuOpen) return undefined;
    const onDoc = (e) => { if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false); };
    const onKey = (e) => { if (e.key === "Escape") setMenuOpen(false); };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDoc); document.removeEventListener("keydown", onKey); };
  }, [menuOpen]);

  const submit = (e) => {
    e.preventDefault();
    const term = q.trim();
    setSheetOpen(false);
    navigate(term ? `/auctions?q=${encodeURIComponent(term)}` : "/auctions");
  };

  const handleLogout = async () => {
    setMenuOpen(false);
    setSheetOpen(false);
    try { await logout(); } finally { navigate("/"); }
  };

  const bell = (
    <Link to="/notifications" aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"} className="relative flex text-ink hover:text-red-text" data-testid="nav-notifications">
      <Bell size={22} strokeWidth={1.75} />
      {unread > 0 && (
        <span className="absolute -right-2 -top-2 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-red px-1 font-mono text-[10px] font-semibold leading-none text-white">
          {unread > 99 ? "99+" : unread}
        </span>
      )}
    </Link>
  );

  const menuItems = [
    { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/seller", label: "Seller", icon: Store },
    { to: "/settings", label: "Settings", icon: Settings },
    ...(user?.role === "admin" ? [{ to: "/admin", label: "Admin", icon: ShieldCheck }] : []),
  ];

  return (
    <header className="sticky top-0 z-50 bg-bar" data-testid="navbar">
      <div className="border-b border-line">
        {/* Desktop */}
        <div className="hidden wrap items-center gap-8 py-4 md:flex">
          <Logo height={40} />
          {/* The home page has its own big search in the hero; one search on screen is enough. */}
          {location.pathname === "/" ? <div className="flex-1" /> : <SearchBox value={q} onChange={setQ} onSubmit={submit} className="min-w-0 flex-1" />}
          <nav aria-label="Main" className="flex items-center gap-4 lg:gap-6">
            <NavLink to="/auctions" className={linkCls}>Browse</NavLink>
            <NavLink to="/how-it-works" className={linkCls}>How it works</NavLink>
            {isAuthenticated ? (
              <>
                {bell}
                <Link to="/watchlist" aria-label="Watchlist" className="flex text-ink hover:text-red-text" data-testid="nav-watchlist">
                  <Heart size={22} strokeWidth={1.75} />
                </Link>
                <Link to="/create-listing" className="rounded-md bg-ink px-5 py-[11px] text-[16px] font-semibold text-on-ink hover:bg-ink-2 hover:text-on-ink">Sell an item</Link>
                <div className="relative" ref={menuRef}>
                  <button
                    type="button"
                    onClick={() => setMenuOpen((o) => !o)}
                    aria-haspopup="menu"
                    aria-expanded={menuOpen}
                    aria-label="Account menu"
                    className="flex rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
                    data-testid="user-menu-button"
                  >
                    <Avatar user={user} size={36} />
                  </button>
                  {menuOpen && (
                    <div role="menu" className="absolute right-0 top-12 w-60 rounded-xl border border-line bg-card p-1.5 shadow-lg" data-testid="user-menu">
                      <div className="flex items-center gap-3 border-b border-line px-3 pb-2.5 pt-2">
                        <Avatar user={user} size={36} />
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold" data-testid="user-menu-name">{user?.display_name || user?.full_name}</div>
                          <div className="truncate text-xs text-ink-3">{user?.email}</div>
                        </div>
                      </div>
                      <div className="py-1.5">
                        {menuItems.map(({ to, label, icon: Icon }) => (
                          <Link key={to} to={to} role="menuitem" className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-ink hover:bg-wash hover:text-ink">
                            <Icon size={16} strokeWidth={1.75} className="text-ink-2" />{label}
                          </Link>
                        ))}
                      </div>
                      <div className="border-t border-line pt-1.5">
                        <button type="button" role="menuitem" onClick={handleLogout} className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-ink hover:bg-wash" data-testid="logout-button">
                          <LogOut size={16} strokeWidth={1.75} className="text-ink-2" />Sign out
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </>
            ) : (
              <>
                <NavLink to="/create-listing" className={linkCls} data-testid="nav-sell">Sell an item</NavLink>
                <Link to="/login" className="text-[16px] font-medium text-ink decoration-2 underline-offset-[6px] hover:text-ink hover:underline" data-testid="nav-login">Sign in</Link>
                <Link to="/register" className="rounded-md bg-red px-5 py-[11px] text-[16px] font-semibold text-white hover:bg-red-deep hover:text-white" data-testid="nav-register">Create account</Link>
              </>
            )}
            <ThemeToggle className="-ml-2" />
          </nav>
        </div>

        {/* Phone */}
        <div className="flex items-center justify-between px-5 py-4 md:hidden">
          <Logo height={30} />
          <div className="flex items-center gap-2">
            {isAuthenticated && bell}
            <ThemeToggle />
            <button type="button" onClick={() => setSheetOpen(true)} aria-label="Open menu" className="flex h-11 w-9 items-center justify-end text-ink" data-testid="mobile-menu-button">
              <Menu size={24} strokeWidth={1.75} />
            </button>
          </div>
        </div>
      </div>

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent side="right" className="w-[85vw] max-w-sm overflow-y-auto bg-card p-0">
          <SheetTitle className="sr-only">Menu</SheetTitle>
          <div className="px-5 pb-6 pt-5">
            <Logo height={30} />
            <SearchBox value={q} onChange={setQ} onSubmit={submit} height="h-[46px]" className="mt-5" />
            <nav aria-label="Menu" className="mt-4 flex flex-col text-base font-medium">
              {[["/auctions", "Browse"], ["/how-it-works", "How it works"], ["/create-listing", "Sell an item"]].map(([to, label]) => (
                <SheetClose asChild key={to}><Link to={to} className="border-b border-line py-3.5 text-ink">{label}</Link></SheetClose>
              ))}
              {isAuthenticated && (
                <>
                  <SheetClose asChild><Link to="/watchlist" className="border-b border-line py-3.5 text-ink">Watchlist</Link></SheetClose>
                  <SheetClose asChild><Link to="/notifications" className="flex items-center justify-between border-b border-line py-3.5 text-ink">Notifications{unread > 0 && <span className="font-mono text-xs text-red-text">{unread}</span>}</Link></SheetClose>
                  {menuItems.map(({ to, label }) => (
                    <SheetClose asChild key={to}><Link to={to} className="border-b border-line py-3.5 text-ink">{label}</Link></SheetClose>
                  ))}
                </>
              )}
            </nav>
            <div className="mt-6">
              {isAuthenticated ? (
                <button type="button" onClick={handleLogout} className="h-12 w-full rounded-md border border-line-strong text-base font-semibold">Sign out</button>
              ) : (
                <div className="flex flex-col gap-3">
                  <SheetClose asChild><Link to="/register" className="flex h-12 items-center justify-center rounded-md bg-red text-base font-semibold text-white hover:text-white">Create account</Link></SheetClose>
                  <SheetClose asChild><Link to="/login" className="flex h-12 items-center justify-center rounded-md border border-line-strong text-base font-semibold">Sign in</Link></SheetClose>
                </div>
              )}
            </div>
          </div>
        </SheetContent>
      </Sheet>
    </header>
  );
}
