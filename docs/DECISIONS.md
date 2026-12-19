# Decisions, and where reality differed from the plan

Everything here was checked against the live source on 18 December 2026.

| Plan | What we found | What we did |
|---|---|---|
| GRAP rules from the 2023 revision | CAQM revised the schedule on 29.09.2026. AQI bands are unchanged. Vehicle limits now include Sonipat, and classes go hybrid, not online only | Rules quoted from the [current schedule](https://caqm.nic.in/FileUploadDomain/WebsiteDocument/GRAP/GRAP%20Schedule/01fcdebf-83e1-4cfe-bc0c-d0b1470a4d4e.pdf) |
| "Stage II on 7 December" as a hook | CAQM's order list has no December order. Stage II was ordered on 2 November and has stayed in force; Stage III ran 6 to 17 November | Line dropped |
| 474 deaths "between 15 Dec and 10 Jan" | The NGO's own table and NHRC's "56 days" mean 15 November to 10 January | Dates corrected |
| About 190 shelters, about 8,000 free beds | 383 listed, 284 reported on 17 December | 11,181, counted only over shelters that reported |
| Read the stage from caqm.nic.in | The site is a JavaScript app with an encrypted API | CAQM's releases on PIB, with a manual override |
| Geocode shelter names | Each shelter's page gives official coordinates (with the lat and lng labels swapped), its revenue district and its purpose | Read once, one page a second; Amazon Location only fills gaps |
| MP3 links valid for 48 hours | A link signed by a Lambda role stops working when the role's session ends, long before that | Signed for 15 minutes at the moment Twilio asks |
| GRAP forecast at 20:00 | The GRAP call also starts at 20:00 | Forecast at 19:45 |
| Stage follows the AQI band | CAQM keeps a stage on well after the air leaves the band (III was lifted at AQI 204) | We forecast the stage likely to be *in force*. A stage is only forecast to lift, one step, when the corrected AQI is 100 points below it. The plain band is stored too |
| CAMS used as it is | It reads well below Delhi's monitors | Scaled by the last 24 hours at the monitors (limited to 0.5 to 3 times); with no monitors, confidence drops a level |
| The last column is last night | The board opens a blank column at midnight and fills it through the day | The headline uses the newest night that most shelters have reported; a shelter's own newer figure is used as soon as it arrives |
| A geocoded name can be trusted | Some matches were up to 27 km off ("Old Yamuna Bridge 3") | Positions more than 10 km from the shelter's district centre (16 km for the board's own) are dropped |
| WAQI as a fallback | It publishes the US index, not concentrations | Converted back to µg/m³ first |
| 9 stops calls everywhere | In the morning count, 9 can mean nine people | 99 stops calls there |
| Angithi call written by the agent | This is safety advice: carbon monoxide from a brazier in a closed room kills | Always the fixed script, and judged by the person's own district |
| Chart of empty beds against cold | Different shelters report on different nights, so plain totals can't be compared | Only shelters that reported every night are counted |
| CPCB readings through data.gov.in | OpenAQ gives the same monitors with hourly history, which a 24-hour AQI needs | OpenAQ first, WAQI as the fallback |
| Anyone can be offered the nearest shelter | Some are for women, families, children or treatment | Matched to who the bed is for |
| Nova 2 Lite writes every call | AWS refuses Bedrock for this account, and declined our request | Nova is still asked first; then NVIDIA-hosted Nemotron 3 Ultra and 3.5 Super, under the same check; then the fixed script |
| Gemma 4 31B as the stand-in | NVIDIA retired its free endpoint on 24 November 2026 (it answers "410 Gone"). Qwen4 35B ran out of tokens; MiniMax M3.1 Flash and GLM 5.3 Flash timed out | Nemotron 3 Ultra and 3.5 Super, with "thinking" switched off so a script takes about 5 to 18 seconds |
| A number check is enough | In testing, models said beds "are" free from last night's count, and that school "will be normal" | The check rejects both |
| Walking distance from Amazon Location | It returns no distance unless the summary is asked for, so distances before 11:08 on 19 December were straight lines | Summary requested, with a test |
| Judges can hear a call | Only allowlisted numbers can be rung | Each call run also records the same call for all 11 districts; the home page plays it on a keypad phone. Ring, key and hang-up sounds are made in the browser |
| The forecast's own confidence can be trusted | Over 65 past days, "high" was right 1 time in 9, because it meant "far from a band edge", not "likely to happen" | A forecast of a change is always low confidence. The rule that picks the stage was not retuned on those days |
| Twilio signs every request | Its trial reads our TwiML through its own proxy, unsigned, and cannot follow a relative address | Signed requests are checked as before. An unsigned one needs a secret made for that one call, plus our account ID; key presses get the full address |
| Twilio's `TimeLimit` caps a call | The trial refuses the setting | Our own code keeps the time: no repeat is started that would run past about a minute on a test call |

**Number words.** The guardrail rejects numbers written as Hindi words, except एक and दो on their own, which are also everyday words ("a", "give"). With a unit after them they are rejected too.

**Registration replies.** The site gives the same answer whether a number is new, already registered or has opted out, so nobody can use the form to look people up. A number that pressed 9 can't be added again from the site. A repeat sign-up gets a family-page link of the same shape that shows nothing, for the same reason.

**Encryption.** DynamoDB encrypts every table at rest by default with a key AWS owns, at no cost.

**District names.** We use the 11 revenue districts that the shelter board uses. The points are set by hand; `scripts/check_districts.py` compares them with Amazon Location.

Confirmed after deploying on 19 December 2026: PIB, the shelter board and Open-Meteo all answer requests from AWS in Mumbai.

## Not yet confirmed on live systems

- WAQI responses: written from its documentation. OpenAQ is confirmed: 11 of 11 districts on 19 December 2026.
- Nova's Hindi, and Polly's reading of English shelter names. Listen to all four dry-run MP3s before filming.
