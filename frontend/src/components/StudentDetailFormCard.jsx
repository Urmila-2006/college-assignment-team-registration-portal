import { useState } from 'react'
import { CheckCircle2, ShieldCheck, AlertCircle } from 'lucide-react'
import { api } from '../services/api'
import {
  GROUP_A_SECTIONS,
  GROUP_B_SECTIONS,
  getGroupForSection,
  normalizeRegNo,
} from '../services/validation'

export default function StudentDetailFormCard({
  index,
  member,
  errors = {},
  expectedGroup = '',
  onChange,
}) {
  const isLeader = index === 0
  const [verifying, setVerifying] = useState(false)
  const [verifyError, setVerifyError] = useState('')
  const groupName = getGroupForSection(member.section) || member.official_group || ''
  const officialGroup = member.official_group || ''
  const locked = member.lockedFields || {}

  const handleField = (field, value) => {
    const patch = { [field]: value }
    if (!isLeader && (field === 'registration_number' || field === 'student_name')) {
      patch.verified = false
      patch.verifyMessage = ''
      patch.official_group = ''
      patch.lockedFields = {}
    }
    setVerifyError('')
    onChange(index, patch)
  }

  const handleVerifyStudent = async () => {
    setVerifyError('')
    const reg = normalizeRegNo(member.registration_number)
    const name = String(member.student_name || '').trim()
    if (!reg || !name) {
      setVerifyError('Enter both Registration Number and Student Name before verifying.')
      return
    }
    setVerifying(true)
    try {
      const res = await api.verifyTeamMember(reg, name, expectedGroup || null)
      if (!res.valid) {
        onChange(index, {
          verified: false,
          verifyMessage: res.message,
        })
        setVerifyError(res.message)
      } else {
        const nextPatch = {
          registration_number: res.registration_number,
          student_name: res.student_name || name,
          official_group: res.preloaded_group || '',
          verified: true,
          verifyMessage: res.message,
          lockedFields: {
            ...(res.preloaded_section ? { section: true } : {}),
            ...(res.preloaded_gender ? { gender: true } : {}),
          },
        }
        if (res.preloaded_section) nextPatch.section = res.preloaded_section
        if (res.preloaded_gender) nextPatch.gender = res.preloaded_gender
        onChange(index, nextPatch)
      }
    } catch (err) {
      setVerifyError(err.message || 'Verification failed.')
    } finally {
      setVerifying(false)
    }
  }

  const inputClass = (field, disabled = false) =>
    `w-full rounded-lg border px-3 py-2 text-sm transition focus:outline-none focus:ring-2 ${
      disabled
        ? 'bg-[#F5F7FC] text-slate-600 border-slate-200 cursor-not-allowed'
        : errors[field]
        ? 'border-red-400 bg-red-50/40 focus:ring-red-200'
        : 'border-slate-300 bg-white text-[#010D47] focus:border-[#010D47] focus:ring-[#00FFFF]/30'
    }`

  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3.5 border-b bg-[#F5F7FC] text-[#010D47] border-slate-200">
        <div className="flex items-center gap-2.5">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#010D47] text-xs font-bold text-[#00FFFF]">
            {index + 1}
          </span>
          <div>
            <h3 className="text-sm sm:text-base font-bold">
              Team Member {index + 1}
            </h3>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {groupName && (
            <span className="rounded-full px-3 py-0.5 text-xs font-bold bg-blue-100 text-blue-800">
              {groupName} ({member.section})
            </span>
          )}
          {member.verified && (
            <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-emerald-100 text-emerald-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Verified
            </span>
          )}
        </div>
      </div>

      <div className="p-5 space-y-5">
        {/* Identity row + Verify button */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
          <div className="md:col-span-5">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Student Name *
            </label>
            <input
              type="text"
              value={member.student_name}
              disabled={isLeader || locked.student_name}
              onChange={(e) => handleField('student_name', e.target.value)}
              placeholder="Full name as per college records"
              className={inputClass('student_name', isLeader || locked.student_name)}
            />
            {errors.student_name && (
              <p className="mt-1 text-xs text-red-600">{errors.student_name}</p>
            )}
          </div>

          <div className="md:col-span-4">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Registration Number *
            </label>
            <input
              type="text"
              value={member.registration_number}
              disabled={isLeader || locked.registration_number}
              onChange={(e) =>
                handleField('registration_number', e.target.value.toUpperCase())
              }
              placeholder="e.g., 24091A0502"
              className={inputClass(
                'registration_number',
                isLeader || locked.registration_number
              )}
            />
            {errors.registration_number && (
              <p className="mt-1 text-xs text-red-600">
                {errors.registration_number}
              </p>
            )}
          </div>

          {!isLeader && (
            <div className="md:col-span-3 flex items-end">
              <button
                type="button"
                onClick={handleVerifyStudent}
                disabled={verifying}
                className="w-full btn-secondary py-2 px-3 text-xs"
              >
                <ShieldCheck className="h-4 w-4 text-[#00FFFF]" />
                {verifying ? 'Checking...' : 'Verify Record'}
              </button>
            </div>
          )}
        </div>

        {verifyError && (
          <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{verifyError}</span>
          </div>
        )}

        {!verifyError && member.verified && member.verifyMessage && !isLeader && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{member.verifyMessage}</span>
          </div>
        )}

        {/* Gender & Contact */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Gender *
            </label>
            <div className="flex items-center gap-4 pt-1">
              {['Male', 'Female'].map((g) => (
                <label
                  key={g}
                  className={`inline-flex items-center gap-2 text-sm font-medium ${
                    locked.gender ? 'cursor-not-allowed text-slate-500' : 'cursor-pointer text-slate-800'
                  }`}
                >
                  <input
                    type="radio"
                    name={`gender-${index}`}
                    value={g}
                    disabled={Boolean(locked.gender)}
                    checked={member.gender === g}
                    onChange={(e) => handleField('gender', e.target.value)}
                    className="h-4 w-4 text-blue-700 focus:ring-blue-600"
                  />
                  {g}
                </label>
              ))}
            </div>
            {errors.gender && (
              <p className="mt-1 text-xs text-red-600">{errors.gender}</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Mobile Number *
            </label>
            <input
              type="tel"
              value={member.mobile_number}
              onChange={(e) => handleField('mobile_number', e.target.value)}
              placeholder="10-digit mobile"
              className={inputClass('mobile_number')}
            />
            {errors.mobile_number && (
              <p className="mt-1 text-xs text-red-600">{errors.mobile_number}</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Email ID *
            </label>
            <input
              type="email"
              value={member.email}
              onChange={(e) => handleField('email', e.target.value)}
              placeholder="student@college.edu"
              className={inputClass('email')}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-red-600">{errors.email}</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              CGPA (0.00 – 10.00) *
            </label>
            <input
              type="number"
              step="0.01"
              min="0"
              max="10"
              value={member.cgpa}
              onChange={(e) => handleField('cgpa', e.target.value)}
              placeholder="8.50"
              className={inputClass('cgpa')}
            />
            {errors.cgpa && (
              <p className="mt-1 text-xs text-red-600">{errors.cgpa}</p>
            )}
          </div>
        </div>

        {/* Section radio buttons */}
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Section &amp; Group *
            </label>
            {groupName && (
              <span className="text-xs font-semibold text-blue-700">
                Detected Group: {groupName}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div
              className={`rounded-xl border p-3 ${
                officialGroup === 'Group B'
                  ? 'border-slate-200 bg-slate-100/70 opacity-55'
                  : 'border-slate-200 bg-slate-50/70'
              }`}
            >
              <p className="text-xs font-bold text-blue-800 mb-2">
                Group A {officialGroup === 'Group A' ? '(Assigned Group)' : ''}
              </p>
              <div className="flex flex-wrap gap-3">
                {GROUP_A_SECTIONS.map((sec) => {
                  const secDisabled =
                    Boolean(locked.section) || officialGroup === 'Group B'
                  return (
                    <label
                      key={sec}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                        member.section === sec
                          ? 'border-[#010D47] bg-[#010D47] text-[#00FFFF] shadow-xs'
                          : 'border-slate-300 bg-white text-slate-700 hover:border-[#010D47]'
                      } ${secDisabled ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'}`}
                    >
                      <input
                        type="radio"
                        name={`section-${index}`}
                        value={sec}
                        disabled={secDisabled}
                        checked={member.section === sec}
                        onChange={(e) => handleField('section', e.target.value)}
                        className="sr-only"
                      />
                      {sec}
                    </label>
                  )
                })}
              </div>
            </div>

            <div
              className={`rounded-xl border p-3 ${
                officialGroup === 'Group A'
                  ? 'border-slate-200 bg-slate-100/70 opacity-55'
                  : 'border-slate-200 bg-slate-50/70'
              }`}
            >
              <p className="text-xs font-bold text-indigo-800 mb-2">
                Group B {officialGroup === 'Group B' ? '(Assigned Group)' : ''}
              </p>
              <div className="flex flex-wrap gap-3">
                {GROUP_B_SECTIONS.map((sec) => {
                  const secDisabled =
                    Boolean(locked.section) || officialGroup === 'Group A'
                  return (
                    <label
                      key={sec}
                      className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                        member.section === sec
                          ? 'border-[#010D47] bg-[#010D47] text-[#00FFFF] shadow-xs'
                          : 'border-slate-300 bg-white text-slate-700 hover:border-[#010D47]'
                      } ${secDisabled ? 'opacity-70 cursor-not-allowed' : 'cursor-pointer'}`}
                    >
                      <input
                        type="radio"
                        name={`section-${index}`}
                        value={sec}
                        disabled={secDisabled}
                        checked={member.section === sec}
                        onChange={(e) => handleField('section', e.target.value)}
                        className="sr-only"
                      />
                      {sec}
                    </label>
                  )
                })}
              </div>
            </div>
          </div>
          {errors.section && (
            <p className="mt-1 text-xs text-red-600">{errors.section}</p>
          )}
        </div>

        {/* Profile Links */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              GitHub Profile Link *
            </label>
            <input
              type="url"
              value={member.github_url}
              onChange={(e) => handleField('github_url', e.target.value)}
              placeholder="https://github.com/username"
              className={inputClass('github_url')}
            />
            {errors.github_url && (
              <p className="mt-1 text-xs text-red-600">{errors.github_url}</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
              LinkedIn Profile Link *
            </label>
            <input
              type="url"
              value={member.linkedin_url}
              onChange={(e) => handleField('linkedin_url', e.target.value)}
              placeholder="https://www.linkedin.com/in/username"
              className={inputClass('linkedin_url')}
            />
            {errors.linkedin_url && (
              <p className="mt-1 text-xs text-red-600">{errors.linkedin_url}</p>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
