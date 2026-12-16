export const GROUP_A_SECTIONS = ['A1', 'A2', 'A3']
export const GROUP_B_SECTIONS = ['A4', 'A5', 'A6']
export const ALL_SECTIONS = [...GROUP_A_SECTIONS, ...GROUP_B_SECTIONS]

export const CONFIRMATION_STATEMENT =
  'I have carefully read and understood all the Assignment Team Formation Rules, Expected Outcomes, and Additional Opportunities mentioned above. I confirm that all the information entered for my team is accurate and that every team member agrees to these rules. I understand that each student can register in only one team and that no changes to team members or team composition will be permitted after registration. I take responsibility for submitting the correct team details.'

export const REG_NO_REGEX = /^[A-Z0-9]{4,32}$/
export const DOB_REGEX = /^(0[1-9]|[12][0-9]|3[01])-(0[1-9]|1[0-2])-(\d{4})$/
export const MOBILE_REGEX = /^[6-9]\d{9}$/
export const EMAIL_REGEX =
  /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/
export const GITHUB_REGEX =
  /^https?:\/\/(www\.)?github\.com\/[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}\/?$/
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
  /^https?:\/\/([a-z]{2,3}\.)?linkedin\.com\/in\/[A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9]\/?$/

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
    /^https?:\/\/(?:www\.)?github\.com\/([A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})$/i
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
    /^https?:\/\/(?:[a-z]{2,3}\.)?linkedin\.com\/in\/([A-Za-z0-9][A-Za-z0-9\-_%]{1,98}[A-Za-z0-9])$/i
  )
  return match
    ? `https://www.linkedin.com/in/${match[1].toLowerCase()}`
    : raw
}

export function isValidLinkedinUrl(value) {
  const raw = String(value || '').trim().split(/[?#]/)[0].replace(/\/+$/, '')
  return LINKEDIN_REGEX.test(raw)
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
    official_group: '',
    github_url: '',
    linkedin_url: '',
    verified: false,
    verifyMessage: '',
    verifyError: '',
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

  if (!REG_NO_REGEX.test(regNo)) {
    errors.registration_number = 'Registration number must be 4–32 alphanumeric characters.'
  } else if (!member.verified) {
    errors.registration_number =
      member.verifyError ||
      'Enter a valid unregistered III CSE registration number to fetch student details.'
  }
  if (name.length < 2) {
    errors.student_name = 'Student name is auto-filled from a valid registration number.'
  }
  if (member.gender !== 'Male' && member.gender !== 'Female') {
    errors.gender = 'Gender is auto-filled from a valid registration number.'
  }
  if (!MOBILE_REGEX.test(mobile)) {
    errors.mobile_number = 'Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9.'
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
