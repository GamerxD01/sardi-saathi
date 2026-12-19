#!/usr/bin/env bash
# Asks for each value and stores it encrypted in SSM. Nothing is shown or put on a command line.
# Usage: set_secrets.sh [name ...]   With no names it asks for all of them.
source "$(dirname "$0")/_stack.sh"
umask 077; TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT
put() { # name, value, type
  NAME="/sardi/$1" VALUE="$2" TYPE="$3" python3 -c 'import json,os;print(json.dumps({"Name":os.environ["NAME"],"Value":os.environ["VALUE"],"Type":os.environ["TYPE"],"Overwrite":True}))' >"$TMP"
  aws ssm put-parameter --cli-input-json "file://$TMP" >/dev/null; : >"$TMP"
  echo "   saved $1 (${#2} characters)"
}
declare -A LABEL=(
  [twilio_sid]="Twilio account SID" [twilio_token]="Twilio auth token" [twilio_number]="Twilio phone number, with country code"
  [openaq_key]="OpenAQ API key" [waqi_token]="WAQI token" [nvidia_key]="NVIDIA API key, starts with nvapi- (backup writer)" [allowed_numbers]="Phone numbers that agreed to be called, separated by commas")
for name in "${@:-twilio_sid twilio_token twilio_number openaq_key waqi_token nvidia_key allowed_numbers}"; do
  for n in $name; do
    read -rsp "${LABEL[$n]} (paste, then Enter. Enter alone skips): " v; echo
    v=$(tr -d '[:space:]' <<<"$v"); [ -z "$v" ] || put "$n" "$v" SecureString
  done
done
aws ssm get-parameter --name /sardi/admin_token >/dev/null 2>&1 || put admin_token "$(openssl rand -hex 24)" SecureString
aws ssm get-parameter --name /sardi/dry_run >/dev/null 2>&1 || put dry_run true String
aws ssm get-parameter --name /sardi/test_calls >/dev/null 2>&1 || put test_calls false String  # the test-call button
echo "Stored: $(aws ssm get-parameters-by-path --path /sardi --query 'Parameters[].Name' --output text)"
