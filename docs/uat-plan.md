# Pricee user acceptance test (UAT) plan

Doc I §1.4.3 calls for task-based UAT with 15 users, and Doc II's NFR Usability requires first-time users to find
the lowest-cost option without training. This plan sets out how to run the sessions and what to record so the
results can be compared with the 47-response pre-development survey (Doc II §3.1).

## Participants

- 15 participants who shop online at least monthly. Match the survey mix: mostly 18–30, students and young
  professionals, at least 5 who have bought from Taobao or AliExpress.
- At least 10 sessions on an Android phone (the APK), and the rest on the web app in a desktop browser.
- Get consent for recording timings and answers. No personal data, accounts or payment details are collected.

## Setup (before each session)

1. Start Pricee's Chrome (`python scripts/start_chrome.py`) and check that Shopee and Taobao are still logged in.
2. Start the backend with `PRICEE_BROWSER_CDP_URL` set and run `pytest -m live` to confirm the connectors work.
3. Prepare the task links and photos below. Re-check that the links still work on the day.
4. Fallback: if a marketplace blocks during a session, note it and carry on. If several block, switch to demo
   mode (`PRICEE_DEMO_MODE=true`) and record that the session used demo data.

## Tasks

Read each task aloud and don't help unless the participant is stuck for 2 minutes (record it as an assist).

| # | Task | Success when | Record |
|---|---|---|---|
| T1 | "Here is a Shopee link to a power bank. Find where it's cheapest to buy, including delivery." | Names the Best Deal platform and its true total | Time, assists, correct? |
| T2 | "How much of that total is shipping, and is it an exact fee or an estimate?" | Reads the shipping row and the "estimated" label | Correct? |
| T3 | "Here is a Lazada link to a skincare product. Is your link already the cheapest?" | States yes/no from the ranking | Time, correct? |
| T4 | "Take or choose a photo of this item (provided) and compare prices." | Reaches a ranked result from the photo | Time, assists |
| T5 | "You have a RM10 Shopee voucher. Does it change the best deal?" | Enters it under My vouchers and reads the new ranking | Correct? |
| T6 | "Open the cheapest listing to buy it." | The marketplace app or page opens on that product | Success? |
| T7 | "One result is marked Low match. What does that mean for you?" | Explains it may not be the same product | Understood? |

Targets (Doc II NFRs): at least 80 % of participants complete T1 unaided, and results appear within 30 s.

## Post-test questionnaire (1–5, strongly disagree → strongly agree)

The same TAM statements as the survey (Q18–Q30), now about the real app:

1. Pricee helped me find a better deal.
2. Pricee saved me time compared with checking each platform myself.
3. The cost breakdown helped me make a more informed decision.
4. Pricee reduced the effort of working out cross-border (Taobao/AliExpress) costs.
5. Seeing the true total would change which platform I buy from.
6. Pasting a product link was easy.
7. Searching with a photo was easy.
8. The ranked results were easy to understand.
9. I could use Pricee without instructions.
10. The interface was clear and friendly.

Then: "How likely are you to use Pricee for your online shopping?" (1–10), and "What would you change?" (open).

## Recording sheet (per participant)

| Participant | Device | T1 time (s) | T1 ok | T2 | T3 | T4 time (s) | T5 | T6 | T7 | Assists | Blocks/notes |
|---|---|---|---|---|---|---|---|---|---|---|---|

## Analysis

- Task completion rate and median time per task, and the share completing T1 without help.
- Mean and % agree (4–5) for each questionnaire item, set beside the matching survey item (expected versus
  experienced usefulness and ease of use).
- Group the open answers into themes. Feed the top issues into the week-8 refinement sprint.
