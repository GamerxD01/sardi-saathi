# Sardi Saathi (सर्दी साथी)

**Sardi Saathi reads Delhi's live winter data and phones people in Hindi: how cold it is, how bad the air is, and where a bed is free tonight. Any keypad phone will do.**

- Video: _add the YouTube link_
- Live site: _add the Amplify link printed by `scripts/deploy_site.sh`_

![Architecture](docs/architecture.png)

```mermaid
flowchart LR
  S[Open-Meteo, OpenAQ, shelter board, CAQM via PIB] --> R[Lambda readers]
  E[EventBridge Scheduler] --> R & D[Dispatcher]
  R --> DB[(DynamoDB, S3)]
  D --> C[Dialler] --> B[Nova 2 Lite with Strands] --> G{Number check}
  DB --> B
  G -->|pass, or fixed script| P[Polly] --> T[Twilio] --> K((Keypad phone))
  K -->|key press| A[API Gateway] --> DB --> W[Amplify site]
```

## The four calls

| Call | Who | When (IST) | Says | Keys |
|---|---|---|---|---|
| Dadi call | grandparents, registered by family | 7:00 am daily | today's low, fog, AQI, GRAP stage in force, one tip | 1 I'm fine, 2 repeat. Two missed calls, ten minutes apart, ring the family |
| Bed call | people who need a bed tonight | 6:00 pm, cold or foggy nights | nearest shelter with free beds, distance, direction | 1 repeat, 2 next shelter |
| Helper call | volunteers, NGO workers | 7:00 pm, cold or foggy nights | coldest areas, shelters with space nearby | 1 I'll do a round. At 7:15 next morning: type how many people you helped |
| Kal Ka GRAP | car owners, parents | 8:00 pm daily | tomorrow's likely GRAP stage, how sure, what it means for them | 1 repeat, 2 remind me at 7 am |

Pressing 9 in any call stops all further calls (99 in the morning count, where 9 could mean nine people).

## It checks itself

- **Numbers:** code compares every number in the agent's script with what the tools returned, including its unit. If one doesn't match, a fixed Hindi script is used instead, and the log says so.
- **Forecasts:** each evening's GRAP forecast is stored and scored the next evening against the stage CAQM has in force. Misses stay on the scorecard.
- **Shelters:** helpers' counts sit beside the change in night occupancy that the shelter board publishes the next day.

## How it fits the Winter Hacks ideas

It joins three of them: **Clear Air Window** (smog-aware choices), **Blanket Run** (shelters and volunteers) and **Fog Mode** (warnings before trouble).

## AWS services and what each one does

| Service | Job |
|---|---|
| AWS SAM (open source) | defines and deploys the stack from `template.yaml` |
| EventBridge Scheduler | data reads, the call runs, and one-off retries and reminders, in Indian time |
| Lambda (Python 3.12) | readers, forecast, agent, dialler, Twilio webhooks, site API |
| Bedrock: Amazon Nova 2 Lite, with Strands Agents | calls the tools and writes each Hindi script; second reader on official GRAP titles |
| Polly (Kajal, neural, hi-IN) | the voice |
| DynamoDB | people, snapshots, shelters, GRAP log, calls with full traces, rounds |
| S3 | MP3s (deleted after 2 days), raw shelter report (staff contacts removed), compact shelter file |
| API Gateway HTTP API | Twilio webhooks and site API |
| Amazon Location Service | map tiles, walking distance to shelters, positions the shelter board doesn't give |
| Amplify Hosting | the website |
| SSM Parameter Store | secrets and the dry-run switch |
| SNS, CloudWatch Logs | failure e-mails; logs kept 3 days |

## Set it up

You need the AWS CLI (signed in), the SAM CLI, Node 20+, Python 3.12 (or Docker) and a Twilio number. On Windows use Git Bash.

1. `git clone https://github.com/GamerxD01/sardi-saathi && cd sardi-saathi`
2. `scripts/set_secrets.sh` asks for the Twilio, OpenAQ and WAQI values and the numbers that agreed to be called.
3. `ALERT_EMAIL=you@example.com scripts/deploy.sh`, then confirm the e-mail from SNS.
4. `scripts/first_run.sh` reads every source once and prints one real row per table.
5. `scripts/deploy_site.sh`, then register a person on the site.
6. `scripts/call_now.sh people` shows IDs; `scripts/call_now.sh <id> dadi` makes a dry run. See it on the Pipeline page.
7. `scripts/call_now.sh dry-run off` allows real calls, only to numbers on the allowlist.
8. `scripts/verify.sh` runs every check. `scripts/pause_all.sh` stops all schedules.

## Cost guardrails

No servers, VPC, NAT or provisioned capacity. MP3s expire after 2 days and logs after 3. Dry run is on by default. `scripts/cost_check.sh` shows the month so far. Phone calls are billed by Twilio, not AWS.

## Limits, plainly

- The GRAP forecast uses the CAMS global model (about 45 km), corrected with the last day's readings from Delhi's monitors. It says "likely". Only CAQM orders a stage.
- A stage tends to stay in force for days or weeks, so a few right nights don't prove skill.
- Free beds come from the last night the shelter reported. A bed may have gone by the time someone arrives.
- A shelter is skipped unless both of its last two nights were reported, and shelters kept for women, families or treatment aren't offered to others.
- CAQM's site can't be read by a program, so the stage comes from CAQM's press releases on PIB. If the rule and the model disagree on a title, nothing changes and an e-mail asks for a person.

## Data credits

Weather and CAMS air-quality forecasts: [Open-Meteo](https://open-meteo.com/), CC BY 4.0, with CAMS data from Copernicus. Station readings: [OpenAQ](https://openaq.org/) and [WAQI](https://aqicn.org/), from CPCB and other monitors. Shelters: [Delhi Urban Shelter Improvement Board](https://www.delhishelterboard.in/occupancy-report/). GRAP schedule and orders: [CAQM](https://caqm.nic.in/), through [PIB](https://www.pib.gov.in/). Cross-checked by eye with [IITM's Air Quality Early Warning System](https://ews.tropmet.res.in/).

Code: MIT licence.
