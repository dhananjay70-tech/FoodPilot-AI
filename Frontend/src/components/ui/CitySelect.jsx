import { useCities } from '../../hooks/useCities'

// A choice of the cities that have restaurants.
export default function CitySelect({ value, onChange, placeholder = 'Select a city', ...props }) {
  const { cities } = useCities()
  // keeps a saved city visible while the list loads; once loaded, only listed cities show
  const unknown = value && cities.length === 0
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} {...props}>
      <option value="">{placeholder}</option>
      {unknown && <option value={value}>{value}</option>}
      {cities.map((c) => <option key={c.city} value={c.city}>{c.city}</option>)}
    </select>
  )
}
