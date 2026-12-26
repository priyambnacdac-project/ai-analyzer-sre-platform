# PagerDuty - install, configure and connect to Prometheus/Alertmanager

PagerDuty is a hosted service (SaaS): there is no server to install. "Installing" it means **creating an account and configuring it in the website**, then connecting it to Alertmanager. Nothing runs in Kubernetes for PagerDuty itself.

```
Prometheus rule fires -> Alertmanager (route: namespace="sre-demo") -> PagerDuty Events API v2 (routing key read from a Secret)
  -> PagerDuty incident -> escalation policy -> your phone CALL + e-mail to your Gmail
```
* **In PagerDuty (by hand, once, ~10 minutes, steps below):** the service, escalation policy, your phone/e-mail contact methods and the Prometheus *integration key*.
* **In Kubernetes:** the Secret `pagerduty-routing-key` (a YAML file with the key in base64, you apply it with `kubectl`) and the Alertmanager receiver (`k8s/10-monitoring/05-alertmanager.yaml`, a plain file you can read).

## Step by step in the PagerDuty website (Figures 7 and 8 in `docs/screens/`)
(Menu names move a little between PagerDuty versions; look for the equivalent.)
1. Sign up at https://www.pagerduty.com with your **Gmail address** (the 14-day trial has all features; check the current free-plan limits for phone calls).
2. **Your phone:** avatar -> *My Profile -> Contact Information* -> *Add contact method* -> **Phone**: country (India = +91) and number. PagerDuty calls you with a PIN - **verify** it.
   Your Gmail address is already an e-mail contact method (you signed up with it).
3. **Notification rules:** *My Profile -> Notification Rules* -> section **High-urgency**: add "at start of incident -> **Phone call**" and "-> **Email**". (SMS/push optional.)
4. **Escalation policy:** *People -> Escalation Policies -> New*: name `sre-demo-escalation`, level 1 = **you**, escalate after 10 minutes, repeat 2 times. Save.
5. **Service:** *Services -> Service Directory -> + New Service*: name `sre-demo-kubernetes`, escalation policy = the one above, *Create alerts and incidents*, urgency **High**.
   In the *Integrations* step pick **Prometheus** (not "Events API v1"). Create.
6. Open the service -> *Integrations* tab -> the Prometheus integration -> copy the **Integration Key**.

## Give the key to Kubernetes (base64 by hand)
Encode the Integration Key (`-n` = no newline, `-w0` = one line) and paste it into your copy of the secret file (Part 6 of the guide):
```bash
echo -n 'PASTE_INTEGRATION_KEY' | base64 -w0; echo
nano ~/secrets/03-pagerduty-routing-key.yaml          # replace BASE64_OF_PAGERDUTY_INTEGRATION_KEY with the output
kubectl apply -f ~/secrets/03-pagerduty-routing-key.yaml
```
Alertmanager reads the key from a file mounted from this Secret, so restart it after a change:
```bash
kubectl -n monitoring rollout restart deployment/alertmanager
kubectl -n monitoring logs deploy/alertmanager --tail=10        # no "error" lines
```
Verify the stored value (decodes the base64 again): `kubectl -n monitoring get secret pagerduty-routing-key -o jsonpath='{.data.routing-key}' | base64 -d; echo`

## Test it without breaking anything
```bash
KEY=$(kubectl -n monitoring get secret pagerduty-routing-key -o jsonpath='{.data.routing-key}' | base64 -d)
curl -s -X POST https://events.pagerduty.com/v2/enqueue -H 'Content-Type: application/json' \
  -d '{"routing_key":"'"$KEY"'","event_action":"trigger","payload":{"summary":"Test page from training project","source":"laptop","severity":"critical"}}'
```
Your phone should ring and Gmail should receive a mail within a minute. Resolve the incident in PagerDuty afterwards.
If nothing happens: is the phone verified (step 2)? Do the notification rules (step 3) exist? Is the integration type *Prometheus*/Events v2?
