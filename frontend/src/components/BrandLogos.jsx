export default function BrandLogos({ size = 'md' }) {
  const collegeHeight = size === 'sm' ? 'h-10 sm:h-12' : 'h-12 sm:h-16'
  const deptHeight = size === 'sm' ? 'h-9 sm:h-11' : 'h-11 sm:h-14'
  const containerPad = size === 'sm' ? 'px-3 py-1.5 gap-2.5 rounded-xl' : 'px-3.5 py-2 gap-3 rounded-2xl'

  return (
    <div
      className={`inline-flex shrink-0 items-center bg-white shadow-sm border border-[#00FFFF]/45 ${containerPad}`}
    >
      <img
        src="/images/college-logo.jpg"
        alt="College Logo"
        width={48}
        height={48}
        decoding="async"
        fetchPriority="high"
        className={`${collegeHeight} w-auto object-contain`}
      />
      <span className="h-9 w-px bg-slate-200" aria-hidden="true" />
      <img
        src="/images/dept-logo.png"
        alt="Department of CSE Logo"
        width={44}
        height={44}
        decoding="async"
        fetchPriority="high"
        className={`${deptHeight} w-auto object-contain`}
      />
    </div>
  )
}
