import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { TERMS_VERSION, emptyMemberDraft, formatCgpaDisplay } from '../services/validation'
import { useAuth } from './AuthContext'

const TeamDraftContext = createContext(null)
const STORAGE_KEY_PREFIX = 'college_team_draft_'

const EMPTY_TERMS_STATE = {
  accepted: false,
  teamSize: null,
  version: null,
}

export function TeamDraftProvider({ children }) {
  const { user } = useAuth()
  const [rulesAccepted, setRulesAccepted] = useState(false)
  const [termsState, setTermsState] = useState(EMPTY_TERMS_STATE)
  const [teamSize, setTeamSizeState] = useState(2)
  const [members, setMembers] = useState([emptyMemberDraft(), emptyMemberDraft()])
  const [leaderProfile, setLeaderProfile] = useState(null)
  const [submittedTeam, setSubmittedTeam] = useState(null)

  const termsAccepted = Boolean(
    termsState.accepted &&
      termsState.teamSize === teamSize &&
      termsState.version === TERMS_VERSION
  )

  const setTermsAccepted = useCallback(
    (checked) => {
      if (checked && [2, 3, 4].includes(Number(teamSize))) {
        setTermsState({
          accepted: true,
          teamSize: Number(teamSize),
          version: TERMS_VERSION,
        })
      } else {
        setTermsState(EMPTY_TERMS_STATE)
      }
    },
    [teamSize]
  )

  const storageKey = user?.role === 'student' ? `${STORAGE_KEY_PREFIX}${user.identifier}` : null

  useEffect(() => {
    if (!storageKey) {
      setRulesAccepted(false)
      setTermsState(EMPTY_TERMS_STATE)
      setTeamSizeState(2)
      setMembers([emptyMemberDraft(), emptyMemberDraft()])
      setLeaderProfile(null)
      setSubmittedTeam(null)
      return
    }
    setTermsState(EMPTY_TERMS_STATE)
    try {
      const saved = sessionStorage.getItem(storageKey)
      if (saved) {
        const parsed = JSON.parse(saved)
        if (typeof parsed.rulesAccepted === 'boolean') {
          setRulesAccepted(parsed.rulesAccepted)
        }
        if ([2, 3, 4].includes(parsed.teamSize)) {
          setTeamSizeState(parsed.teamSize)
        }
        if (Array.isArray(parsed.members) && parsed.members.length >= 2) {
          setMembers(parsed.members)
        }
      }
    } catch {
      // ignore corrupted session draft
    }
  }, [storageKey])

  useEffect(() => {
    if (!storageKey) return
    try {
      sessionStorage.setItem(
        storageKey,
        JSON.stringify({ rulesAccepted, teamSize, members })
      )
    } catch {
      // ignore storage quota errors
    }
  }, [storageKey, rulesAccepted, teamSize, members])

  const applyLeaderProfile = useCallback((profile) => {
    setLeaderProfile(profile)
    setMembers((prev) => {
      const next = [...prev]
      const currentLeader = next[0] || emptyMemberDraft()
      next[0] = {
        ...currentLeader,
        student_name: profile.name || currentLeader.student_name,
        registration_number:
          profile.registration_number || currentLeader.registration_number,
        gender: profile.gender || currentLeader.gender,
        mobile_number: profile.mobile_number || currentLeader.mobile_number,
        email: profile.email || currentLeader.email,
        cgpa:
          profile.cgpa !== null && profile.cgpa !== undefined
            ? String(profile.cgpa)
            : '',
        cgpa_display: profile.cgpa_display || formatCgpaDisplay(profile.cgpa),
        branch: profile.branch || 'CSE',
        year: profile.year || 'III Year',
        section: profile.section || currentLeader.section,
        verified: true,
        verifyMessage: 'Verified Logged-in Student',
        verifyError: '',
        lockedFields: {
          student_name: true,
          registration_number: true,
          gender: true,
          branch: true,
          year: true,
          cgpa: true,
          section: Boolean(profile.section),
        },
      }
      return next
    })
  }, [])

  const setTeamSize = useCallback((newSize) => {
    const size = Number(newSize)
    if (![2, 3, 4].includes(size)) return
    setTermsState(EMPTY_TERMS_STATE)
    setTeamSizeState(size)
    setMembers((prev) => {
      if (prev.length === size) return prev
      if (prev.length > size) return prev.slice(0, size)
      const expanded = [...prev]
      while (expanded.length < size) {
        expanded.push(emptyMemberDraft())
      }
      return expanded
    })
  }, [])

  const updateMember = useCallback((index, patch) => {
    setTermsState(EMPTY_TERMS_STATE)
    setMembers((prev) =>
      prev.map((m, i) => (i === index ? { ...m, ...patch } : m))
    )
  }, [])

  const clearDraft = useCallback(() => {
    if (storageKey) {
      sessionStorage.removeItem(storageKey)
    }
    setRulesAccepted(false)
    setTermsState(EMPTY_TERMS_STATE)
    setTeamSizeState(2)
    setMembers([emptyMemberDraft(), emptyMemberDraft()])
  }, [storageKey])

  return (
    <TeamDraftContext.Provider
      value={{
        rulesAccepted,
        setRulesAccepted,
        termsAccepted,
        acceptedTeamSize: termsState.teamSize,
        acceptedTermsVersion: termsState.version,
        setTermsAccepted,
        teamSize,
        setTeamSize,
        members,
        setMembers,
        updateMember,
        leaderProfile,
        applyLeaderProfile,
        submittedTeam,
        setSubmittedTeam,
        clearDraft,
      }}
    >
      {children}
    </TeamDraftContext.Provider>
  )
}

export function useTeamDraft() {
  const ctx = useContext(TeamDraftContext)
  if (!ctx) {
    throw new Error('useTeamDraft must be used inside TeamDraftProvider')
  }
  return ctx
}
