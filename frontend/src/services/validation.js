export const GROUP_A_SECTIONS = ['A1', 'A2', 'A3']
export const GROUP_B_SECTIONS = ['A4', 'A5', 'A6']
export const ALL_SECTIONS = [...GROUP_A_SECTIONS, ...GROUP_B_SECTIONS]

export const CONFIRMATION_STATEMENT =
  'I hereby confirm that all the details entered above are correct. I have verified the registration numbers, names, contact information and other details of every team member. I understand that after submitting this form, the team details cannot be edited.'

export const REG_NO_REGEX = /^[A-Z0-9]{4,32}$/
export const DOB_REGEX = /^(0[1-9]|[12][0-9]|3[01])-(0[1-9]|1[0-2])-(\d{4})$/
export const MOBILE_REGEX = /^\d{10}$/
export const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
export const GITHUB_REGEX =
  /^https?:\/\/(www\.)?github\.com\/[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\/?$/
export const LINKEDIN_REGEX =
  /^https?:\/\/([a-z]{2,3}\.)?linkedin\.com\/(in|pub)\/[A-Za-z0-9\-_%]+\/?$/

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

export function normalizeGithubUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  if (!raw) return ''
  const match = raw.match(
    /^https?:\/\/(?:www\.)?github\.com\/([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)$/i
  )
  return match ? `https://github.com/${match[1].toLowerCase()}` : raw
}

export function normalizeLinkedinUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  if (!raw) return ''
  const match = raw.match(
    /^https?:\/\/(?:[a-z]{2,3}\.)?linkedin\.com\/(in|pub)\/([A-Za-z0-9\-_%]+)$/i
  )
  return match
    ? `https://www.linkedin.com/${match[1].toLowerCase()}/${match[2].toLowerCase()}`
    : raw
}

export function emptyMemberDraft() {
  return {
    student_name: '',
    registration_number: '',
    gender: '',
    mobile_number: '',
    email: '',
    cgpa: '',
    section: '',
    github_url: '',
    linkedin_url: '',
    verified: false,
    verifyMessage: '',
    lockedFields: {},
  }
}

export function validateMemberField(member) {
  const errors = {}
  const name = normalizeName(member.student_name)
  const regNo = normalizeRegNo(member.registration_number)
  const mobile = String(member.mobile_number || '').replace(/[\s-]/g, '')
  const email = String(member.email || '').trim()
  const cgpaNum = Number(member.cgpa)
  const section = String(member.section || '').trim().toUpperCase()
  const github = String(member.github_url || '').trim()
  const linkedin = String(member.linkedin_url || '').trim()

  if (name.length < 2) errors.student_name = 'Enter full student name.'
  if (!REG_NO_REGEX.test(regNo)) {
    errors.registration_number = 'Registration number must be 4–32 alphanumeric characters.'
  }
  if (member.gender !== 'Male' && member.gender !== 'Female') {
    errors.gender = 'Select Male or Female.'
  }
  if (!MOBILE_REGEX.test(mobile)) {
    errors.mobile_number = 'Enter a valid 10-digit mobile number.'
  }
  if (!EMAIL_REGEX.test(email)) {
    errors.email = 'Enter a valid email address.'
  }
  if (
    member.cgpa === '' ||
    member.cgpa === null ||
    Number.isNaN(cgpaNum) ||
    cgpaNum < 0 ||
    cgpaNum > 10
  ) {
    errors.cgpa = 'CGPA must be between 0.00 and 10.00.'
  }
  if (!ALL_SECTIONS.includes(section)) {
    errors.section = 'Select a section (A1–A6).'
  }
  if (!GITHUB_REGEX.test(github)) {
    errors.github_url = 'Enter a valid GitHub profile URL (https://github.com/username).'
  }
  if (!LINKEDIN_REGEX.test(linkedin)) {
    errors.linkedin_url = 'Enter a valid LinkedIn profile URL (https://www.linkedin.com/in/profile).'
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

  const groups = new Set(
    members.map((m) => getGroupForSection(m.section)).filter(Boolean)
  )
  if (groups.size > 1) {
    teamErrors.push(
      'All team members must belong to the same group (Group A: A1–A3, or Group B: A4–A6).'
    )
  }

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
