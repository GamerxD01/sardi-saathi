<p align="center"><img src="docs/banner.svg" alt="Sardi Saathi: on a cold night, a phone call that knows the way. A keypad phone rings and shows the five daily calls in Hindi." width="100%"></p>

<p align="center">
<a href="https://youtu.be/rBg_fnNn2HI"><b>Demo video</b></a> &nbsp;·&nbsp;
<a href="https://main.d3gengjvsht01z.amplifyapp.com"><b>Live site</b></a> &nbsp;·&nbsp;
<a href="https://main.d3gengjvsht01z.amplifyapp.com/#/map"><b>Tonight's map</b></a> &nbsp;·&nbsp;
<a href="WRITEUP.md"><b>Writeup</b></a>
</p>

<p align="center">For judges and developers, not in the site's menu:
<a href="https://main.d3gengjvsht01z.amplifyapp.com/#/pipeline">how each call was made</a> &nbsp;·&nbsp;
<a href="https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard">how our forecasts scored</a>
</p>

<p align="center">
<img alt="Built on AWS SAM" src="https://img.shields.io/badge/AWS-SAM%20%C2%B7%20Lambda%20%C2%B7%20Bedrock%20%C2%B7%20Polly-ffb81c?style=flat-square&labelColor=10233a">
<img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-0a5a86?style=flat-square&labelColor=10233a">
<img alt="131 tests passing" src="https://img.shields.io/badge/tests-131%20passing-0b6e5f?style=flat-square&labelColor=10233a">
<img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-465568?style=flat-square&labelColor=10233a">
</p>

# 11,181 beds were empty that night

On 17 December 2026, 284 of Delhi's night shelters reported room for 17,714 people. 6,856 came. The [figures are public](https://www.delhishelterboard.in/occupancy-report/), on a web page. Someone sleeping outside with a keypad phone will never see them.

**Sardi Saathi (सर्दी साथी, "winter companion") reads Delhi's live winter data morning and evening, and phones the people it matters to, in Hindi.** There is nothing to install and nothing to read.

## Watch the demo (2:43)

<p align="center"><a href="https://youtu.be/rBg_fnNn2HI"><img src="docs/screens/demo-video.jpg" alt="Watch the demo video: 9,976 empty beds. Now the phone rings." width="720"></a></p>

It includes a real call to a real phone, from 19 December 2026.

## What a call sounds like

Written by the system at 1:07 am on 19 December 2026, from that night's data:

> **नमस्ते, सर्दी साथी से बोल रही हूँ। आपके सबसे पास का रैन बसेरा है Gali Borian, Ajmere Gate। यह दक्षिण-पश्चिम की तरफ़ क़रीब 0.6 किलोमीटर दूर है। सबसे ताज़ा गिनती में वहाँ 102 बिस्तर ख़ाली थे।**
>
> *Hello, this is Sardi Saathi. The night shelter nearest to you is Gali Borian, Ajmere Gate. It is about 0.6 km to the south-west. By the latest count it had 102 beds free.*

## Five calls a day

| | Call | Who gets it | What it says | Keys |
|---|---|---|---|---|
| **7 am** | **Dadi call** | grandparents, registered by family | today's low, fog, air and the GRAP stage in force, with one tip | `1` I'm fine `2` repeat |
| **6 pm** | **Bed call** | people who need a bed tonight | the nearest shelter with space, how far and which way | `1` repeat `2` next shelter |
| **7 pm** | **Helper call** | volunteers and NGO workers | where it will be coldest, and which shelters have room | `1` I'll do a round |
| **8 pm** | **Kal Ka GRAP** | car owners and parents | tomorrow's likely pollution stage, how sure we are, and what it means for their car or school | `1` repeat `2` remind me at 7 am |
| **9 pm** | **Angithi call** | the same grandparents | tonight's low, and why a coal brazier must not burn in a closed room | `1` understood `2` repeat |

- Two missed Dadi calls, ten minutes apart, and **the family's phone rings**.
- The 6 pm and 7 pm calls go out on cold or foggy nights, the 9 pm call on cold ones.
- At 7:15 the next morning, helpers are asked how many people they helped. They type the number.
- Pressing `9` in any call stops them all (`99` in the morning count, where 9 could mean nine people).

## See it

| Tonight's map | Cold against empty beds |
|---|---|
| ![Map of Delhi with shelters coloured by free beds and live air quality per district](docs/screens/map.jpg) | ![Empty beds and night temperature from 12 to 17 December 2026](docs/screens/week.jpg) |
| **For judges: every call, step by step** | **Nothing to learn** |
| ![The pipeline page showing each recorded step of one call](docs/screens/pipeline.jpg) | ![The home page with a keypad phone](docs/screens/home.jpg) |

The chart is the whole problem in one picture: between 12 and 16 December the nights got 3.5°C colder, and the number of empty beds hardly moved.

### Take the call yourself

Open the [site](https://main.d3gengjvsht01z.amplifyapp.com) and press **Hear today's call**. A keypad phone rings; answer it, listen, press a key. It is the real Hindi voice with today's live data for any of Delhi's 11 districts, with English subtitles, and no number needed. Every recording goes through the same agent, checks and voice as a phone call, and is remade after each call run.

**Or have your own phone ring.** On the Register page, *Test call now* places one real call straight away. We run on Twilio's free trial, which rings only numbers verified beforehand, so any other number is offered the browser version instead. Limits protect the trial minutes and the people on the list: 90 seconds between calls, 6 a day per number, 15 a day and 45 in all, and each call ends by itself within about a minute.

The public site has three pages: **Home**, **Register** and **Map**, in Hindi and English. Each family also gets a private page with the result of every call to their grandparent. It shows no name and no number.

## It checks itself

**No made-up number gets spoken.** Every number in the AI's script must match something a tool returned, in the same unit. If one doesn't, the script is thrown away and the next model tries; if none passes, a fixed Hindi script is used. The check also rejects beds spoken of as free *now* (we only know the last count), forecasts spoken as certain, and any promise that school will run as normal.

For example, from the test suite:

```text
agent writes   "... एक्यूआई 412 होगा"        (the AQI will be 412)
tools returned  stage 2, AQI 316
number check    412 is not in any tool result  ->  script is thrown away, reason is logged
```

**Forecasts are marked in public.** Each evening's GRAP forecast is saved, then scored the next evening against the stage CAQM actually has in force. Misses stay on the [scorecard](https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard).

**And tested on the past.** We ran the same forecast code over 65 past days (15 October to 18 December 2026) against CAQM's orders. It was right on 49 days. Simply saying "same as today" would have been right on 61, because stages rarely change. What ours added was a day's warning of 2 of the 4 real changes, with 14 false alarms. So a forecast of a change is now always spoken as *low confidence*. Every day is in [`backtest.json`](src/data/backtest.json) and on the [scorecard](https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard).

**Help is measured against official counts.** What helpers report sits beside the change in shelter occupancy that the board publishes the next day.

## How it works

![Architecture: public sources are read by Lambda into DynamoDB and S3, an AI agent writes a script, a number check passes it, and the dialler rings a keypad phone](docs/architecture.png)

<details>
<summary><b>The same thing as a flowchart</b></summary>

```mermaid
flowchart LR
  S[Open-Meteo, OpenAQ, shelter board, CAQM via PIB] --> R[Lambda readers]
  E[EventBridge Scheduler] --> R & D[Dispatcher]
  R --> DB[(DynamoDB, S3)]
  D --> C[Dialler] --> B[Strands agent: Nova 2 Lite, or Nemotron] --> G{Number check}
  DB --> B
  G -->|pass, or fixed script| P[Polly] --> T[Twilio] --> K((Keypad phone))
  K -->|key press| A[API Gateway] --> DB --> W[Amplify site]
```
</details>

### What each AWS service does

| Service | Job |
|---|---|
| AWS SAM (open source) | defines and deploys the stack from `template.yaml` |
| EventBridge Scheduler | data reads, the call runs, and one-off retries and reminders, in Indian time |
| Lambda (Python 3.12) | readers, forecast, agent, dialler, Twilio webhooks, site API |
| Bedrock: Amazon Nova 2 Lite, with Strands Agents | first choice for calling the tools and writing each Hindi script; second reader on official GRAP titles |
| Polly (Kajal, neural, hi-IN) | the voice |
| DynamoDB | people, snapshots, shelters, GRAP log, calls with full traces, rounds |
| S3 | MP3s (deleted after 2 days), raw shelter report (staff contacts removed), compact shelter file |
| API Gateway HTTP API | Twilio webhooks and site API |
| Amazon Location Service | map tiles, walking distance to shelters, positions the shelter board doesn't give |
| Amplify Hosting | the website |
| SSM Parameter Store | secrets and the dry-run switch |
| SNS, CloudWatch Logs | e-mails for failures, severe air or fog, and two missed calls; logs kept 3 days |

### What runs today, and one AWS account limit (19 December 2026)

- **Live:** data readers, forecast, voice, schedules, site, and dry runs of every call type.
- **Bedrock is refused by our AWS account.** The agent tries Amazon Nova 2 Lite first on every call, but AWS currently answers "Operation not allowed". It is not a region or model problem: all 15 regions open to this account that offer the model gave the same answer, and so did AWS's own starter example with another model. We asked AWS to raise the limit, and AWS declined for now.
- **So today NVIDIA's open Nemotron models write the scripts.** The same Strands agent, with the same tools and the same checks, runs on [Nemotron 3 Ultra](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b), then [Nemotron 3.5 Super](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b), on NVIDIA's free trial API. That API is for evaluation and records what it is sent, so the models never get a name, phone number or map position.
- **If no model passes the check,** the call uses a fixed Hindi script filled with the same live data. The [call record page](https://main.d3gengjvsht01z.amplifyapp.com/#/pipeline) shows which one wrote each call.

## Built for Winter Hacks

It joins three of the ideas the organisers suggested: **Clear Air Window** (smog-aware choices), **Blanket Run** (shelters and volunteers) and **Fog Mode** (warnings before trouble).

## Run your own

You need the AWS CLI (signed in), the SAM CLI, Node 20+, Python 3.12 (or Docker) and a Twilio number. On Windows use Git Bash.

```bash
git clone https://github.com/GamerxD01/sardi-saathi && cd sardi-saathi
scripts/set_secrets.sh                                # Twilio, OpenAQ, and the numbers that agreed to be called
ALERT_EMAIL=you@example.com scripts/deploy.sh         # then confirm the e-mail from SNS
scripts/first_run.sh                                  # reads every source once and prints one real row per table
scripts/deploy_site.sh                                # publishes the website
```

<details>
<summary><b>Make a call, check everything, stop everything</b></summary>

| Command | What it does |
|---|---|
| `scripts/call_now.sh people` | lists registered people by ID, numbers masked |
| `scripts/call_now.sh <id> dadi` | makes one call; a dry run unless you switched that off |
| `scripts/call_now.sh dry-run off` | allows real calls, only to numbers on the allowlist |
| `scripts/verify.sh` | tests, secret scan and live checks |
| `scripts/cost_check.sh` | this month's spend so far |
| `scripts/pause_all.sh` | stops all daily schedules |
</details>

**Built to stay small:** no servers, VPC, NAT or provisioned capacity. Audio is deleted after 2 days and logs after 3. Phone calls are billed by Twilio, not AWS.

## Privacy and consent

- Only numbers on an allowlist, whose owners agreed, can be rung. Dry run is on by default.
- Numbers are shown only as their last 2 digits, and never reach the AI model.
- The shelter report lists staff phone numbers. They are removed before anything is stored.

## Limits, plainly

- The GRAP forecast uses the CAMS global model (about 45 km), corrected with the last day's readings from Delhi's monitors. It says "likely". Only CAQM orders a stage.
- A stage tends to stay in force for days or weeks, so a few right nights don't prove skill.
- Free beds come from the last night the shelter reported. A bed may have gone by the time someone arrives.
- A shelter is skipped unless both of its last two nights were reported, and shelters kept for women, families or treatment aren't offered to others.
- CAQM's site can't be read by a program, so the stage comes from CAQM's press releases on PIB. If the rule and the model disagree on a title, nothing changes and an e-mail asks for a person.

Need a shelter in Delhi now? The shelter board's free helpline is [**14461**](https://delhishelterboard.in/main/?page_id=3346). In an emergency, call **112**.

## Data credits

Weather and CAMS air-quality forecasts: [Open-Meteo](https://open-meteo.com/), CC BY 4.0, with CAMS data from Copernicus. Station readings: [OpenAQ](https://openaq.org/) and [WAQI](https://aqicn.org/), from CPCB and other monitors. Shelters: [Delhi Urban Shelter Improvement Board](https://www.delhishelterboard.in/occupancy-report/). GRAP schedule and orders: [CAQM](https://caqm.nic.in/), through [PIB](https://www.pib.gov.in/). Cross-checked by eye with [IITM's Air Quality Early Warning System](https://ews.tropmet.res.in/).

## Licence

[MIT](LICENSE). Built by [Chandra Prakash](https://github.com/GamerxD01) for Winter Hacks 2026.
