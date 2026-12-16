import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react'
import { api } from '../services/api'
import {
  GROUP_A_SECTIONS,
  GROUP_B_SECTIONS,
  REG_NO_REGEX,
  getGroupForSection,
  normalizeRegNo,
} from '../services/validation'

export default function StudentDetailFormCard({
  index,
  member,
  allMembers = [],
  errors = {},
  expectedGroup = '',
  onChange,
}) {
  const isLeader = index === 0
  const [verifying, setVerifying] = useState(false)
  const latestLookupRef = useRef('')
  const lastCompletedRegRef = useRef(
    isLeader ? normalizeRegNo(member.registration_number) : ''
  )

  const groupName = getGroupForSection(member.section) || member.official_group || ''
  const officialGroup = member.official_group || ''
  const locked = member.lockedFields || {}
  const regNo = normalizeRegNo(member.registration_number)
  const displayVerifyError = member.verifyError || ''

  const otherRegs = allMembers
    .filter((_, idx) => idx !== index)
    .map((m) => normalizeRegNo(m.registration_number))
    .filter(Boolean)
  const otherRegsKey = otherRegs.join('|')

  const handleField = (field, value) => {
    if (field === 'student_name' || field === 'gender') {
      return
    }
    const patch = { [field]: value }
    if (!isLeader && field === 'registration_number') {
      lastCompletedRegRef.current = ''
      patch.student_name = ''
      patch.gender = ''
      patch.verified = false
      patch.verifyMessage = ''
      patch.verifyError = ''
      patch.official_group = ''
      if (locked.section) {
        patch.section = ''
      }
      patch.lockedFields = {}
    }
    onChange(index, patch)
  }

  const runLookup = useCallback(
    async (targetReg) => {
      if (isLeader) return
      const cleanReg = normalizeRegNo(targetReg)
      if (!cleanReg) return

      if (!REG_NO_REGEX.test(cleanReg)) {
        onChange(index, {
          student_name: '',
          gender: '',
          verified: false,
          verifyMessage: '',
          verifyError:
            cleanReg.length >= 4
              ? 'Registration number must be 4–32 alphanumeric characters.'
              : '',
          official_group: '',
        })
        return
      }

      if (otherRegs.includes(cleanReg)) {
        lastCompletedRegRef.current = cleanReg
        onChange(index, {
          student_name: '',
          gender: '',
          verified: false,
          verifyMessage: '',
          verifyError: 'Duplicate registration numbers are not allowed within the same team.',
          official_group: '',
        })
        return
      }

      if (lastCompletedRegRef.current === cleanReg && (member.verified || member.verifyError)) {
        return
      }

      latestLookupRef.current = cleanReg
      setVerifying(true)
      try {
        const res = await api.verifyTeamMember(cleanReg, null, expectedGroup || null)
        if (latestLookupRef.current !== cleanReg) return
        lastCompletedRegRef.current = cleanReg

        if (!res.valid) {
          onChange(index, {
            student_name: '',
            gender: '',
            verified: false,
            verifyMessage: '',
            verifyError: res.message,
            official_group: '',
            lockedFields: {},
          })
        } else {
          const nextPatch = {
            registration_number: res.registration_number,
            student_name: res.student_name || '',
            gender: res.preloaded_gender || '',
            official_group: res.preloaded_group || '',
            verified: true,
            verifyMessage: res.message,
            verifyError: '',
            lockedFields: {
              student_name: true,
              gender: true,
              ...(res.preloaded_section ? { section: true } : {}),
            },
          }
          if (res.preloaded_section) {
            nextPatch.section = res.preloaded_section
          }
          onChange(index, nextPatch)
        }
      } catch (err) {
        if (latestLookupRef.current !== cleanReg) return
        onChange(index, {
          student_name: '',
          gender: '',
          verified: false,
          verifyMessage: '',
          verifyError: err.message || 'Unable to verify registration number.',
          official_group: '',
        })
      } finally {
        if (latestLookupRef.current === cleanReg) {
          setVerifying(false)
        }
      }
    },
    [expectedGroup, index, isLeader, member.verified, member.verifyError, onChange, otherRegsKey] // eslint-disable-line react-hooks/exhaustive-deps
  )

  useEffect(() => {
    if (isLeader) return
    if (!regNo) {
      lastCompletedRegRef.current = ''
      if (member.student_name || member.gender || member.verified || member.verifyError) {
        onChange(index, {
          student_name: '',
          gender: '',
          verified: false,
          verifyMessage: '',
          verifyError: '',
          official_group: '',
          lockedFields: {},
        })
      }
      return
    }

    if (otherRegs.includes(regNo)) {
      if (
        member.verifyError !==
          'Duplicate registration numbers are not allowed within the same team.' ||
        member.verified
      ) {
        lastCompletedRegRef.current = regNo
        onChange(index, {
          student_name: '',
          gender: '',
          verified: false,
          verifyMessage: '',
          verifyError:
            'Duplicate registration numbers are not allowed within the same team.',
          official_group: '',
        })
      }
      return
    }

    if (!REG_NO_REGEX.test(regNo)) return

    if (
      lastCompletedRegRef.current === regNo &&
      (member.verified ||
        (member.verifyError &&
          member.verifyError !==
            'Duplicate registration numbers are not allowed within the same team.'))
    ) {
      return
    }

    const timer = setTimeout(() => {
      runLookup(regNo)
    }, 350)

    return () => clearTimeout(timer)
  }, [regNo, otherRegsKey, isLeader]) // eslint-disable-line react-hooks/exhaustive-deps

  const inputClass = (field, disabled = false) =>
    `w-full rounded-lg border px-3 py-2 text-sm transition focus:outline-none focus:ring-2 ${
      disabled
        ? 'bg-[#F5F7FC] text-slate-600 border-slate-200 cursor-not-allowed'
        : errors[field] || (field === 'registration_number' && displayVerifyError)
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
              {groupName}
              {member.section ? ` (${member.section})` : ''}
            </span>
          )}
          {verifying && (
            <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-amber-100 text-amber-800">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Fetching Student...
            </span>
          )}
          {!verifying && member.verified && (
            <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-emerald-100 text-emerald-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Verified from DB
            </span>
          )}
        </div>
      </div>

      <div className="p-5 space-y-5">
        {/* Identity Row: Registration Number -> Auto-fetched Read-Only Name & Gender */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12">
          <div className="md:col-span-4">
            <label
              htmlFor={`reg-no-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Registration Number *
            </label>
            <input
              id={`reg-no-${index}`}
              type="text"
              value={member.registration_number}
              readOnly={isLeader}
              disabled={isLeader}
              onChange={(e) =>
                handleField('registration_number', e.target.value.toUpperCase())
              }
              onBlur={() => {
                if (!isLeader && REG_NO_REGEX.test(regNo)) {
                  runLookup(regNo)
                }
              }}
              placeholder="e.g., 24091A0502"
              className={inputClass('registration_number', isLeader)}
            />
            {(displayVerifyError || errors.registration_number) && (
              <p className="mt-1 text-xs font-medium text-red-600">
                {displayVerifyError || errors.registration_number}
              </p>
            )}
          </div>

          <div className="md:col-span-5">
            <label
              htmlFor={`student-name-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Student Name (Read-Only) *
            </label>
            <input
              id={`student-name-${index}`}
              type="text"
              value={member.student_name}
              readOnly
              disabled
              placeholder="Auto-filled from student database"
              className={inputClass('student_name', true)}
            />
            {errors.student_name && (
              <p className="mt-1 text-xs text-red-600">{errors.student_name}</p>
            )}
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Gender (Read-Only) *
            </label>
            <div className="flex items-center gap-4 pt-1.5">
              {['Male', 'Female'].map((g) => (
                <label
                  key={g}
                  className="inline-flex items-center gap-2 text-sm font-medium cursor-not-allowed text-slate-600"
                >
                  <input
                    type="radio"
                    name={`gender-${index}`}
                    value={g}
                    disabled
                    readOnly
                    checked={member.gender === g}
                    className="h-4 w-4 text-blue-700"
                  />
                  {g}
                </label>
              ))}
            </div>
            {errors.gender && (
              <p className="mt-1 text-xs text-red-600">{errors.gender}</p>
            )}
          </div>
        </div>

        {displayVerifyError && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{displayVerifyError}</span>
          </div>
        )}

        {!displayVerifyError && member.verified && member.verifyMessage && !isLeader && (
          <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{member.verifyMessage}</span>
          </div>
        )}

        {/* Contact & Academic Row */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label
              htmlFor={`email-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Email Address *
            </label>
            <input
              id={`email-${index}`}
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
            <label
              htmlFor={`mobile-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Mobile Number *
            </label>
            <input
              id={`mobile-${index}`}
              type="tel"
              maxLength={10}
              value={member.mobile_number}
              onChange={(e) =>
                handleField('mobile_number', e.target.value.replace(/[^\d]/g, '').slice(0, 10))
              }
              placeholder="10-digit Indian mobile (6–9...)"
              className={inputClass('mobile_number')}
            />
            {errors.mobile_number && (
              <p className="mt-1 text-xs text-red-600">{errors.mobile_number}</p>
            )}
          </div>

          <div>
            <label
              htmlFor={`cgpa-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              CGPA (0.00 – 10.00) *
            </label>
            <input
              id={`cgpa-${index}`}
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
            <label
              htmlFor={`github-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              GitHub Profile URL *
            </label>
            <input
              id={`github-${index}`}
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
            <label
              htmlFor={`linkedin-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              LinkedIn Profile URL *
            </label>
            <input
              id={`linkedin-${index}`}
              type="url"
              value={member.linkedin_url}
              onChange={(e) => handleField('linkedin_url', e.target.value)}
              placeholder="https://www.linkedin.com/in/username/"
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
