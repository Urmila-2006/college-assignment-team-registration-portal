import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  BookOpenCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  FileCheck2,
  GraduationCap,
  LogOut,
  Menu,
  Users,
  UsersRound,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import BrandLogos from './BrandLogos'
import Footer from './Footer'

export default function StudentLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const navItems = user?.has_submitted_team
    ? [
        { to: '/status', label: 'Team Status', icon: CheckCircle2 },
        { to: '/faculty-guide', label: 'Faculty Guide', icon: GraduationCap },
        { to: '/terms', label: 'Terms & Conditions', icon: FileCheck2 },
      ]
    : [
        { to: '/rules', label: 'Rules & Regulations', icon: BookOpenCheck },
        { to: '/register/team-size', label: 'Team Size', icon: UsersRound },
        { to: '/register/members', label: 'Team Members', icon: Users },
        { to: '/register/review', label: 'Review Team', icon: ClipboardCheck },
        { to: '/register/terms', label: 'Terms & Submit', icon: FileCheck2 },
      ]

  return (
    <div className="min-h-screen flex bg-[#F5F7FC]">
      {/* Desktop / Tablet Collapsible Left Sidebar */}
      <aside
        className={`hidden md:flex md:flex-col md:sticky md:top-0 md:h-screen shrink-0 bg-[#010D47] text-white border-r border-[#00FFFF]/20 transition-all duration-200 z-30 ${
          collapsed ? 'w-[78px]' : 'w-[260px]'
        }`}
      >
        {/* Header with Logos */}
        <div className="px-3.5 py-4 border-b border-white/10">
          <div className="flex items-center justify-between gap-2">
            {!collapsed && <BrandLogos size="sm" />}
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/15 bg-white/5 text-[#00FFFF] hover:bg-white/15 transition"
            >
              {collapsed ? (
                <ChevronRight className="h-4 w-4" />
              ) : (
                <ChevronLeft className="h-4 w-4" />
              )}
            </button>
          </div>
          {!collapsed && (
            <div className="mt-3">
              <div className="text-sm font-bold text-white leading-tight">
                Assignment Team Registration
              </div>
              <div className="text-[11px] font-medium text-[#00FFFF] mt-0.5">
                Student Portal
              </div>
            </div>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5" aria-label="Student Navigation">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-all duration-150 ${
                    isActive
                      ? 'bg-[#00FFFF]/15 text-[#00FFFF] border border-[#00FFFF]/40'
                      : 'text-slate-200 hover:bg-white/10 hover:text-white border border-transparent'
                  } ${collapsed ? 'justify-center' : ''}`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`h-5 w-5 shrink-0 ${
                        isActive ? 'text-[#00FFFF]' : 'text-slate-300 group-hover:text-[#00FFFF]'
                      }`}
                    />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </>
                )}
              </NavLink>
            )
          })}
        </nav>

        {/* Bottom Student Profile & Logout */}
        <div className="border-t border-white/10 p-3 bg-[#010935]">
          {!collapsed && (
            <div className="mb-2.5 flex items-center gap-2.5 rounded-xl bg-white/5 px-3 py-2 border border-white/10">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#FF6600] text-white">
                <GraduationCap className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-white">
                  {user?.name || 'Student'}
                </p>
                <p className="truncate font-mono text-[11px] font-semibold text-[#00FFFF]">
                  {user?.identifier}
                </p>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            title="Logout"
            className={`w-full flex items-center gap-2 rounded-xl bg-[#FF6600] hover:bg-[#e55b00] px-3 py-2 text-xs font-bold text-white transition cursor-pointer ${
              collapsed ? 'justify-center' : 'justify-center'
            }`}
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Logout</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Overlay Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-[#010D47]/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-[#010D47] text-white shadow-2xl">
            <div className="flex items-center justify-between px-4 py-4 border-b border-white/10">
              <BrandLogos size="sm" />
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation menu"
                className="rounded-lg p-1.5 text-slate-200 hover:bg-white/10 hover:text-[#00FFFF]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5">
              {navItems.map((item) => {
                const Icon = item.icon
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                        isActive
                          ? 'bg-[#00FFFF]/15 text-[#00FFFF] border border-[#00FFFF]/40'
                          : 'text-slate-200 hover:bg-white/10 hover:text-white'
                      }`
                    }
                  >
                    <Icon className="h-5 w-5 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                )
              })}
            </nav>
            <div className="border-t border-white/10 p-4 bg-[#010935] space-y-3">
              <div>
                <p className="text-xs font-bold text-white truncate">{user?.name}</p>
                <p className="text-[11px] font-mono text-[#00FFFF]">{user?.identifier}</p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="w-full btn-primary py-2 text-xs"
              >
                <LogOut className="h-4 w-4" />
                Logout
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content Column */}
      <div className="flex-1 min-w-0 flex flex-col min-h-screen">
        {/* Top Mobile Header + Desktop Context Bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 shadow-xs md:hidden">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open student navigation"
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]"
            >
              <Menu className="h-5 w-5" />
            </button>
            <BrandLogos size="sm" />
          </div>
          <span className="truncate font-mono text-xs font-bold text-[#010D47]">
            {user?.identifier}
          </span>
        </header>

        <main className="flex-1 min-w-0">
          <Outlet />
        </main>

        <Footer />
      </div>
    </div>
  )
}
