import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  ChevronLeft,
  ChevronRight,
  FileSpreadsheet,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Server,
  ShieldCheck,
  Upload,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import BrandLogos from './BrandLogos'
import Footer from './Footer'

const ADMIN_NAV_ITEMS = [
  {
    to: '/admin/dashboard',
    label: 'Dashboard',
    icon: LayoutDashboard,
    end: true,
  },
  {
    to: '/admin/students',
    label: 'Students',
    icon: Users,
    end: true,
  },
  {
    to: '/admin/upload',
    label: 'Student Data Management',
    icon: Upload,
    end: true,
  },
  {
    to: '/admin/teams',
    label: 'Teams',
    icon: ShieldCheck,
    end: false,
  },
  {
    to: '/admin/faculty',
    label: 'Faculty Management',
    icon: GraduationCap,
    end: false,
  },
  {
    to: '/admin/emails',
    label: 'Email Notifications',
    icon: Mail,
    end: true,
  },
  {
    to: '/admin/reports',
    label: 'Excel Reports',
    icon: FileSpreadsheet,
    end: true,
  },
  {
    to: '/admin/server',
    label: 'Server Management',
    icon: Server,
    end: true,
  },
]

export default function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const [mobileOpen, setMobileOpen] = useState(false)
  const [tabletCollapsed, setTabletCollapsed] = useState(() => {
    if (typeof window !== 'undefined') {
      return window.innerWidth >= 768 && window.innerWidth < 1024
    }
    return false
  })

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 1024) {
        setMobileOpen(false)
      }
    }
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [])

  const handleLogout = async () => {
    setMobileOpen(false)
    await logout()
    navigate('/admin/login')
  }

  const navItemClass = ({ isActive }, isCollapsed = false) =>
    `group flex items-center ${
      isCollapsed ? 'justify-center px-2.5' : 'gap-3 px-3.5'
    } py-2.5 rounded-xl text-sm font-semibold transition-all duration-150 ${
      isActive
        ? 'bg-white/12 text-[#00FFFF] border-l-4 border-[#00FFFF] shadow-xs'
        : 'text-slate-200 border-l-4 border-transparent hover:bg-white/5 hover:text-[#00FFFF]'
    }`

  const renderSidebarContent = (isCollapsed = false, isMobileDrawer = false) => (
    <div className="flex h-full flex-col bg-[#010D47] text-white">
      {/* Sidebar Header */}
      <div
        className={`flex flex-col gap-3 border-b border-[#00FFFF]/20 px-4 py-4 ${
          isCollapsed ? 'items-center' : ''
        }`}
      >
        <div className="flex w-full items-center justify-between gap-2">
          {!isCollapsed ? (
            <BrandLogos size="sm" />
          ) : (
            <img
              src="/images/college-logo.jpg"
              alt="College Logo"
              className="h-10 w-auto rounded-lg bg-white p-0.5 object-contain"
            />
          )}

          {isMobileDrawer ? (
            <button
              type="button"
              aria-label="Close navigation menu"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg p-1.5 text-slate-300 hover:bg-white/10 hover:text-[#00FFFF]"
            >
              <X className="h-5 w-5" />
            </button>
          ) : (
            <button
              type="button"
              aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              onClick={() => setTabletCollapsed((prev) => !prev)}
              className="hidden md:inline-flex lg:hidden rounded-lg p-1.5 text-slate-300 hover:bg-white/10 hover:text-[#00FFFF]"
            >
              {isCollapsed ? (
                <ChevronRight className="h-4 w-4" />
              ) : (
                <ChevronLeft className="h-4 w-4" />
              )}
            </button>
          )}
        </div>

        {!isCollapsed && (
          <div className="min-w-0">
            <p className="truncate text-sm font-extrabold tracking-tight text-white">
              Assignment Team Registration
            </p>
            <p className="truncate text-[11px] font-medium text-[#00FFFF]/85">
              Admin Portal
            </p>
          </div>
        )}
      </div>

      {/* Navigation Links */}
      <nav
        aria-label="Admin Navigation"
        className="flex-1 space-y-1.5 overflow-y-auto px-3 py-4"
      >
        {ADMIN_NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              title={isCollapsed ? item.label : undefined}
              onClick={() => {
                if (isMobileDrawer) setMobileOpen(false)
              }}
              className={(state) => navItemClass(state, isCollapsed)}
            >
              <Icon className="h-5 w-5 shrink-0" />
              {!isCollapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          )
        })}
      </nav>

      {/* Fixed Bottom Admin Profile */}
      <div className="mt-auto border-t border-[#00FFFF]/20 bg-[#010A38] p-3">
        {!isCollapsed ? (
          <div className="space-y-3">
            <div className="flex items-center gap-3 rounded-xl border border-[#00FFFF]/25 bg-white/5 p-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#FF6600] text-xs font-extrabold text-white">
                PA
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-white">
                  {user?.name || 'Portal Administrator'}
                </p>
                <p className="text-[11px] font-bold tracking-wider text-[#00FFFF] uppercase">
                  ADMINISTRATOR
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-[#00FFFF]/35 bg-white/10 px-3 py-2 text-xs font-bold text-white transition hover:border-[#FF6600] hover:bg-[#FF6600]"
            >
              <LogOut className="h-4 w-4" />
              Logout
            </button>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <div
              title={`${user?.name || 'Portal Administrator'} (ADMINISTRATOR)`}
              className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#FF6600] text-xs font-extrabold text-white"
            >
              PA
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Logout"
              aria-label="Logout"
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#00FFFF]/35 bg-white/10 text-white transition hover:border-[#FF6600] hover:bg-[#FF6600]"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#F5F7FC]">
      {/* Mobile Top Bar (< 768px) */}
      <header className="sticky top-0 z-30 flex md:hidden items-center justify-between border-b border-[#00FFFF]/25 bg-[#010D47] px-3 py-2.5 text-white shadow-md">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            aria-label="Open navigation menu"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg border border-white/20 p-2 text-white hover:border-[#00FFFF] hover:text-[#00FFFF]"
          >
            <Menu className="h-5 w-5" />
          </button>
          <BrandLogos size="sm" />
          <div className="hidden xs:block min-w-0">
            <p className="truncate text-xs font-extrabold text-white">
              Assignment Team Registration
            </p>
            <p className="truncate text-[10px] text-[#00FFFF]">Admin</p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex items-center gap-1 rounded-lg border border-[#00FFFF]/35 bg-white/10 px-2.5 py-1.5 text-xs font-bold text-white hover:border-[#FF6600] hover:bg-[#FF6600]"
        >
          <LogOut className="h-3.5 w-3.5" />
          Logout
        </button>
      </header>

      {/* Mobile Drawer Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-[#010D47]/55"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-[250px] max-w-[85vw] border-r border-[#00FFFF]/25 bg-[#010D47] shadow-2xl">
            {renderSidebarContent(false, true)}
          </aside>
        </div>
      )}

      {/* Tablet Collapsible Sidebar (768px - 1023px) */}
      <aside
        className={`hidden md:block lg:hidden shrink-0 sticky top-0 h-screen border-r border-[#00FFFF]/20 bg-[#010D47] transition-all duration-200 ${
          tabletCollapsed ? 'w-[76px]' : 'w-[250px]'
        }`}
      >
        {renderSidebarContent(tabletCollapsed, false)}
      </aside>

      {/* Desktop Fixed/Sticky Sidebar (>= 1024px, 250px width) */}
      <aside className="hidden lg:block w-[250px] shrink-0 sticky top-0 h-screen border-r border-[#00FFFF]/20 bg-[#010D47]">
        {renderSidebarContent(false, false)}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <main className="flex-1">
          <Outlet />
        </main>
        <Footer />
      </div>
    </div>
  )
}
