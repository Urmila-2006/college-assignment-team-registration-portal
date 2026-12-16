import { useRef, useState } from 'react'
import { Calendar } from 'lucide-react'
import {
  formatDobInputChange,
  validateDobValue,
} from '../services/validation'

export default function DobInput({
  id = 'dob',
  name = 'student_dob',
  value = '',
  onChange,
  label = 'Date of Birth *',
  placeholder = 'DD/MM/YYYY',
  externalError = '',
  className = '',
  labelClassName = 'block text-xs font-bold uppercase tracking-wide text-[#010D47] mb-1.5',
}) {
  const inputRef = useRef(null)
  const [touched, setTouched] = useState(false)
  const [inlineError, setInlineError] = useState('')

  const handleChange = (e) => {
    const rawValue = e.target.value
    const prevValue = String(value || '')
    const selectionStart = e.target.selectionStart ?? rawValue.length
    const cursorAtEnd = selectionStart >= rawValue.length
    const isDeleting =
      Boolean(e.nativeEvent?.inputType?.startsWith('delete')) ||
      rawValue.length < prevValue.length

    const digitsBeforeCursor = rawValue
      .slice(0, selectionStart)
      .replace(/\D/g, '').length

    const nextFormatted = formatDobInputChange({
      rawValue,
      prevValue,
      isDeleting,
      cursorAtEnd,
    })

    onChange?.(nextFormatted)

    const formattedDigits = nextFormatted.replace(/\D/g, '').length
    if (formattedDigits === 8 || touched) {
      if (!nextFormatted) {
        setInlineError('')
      } else {
        const res = validateDobValue(nextFormatted)
        setInlineError(res.valid ? '' : res.error)
      }
    } else if (inlineError) {
      setInlineError('')
    }

    const rawDigits = rawValue.replace(/\D/g, '').length
    const paddedDelta = Math.max(0, formattedDigits - rawDigits)
    const targetDigits = cursorAtEnd
      ? formattedDigits
      : digitsBeforeCursor + paddedDelta

    window.requestAnimationFrame(() => {
      const el = inputRef.current
      if (!el || document.activeElement !== el) return
      if (cursorAtEnd) {
        el.setSelectionRange(nextFormatted.length, nextFormatted.length)
        return
      }
      let seen = 0
      let pos = nextFormatted.length
      for (let idx = 0; idx < nextFormatted.length; idx += 1) {
        if (/\d/.test(nextFormatted[idx])) {
          seen += 1
        }
        if (seen >= targetDigits) {
          pos = idx + 1
          break
        }
      }
      if (targetDigits === 0) pos = 0
      el.setSelectionRange(pos, pos)
    })
  }

  const handleBlur = () => {
    setTouched(true)
    if (!value) {
      setInlineError('')
      return
    }
    const res = validateDobValue(value)
    setInlineError(res.valid ? '' : res.error)
  }

  const shownError = externalError || inlineError

  return (
    <div>
      {label && (
        <label htmlFor={id} className={labelClassName}>
          {label}
        </label>
      )}
      <div className="relative">
        <input
          ref={inputRef}
          id={id}
          name={name}
          type="text"
          inputMode="numeric"
          autoComplete="off"
          data-lpignore="true"
          data-form-type="other"
          maxLength={10}
          value={value}
          onChange={handleChange}
          onBlur={handleBlur}
          placeholder={placeholder}
          aria-invalid={Boolean(shownError)}
          className={
            className ||
            `w-full rounded-xl border bg-white px-4 py-2.5 pr-10 text-sm font-medium text-[#010D47] placeholder:text-slate-400 focus:outline-none focus:ring-2 ${
              shownError
                ? 'border-red-400 bg-red-50/40 focus:ring-red-200'
                : 'border-slate-300 focus:border-[#010D47] focus:ring-[#00FFFF]/30'
            }`
          }
        />
        <Calendar
          aria-hidden="true"
          className="h-4 w-4 text-slate-400 absolute right-3.5 top-3 pointer-events-none"
        />
      </div>
      {shownError ? (
        <p className="mt-1 text-xs font-medium text-red-600">{shownError}</p>
      ) : (
        <p className="mt-1 text-[11px] text-slate-400">
          Format: DD/MM/YYYY (e.g., 08/05/2005)
        </p>
      )}
    </div>
  )
}
