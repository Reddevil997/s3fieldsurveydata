# Quick guide for admins and surveyors

The app is a web page. Open the server address (for example `https://survey.example.com`) in Chrome on
Android or Safari on iPhone. On a phone, use "Add to Home screen" so it opens like an app.
The language can be English, Hindi or Telugu. It follows each user's preferred language.

## Admin, Assistant Admin and Superroot

You land on **Dashboard** after logging in. The menu on the left has:

| Screen | What you do there |
|---|---|
| Dashboard | Surveys today, surveyors checked in now, active projects. |
| Users | Create, edit, deactivate or delete Admins, Assistant Admins and Surveyors, and reset passwords. All three admin roles can do this. A temporary password is generated; the person chooses their own at their next login. Deactivating signs the person out at once. |
| Projects | Create a project (brief, target audience, goals), upload tagged documents, assign surveyors, see progress per surveyor. |
| Questionnaires (inside a project) | Build questions in the visual builder or as JSON, press **Validate**, then save a draft. |
| Approvals | Approve a draft questionnaire. Surveyors only see approved versions. Once used by surveys a version is frozen, so changes become a new version. |
| Surveys | Every submitted survey with answers, location, flags, recordings, transcripts and the Field Insights thread. You can reply to a surveyor's insights and mark them reviewed. |
| Team | Each surveyor's surveys today, this week and in total against the daily and weekly targets (set by Superroot in Settings), valid, flagged and rejected surveys, days and hours in the field, first and last check-in, and a ranking: most valid surveys first, then fewer rejected, then more hours. Filter by dates and project. |
| Attendance | Daily log of check-in and check-out time and place (map link), hours and surveys per surveyor, with a per-surveyor summary (days present, total hours, days they forgot to check out). Export to Excel (with a Summary sheet) or CSV for stipend and attendance records. |
| Map | Live position of every checked-in surveyor, their trail for a day, and the ground covered. |
| Exports | Create an Excel or CSV export for a project and date range, then download it. |
| Audit log | Who changed what and when (Superroot). |
| Settings | Superroot only: location interval, live map refresh, check-out hour, timezone, languages, password and lockout rules, speech-to-text provider and key, upload limits. Changes apply at once. |
| Connect Claude | The connector address and step-by-step instructions for adding the app to your Claude. |

**Your own password:** use **Change password** at the top of the screen. After an admin resets it, the app asks
you to choose a new one before anything else.

### Using Claude with the app

Admins add the app as a custom connector in their own Claude app and sign in with their app
username and password. Claude can then read projects, documents and survey results, draft questionnaires
and write respondent impressions. Claude cannot approve, submit or delete anything; you approve its drafts
in **Approvals**. Setup steps: [CLAUDE_CONNECTOR.md](CLAUDE_CONNECTOR.md).

## Surveyor

1. **Log in** with the username and password your admin gave you. Allow location when the phone asks.
   You only need to allow it once.
2. On **Today**, tap **Check-in** at the start of the day. Your location is shared while the app is open.
3. Under **Projects**, pick a project and start a survey. Answer the questions. You can also record the
   conversation with the respondent.
4. Submit the survey. If there is no signal, it is kept safely on the phone and sent automatically when
   the connection comes back. The **Unsynced items** count shows what is still waiting. Do not log out or
   clear the browser while that count is above zero.
5. Open **Field Insights** on any survey to add your own analysis as text, a voice note (turned into text),
   or chat-style entries, with photos and documents attached. You can edit them later.
6. **Submissions** lists everything you sent today and whether it has reached the server.
7. Tap **Check-out** at the end of the day. If you forget, the day closes automatically at night.

## Good to know

- Transcripts of recordings need a speech-to-text provider set in `.env` (`FS_STT_PROVIDER`). With it set to
  `none`, recordings are stored but not transcribed.
- Location is only collected while the app is open on the phone. Browsers do not allow tracking in the
  background.
