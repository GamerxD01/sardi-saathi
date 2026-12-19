# Sardi Saathi: a winter phone call for people without a smartphone

## The problem

Delhi's winter is three crises at once: cold, smog and fog.

- **Cold.** An NGO, the Centre for Holistic Development, counted 474 deaths of homeless people in Delhi between 15 November 2024 and 10 January 2025. The National Human Rights Commission [took notice](https://nhrc.nic.in/media/press-release/nhrc-india-takes-suo-motu-cognisance-the-reported-death-474-homeless-persons-within-a-span-56-days-during-this-winter-season-in-delhi).
- **Empty beds.** On the night of 17 December 2026, 284 of Delhi's shelters reported 6,856 people and room for 17,714. That is 11,181 free beds, counted shelter by shelter from the [board's public report](https://www.delhishelterboard.in/occupancy-report/).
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

Anyone can take a call on the site: a keypad phone rings, and the real Hindi voice reads today's live data, with English subtitles.

Each family gets a private page with every call's result, and the map sets a week of empty beds beside night temperatures.

## How it works

EventBridge Scheduler starts Lambda readers for weather, air, shelters and the GRAP stage. At call time a Strands agent calls tools over that stored data and writes a short Hindi script. Code checks every number in it. Polly speaks it, S3 holds the MP3 and Twilio rings the phone. Each key press comes back through API Gateway. Every step is stored with its time, and a [page for judges](https://main.d3gengjvsht01z.amplifyapp.com/#/pipeline) plays it back.

## Where AWS fits

SAM deploys everything. Scheduler, Lambda, DynamoDB, S3 and API Gateway run it. Polly speaks each call. Bedrock's Nova 2 Lite is the first choice to write it (see below). Amazon Location gives walking distances and the map. Amplify hosts the site. SNS e-mails failures, severe air or fog, and missed calls.

### One limit we hit

AWS refuses every Bedrock request from this account ("Operation not allowed"), in all 15 regions open to it that offer Nova 2 Lite. We asked AWS to raise the limit, and AWS declined for now. The agent still asks Nova first on every call. When it is refused, the same Strands agent runs on NVIDIA's open Nemotron models through NVIDIA's free trial API, with the same tools and the same checks. If no model's script passes, a fixed Hindi script filled with the same live data is spoken. The record of each call shows which one wrote it. Everything else named above runs live on AWS, and when Bedrock access opens, Nova takes over with no code change.

## Data and honesty

- **The agent can't slip in a number.** Every number must match a tool result, in the same unit, and must be listed as a fact. Beds are always spoken as a count from a given night, never as free now. A script that fails is thrown away.
- **Forecasts are called likely.** The calls always say that the order is CAQM's.
- **We tested the forecast and published the result.** Over 65 past days it was right on 49; "same as today" would have been right on 61. It caught 2 of 4 stage changes a day ahead, with 14 false alarms. So every forecast of a change is now spoken as low confidence.
- **Missing stays missing.** A shelter that hasn't reported is left out, not guessed.
- **Privacy.** Phone numbers are shown only as their last 2 digits. No name, number or map position ever reaches a model. The shelter report lists staff phone numbers; we remove them before storing it.
- **Consent.** Only allowlisted numbers can be rung, and 9 stops all calls.

## Results so far

_Fill in from the live [Scorecard page](https://main.d3gengjvsht01z.amplifyapp.com/#/scorecard) just before submitting. Use only what it shows._

- GRAP: __ of __ nights right. The first forecast (19 December, Stage II, low confidence) was committed at 23:56 on 18 December, before that day began.
- Helper counts beside the official change: __
- Calls placed: __; scripts that passed the number check: __; fixed scripts used: __

## AI tools used

- **Claude (Anthropic)** wrote most of the code, tests and documents from my plan and under my direction, and inspected the live data sources using Firecrawl.
- _Add any other AI tool you used._
- The product itself uses NVIDIA Nemotron 3 Ultra and Nemotron 3.5 Super (through NVIDIA's free trial API), Amazon Polly, and Amazon Nova 2 Lite once Bedrock access opens.

## What's next

More cities, frost calls for farmers, and more languages.
