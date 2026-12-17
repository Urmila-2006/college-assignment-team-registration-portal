export const GROUP_A_SECTIONS = ['A1', 'A2', 'A3']
export const GROUP_B_SECTIONS = ['A4', 'A5', 'A6']
export const ALL_SECTIONS = [...GROUP_A_SECTIONS, ...GROUP_B_SECTIONS]

export const TERMS_VERSION = 'v2.0-team-size'
export const ADDITIONAL_OPPORTUNITY_TEXT =
  "All teams may also publish a Book Chapter, depending entirely on their mentor's guidance and approval."
export const TERMS_ACCEPTANCE_DECLARATION =
  'I have read and understood the team development requirements and additional opportunity applicable to my selected team size. I agree to follow these requirements.'

export const TEAM_SIZE_TERMS = {
  2: {
    team_development: 'Design and develop an application and deploy it successfully.',
    product_development: null,
    additional_opportunity: ADDITIONAL_OPPORTUNITY_TEXT,
  },
  3: {
    team_development:
      'Design, develop, and deploy an application, and also work towards obtaining a patent.',
    product_development:
      'Transform the developed application into an industry-ready product.',
    additional_opportunity: ADDITIONAL_OPPORTUNITY_TEXT,
  },
  4: {
    team_development:
      'Design, develop, and deploy an application, and prepare a research publication paper.',
    product_development: null,
    additional_opportunity: ADDITIONAL_OPPORTUNITY_TEXT,
  },
}

export function getTermsForTeamSize(teamSize) {
  return TEAM_SIZE_TERMS[Number(teamSize)] || null
}

export function buildTermsConfirmationText(teamSize) {
  const size = Number(teamSize)
  const terms = getTermsForTeamSize(size)
  if (!terms) return ''
  const parts = [
    `[Team Size: ${size} | Terms Version: ${TERMS_VERSION}]`,
    `Team Development Requirements: ${terms.team_development}`,
  ]
  if (terms.product_development) {
    parts.push(
      `Additional Product Development Requirement: ${terms.product_development}`
    )
  }
  parts.push(`Additional Opportunity: ${terms.additional_opportunity}`)
  parts.push(`Acceptance: ${TERMS_ACCEPTANCE_DECLARATION}`)
  return parts.join(' ')
}

export const REG_NO_REGEX = /^[0-9]{5}[A-Z0-9]{5}$/
export const NAME_REGEX = /^[A-Za-z][A-Za-z .'-]{0,99}$/
export const DOB_REGEX = /^(0[1-9]|[12][0-9]|3[01])[/-](0[1-9]|1[0-2])[/-](\d{4})$/
export const MOBILE_REGEX = /^[6-9][0-9]{9}$/
export const EMAIL_REGEX = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/
export const CGPA_REGEX = /^(?:10(?:\.0{1,4})?|[0-9](?:\.[0-9]{1,4})?)$/
export const SECTION_REGEX = /^(A1|A2|A3|A4|A5|A6)$/
export const GITHUB_REGEX =
  /^https:\/\/(?:www\.)?github\.com\/[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}\/?$/
export const GITHUB_RESERVED_USERNAMES = new Set([
  'about',
  'collections',
  'contact',
  'enterprise',
  'events',
  'explore',
  'features',
  'issues',
  'join',
  'login',
  'marketplace',
  'notifications',
  'orgs',
  'organizations',
  'pricing',
  'pulls',
  'search',
  'security',
  'settings',
  'signup',
  'sponsors',
  'team',
  'teams',
  'topics',
  'trending',
])
export const LINKEDIN_REGEX =
  /^https:\/\/(?:[a-z]{2,3}\.)?linkedin\.com\/in\/[A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9]\/?$/

export function getGroupForSection(section) {
  const sec = String(section || '').trim().toUpperCase()
  if (GROUP_A_SECTIONS.includes(sec)) return 'Group A'
  if (GROUP_B_SECTIONS.includes(sec)) return 'Group B'
  return ''
}

export function normalizeRegNo(value) {
  return String(value || '').trim().toUpperCase()
}

export function normalizeName(value) {
  return String(value || '').trim().replace(/\s+/g, ' ')
}

export const DUPLICATE_EMAIL_MESSAGE =
  'This email address is already registered. Please use a different email address.'
export const DUPLICATE_MOBILE_MESSAGE =
  'This mobile number is already registered. Please use a different mobile number.'

export function normalizeEmail(value) {
  return String(value || '').trim().toLowerCase()
}

export function normalizeMobile(value) {
  let cleaned = String(value || '').trim().replace(/[\s\-()]+/g, '')
  if (/^\+91\d{10}$/.test(cleaned)) {
    cleaned = cleaned.slice(3)
  } else if (/^91[6-9]\d{9}$/.test(cleaned)) {
    cleaned = cleaned.slice(2)
  } else if (/^0[6-9]\d{9}$/.test(cleaned)) {
    cleaned = cleaned.slice(1)
  }
  return cleaned
}

export function normalizeGithubUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  if (!raw) return ''
  const match = raw.match(
    /^https:\/\/(?:www\.)?github\.com\/([A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})$/i
  )
  return match ? `https://github.com/${match[1].toLowerCase()}` : raw
}

export function isValidGithubUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  if (!GITHUB_REGEX.test(raw)) return false
  const username = raw.split('/').pop()?.toLowerCase() || ''
  return !GITHUB_RESERVED_USERNAMES.has(username)
}

export function normalizeLinkedinUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  if (!raw) return ''
  const match = raw.match(
    /^https:\/\/(?:[a-z]{2,3}\.)?linkedin\.com\/in\/([A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9])$/i
  )
  return match
    ? `https://www.linkedin.com/in/${match[1].toLowerCase()}`
    : raw
}

export function isValidLinkedinUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  return LINKEDIN_REGEX.test(raw)
}

export function isValidCgpa(value) {
  const raw = String(value ?? '').trim()
  if (!raw || !CGPA_REGEX.test(raw)) return false
  const num = Number(raw)
  return !Number.isNaN(num) && num >= 0 && num <= 10
}

export function formatCgpaDisplay(value, fallback = 'Not Available') {
  if (value === null || value === undefined) return fallback
  const raw = String(value).trim()
  if (!raw || raw.toLowerCase() === 'not available') return fallback
  const num = Number(raw)
  if (Number.isNaN(num)) return fallback
  const fixed = num.toFixed(4).replace(/0+$/, '')
  const [whole, frac = ''] = fixed.split('.')
  const paddedFrac = frac.length < 2 ? frac.padEnd(2, '0') : frac
  return `${whole}.${paddedFrac}`
}

export function isValidStudentName(value) {
  const cleaned = normalizeName(value)
  return cleaned.length >= 2 && NAME_REGEX.test(cleaned)
}

export function emptyMemberDraft() {
  return {
    student_name: '',
    registration_number: '',
    gender: '',
    mobile_number: '',
    email: '',
    cgpa: '',
    cgpa_display: '',
    branch: '',
    year: '',
    section: '',
    github_url: '',
    linkedin_url: '',
    verified: false,
    verifyMessage: '',
    verifyError: '',
    contactErrors: {},
    lockedFields: {},
  }
}

export function validateMemberField(member) {
  const errors = {}
  const name = normalizeName(member.student_name)
  const regNo = normalizeRegNo(member.registration_number)
  const mobile = normalizeMobile(member.mobile_number)
  const email = normalizeEmail(member.email)
  const cgpaNum = Number(member.cgpa)
  const section = String(member.section || '').trim().toUpperCase()
  const github = String(member.github_url || '').trim()
  const linkedin = String(member.linkedin_url || '').trim()

  if (!REG_NO_REGEX.test(regNo)) {
    errors.registration_number =
      'Enter a valid 10-character registration number (e.g., 24091A0501).'
  } else if (!member.verified) {
    errors.registration_number =
      member.verifyError ||
      'Enter a valid unregistered III CSE registration number to fetch student details.'
  }
  if (name.length < 2 || (!member.verified && !NAME_REGEX.test(name))) {
    errors.student_name = 'Student name is auto-filled from a valid registration number.'
  }
  if (member.gender !== 'Male' && member.gender !== 'Female') {
    errors.gender = 'Gender is auto-filled from a valid registration number.'
  }
  if (!MOBILE_REGEX.test(mobile)) {
    errors.mobile_number = 'Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9.'
  } else if (member.contactErrors?.mobile_number) {
    errors.mobile_number = member.contactErrors.mobile_number
  }
  if (!EMAIL_REGEX.test(email)) {
    errors.email = 'Enter a valid email address.'
  } else if (member.contactErrors?.email) {
    errors.email = member.contactErrors.email
  }
  const hasCgpa =
    member.cgpa !== '' && member.cgpa !== null && member.cgpa !== undefined
  if (hasCgpa && (!isValidCgpa(member.cgpa) || Number.isNaN(cgpaNum) || cgpaNum < 0 || cgpaNum > 10)) {
    errors.cgpa = 'CGPA must be a valid score from 0.00 to 10.00 (up to 4 decimals).'
  } else if (!hasCgpa && !member.verified) {
    errors.cgpa = 'CGPA is populated automatically after student verification.'
  }
  if (!SECTION_REGEX.test(section)) {
    errors.section = 'Select a section (A1–A6).'
  }
  if (!isValidGithubUrl(github)) {
    errors.github_url =
      'Enter a valid GitHub profile URL (e.g., https://github.com/username).'
  }
  if (!isValidLinkedinUrl(linkedin)) {
    errors.linkedin_url =
      'Enter a valid LinkedIn profile URL (e.g., https://www.linkedin.com/in/username/).'
  }
  return errors
}

export function validateTeamDraft(members, teamSize) {
  const memberErrors = members.map((m) => validateMemberField(m))
  const teamErrors = []

  if (members.length !== teamSize) {
    teamErrors.push(`Team size is set to ${teamSize} members.`)
  }

  const regCounts = {}
  members.forEach((m, idx) => {
    const reg = normalizeRegNo(m.registration_number)
    if (reg) {
      regCounts[reg] = regCounts[reg] || []
      regCounts[reg].push(idx)
    }
  })

  Object.entries(regCounts).forEach(([, indices]) => {
    if (indices.length > 1) {
      teamErrors.push('Duplicate registration numbers are not allowed within the same team.')
      indices.forEach((idx) => {
        memberErrors[idx].registration_number = 'Duplicate registration number in team.'
      })
    }
  })

  const emailCounts = {}
  const mobileCounts = {}
  members.forEach((m, idx) => {
    const emailVal = normalizeEmail(m.email)
    if (emailVal) {
      emailCounts[emailVal] = emailCounts[emailVal] || []
      emailCounts[emailVal].push(idx)
    }
    const mobileVal = normalizeMobile(m.mobile_number)
    if (mobileVal) {
      mobileCounts[mobileVal] = mobileCounts[mobileVal] || []
      mobileCounts[mobileVal].push(idx)
    }
  })

  Object.entries(emailCounts).forEach(([, indices]) => {
    if (indices.length > 1) {
      teamErrors.push(DUPLICATE_EMAIL_MESSAGE)
      indices.forEach((idx) => {
        memberErrors[idx].email = DUPLICATE_EMAIL_MESSAGE
      })
    }
  })

  Object.entries(mobileCounts).forEach(([, indices]) => {
    if (indices.length > 1) {
      teamErrors.push(DUPLICATE_MOBILE_MESSAGE)
      indices.forEach((idx) => {
        memberErrors[idx].mobile_number = DUPLICATE_MOBILE_MESSAGE
      })
    }
  })

  const githubCounts = {}
  const linkedinCounts = {}
  members.forEach((m, idx) => {
    const gh = normalizeGithubUrl(m.github_url).toLowerCase()
    if (gh) {
      githubCounts[gh] = githubCounts[gh] || []
      githubCounts[gh].push(idx)
    }
    const li = normalizeLinkedinUrl(m.linkedin_url).toLowerCase()
    if (li) {
      linkedinCounts[li] = linkedinCounts[li] || []
      linkedinCounts[li].push(idx)
    }
  })

  Object.entries(githubCounts).forEach(([, indices]) => {
    if (indices.length > 1) {
      teamErrors.push('Each team member must have a unique GitHub profile URL.')
      indices.forEach((idx) => {
        memberErrors[idx].github_url = 'Duplicate GitHub profile URL in team.'
      })
    }
  })

  Object.entries(linkedinCounts).forEach(([, indices]) => {
    if (indices.length > 1) {
      teamErrors.push('Each team member must have a unique LinkedIn profile URL.')
      indices.forEach((idx) => {
        memberErrors[idx].linkedin_url = 'Duplicate LinkedIn profile URL in team.'
      })
    }
  })

  const genders = new Set(members.map((m) => m.gender).filter(Boolean))
  if (members.every((m) => m.gender) && (!genders.has('Male') || !genders.has('Female'))) {
    teamErrors.push('Every team must include at least one Male and one Female member.')
  }

  const hasFieldErrors = memberErrors.some((err) => Object.keys(err).length > 0)
  return {
    isValid: !hasFieldErrors && teamErrors.length === 0,
    memberErrors,
    teamErrors,
  }
}

export function formatDobFromDigits(rawDigits) {
  const digits = String(rawDigits || '').replace(/\D/g, '').slice(0, 8)
  if (!digits) return ''

  // Handle full pasted/entered unseparated 7-digit strings like 8052005, 5052005, 1082005
  if (digits.length === 7) {
    const first = Number(digits[0])
    if (first >= 4 && first <= 9) {
      return `0${digits[0]}/${digits.slice(1, 3)}/${digits.slice(3, 7)}`
    }
    // Single-digit day (1..3) followed by zero-padded month 01..09 (e.g. 1082005 -> 01/08/2005)
    if (digits[1] === '0' && digits[2] !== '0') {
      return `0${digits[0]}/${digits.slice(1, 3)}/${digits.slice(3, 7)}`
    }
    const twoDigitDay = Number(digits.slice(0, 2))
    if (twoDigitDay >= 10 && twoDigitDay <= 31 && Number(digits[2]) >= 2) {
      return `${digits.slice(0, 2)}/0${digits[2]}/${digits.slice(3, 7)}`
    }
  }

  // Handle 6-digit compact d + m + yyyy (both single-digit >= 4 / >= 2)
  if (
    digits.length === 6 &&
    Number(digits[0]) >= 4 &&
    Number(digits[1]) >= 2
  ) {
    return `0${digits[0]}/0${digits[1]}/${digits.slice(2, 6)}`
  }

  let day = ''
  let i = 0
  const d0 = Number(digits[0])
  if (d0 >= 4 && d0 <= 9) {
    day = `0${digits[0]}`
    i = 1
  } else if (digits.length >= 2) {
    day = digits.slice(0, 2)
    i = 2
  } else {
    return digits[0]
  }

  if (i >= digits.length) {
    return `${day}/`
  }

  let month = ''
  const m0 = Number(digits[i])
  if (m0 >= 2 && m0 <= 9) {
    month = `0${digits[i]}`
    i += 1
  } else if (i + 1 < digits.length) {
    month = digits.slice(i, i + 2)
    i += 2
  } else {
    return `${day}/${digits[i]}`
  }

  if (i >= digits.length) {
    return `${day}/${month}/`
  }

  const year = digits.slice(i, i + 4)
  return `${day}/${month}/${year}`
}

export function formatDobInputChange({
  rawValue,
  prevValue = '',
  isDeleting = false,
  cursorAtEnd = true,
}) {
  const trimmed = String(rawValue || '')
  if (!trimmed) return ''

  // Preserve segment boundaries when editing in the middle of an already slashed date (e.g. 12/05/2005)
  if (!cursorAtEnd && trimmed.includes('/')) {
    const parts = trimmed.split('/').slice(0, 3)
    const dayDigits = (parts[0] || '').replace(/\D/g, '').slice(0, 2)
    const monthDigits = (parts[1] || '').replace(/\D/g, '').slice(0, 2)
    const yearDigits = (parts[2] || '').replace(/\D/g, '').slice(0, 4)
    if (parts.length === 3) {
      const finalDay =
        !isDeleting && dayDigits.length === 1 && Number(dayDigits) >= 4
          ? `0${dayDigits}`
          : dayDigits
      const finalMonth =
        !isDeleting && monthDigits.length === 1 && Number(monthDigits) >= 2
          ? `0${monthDigits}`
          : monthDigits
      return `${finalDay}/${finalMonth}/${yearDigits}`
    }
    if (parts.length === 2) {
      const finalDay =
        !isDeleting && dayDigits.length === 1 && Number(dayDigits) >= 4
          ? `0${dayDigits}`
          : dayDigits
      return `${finalDay}/${monthDigits}`
    }
  }

  if (isDeleting) {
    let digits = trimmed.replace(/\D/g, '').slice(0, 8)
    // If user backspaced directly over a slash separator, drop the preceding digit smoothly
    if (
      prevValue.endsWith('/') &&
      trimmed === prevValue.slice(0, -1) &&
      digits.length > 0
    ) {
      digits = digits.slice(0, -1)
    }
    if (digits.length <= 2) return digits
    if (digits.length <= 4) return `${digits.slice(0, 2)}/${digits.slice(2)}`
    return `${digits.slice(0, 2)}/${digits.slice(2, 4)}/${digits.slice(4, 8)}`
  }

  // Handle explicit '/' typed by the student after single-digit day or month (e.g. "1/" or "08/5/")
  if (trimmed.includes('/')) {
    const parts = trimmed.split('/')
    if (parts.length === 2 && parts[0].replace(/\D/g, '').length === 1 && parts[1] === '') {
      return `0${parts[0].replace(/\D/g, '')}/`
    }
    if (
      parts.length === 3 &&
      parts[0].replace(/\D/g, '').length === 2 &&
      parts[1].replace(/\D/g, '').length === 1 &&
      parts[2] === ''
    ) {
      return `${parts[0].replace(/\D/g, '')}/0${parts[1].replace(/\D/g, '')}/`
    }
  }

  const nextDigits = trimmed.replace(/\D/g, '').slice(0, 8)
  const prevDigits = String(prevValue || '').replace(/\D/g, '')

  // Incremental keystroke formatting vs bulk paste
  if (nextDigits.length - prevDigits.length <= 1 && prevValue.includes('/')) {
    const parts = prevValue.split('/')
    const hadTwoDigitDayPrefix =
      parts[0]?.length === 2 && nextDigits.startsWith(parts[0])
    if (hadTwoDigitDayPrefix && nextDigits.length >= 2) {
      const day = nextDigits.slice(0, 2)
      const rest = nextDigits.slice(2)
      if (!rest) return `${day}/`
      let month = ''
      let yrStart = 0
      const m0 = Number(rest[0])
      if (m0 >= 2 && m0 <= 9) {
        month = `0${rest[0]}`
        yrStart = 1
      } else if (rest.length >= 2) {
        month = rest.slice(0, 2)
        yrStart = 2
      } else {
        return `${day}/${rest[0]}`
      }
      const year = rest.slice(yrStart, yrStart + 4)
      return year ? `${day}/${month}/${year}` : `${day}/${month}/`
    }
  }

  return formatDobFromDigits(nextDigits)
}

export function validateDobValue(value) {
  const raw = String(value || '').trim()
  if (!raw) {
    return { valid: false, error: 'Date of Birth is required (DD/MM/YYYY).' }
  }
  const digitsCount = raw.replace(/\D/g, '').length
  if (raw.length < 10 || digitsCount < 8) {
    return {
      valid: false,
      error: 'Enter complete Date of Birth in DD/MM/YYYY format.',
    }
  }
  const parts = raw.split('/')
  if (parts.length !== 3 || parts[0].length !== 2 || parts[1].length !== 2 || parts[2].length !== 4) {
    return { valid: false, error: 'Date of Birth must be in DD/MM/YYYY format.' }
  }
  const day = Number(parts[0])
  const month = Number(parts[1])
  const year = Number(parts[2])
  if (Number.isNaN(day) || day < 1 || day > 31) {
    return { valid: false, error: 'Day must be between 01 and 31.' }
  }
  if (Number.isNaN(month) || month < 1 || month > 12) {
    return { valid: false, error: 'Month must be between 01 and 12.' }
  }
  if (Number.isNaN(year) || year < 1900) {
    return { valid: false, error: 'Enter a valid 4-digit birth year.' }
  }
  const candidate = new Date(year, month - 1, day)
  if (
    candidate.getFullYear() !== year ||
    candidate.getMonth() !== month - 1 ||
    candidate.getDate() !== day
  ) {
    return {
      valid: false,
      error: `Invalid calendar date (${raw}). Please enter a valid date.`,
    }
  }
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  candidate.setHours(0, 0, 0, 0)
  if (candidate > today) {
    return { valid: false, error: 'Date of Birth cannot be a future date.' }
  }
  return { valid: true, error: '' }
}
