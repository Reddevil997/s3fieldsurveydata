// UI strings for the surveyor screens in English, Hindi and Telugu.
// Kept here (not in src/i18n) so the admin and surveyor workstreams do not edit the same file.
import { useSession } from '../../lib/session'

const en = {
  today: 'Today', projects: 'My projects', submissions: 'My submissions', insights: 'Field Insights',
  start_day: 'Start day', end_day: 'End day', checked_in_at: 'Checked in at', checked_out_at: 'Day ended at',
  not_checked_in: 'You have not started your day yet.', start_day_hint: 'Starting your day asks for location permission once. Your location is recorded while the app is open.',
  getting_location: 'Getting your location…', location_denied: 'Location permission is blocked. Allow location for this site in your browser settings, then try again.',
  location_unavailable: 'Could not get your location. Move to an open area and try again.',
  location_ok: 'Location on', location_off: 'Location off', accuracy: 'accuracy',
  confirm_end_day: 'End your work day now?',
  no_projects: 'No projects are assigned to you yet.', start_survey: 'Start survey', target: 'Target',
  offline_copy: 'Showing the copy saved on this device.', online: 'Online', offline: 'Offline',
  unsynced: 'Waiting to sync', rejected: 'Rejected', last_sync: 'Last sync', never: 'never', sync_now: 'Sync now',
  no_questionnaire: 'This project has no approved questionnaire yet.', questionnaire_offline: 'The questionnaire is not saved on this device yet. Open it once while online.',
  respondent: 'Respondent', language: 'Language', next: 'Next', back: 'Back', submit: 'Submit survey', review: 'Review',
  required: 'Please answer this question.', too_small: 'The value is too small.', too_large: 'The value is too large.', too_many: 'Too many options selected.',
  record_interview: 'Record interview', stop_recording: 'Stop recording', recording: 'Recording', recorded: 'Recording saved',
  discard: 'Discard', retry: 'Retry', cancel: 'Cancel', save: 'Save', edit: 'Edit', delete: 'Delete', reply: 'Reply', send: 'Send',
  submitted: 'Survey saved. It will sync automatically.', add_insights: 'Add Field Insights', new_survey: 'Start another survey',
  status_pending: 'Waiting to sync', status_synced: 'Synced', status_rejected: 'Rejected',
  no_submissions: 'No surveys submitted from this device yet.', server_rejections: 'Items the server rejected',
  note: 'Note', chat: 'Chat', voice: 'Voice note', attach: 'Attach photos or files', caption: 'Caption',
  write_note: 'Write your analysis of this survey…', write_chat: 'Type a message…', record_voice: 'Record voice note',
  pending_sync: 'pending sync', edited: 'edited', transcript: 'Transcript', open_file: 'Open',
  insights_wait: 'This survey has not synced yet. Insights you add now will be sent after it syncs.',
  no_insights: 'No insights yet.', confirm_delete: 'Delete this entry?', confirm_discard: 'Remove this item from the device? It will not be sent.',
  file_too_large: 'File is too large', mic_denied: 'Microphone permission is blocked.', resume_draft: 'An unfinished survey was restored.',
  start_over: 'Start over', orphan_recording: 'A recording from an interrupted survey was found.', keep_as_insight: 'Upload',
  answers: 'Answers', flags: 'Flags',
}
type Dict = typeof en
export type SKey = keyof Dict

const hi: Dict = {
  today: 'आज', projects: 'मेरे प्रोजेक्ट', submissions: 'मेरे सबमिशन', insights: 'फ़ील्ड इनसाइट्स',
  start_day: 'दिन शुरू करें', end_day: 'दिन समाप्त करें', checked_in_at: 'चेक-इन समय', checked_out_at: 'दिन समाप्त हुआ',
  not_checked_in: 'आपने अभी अपना दिन शुरू नहीं किया है।', start_day_hint: 'दिन शुरू करने पर एक बार लोकेशन की अनुमति मांगी जाएगी। ऐप खुला रहने पर आपकी लोकेशन दर्ज होती है।',
  getting_location: 'आपकी लोकेशन ली जा रही है…', location_denied: 'लोकेशन की अनुमति बंद है। ब्राउज़र सेटिंग में इस साइट के लिए लोकेशन चालू करें, फिर दोबारा कोशिश करें।',
  location_unavailable: 'लोकेशन नहीं मिल सकी। खुली जगह पर जाकर दोबारा कोशिश करें।',
  location_ok: 'लोकेशन चालू', location_off: 'लोकेशन बंद', accuracy: 'सटीकता',
  confirm_end_day: 'क्या अभी अपना कार्य दिवस समाप्त करें?',
  no_projects: 'आपको अभी कोई प्रोजेक्ट नहीं दिया गया है।', start_survey: 'सर्वे शुरू करें', target: 'लक्ष्य',
  offline_copy: 'इस डिवाइस पर सहेजी गई कॉपी दिखाई जा रही है।', online: 'ऑनलाइन', offline: 'ऑफ़लाइन',
  unsynced: 'सिंक बाकी', rejected: 'अस्वीकृत', last_sync: 'आख़िरी सिंक', never: 'कभी नहीं', sync_now: 'अभी सिंक करें',
  no_questionnaire: 'इस प्रोजेक्ट की कोई स्वीकृत प्रश्नावली अभी नहीं है।', questionnaire_offline: 'प्रश्नावली इस डिवाइस पर सहेजी नहीं गई है। इसे एक बार ऑनलाइन खोलें।',
  respondent: 'उत्तरदाता', language: 'भाषा', next: 'आगे', back: 'पीछे', submit: 'सर्वे जमा करें', review: 'समीक्षा',
  required: 'कृपया इस प्रश्न का उत्तर दें।', too_small: 'मान बहुत छोटा है।', too_large: 'मान बहुत बड़ा है।', too_many: 'बहुत अधिक विकल्प चुने गए हैं।',
  record_interview: 'इंटरव्यू रिकॉर्ड करें', stop_recording: 'रिकॉर्डिंग रोकें', recording: 'रिकॉर्डिंग', recorded: 'रिकॉर्डिंग सहेजी गई',
  discard: 'हटाएँ', retry: 'फिर से भेजें', cancel: 'रद्द करें', save: 'सहेजें', edit: 'संपादित करें', delete: 'मिटाएँ', reply: 'जवाब दें', send: 'भेजें',
  submitted: 'सर्वे सहेजा गया। यह अपने आप सिंक होगा।', add_insights: 'फ़ील्ड इनसाइट्स जोड़ें', new_survey: 'एक और सर्वे शुरू करें',
  status_pending: 'सिंक बाकी', status_synced: 'सिंक हो गया', status_rejected: 'अस्वीकृत',
  no_submissions: 'इस डिवाइस से अभी कोई सर्वे जमा नहीं हुआ है।', server_rejections: 'सर्वर द्वारा अस्वीकृत आइटम',
  note: 'नोट', chat: 'चैट', voice: 'वॉइस नोट', attach: 'फ़ोटो या फ़ाइलें जोड़ें', caption: 'कैप्शन',
  write_note: 'इस सर्वे का अपना विश्लेषण लिखें…', write_chat: 'संदेश लिखें…', record_voice: 'वॉइस नोट रिकॉर्ड करें',
  pending_sync: 'सिंक बाकी', edited: 'संपादित', transcript: 'ट्रांसक्रिप्ट', open_file: 'खोलें',
  insights_wait: 'यह सर्वे अभी सिंक नहीं हुआ है। अभी जोड़े गए इनसाइट्स सर्वे सिंक होने के बाद भेजे जाएंगे।',
  no_insights: 'अभी कोई इनसाइट नहीं।', confirm_delete: 'यह प्रविष्टि मिटाएँ?', confirm_discard: 'इस आइटम को डिवाइस से हटाएँ? यह भेजा नहीं जाएगा।',
  file_too_large: 'फ़ाइल बहुत बड़ी है', mic_denied: 'माइक्रोफ़ोन की अनुमति बंद है।', resume_draft: 'एक अधूरा सर्वे वापस लाया गया।',
  start_over: 'फिर से शुरू करें', orphan_recording: 'रुके हुए सर्वे की एक रिकॉर्डिंग मिली।', keep_as_insight: 'अपलोड करें',
  answers: 'उत्तर', flags: 'फ़्लैग',
}

const te: Dict = {
  today: 'ఈరోజు', projects: 'నా ప్రాజెక్టులు', submissions: 'నా సమర్పణలు', insights: 'ఫీల్డ్ ఇన్‌సైట్స్',
  start_day: 'రోజు ప్రారంభించండి', end_day: 'రోజు ముగించండి', checked_in_at: 'చెక్-ఇన్ సమయం', checked_out_at: 'రోజు ముగిసింది',
  not_checked_in: 'మీరు ఇంకా మీ రోజును ప్రారంభించలేదు.', start_day_hint: 'రోజు ప్రారంభించేటప్పుడు ఒకసారి లొకేషన్ అనుమతి అడుగుతుంది. యాప్ తెరిచి ఉన్నప్పుడు మీ లొకేషన్ నమోదు అవుతుంది.',
  getting_location: 'మీ లొకేషన్ తీసుకుంటోంది…', location_denied: 'లొకేషన్ అనుమతి నిరోధించబడింది. బ్రౌజర్ సెట్టింగ్‌లలో ఈ సైట్‌కు లొకేషన్ అనుమతించి మళ్లీ ప్రయత్నించండి.',
  location_unavailable: 'లొకేషన్ దొరకలేదు. బహిరంగ ప్రదేశానికి వెళ్లి మళ్లీ ప్రయత్నించండి.',
  location_ok: 'లొకేషన్ ఆన్', location_off: 'లొకేషన్ ఆఫ్', accuracy: 'ఖచ్చితత్వం',
  confirm_end_day: 'ఇప్పుడు మీ పని దినాన్ని ముగించాలా?',
  no_projects: 'మీకు ఇంకా ఏ ప్రాజెక్టులూ కేటాయించబడలేదు.', start_survey: 'సర్వే ప్రారంభించండి', target: 'లక్ష్యం',
  offline_copy: 'ఈ పరికరంలో సేవ్ చేసిన కాపీ చూపిస్తోంది.', online: 'ఆన్‌లైన్', offline: 'ఆఫ్‌లైన్',
  unsynced: 'సింక్ కావాల్సినవి', rejected: 'తిరస్కరించబడింది', last_sync: 'చివరి సింక్', never: 'ఎప్పుడూ లేదు', sync_now: 'ఇప్పుడు సింక్ చేయండి',
  no_questionnaire: 'ఈ ప్రాజెక్టుకు ఇంకా ఆమోదించిన ప్రశ్నావళి లేదు.', questionnaire_offline: 'ప్రశ్నావళి ఈ పరికరంలో సేవ్ కాలేదు. ఒకసారి ఆన్‌లైన్‌లో తెరవండి.',
  respondent: 'ప్రతివాది', language: 'భాష', next: 'తదుపరి', back: 'వెనుకకు', submit: 'సర్వే సమర్పించండి', review: 'సమీక్ష',
  required: 'దయచేసి ఈ ప్రశ్నకు సమాధానం ఇవ్వండి.', too_small: 'విలువ చాలా తక్కువ.', too_large: 'విలువ చాలా ఎక్కువ.', too_many: 'చాలా ఎంపికలు ఎంచుకున్నారు.',
  record_interview: 'ఇంటర్వ్యూ రికార్డ్ చేయండి', stop_recording: 'రికార్డింగ్ ఆపండి', recording: 'రికార్డింగ్', recorded: 'రికార్డింగ్ సేవ్ అయింది',
  discard: 'తీసివేయండి', retry: 'మళ్లీ పంపండి', cancel: 'రద్దు', save: 'సేవ్', edit: 'సవరించండి', delete: 'తొలగించండి', reply: 'జవాబు', send: 'పంపండి',
  submitted: 'సర్వే సేవ్ అయింది. ఇది ఆటోమేటిక్‌గా సింక్ అవుతుంది.', add_insights: 'ఫీల్డ్ ఇన్‌సైట్స్ జోడించండి', new_survey: 'మరో సర్వే ప్రారంభించండి',
  status_pending: 'సింక్ కావాలి', status_synced: 'సింక్ అయింది', status_rejected: 'తిరస్కరించబడింది',
  no_submissions: 'ఈ పరికరం నుండి ఇంకా ఏ సర్వేలూ సమర్పించలేదు.', server_rejections: 'సర్వర్ తిరస్కరించిన అంశాలు',
  note: 'నోట్', chat: 'చాట్', voice: 'వాయిస్ నోట్', attach: 'ఫోటోలు లేదా ఫైళ్లు జోడించండి', caption: 'క్యాప్షన్',
  write_note: 'ఈ సర్వేపై మీ విశ్లేషణ రాయండి…', write_chat: 'సందేశం టైప్ చేయండి…', record_voice: 'వాయిస్ నోట్ రికార్డ్ చేయండి',
  pending_sync: 'సింక్ కావాలి', edited: 'సవరించబడింది', transcript: 'ట్రాన్స్‌క్రిప్ట్', open_file: 'తెరవండి',
  insights_wait: 'ఈ సర్వే ఇంకా సింక్ కాలేదు. ఇప్పుడు జోడించే ఇన్‌సైట్స్ సర్వే సింక్ అయిన తర్వాత పంపబడతాయి.',
  no_insights: 'ఇంకా ఇన్‌సైట్స్ లేవు.', confirm_delete: 'ఈ ఎంట్రీని తొలగించాలా?', confirm_discard: 'ఈ అంశాన్ని పరికరం నుండి తీసివేయాలా? ఇది పంపబడదు.',
  file_too_large: 'ఫైల్ చాలా పెద్దది', mic_denied: 'మైక్రోఫోన్ అనుమతి నిరోధించబడింది.', resume_draft: 'అసంపూర్ణ సర్వే తిరిగి తెరవబడింది.',
  start_over: 'మళ్లీ ప్రారంభించండి', orphan_recording: 'ఆగిపోయిన సర్వే నుండి ఒక రికార్డింగ్ దొరికింది.', keep_as_insight: 'అప్‌లోడ్ చేయండి',
  answers: 'సమాధానాలు', flags: 'ఫ్లాగ్‌లు',
}

const dictionaries = { en, hi, te }

export function useST() {
  const { me } = useSession()
  const lang = (localStorage.getItem('fs.lang') as keyof typeof dictionaries) || me?.user.preferred_language || 'en'
  return (k: SKey) => dictionaries[lang]?.[k] ?? en[k]
}

export function useUiLang(): string {
  const { me } = useSession()
  return localStorage.getItem('fs.lang') || me?.user.preferred_language || 'en'
}

export const fmtTime = (iso: string | number | null | undefined) =>
  iso === null || iso === undefined ? '' : new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
