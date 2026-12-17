import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertCircle, Crown, Loader2 } from 'lucide-react'
import { api } from '../services/api'
import {
  DUPLICATE_EMAIL_MESSAGE,
  DUPLICATE_MOBILE_MESSAGE,
  EMAIL_REGEX,
  MOBILE_REGEX,
  REG_NO_REGEX,
  formatCgpaDisplay,
  isValidGithubUrl,
  isValidLinkedinUrl,
  normalizeEmail,
  normalizeMobile,
  normalizeRegNo,
} from '../services/validation'

export default function StudentDetailFormCard({
  index,
  member,
  allMembers = [],
  errors = {},
  onChange,
}) {
  const isLeader = index === 0
  const [verifying, setVerifying] = useState(false)
  const [touched, setTouched] = useState({})
  const latestLookupRef = useRef('')
  const lastCompletedRegRef = useRef(
    isLeader ? normalizeRegNo(member.registration_number) : ''
  )

  const regNo = normalizeRegNo(member.registration_number)
  const cleanEmail = normalizeEmail(member.email)
  const cleanMobile = normalizeMobile(member.mobile_number)
  const inlineErrors = {
    email:
      touched.email && member.email && !EMAIL_REGEX.test(cleanEmail)
        ? 'Enter a valid email address.'
        : '',
    mobile_number:
      touched.mobile_number && member.mobile_number && !MOBILE_REGEX.test(cleanMobile)
        ? 'Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9.'
        : '',
    github_url:
      touched.github_url && member.github_url && !isValidGithubUrl(member.github_url)
        ? 'Enter a valid HTTPS GitHub profile URL (e.g., https://github.com/username).'
        : '',
    linkedin_url:
      touched.linkedin_url && member.linkedin_url && !isValidLinkedinUrl(member.linkedin_url)
        ? 'Enter a valid HTTPS LinkedIn profile URL (e.g., https://www.linkedin.com/in/username/).'
        : '',
  }
  const displayVerifyError = member.verifyError || ''
  const displayEmailError =
    member.contactErrors?.email || inlineErrors.email || errors.email || ''
  const displayMobileError =
    member.contactErrors?.mobile_number ||
    inlineErrors.mobile_number ||
    errors.mobile_number ||
    ''
  const displayCgpaError = errors.cgpa || ''
  const displayGithubError = inlineErrors.github_url || errors.github_url || ''
  const displayLinkedinError = inlineErrors.linkedin_url || errors.linkedin_url || ''

  const otherRegs = allMembers
    .filter((_, idx) => idx !== index)
    .map((m) => normalizeRegNo(m.registration_number))
    .filter(Boolean)
  const otherRegsKey = otherRegs.join('|')

  const otherEmails = allMembers
    .filter((_, idx) => idx !== index)
    .map((m) => normalizeEmail(m.email))
    .filter(Boolean)
  const otherEmailsKey = otherEmails.join('|')

  const otherMobiles = allMembers
    .filter((_, idx) => idx !== index)
    .map((m) => normalizeMobile(m.mobile_number))
    .filter(Boolean)
  const otherMobilesKey = otherMobiles.join('|')

  const handleField = (field, value) => {
    if (
      field === 'student_name' ||
      field === 'gender' ||
      field === 'section' ||
      field === 'cgpa' ||
      field === 'branch' ||
      field === 'year'
    ) {
      return
    }
    const patch = { [field]: value }
    if (field === 'email') {
      patch.contactErrors = { ...(member.contactErrors || {}), email: '' }
    }
    if (field === 'mobile_number') {
      patch.contactErrors = { ...(member.contactErrors || {}), mobile_number: '' }
    }
    if (!isLeader && field === 'registration_number') {
      lastCompletedRegRef.current = ''
      patch.student_name = ''
      patch.gender = ''
      patch.section = ''
      patch.branch = ''
      patch.year = ''
      patch.cgpa = ''
      patch.cgpa_display = ''
      patch.verified = false
      patch.verifyMessage = ''
      patch.verifyError = ''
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
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError:
            cleanReg.length > 0
              ? 'Enter a valid 10-character registration number (e.g., 24091A0501).'
              : '',
        })
        return
      }

      if (otherRegs.includes(cleanReg)) {
        lastCompletedRegRef.current = cleanReg
        onChange(index, {
          student_name: '',
          gender: '',
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError: 'Duplicate registration numbers are not allowed within the same team.',
        })
        return
      }

      if (lastCompletedRegRef.current === cleanReg && (member.verified || member.verifyError)) {
        return
      }

      latestLookupRef.current = cleanReg
      setVerifying(true)
      try {
        const res = await api.verifyTeamMember(cleanReg, null, null)
        if (latestLookupRef.current !== cleanReg) return
        lastCompletedRegRef.current = cleanReg

        if (!res.valid) {
          onChange(index, {
            student_name: '',
            gender: '',
            section: '',
            branch: '',
            year: '',
            cgpa: '',
            cgpa_display: '',
            verified: false,
            verifyMessage: '',
            verifyError: res.message,
            lockedFields: {},
          })
        } else {
          onChange(index, {
            registration_number: res.registration_number,
            student_name: res.student_name || '',
            gender: res.preloaded_gender || '',
            section: res.preloaded_section || '',
            branch: res.preloaded_branch || 'CSE',
            year: res.preloaded_year || 'III Year',
            cgpa:
              res.preloaded_cgpa !== null && res.preloaded_cgpa !== undefined
                ? String(res.preloaded_cgpa)
                : '',
            cgpa_display:
              res.preloaded_cgpa_display || formatCgpaDisplay(res.preloaded_cgpa),
            verified: true,
            verifyMessage: res.message,
            verifyError: '',
            lockedFields: {
              student_name: true,
              gender: true,
              section: true,
              branch: true,
              year: true,
              cgpa: true,
            },
          })
        }
      } catch (err) {
        if (latestLookupRef.current !== cleanReg) return
        onChange(index, {
          student_name: '',
          gender: '',
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError: err.message || 'Unable to verify registration number.',
        })
      } finally {
        if (latestLookupRef.current === cleanReg) {
          setVerifying(false)
        }
      }
    },
    [index, isLeader, member.verified, member.verifyError, onChange, otherRegsKey] // eslint-disable-line react-hooks/exhaustive-deps
  )

  useEffect(() => {
    if (isLeader) return
    if (!regNo) {
      lastCompletedRegRef.current = ''
      if (
        member.student_name ||
        member.gender ||
        member.section ||
        member.cgpa ||
        member.branch ||
        member.year ||
        member.verified ||
        member.verifyError
      ) {
        onChange(index, {
          student_name: '',
          gender: '',
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError: '',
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
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError:
            'Duplicate registration numbers are not allowed within the same team.',
        })
      }
      return
    }

    if (!REG_NO_REGEX.test(regNo)) {
      if (regNo.length >= 10) {
        onChange(index, {
          student_name: '',
          gender: '',
          section: '',
          branch: '',
          year: '',
          cgpa: '',
          cgpa_display: '',
          verified: false,
          verifyMessage: '',
          verifyError:
            'Enter a valid 10-character registration number (e.g., 24091A0501).',
        })
      }
      return
    }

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

  useEffect(() => {
    let active = true
    const currentEmailErr = member.contactErrors?.email || ''
    const currentMobileErr = member.contactErrors?.mobile_number || ''

    const localEmailErr =
      cleanEmail && otherEmails.includes(cleanEmail) ? DUPLICATE_EMAIL_MESSAGE : ''
    const localMobileErr =
      cleanMobile && otherMobiles.includes(cleanMobile) ? DUPLICATE_MOBILE_MESSAGE : ''

    const needsServerEmail = Boolean(!localEmailErr && EMAIL_REGEX.test(cleanEmail))
    const needsServerMobile = Boolean(!localMobileErr && MOBILE_REGEX.test(cleanMobile))

    if (!needsServerEmail && !needsServerMobile) {
      if (currentEmailErr !== localEmailErr || currentMobileErr !== localMobileErr) {
        onChange(index, {
          contactErrors: {
            email: localEmailErr,
            mobile_number: localMobileErr,
          },
        })
      }
      return
    }

    const timer = setTimeout(async () => {
      try {
        const res = await api.checkTeamContact({
          registration_number: regNo || null,
          email: needsServerEmail ? cleanEmail : null,
          mobile_number: needsServerMobile ? cleanMobile : null,
        })
        if (!active) return
        const nextEmailErr = localEmailErr || (!res.email_available ? res.email_message || DUPLICATE_EMAIL_MESSAGE : '')
        const nextMobileErr = localMobileErr || (!res.mobile_available ? res.mobile_message || DUPLICATE_MOBILE_MESSAGE : '')
        if (currentEmailErr !== nextEmailErr || currentMobileErr !== nextMobileErr) {
          onChange(index, {
            contactErrors: {
              email: nextEmailErr,
              mobile_number: nextMobileErr,
            },
          })
        }
      } catch {
        // Ignore transient network errors; submit validation still enforces uniqueness
      }
    }, 350)

    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [cleanEmail, cleanMobile, regNo, otherEmailsKey, otherMobilesKey]) // eslint-disable-line react-hooks/exhaustive-deps

  const inputClass = (field, disabled = false) =>
    `w-full rounded-lg border px-3 py-2 text-sm transition focus:outline-none focus:ring-2 ${
      disabled
        ? 'bg-[#F5F7FC] text-slate-700 border-slate-200 cursor-not-allowed'
        : errors[field] ||
          (field === 'registration_number' && displayVerifyError) ||
          (field === 'email' && displayEmailError) ||
          (field === 'mobile_number' && displayMobileError) ||
          (field === 'cgpa' && displayCgpaError) ||
          (field === 'github_url' && displayGithubError) ||
          (field === 'linkedin_url' && displayLinkedinError)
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
          <h3 className="text-sm sm:text-base font-bold">
            Team Member {index + 1}
          </h3>
          {isLeader && (
            <span className="inline-flex items-center gap-1 rounded-full bg-[#010D47] border border-[#00FFFF]/40 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-[#00FFFF]">
              <Crown className="h-3 w-3 text-[#FF6600]" />
              TEAM LEADER
            </span>
          )}
        </div>

        {verifying && (
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold bg-amber-100 text-amber-800">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Fetching Student...
            </span>
          </div>
        )}
      </div>

      <div className="p-5 space-y-5">
        {/* Identity Row: Registration Number -> Auto-filled Student Name & Gender */}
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
              name={`team-member-reg-${index}`}
              type="text"
              autoComplete="off"
              data-lpignore="true"
              data-form-type="other"
              value={member.registration_number}
              readOnly={isLeader}
              disabled={isLeader}
              maxLength={10}
              onChange={(e) =>
                handleField(
                  'registration_number',
                  e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 10)
                )
              }
              onBlur={() => {
                if (!isLeader && regNo) {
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
              Student Name *
            </label>
            <input
              id={`student-name-${index}`}
              type="text"
              value={member.student_name}
              readOnly
              disabled
              placeholder="Student Name"
              className={inputClass('student_name', true)}
            />
            {errors.student_name && (
              <p className="mt-1 text-xs text-red-600">{errors.student_name}</p>
            )}
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Gender *
            </label>
            <div className="flex items-center gap-4 pt-1.5">
              {['Male', 'Female'].map((g) => (
                <label
                  key={g}
                  className="inline-flex items-center gap-2 text-sm font-medium cursor-not-allowed text-slate-700"
                >
                  <input
                    type="radio"
                    name={`gender-${index}`}
                    value={g}
                    disabled
                    readOnly
                    checked={member.gender === g}
                    className="h-4 w-4 text-[#010D47]"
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

        {/* Auto-filled Academic Row: Branch, Year, Section & Read-Only CGPA */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-12">
          <div className="md:col-span-3">
            <label
              htmlFor={`student-branch-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Branch
            </label>
            <input
              id={`student-branch-${index}`}
              type="text"
              value={member.branch || ''}
              readOnly
              disabled
              placeholder="Branch"
              className={inputClass('branch', true)}
            />
          </div>

          <div className="md:col-span-3">
            <label
              htmlFor={`student-year-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Year
            </label>
            <input
              id={`student-year-${index}`}
              type="text"
              value={member.year || ''}
              readOnly
              disabled
              placeholder="Year"
              className={inputClass('year', true)}
            />
          </div>

          <div className="md:col-span-3">
            <label
              htmlFor={`student-section-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Section *
            </label>
            <input
              id={`student-section-${index}`}
              type="text"
              value={member.section || ''}
              readOnly
              disabled
              placeholder="A1–A6"
              className={inputClass('section', true)}
            />
            {errors.section && (
              <p className="mt-1 text-xs text-red-600">{errors.section}</p>
            )}
          </div>

          <div className="md:col-span-3">
            <label
              htmlFor={`cgpa-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              CGPA (Auto-filled)
            </label>
            <input
              id={`cgpa-${index}`}
              type="text"
              value={
                member.verified
                  ? member.cgpa !== '' &&
                    member.cgpa !== null &&
                    member.cgpa !== undefined
                    ? formatCgpaDisplay(member.cgpa)
                    : 'Not Available'
                  : ''
              }
              readOnly
              disabled
              placeholder="CGPA"
              className={inputClass('cgpa', true)}
            />
            {displayCgpaError && (
              <p role="alert" className="mt-1 text-xs text-red-600">
                {displayCgpaError}
              </p>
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

        {/* Contact Row */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label
              htmlFor={`email-${index}`}
              className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1"
            >
              Email Address *
            </label>
            <input
              id={`email-${index}`}
              name={`team-member-email-${index}`}
              type="email"
              autoComplete="off"
              value={member.email}
              onChange={(e) => handleField('email', e.target.value)}
              onBlur={() => {
                setTouched((prev) => ({ ...prev, email: true }))
                if (member.email && member.email !== normalizeEmail(member.email)) {
                  handleField('email', normalizeEmail(member.email))
                }
              }}
              placeholder="student@college.edu"
              className={inputClass('email')}
            />
            {displayEmailError && (
              <p role="alert" className="mt-1 text-xs font-medium text-red-600">
                {displayEmailError}
              </p>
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
              name={`team-member-mobile-${index}`}
              type="tel"
              autoComplete="off"
              maxLength={14}
              value={member.mobile_number}
              onChange={(e) =>
                handleField(
                  'mobile_number',
                  normalizeMobile(e.target.value).replace(/[^\d]/g, '').slice(0, 10)
                )
              }
              onBlur={() => setTouched((prev) => ({ ...prev, mobile_number: true }))}
              placeholder="10-digit Indian mobile (6–9...)"
              className={inputClass('mobile_number')}
            />
            {displayMobileError && (
              <p role="alert" className="mt-1 text-xs font-medium text-red-600">
                {displayMobileError}
              </p>
            )}
          </div>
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
              name={`team-member-github-${index}`}
              type="url"
              autoComplete="off"
              value={member.github_url}
              onChange={(e) => handleField('github_url', e.target.value)}
              onBlur={() => setTouched((prev) => ({ ...prev, github_url: true }))}
              placeholder="https://github.com/username"
              className={inputClass('github_url')}
            />
            {displayGithubError && (
              <p role="alert" className="mt-1 text-xs text-red-600">{displayGithubError}</p>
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
              name={`team-member-linkedin-${index}`}
              type="url"
              autoComplete="off"
              value={member.linkedin_url}
              onChange={(e) => handleField('linkedin_url', e.target.value)}
              onBlur={() => setTouched((prev) => ({ ...prev, linkedin_url: true }))}
              placeholder="https://www.linkedin.com/in/username/"
              className={inputClass('linkedin_url')}
            />
            {displayLinkedinError && (
              <p role="alert" className="mt-1 text-xs text-red-600">{displayLinkedinError}</p>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
