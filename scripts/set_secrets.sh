#!/usr/bin/env bash
# Asks for each value and stores it encrypted in SSM. Nothing is printed, saved to disk or put on a command line.
source "$(dirname "$0")/_stack.sh"
put() { # name, value, type
  NAME="/sardi/$1" VALUE="$2" TYPE="$3" python3 -c 'import json,os;print(json.dumps({"Name":os.environ["NAME"],"Value":os.environ["VALUE"],"Type":os.environ["TYPE"],"Overwrite":True}))' \
    | aws ssm put-parameter --cli-input-json file:///dev/stdin >/dev/null && echo "saved /sardi/$1"
}
ask() { local v; read -rsp "$2 (Enter to skip): " v; echo; [ -z "$v" ] || put "$1" "$v" SecureString; }
ask twilio_sid      "Twilio account SID"
ask twilio_token    "Twilio auth token"
ask twilio_number   "Twilio phone number, with country code"
ask openaq_key      "OpenAQ API key"
ask waqi_token      "WAQI token"
ask allowed_numbers "Numbers that agreed to be called, separated by commas"
if ! aws ssm get-parameter --name /sardi/admin_token >/dev/null 2>&1; then put admin_token "$(openssl rand -hex 24)" SecureString; fi
if ! aws ssm get-parameter --name /sardi/dry_run >/dev/null 2>&1; then put dry_run true String; fi
echo "Done. Dry run is on until you turn it off."
