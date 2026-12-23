export const usd = (amount: number) => `$${amount.toFixed(2)}`

export function when(iso: string) {
  const at = new Date(iso)
  const time = at.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  const today = at.toDateString() === new Date().toDateString()
  return `${today ? 'Today' : at.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })} ${time}`
}

export const day = (iso: string) => new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })
