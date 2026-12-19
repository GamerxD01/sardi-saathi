# Demo video, under 3:00

Record at 1080p. Crop or blur every phone number. The Scorecard and Pipeline pages are not in the site's menu: open them with `#/scorecard` and `#/pipeline`. Take the figures from the live site on the day, and change the lines below to match.

| Time | On screen | You say |
|---|---|---|
| 0:00 | Home page, the empty-beds figure | "Last night, Delhi's shelters reported [11,181] empty beds. Most people who needed one had no way to know." |
| 0:12 | Keypad phone on a table | "The data is public. The people who need it often have a phone like this." |
| 0:20 | `docs/architecture.png` | "Sardi Saathi reads Delhi's winter data morning and evening, writes a short Hindi script, checks it, and phones people, on AWS." |
| 0:40 | Dadi call rings. Let it play. Press 1 | Subtitles only |
| 1:05 | Bed call. Press 2 for the next shelter. Cut to the map | "The nearest shelter with space, matched to who the bed is for." |
| 1:35 | Helper call. Press 1. Map shows a helper in that district | "Volunteers hear where it is coldest. In the morning we ask how many people they helped, and put it next to the official count." |
| 1:55 | GRAP call, then the Scorecard | "We say what tomorrow will probably bring, and then we show whether we were right. [x of y] nights so far." |
| 2:15 | Pipeline page for the call just made | "Every step is recorded. The agent asked these tools, and this check compared every number it wrote with the data." |
| 2:30 | Console: Scheduler, Brain logs (`agent_tool`, `guardrail`), DynamoDB Calls, S3 audio | "EventBridge Scheduler, Lambda with a Strands agent, DynamoDB, Polly audio in S3, API Gateway, Amazon Location, Amplify." |
| 2:50 | Name, repo and site links | "Next: more cities, and frost calls for farmers." |

**Say who wrote the script.** The Pipeline page names the writer of each call. If it is Nemotron, say at 2:15: "Our AWS account can't use Bedrock yet, so NVIDIA's open Nemotron model wrote this one. The same check compared every number with the data." If it says fixed script, say that instead.

## English subtitles

These follow the fixed scripts. If the agent's wording is used, translate what is actually spoken.

- **Dadi:** "Hello, this is Sardi Saathi. Today's low in Central Delhi is [9] degrees. Dense fog is not expected. The AQI is [..]. GRAP Stage [2] is in force. Wear warm clothes and keep sipping warm water. Press 1 if you're fine, 2 to hear this again, 9 to stop these calls."
- **Bed:** "Hello, this is Sardi Saathi. The shelter nearest to you is [name], about [..] kilometres to the [north]. By last night's count it had [..] beds free. Press 1 to hear the way again, 2 for the next shelter."
- **Helper:** "Hello, this is Sardi Saathi. Tonight it will be coldest in [area], [..] degrees. There is space near you at [name], [..] beds. Press 1 if you'll do a round tonight."
- **GRAP:** "Hello, this is Sardi Saathi. We expect GRAP Stage [2] to be likely in Delhi tomorrow; our confidence is [low]. No rule at this stage restricts your car or your child's school. The official order comes only from CAQM. Press 2 for a reminder at 7 am."

## Before filming

1. `scripts/call_now.sh people`, then a dry run of each call. Listen to all four MP3s in S3.
2. `scripts/call_now.sh dry-run off` just before filming, and `dry-run on` straight after.
3. Any call can be filmed at any hour with `scripts/call_now.sh <id> <type>`. It uses the latest real data.
4. If you film the bed call on a night above the cold mark, say that you started it by hand.
