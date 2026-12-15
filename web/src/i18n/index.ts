// UI strings in English, Hindi and Telugu. Add keys here; never hardcode business values.
import { useSession } from '../lib/session'

const en = { app: 'Field Survey', login: 'Log in', username: 'Username', password: 'Password', logout: 'Log out', loading: 'Loading…', unsynced: 'Unsynced items' }
type Dict = typeof en
const hi: Dict = { app: 'फ़ील्ड सर्वे', login: 'लॉग इन', username: 'उपयोगकर्ता नाम', password: 'पासवर्ड', logout: 'लॉग आउट', loading: 'लोड हो रहा है…', unsynced: 'असिंक आइटम' }
const te: Dict = { app: 'ఫీల్డ్ సర్వే', login: 'లాగిన్', username: 'వినియోగదారు పేరు', password: 'పాస్‌వర్డ్', logout: 'లాగ్ అవుట్', loading: 'లోడ్ అవుతోంది…', unsynced: 'సమకాలీకరించని అంశాలు' }
export const dictionaries = { en, hi, te }

export function useT() {
  const { me } = useSession()
  const lang = (localStorage.getItem('fs.lang') as keyof typeof dictionaries) || me?.user.preferred_language || 'en'
  return (k: keyof Dict) => dictionaries[lang]?.[k] ?? en[k]
}
