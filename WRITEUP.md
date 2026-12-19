# Sardi Saathi: a winter phone call for people without a smartphone

[Demo video](https://youtu.be/rBg_fnNn2HI) · [Live site](https://main.d3gengjvsht01z.amplifyapp.com) · [Code](https://github.com/GamerxD01/sardi-saathi)

## The problem

Delhi's winter is three crises at once: cold, smog and fog.

- **Cold.** An NGO, the Centre for Holistic Development, counted 474 deaths of homeless people in Delhi between 15 November 2024 and 10 January 2025. The National Human Rights Commission [took notice](https://nhrc.nic.in/media/press-release/nhrc-india-takes-suo-motu-cognisance-the-reported-death-474-homeless-persons-within-a-span-56-days-during-this-winter-season-in-delhi).
- **Empty beds.** On the night of 18 December 2026, 248 of Delhi's shelters reported 9,976 free beds between them, counted shelter by shelter from the [board's public report](https://www.delhishelterboard.in/occupancy-report/).
- **Smog.** CAQM ordered GRAP Stage III on 6 November 2026 and lifted it on 17 November. Stage II has stayed in force since.

The data is public. The people hit hardest often have only a keypad phone.

## What it does

Sardi Saathi reads the data every morning and evening and phones people in Hindi.

| Call | When | What it says |
|---|---|---|
| Dadi call | 7 am | today's cold, fog and air. Two missed calls ring the family |
| Bed call | 6 pm on cold or foggy nights | the nearest shelter with free beds, how far and which way |
| Helper call | 7 pm on cold or foggy nights | the coldest areas and shelters with space; next morning it asks how many people were helped |
| Kal Ka GRAP | 8 pm | tomorrow's likely pollution stage and what it means for your car or your child's school |
| Angithi call | 9 pm on cold nights | why a coal brazier must not burn in a closed room |

The calls are real. On 19 December at 7:21 pm the pollution call rang a phone, spoke, and took a key press that came back to AWS through API Gateway. That call is in the demo video.

Anyone can take a call on the site: a keypad phone rings, and the real Hindi voice reads today's live data, with English subtitles.

Each family gets a private page with every call's result, and the map sets a week of empty beds beside night temperatures.

## How it works

EventBridge Scheduler starts Lambda readers for weather, air, shelters and the GRAP stage. At call time a Strands agent calls tools over that stored data and writes a short Hindi script. Code checks every number in it. Polly speaks it, S3 holds the MP3 and Twilio rings the phone. Each key press comes back through API Gateway. Every step is stored with its time, and a [page for judges](https://main.d3gengjvsht01z.amplifyapp.com/#/pipeline) plays it back.

## Where AWS fits

SAM deploys everything. Scheduler, Lambda, DynamoDB, S3 and API Gateway run it. Polly speaks each call. Bedrock's Nova 2 Lite is the first choice to write it (see below). Amazon Location gives walking distances and the map. Amplify hosts the site. SNS e-mails failures, severe air or fog, and missed calls.

### A writer that can be swapped

The Strands agent asks Amazon Nova 2 Lite first on every call. Bedrock isn't open to this AWS account yet (we asked, and AWS declined for now), so today the same agent, with the same tools, runs on NVIDIA's open Nemotron models. Behind both sits a fixed Hindi script filled with the same live data, so a call can still go out. Each call's record shows who wrote it, and Nova takes over with no code change the moment access opens.

## Data and honesty

- **The agent can't slip in a number.** Every number must match a tool result, in the same unit, and must be listed as a fact. Beds are always spoken as a count from a given night, never as free now. A script that fails is thrown away.
- **Forecasts are called likely.** The calls always say that the order is CAQM's.
- **We score ourselves in public.** Every evening's forecast is checked against CAQM's order the next day. We also ran it over 65 past days and published every one, hits and misses, beside the simple guess it has to beat, on the [scorecard](https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard). What we learned now sets how sure each call sounds.
- **Missing stays missing.** A shelter that hasn't reported is left out, not guessed.
- **Privacy.** Phone numbers are shown only as their last 2 digits. No name, number or map position ever reaches a model. The shelter report lists staff phone numbers; we remove them before storing it.
- **Consent.** Only allowlisted numbers can be rung, and 9 stops all calls. The daily schedule prepares every script and recording, and rings phones only when live calling is switched on.

## Results so far

- **Real calls, end to end.** On 19 December a Dadi call and a pollution call each rang a real phone and played in full, with AI-written scripts that passed the number check. The pollution call also took a key press and answered it.
- **First live forecast: right.** Stage II for 19 December was committed at 23:56 on 18 December, before that day began. Stage II was in force. Later nights are on the live [scorecard](https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard).
- **Running on AWS now:** 14 Lambda functions, 19 schedules and 6 DynamoDB tables, with 131 automated tests behind them.

## AI tools used

- **Claude (Anthropic)** wrote most of the code, tests and documents from my plan and under my direction, and inspected the live data sources using Firecrawl.
- **ElevenLabs** spoke the narration of the demo video. Claude also built the video's motion graphics and music in code.
- The product itself uses NVIDIA Nemotron 3 Ultra and Nemotron 3.5 Super (through NVIDIA's free trial API), Amazon Polly, and Amazon Nova 2 Lite once Bedrock access opens.

## What's next

More cities, frost calls for farmers, and more languages.
