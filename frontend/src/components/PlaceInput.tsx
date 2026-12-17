import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { suggestPlaces } from '../lib/api'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
}

/** Text box with US place suggestions. Addresses and "lat,lng" work too. */
export function PlaceInput({ label, value, onChange }: Props) {
  const id = useId()
  const [typed, setTyped] = useState('')
  const [places, setPlaces] = useState<string[]>([])
  const [active, setActive] = useState(0)

  useEffect(() => {
    if (typed.trim().length < 2) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      suggestPlaces(typed, controller.signal)
        .then((found) => {
          if (controller.signal.aborted) return
          setPlaces(found)
          setActive(0)
        })
        .catch(() => undefined)
    }, 120)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [typed])

  const close = () => {
    setTyped('')
    setPlaces([])
  }
  const choose = (place: string) => {
    onChange(place)
    close()
  }

  const onKeyDown = (event: KeyboardEvent) => {
    if (!places.length) return
    const move = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (move) setActive((active + move + places.length) % places.length)
    else if (event.key === 'Enter') choose(places[active])
    else if (event.key === 'Escape') close()
    else return
    event.preventDefault()
  }

  const open = places.length > 0
  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-activedescendant={open ? `${id}-${active}` : undefined}
        aria-autocomplete="list"
        autoComplete="off"
        placeholder="City, ST or address"
        required
        value={value}
        onFocus={(event) => event.target.select()}
        onChange={(event) => {
          const text = event.target.value
          onChange(text)
          setTyped(text)
          if (text.trim().length < 2) setPlaces([])
        }}
        onKeyDown={onKeyDown}
        onBlur={close}
      />
      {open && (
        <ul id={`${id}-list`} role="listbox" aria-label={`${label}: suggestions`}>
          {places.map((place, i) => (
            <li
              key={place}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === active}
              // Runs before the input loses focus and closes the list.
              onPointerDown={(event) => {
                event.preventDefault()
                choose(place)
              }}
            >
              {place}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
