import { useEffect, useState } from 'react'
import { Crown, ExternalLink, Lock, ShieldCheck } from 'lucide-react'
import { api } from '../../services/api'
import { TeamDetailsSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'

export default function TeamStatusPage() {
  const [team, setTeam] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .getMyTeam()
      .then(setTeam)
      .catch((err) => setError(err.message || 'Unable to load team status.'))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <TeamDetailsSkeleton />

  if (error) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10">
        <AlertBanner type="info" title="No Team Submitted Yet">
          {error}
        </AlertBanner>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-6 text-white sm:px-8 border-b border-[#00FFFF]/30">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-[#00FFFF]/40 bg-white/10 px-3 py-1 text-xs font-bold text-[#00FFFF] mb-2">
                <Lock className="h-3.5 w-3.5" />
                LOCKED &amp; VERIFIED REGISTRATION
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                Batch {team.team_number}
              </h1>
              <p className="text-sm text-slate-200 mt-1">
                {team.team_size} Members • Sections:{' '}
                {[...new Set((team.members || []).map((m) => m.section))].join(', ')} • Submitted{' '}
                {new Date(team.submitted_at).toLocaleString()}
              </p>
            </div>

            <div className="rounded-2xl bg-white/10 px-4 py-3 text-right border border-[#00FFFF]/25">
              <p className="text-[11px] uppercase tracking-wider text-[#00FFFF] font-semibold">
                Team Leader
              </p>
              <p className="text-sm font-bold text-white">{team.leader_name}</p>
              <p className="text-xs text-slate-200">
                {team.leader_registration_number}
              </p>
            </div>
          </div>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          <div className="overflow-x-auto rounded-2xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-[#010D47] text-white">
                <tr className="text-left text-xs font-bold uppercase tracking-wider">
                  <th className="px-4 py-3">Batch No</th>
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Reg. No</th>
                  <th className="px-4 py-3">Gender</th>
                  <th className="px-4 py-3">Section</th>
                  <th className="px-4 py-3">CGPA</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3">Profiles</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {team.members.map((m) => (
                  <tr key={m.id} className={m.is_leader ? 'bg-[#F5F7FC]' : ''}>
                    <td className="px-4 py-3 font-mono text-xs font-bold text-[#010D47]">
                      {m.batch_number || m.member_order}
                    </td>
                    <td className="px-4 py-3 font-semibold text-[#010D47]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span>{m.student_name}</span>
                        {(m.is_leader || m.member_order === 1) && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#010D47] border border-[#00FFFF]/40 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#00FFFF]">
                            <Crown className="h-3 w-3 text-[#FF6600]" />
                            TEAM LEADER
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#010D47]">
                      {m.registration_number}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{m.gender}</td>
                    <td className="px-4 py-3 font-semibold text-[#010D47]">
                      {m.section}
                    </td>
                    <td className="px-4 py-3 font-semibold text-[#010D47]">
                      {m.cgpa.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <div>{m.mobile_number}</div>
                      <div className="text-slate-500">{m.email}</div>
                    </td>
                    <td className="px-4 py-3 text-xs space-y-1">
                      <div>
                        <a
                          href={m.github_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-bold text-[#010D47] hover:text-[#FF6600]"
                        >
                          GitHub <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                      <div>
                        <a
                          href={m.linkedin_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-bold text-[#010D47] hover:text-[#FF6600]"
                        >
                          LinkedIn <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {team.terms_acceptance && (
            <div className="flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs sm:text-sm text-emerald-900">
              <ShieldCheck className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">
                  Terms Accepted on{' '}
                  {new Date(team.terms_acceptance.accepted_at).toLocaleString()}
                </p>
                <p className="mt-1 text-emerald-800">
                  {team.terms_acceptance.confirmation_text}
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
