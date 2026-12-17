import { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { ClipboardCheck, LogOut, Menu, X } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import BrandLogos from './BrandLogos'

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleLogout = async () => {
    setMobileOpen(false)
    const role = user?.role
    await logout()
    navigate(role === 'admin' ? '/admin/login' : '/login')
  }

  const navLinkClass = ({ isActive }) =>
    `inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition duration-150 ${
      isActive
        ? 'bg-white/12 text-[#00FFFF] border border-[#00FFFF]/50 shadow-xs'
        : 'text-slate-200 border border-transparent hover:text-[#00FFFF] hover:bg-white/5'
    }`

  const brandHref =
    user?.role === 'admin'
      ? '/admin/dashboard'
      : user?.role === 'student'
      ? user.has_submitted_team
        ? '/status'
        : '/rules'
      : '/login'

  const renderLinks = (onSelect = undefined) => (
    <>
      {!user && (
        <>
          <NavLink to="/login" className={navLinkClass} onClick={onSelect}>
            Student Login
          </NavLink>
          <NavLink to="/admin/login" className={navLinkClass} onClick={onSelect}>
            Admin Login
          </NavLink>
        </>
      )}

      {user?.role === 'student' && (
        <>
          {user.has_submitted_team ? (
            <NavLink to="/status" className={navLinkClass} onClick={onSelect}>
              <ClipboardCheck className="h-4 w-4" />
              Team Status
            </NavLink>
          ) : (
            <>
              <NavLink to="/rules" className={navLinkClass} onClick={onSelect}>
                Rules
              </NavLink>
              <NavLink
                to="/register/team-size"
                className={navLinkClass}
                onClick={onSelect}
              >
                Team Registration
              </NavLink>
              <NavLink to="/terms" className={navLinkClass} onClick={onSelect}>
                Terms
              </NavLink>
            </>
          )}
        </>
      )}
    </>
  )

  return (
    <header className="sticky top-0 z-40 border-b border-[#00FFFF]/25 bg-[#010D47] text-white shadow-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <Link to={brandHref} className="flex items-center gap-3 min-w-0">
          <BrandLogos />
          <div className="min-w-0">
            <p className="truncate text-sm font-extrabold tracking-tight text-white sm:text-base">
              Assignment Team Registration
            </p>
            <p className="hidden sm:block truncate text-xs text-[#00FFFF]/85">
              Department of Computer Science &amp; Engineering
            </p>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1.5">
          {renderLinks()}
        </nav>

        <div className="flex items-center gap-2.5">
          {user && (
            <div className="flex items-center gap-3">
              <div className="hidden sm:block text-right">
                <p className="text-xs font-bold text-white">{user.name}</p>
                <p className="text-[11px] font-semibold text-[#00FFFF] uppercase">
                  {user.role === 'admin' ? 'Administrator' : user.identifier}
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#00FFFF]/40 bg-white/10 px-3 py-1.5 text-xs font-bold text-white transition hover:border-[#FF6600] hover:bg-[#FF6600]"
              >
                <LogOut className="h-3.5 w-3.5" />
                Logout
              </button>
            </div>
          )}

          <button
            type="button"
            aria-label="Toggle navigation menu"
            onClick={() => setMobileOpen((v) => !v)}
            className="inline-flex md:hidden rounded-xl border border-white/20 p-2 text-white hover:border-[#00FFFF] hover:text-[#00FFFF]"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-[#00FFFF]/20 bg-[#010D47] px-4 py-3 flex flex-col gap-1.5">
          {renderLinks(() => setMobileOpen(false))}
        </div>
      )}
    </header>
  )
}
