import { PORTAL_CONTACT_EMAIL } from '../config/api'

export default function Footer() {
  const contactEmail = PORTAL_CONTACT_EMAIL

  return (
    <footer className="mt-auto border-t border-[#00FFFF]/25 bg-[#010D47] py-5 text-slate-200">
      <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-4 text-xs sm:flex-row sm:px-6 lg:px-8">
        <div className="text-center sm:text-left">
          <p className="font-bold text-white text-sm">
            College Team Registration &amp; Management Portal
          </p>
          <p className="text-xs text-[#00FFFF] mt-0.5">
            Department of Computer Science &amp; Engineering
          </p>
        </div>

        <div className="flex flex-col items-center sm:items-end gap-1 text-center sm:text-right">
          <p className="text-slate-200">
            © {new Date().getFullYear()} College Administration. All rights reserved.
          </p>
          {contactEmail ? (
            <a
              href={`mailto:${contactEmail}`}
              className="text-[11px] text-[#00FFFF] hover:underline"
            >
              Contact: {contactEmail}
            </a>
          ) : (
            <p className="text-[11px] text-slate-300">
              Official Academic Project Portal
            </p>
          )}
        </div>
      </div>
    </footer>
  )
}
