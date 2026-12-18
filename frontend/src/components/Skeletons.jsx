export function SkeletonBox({ className = '' }) {
  return <div aria-hidden="true" className={`skeleton rounded-xl ${className}`} />
}

export function SkeletonText({ className = 'h-4 w-full' }) {
  return <div aria-hidden="true" className={`skeleton rounded-md ${className}`} />
}

export function StatCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="portal-card flex items-center justify-between p-5"
    >
      <div className="space-y-2.5">
        <SkeletonText className="h-3 w-28" />
        <SkeletonText className="h-8 w-16" />
      </div>
      <SkeletonBox className="h-12 w-12 rounded-2xl" />
    </div>
  )
}

export function AdminDashboardSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading admin dashboard"
      className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-2">
          <SkeletonText className="h-7 w-48" />
          <SkeletonText className="h-4 w-64" />
        </div>
        <div className="flex gap-2.5">
          <SkeletonBox className="h-10 w-36" />
          <SkeletonBox className="h-10 w-36" />
        </div>
      </div>

      {/* Progress Bar Card */}
      <div className="portal-card p-6 space-y-3">
        <div className="flex justify-between">
          <SkeletonText className="h-4 w-56" />
          <SkeletonText className="h-4 w-24" />
        </div>
        <SkeletonBox className="h-3 w-full rounded-full" />
      </div>

      {/* 4 Primary Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, idx) => (
          <StatCardSkeleton key={idx} />
        ))}
      </div>

      {/* Email Delivery Card */}
      <div className="portal-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <SkeletonBox className="h-11 w-11 rounded-2xl" />
          <div className="space-y-2">
            <SkeletonText className="h-4 w-48" />
            <SkeletonText className="h-3 w-72" />
          </div>
        </div>
        <div className="flex gap-3">
          <SkeletonBox className="h-10 w-44" />
          <SkeletonBox className="h-10 w-40" />
        </div>
      </div>

      {/* Quick Navigation Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {Array.from({ length: 3 }).map((_, idx) => (
          <div key={idx} className="portal-card p-5 space-y-2.5">
            <SkeletonText className="h-5 w-40" />
            <SkeletonText className="h-3 w-full" />
            <SkeletonText className="h-3 w-4/5" />
          </div>
        ))}
      </div>
    </div>
  )
}

export function TableSkeleton({ rows = 7, cols = 6 }) {
  return (
    <div
      aria-busy="true"
      aria-label="Loading table data"
      className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm"
    >
      <div className="bg-[#010D47]/90 px-4 py-3.5 grid gap-4" style={{ gridTemplateColumns: `repeat(${cols}, minmax(80px, 1fr))` }}>
        {Array.from({ length: cols }).map((_, idx) => (
          <div key={idx} className="h-3 rounded bg-white/25" />
        ))}
      </div>
      <div className="divide-y divide-slate-200">
        {Array.from({ length: rows }).map((_, rIdx) => (
          <div
            key={rIdx}
            className="px-4 py-3.5 grid gap-4 items-center"
            style={{ gridTemplateColumns: `repeat(${cols}, minmax(80px, 1fr))` }}
          >
            {Array.from({ length: cols }).map((__, cIdx) => (
              <SkeletonText
                key={cIdx}
                className={cIdx === 1 ? 'h-4 w-3/4' : 'h-4 w-full'}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

export function TeamDetailsSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading team details"
      className="mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6"
    >
      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47]/90 px-6 py-6 sm:px-8 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-2.5">
            <div className="h-5 w-44 rounded-full bg-white/20" />
            <div className="h-8 w-40 rounded-lg bg-white/25" />
            <div className="h-4 w-64 rounded bg-white/15" />
          </div>
          <div className="h-20 w-44 rounded-2xl bg-white/15" />
        </div>
        <div className="p-6 sm:p-8 space-y-6">
          <TableSkeleton rows={3} cols={6} />
          <div className="rounded-2xl border border-slate-200 p-4 space-y-2">
            <SkeletonText className="h-4 w-56" />
            <SkeletonText className="h-3 w-full" />
          </div>
        </div>
      </div>
    </div>
  )
}

export function TeamSizeSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading team size selection"
      className="mx-auto max-w-4xl px-4 py-8 sm:px-6 space-y-6"
    >
      <SkeletonBox className="h-14 w-full rounded-2xl" />
      <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-3">
          <SkeletonBox className="h-11 w-11 rounded-2xl" />
          <div className="space-y-2">
            <SkeletonText className="h-6 w-52" />
            <SkeletonText className="h-4 w-80" />
          </div>
        </div>
        <SkeletonBox className="h-24 w-full rounded-2xl" />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <SkeletonBox className="h-20 w-full" />
          <SkeletonBox className="h-20 w-full" />
        </div>
        <div className="flex justify-between pt-2">
          <SkeletonBox className="h-10 w-36" />
          <SkeletonBox className="h-10 w-44" />
        </div>
      </div>
    </div>
  )
}

export function TeamMembersSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading member forms"
      className="mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6"
    >
      <SkeletonBox className="h-14 w-full rounded-2xl" />
      <SkeletonBox className="h-20 w-full rounded-2xl" />
      {Array.from({ length: 2 }).map((_, idx) => (
        <div key={idx} className="rounded-2xl border border-slate-200 bg-white overflow-hidden">
          <SkeletonBox className="h-12 w-full rounded-none" />
          <div className="p-5 space-y-4">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <SkeletonBox className="h-10 w-full" />
              <SkeletonBox className="h-10 w-full" />
              <SkeletonBox className="h-10 w-full" />
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
              <SkeletonBox className="h-10 w-full" />
              <SkeletonBox className="h-10 w-full" />
              <SkeletonBox className="h-10 w-full" />
              <SkeletonBox className="h-10 w-full" />
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <SkeletonBox className="h-16 w-full" />
              <SkeletonBox className="h-16 w-full" />
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

export function SubmissionSuccessSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading confirmation"
      className="mx-auto max-w-4xl px-4 py-8 sm:px-6 space-y-6"
    >
      <SkeletonBox className="h-14 w-full rounded-2xl" />
      <div className="rounded-3xl border border-slate-200 bg-white overflow-hidden">
        <SkeletonBox className="h-36 w-full rounded-none" />
        <div className="p-6 sm:p-8 space-y-6">
          <SkeletonBox className="h-28 w-full rounded-2xl" />
          <SkeletonBox className="h-14 w-full rounded-xl" />
          <div className="flex justify-center">
            <SkeletonBox className="h-11 w-60" />
          </div>
        </div>
      </div>
    </div>
  )
}

export function ReportsGridSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading reports" className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div key={idx} className="portal-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <SkeletonBox className="h-10 w-10" />
              <SkeletonBox className="h-6 w-20 rounded-full" />
            </div>
            <div className="space-y-2">
              <SkeletonText className="h-5 w-44" />
              <SkeletonText className="h-3 w-48" />
            </div>
            <SkeletonBox className="h-9 w-full" />
          </div>
        ))}
      </div>
      <div className="portal-card p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <SkeletonBox className="h-12 w-12 rounded-2xl" />
          <div className="space-y-2">
            <SkeletonText className="h-5 w-56" />
            <SkeletonText className="h-3 w-72" />
          </div>
        </div>
        <SkeletonBox className="h-10 w-52" />
      </div>
    </div>
  )
}

export function PageSessionSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Verifying session"
      className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6"
    >
      <div className="space-y-2">
        <SkeletonText className="h-7 w-52" />
        <SkeletonText className="h-4 w-72" />
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCardSkeleton />
        <StatCardSkeleton />
        <StatCardSkeleton />
      </div>
      <TableSkeleton rows={5} cols={5} />
    </div>
  )
}

export function FacultyGuideSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading faculty guide selection"
      className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6"
    >
      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        {/* Header Placeholder */}
        <div className="bg-[#010D47] px-6 py-6 sm:px-8 border-b border-[#00FFFF]/30">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-3">
              <div aria-hidden="true" className="h-6 w-48 rounded-full bg-white/15 animate-pulse" />
              <div aria-hidden="true" className="h-8 w-64 rounded-lg bg-white/20 animate-pulse" />
              <div aria-hidden="true" className="h-4 w-72 rounded-md bg-white/15 animate-pulse" />
            </div>
            <div aria-hidden="true" className="h-9 w-32 rounded-xl bg-white/15 animate-pulse" />
          </div>
        </div>

        {/* Team Members Strip Placeholder */}
        <div className="p-5 sm:p-6 bg-[#F5F7FC] border-b border-slate-200 space-y-3">
          <SkeletonText className="h-3.5 w-36" />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, idx) => (
              <div key={idx} className="rounded-2xl border border-slate-200 bg-white p-3.5 space-y-2">
                <SkeletonText className="h-3 w-24" />
                <SkeletonText className="h-4 w-36" />
                <SkeletonText className="h-3 w-20" />
              </div>
            ))}
          </div>
        </div>

        {/* Faculty 4-Column Grid Placeholder */}
        <div className="p-6 sm:p-8 space-y-6">
          <div className="flex items-center gap-3">
            <SkeletonBox className="h-10 w-10 rounded-xl" />
            <div className="space-y-2">
              <SkeletonText className="h-5 w-52" />
              <SkeletonText className="h-3 w-72" />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 8 }).map((_, idx) => (
              <div
                key={idx}
                className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2.5">
                  <div className="space-y-2 flex-1">
                    <SkeletonText className="h-4 w-4/5" />
                    <SkeletonText className="h-3 w-2/3" />
                  </div>
                  <div aria-hidden="true" className="skeleton h-4 w-4 rounded-full shrink-0 mt-1" />
                </div>
                <div className="pt-2.5 border-t border-slate-100 flex items-center justify-between">
                  <SkeletonText className="h-3 w-16" />
                  <SkeletonBox className="h-5 w-20 rounded-full" />
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 pt-5">
            <SkeletonText className="h-4 w-48" />
            <SkeletonBox className="h-10 w-36" />
          </div>
        </div>
      </div>
    </div>
  )
}

export function FacultyDashboardSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Loading faculty management dashboard"
      className="space-y-6"
    >
      {/* 4 Summary Stat Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {Array.from({ length: 4 }).map((_, idx) => (
          <StatCardSkeleton key={idx} />
        ))}
      </div>

      {/* Team Distribution Card */}
      <div className="portal-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <SkeletonText className="h-5 w-40" />
          <SkeletonText className="h-4 w-36" />
        </div>
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, idx) => (
            <div key={idx} className="space-y-1.5">
              <div className="flex justify-between">
                <SkeletonText className="h-3.5 w-24" />
                <SkeletonText className="h-3.5 w-16" />
              </div>
              <SkeletonBox className="h-2.5 w-full rounded-full" />
            </div>
          ))}
        </div>
      </div>

      {/* Faculty-wise Allocation Table */}
      <div className="portal-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-2">
            <SkeletonText className="h-5 w-48" />
            <SkeletonText className="h-3.5 w-72" />
          </div>
          <div className="flex gap-2">
            <SkeletonBox className="h-9 w-56" />
            <SkeletonBox className="h-9 w-24" />
          </div>
        </div>
        <TableSkeleton rows={7} cols={7} />
      </div>
    </div>
  )
}
