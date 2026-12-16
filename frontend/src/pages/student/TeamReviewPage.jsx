import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import {
  CheckCircle2,
  Edit3,
  ExternalLink,
  Lock,
  Send,
} from 'lucide-react'
import { api } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import { useTeamDraft } from '../../context/TeamDraftContext'
import {
  CONFIRMATION_STATEMENT,
  getGroupForSection,
  normalizeName,
  normalizeRegNo,
  validateTeamDraft,
} from '../../services/validation'
import StepProgress from '../../components/StepProgress'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'

export default function TeamReviewPage() {
  const { refreshSession } = useAuth()
  const {
    teamSize,
    members,
    termsAccepted,
    setSubmittedTeam,
    clearDraft,
  } = useTeamDraft()
  const navigate = useNavigate()

  const activeMembers = members.slice(0, teamSize)
  const validation = validateTeamDraft(activeMembers, teamSize)

  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState('')

  if (!validation.isValid || !termsAccepted) {
    return <Navigate to="/register/members" replace />
  }

  const leader = activeMembers[0]
  const uniqueGroups = [
    ...new Set(activeMembers.map((m) => getGroupForSection(m.section)).filter(Boolean)),
  ]
  const groupName =
    uniqueGroups.length > 1
      ? `${getGroupForSection(leader.section)} (Mixed: ${uniqueGroups.join(' & ')})`
      : getGroupForSection(leader.section)
  const sectionsSummary = [...new Set(activeMembers.map((m) => m.section))].join(', ')

  const handleFinalSubmit = async () => {
    if (!termsAccepted) {
      setSubmitError('Please accept the Terms & Conditions before submitting.')
      return
    }
    setSubmitting(true)
    setSubmitError('')
    try {
      const payload = {
        team_size: teamSize,
        terms_accepted: Boolean(termsAccepted),
        confirmation_text: CONFIRMATION_STATEMENT,
        members: activeMembers.map((m) => ({
          student_name: normalizeName(m.student_name),
          registration_number: normalizeRegNo(m.registration_number),
          gender: m.gender,
          mobile_number: String(m.mobile_number).replace(/[\s-]/g, ''),
          email: String(m.email).trim().toLowerCase(),
          cgpa: Number(Number(m.cgpa).toFixed(2)),
          section: m.section.trim().toUpperCase(),
          github_url: m.github_url.trim(),
          linkedin_url: m.linkedin_url.trim(),
        })),
      }
      const createdTeam = await api.submitTeam(payload)
      setSubmittedTeam(createdTeam)
      clearDraft()
      await refreshSession()
      setConfirmDialogOpen(false)
      navigate('/register/success', { replace: true })
    } catch (err) {
      setConfirmDialogOpen(false)
      setSubmitError(err.message || 'Submission failed. No changes were saved.')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <StepProgress current="review" />

      <div className="space-y-6">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-5">
            <div>
              <h1 className="text-2xl font-bold text-[#010D47]">
                Team Review &amp; Final Confirmation
              </h1>
              <p className="text-sm text-slate-500 mt-1">
                Verify all member details carefully. Submissions cannot be
                edited after confirmation.
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/register/members')}
              className="btn-secondary py-2 px-4 text-xs sm:text-sm"
            >
              <Edit3 className="h-4 w-4 text-[#00FFFF]" />
              Edit Details
            </button>
          </div>

          {submitError && (
            <AlertBanner type="error" title="Submission Failed" className="mt-5">
              {submitError}
            </AlertBanner>
          )}

          {/* Summary KPI Strip */}
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Team Size
              </p>
              <p className="mt-1 text-lg font-extrabold text-[#010D47]">
                {teamSize} Members
              </p>
            </div>
            <div className="rounded-2xl border border-[#010D47]/20 bg-[#010D47] p-4 text-white">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#00FFFF]">
                Group Name
              </p>
              <p className="mt-1 text-lg font-extrabold text-white">
                {groupName}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Section(s)
              </p>
              <p className="mt-1 text-lg font-extrabold text-[#010D47]">
                {sectionsSummary}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Team Leader
              </p>
              <p className="mt-1 text-sm font-extrabold text-[#010D47] truncate">
                {leader.student_name}
              </p>
              <p className="text-xs font-bold text-[#FF6600]">
                {leader.registration_number}
              </p>
            </div>
          </div>

          {/* Member Details Table / Cards */}
          <div className="mt-6 space-y-4">
            <h2 className="text-base font-bold text-[#010D47]">
              All Team Members ({activeMembers.length})
            </h2>
            <div className="grid grid-cols-1 gap-4">
              {activeMembers.map((m, idx) => (
                <div
                  key={m.registration_number}
                  className={`rounded-2xl border p-5 ${
                    idx === 0
                      ? 'border-[#010D47]/30 bg-[#F5F7FC]'
                      : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-[#010D47]">
                        Member {idx + 1}: {m.student_name}
                      </span>
                    </div>
                    <span className="rounded-full bg-slate-100 px-3 py-0.5 text-xs font-bold text-[#010D47]">
                      {m.registration_number} • {m.section} ({getGroupForSection(m.section)})
                    </span>
                  </div>

                  <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-2 lg:grid-cols-4 text-slate-600">
                    <div>
                      <span className="font-semibold text-[#010D47]">Gender:</span>{' '}
                      {m.gender}
                    </div>
                    <div>
                      <span className="font-semibold text-[#010D47]">Mobile:</span>{' '}
                      {m.mobile_number}
                    </div>
                    <div className="truncate">
                      <span className="font-semibold text-[#010D47]">Email:</span>{' '}
                      {m.email}
                    </div>
                    <div>
                      <span className="font-semibold text-[#010D47]">CGPA:</span>{' '}
                      {Number(m.cgpa).toFixed(2)}
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap gap-4 text-xs">
                    <a
                      href={m.github_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-bold text-[#010D47] hover:text-[#FF6600]"
                    >
                      GitHub Profile <ExternalLink className="h-3 w-3" />
                    </a>
                    <a
                      href={m.linkedin_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-bold text-[#010D47] hover:text-[#FF6600]"
                    >
                      LinkedIn Profile <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Accepted Declaration Summary */}
          <div className="mt-8 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-5 space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2 text-emerald-900 font-bold text-sm">
                <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                Terms &amp; Conditions Accepted
              </div>
              <Link
                to="/register/terms"
                className="text-xs font-bold text-[#010D47] hover:text-[#FF6600] underline"
              >
                View Full Terms &amp; Conditions →
              </Link>
            </div>

            <p className="text-xs sm:text-sm font-medium text-[#010D47] leading-relaxed">
              &ldquo;{CONFIRMATION_STATEMENT}&rdquo;
            </p>
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600">
              <Lock className="h-3.5 w-3.5 text-[#FF6600]" />
              Once submitted, team details are permanently locked and cannot be edited.
            </p>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => navigate('/register/members')}
              className="btn-secondary"
            >
              <Edit3 className="h-4 w-4 text-[#00FFFF]" />
              Edit Details
            </button>

            <button
              type="button"
              disabled={!termsAccepted || submitting}
              onClick={() => setConfirmDialogOpen(true)}
              className="btn-primary py-3 px-7 disabled:bg-slate-300 disabled:text-slate-500"
            >
              <Send className="h-4 w-4" />
              {submitting ? 'Registering Team...' : 'Submit / Register Team'}
            </button>
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDialogOpen}
        title="Confirm Permanent Team Submission"
        message="Once submitted, your team will receive an official Team Number and all records will be permanently locked against further edits. Are you sure you want to submit?"
        confirmLabel="Yes, Submit & Lock Team"
        loading={submitting}
        onCancel={() => setConfirmDialogOpen(false)}
        onConfirm={handleFinalSubmit}
      />
    </div>
  )
}
