interface Props<T> {
  name: string
  legend: string
  hideLegend?: boolean
  options: [T, string][]
  value: T
  onChange: (value: T) => void
}

/** A row of buttons where exactly one is on. */
export function Segments<T extends string | number>(props: Props<T>) {
  const { name, legend, hideLegend, options, value, onChange } = props
  return (
    <fieldset className="segments">
      <legend className={hideLegend ? 'sr-only' : undefined}>{legend}</legend>
      {options.map(([option, label]) => (
        <label key={option}>
          <input
            type="radio"
            name={name}
            checked={option === value}
            onChange={() => onChange(option)}
          />
          <span>{label}</span>
        </label>
      ))}
    </fieldset>
  )
}
