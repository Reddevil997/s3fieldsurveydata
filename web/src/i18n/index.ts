// UI strings in English, Hindi and Telugu. Add keys here; never hardcode business values.
import { useSession } from '../lib/session'

const en = { app: 'Field Survey', login: 'Log in', username: 'Username', password: 'Password', logout: 'Log out', loading: 'Loading…', unsynced: 'Unsynced items', change_password: 'Change password', current_password: 'Current password', new_password: 'New password', confirm_password: 'Repeat new password', passwords_differ: 'The two new passwords do not match.', password_changed: 'Password changed.', must_change_intro: 'Please choose your own password before you continue.', back: 'Back' }
type Dict = typeof en
const hi: Dict = { app: 'फ़ील्ड सर्वे', login: 'लॉग इन', username: 'उपयोगकर्ता नाम', password: 'पासवर्ड', logout: 'लॉग आउट', loading: 'लोड हो रहा है…', unsynced: 'असिंक आइटम', change_password: 'पासवर्ड बदलें', current_password: 'मौजूदा पासवर्ड', new_password: 'नया पासवर्ड', confirm_password: 'नया पासवर्ड दोबारा', passwords_differ: 'दोनों नए पासवर्ड मेल नहीं खाते।', password_changed: 'पासवर्ड बदल गया।', must_change_intro: 'आगे बढ़ने से पहले अपना पासवर्ड चुनें।', back: 'वापस' }
const te: Dict = { app: 'ఫీల్డ్ సర్వే', login: 'లాగిన్', username: 'వినియోగదారు పేరు', password: 'పాస్‌వర్డ్', logout: 'లాగ్ అవుట్', loading: 'లోడ్ అవుతోంది…', unsynced: 'సమకాలీకరించని అంశాలు', change_password: 'పాస్‌వర్డ్ మార్చండి', current_password: 'ప్రస్తుత పాస్‌వర్డ్', new_password: 'కొత్త పాస్‌వర్డ్', confirm_password: 'కొత్త పాస్‌వర్డ్ మళ్ళీ', passwords_differ: 'రెండు కొత్త పాస్‌వర్డ్‌లు సరిపోలలేదు.', password_changed: 'పాస్‌వర్డ్ మార్చబడింది.', must_change_intro: 'కొనసాగించే ముందు మీ స్వంత పాస్‌వర్డ్ ఎంచుకోండి.', back: 'వెనక్కి' }
export const dictionaries = { en, hi, te }

export function useT() {
  const { me } = useSession()
  const lang = (localStorage.getItem('fs.lang') as keyof typeof dictionaries) || me?.user.preferred_language || 'en'
  return (k: keyof Dict) => dictionaries[lang]?.[k] ?? en[k]
}
