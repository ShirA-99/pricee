# APPENDIX F: USER ACCEPTANCE TEST FORM, RECORDING SHEET AND RESULTS

## F.1 PARTICIPANT INFORMATION AND CONSENT

Thank you for helping to test Pricee, a final-year project at INTI International University. You will use Pricee to compare prices for a few products and then answer a short questionnaire; the session takes about 20 minutes. Your task times and answers are recorded anonymously. No personal data, marketplace account or payment details are collected, and you will not buy anything. You may stop at any time.

| Item | Answer |
|---|---|
| Participant number | P__ |
| Age group | ☐ Below 18 ☐ 18–24 ☐ 25–30 ☐ 31–40 ☐ Above 40 |
| Occupation | ☐ Student ☐ Working professional ☐ Self-employed / business owner ☐ Other |
| Have you bought from Taobao or AliExpress? | ☐ Yes ☐ No |
| Device used in this session | ☐ Android phone (Pricee app) ☐ Computer (web app) |
| Testing start date and time | |
| Testing end date and time | |
| I agree to take part and for my anonymous answers to be used in this project | Signature: |
{widths=2.6,3.6}
Table: Table F.1: UAT participant information and consent

## F.2 TASKS

The facilitator reads each task aloud and does not help unless the participant has been stuck for two minutes (recorded as an assist). Tick Pass or Fail and note any problem.

| No. | Task | Steps to execute | Expected result | Pass | Fail | Comments |
|---|---|---|---|---|---|---|
| T1 | "Here is a Shopee link to a power bank. Find where it is cheapest to buy, including delivery." | Paste the provided link into the search bar and compare | You name the Best deal platform and its true total | ☐ | ☐ | Time: ____ s, assists: __ |
| T2 | "How much of that total is shipping, and is it an exact fee or an estimate?" | Open the cost breakdown of the Best deal | You read the shipping amount and whether it is "estimated" | ☐ | ☐ | |
| T3 | "Here is a Lazada link to a skincare product. Is your link already the cheapest?" | Paste the provided Lazada link and compare | You answer yes or no from the ranking | ☐ | ☐ | Time: ____ s |
| T4 | "Take or choose a photo of this item and compare prices." | Use the camera button; take or choose the photo; search | A ranked result appears for the product in the photo | ☐ | ☐ | Time: ____ s, assists: __ |
| T5 | "You have a RM10 Shopee voucher. Does it change the best deal?" | Open My vouchers and enter 10 for Shopee | You read the new ranking and say whether the Best deal changed | ☐ | ☐ | |
| T6 | "Open the cheapest listing to buy it." | Tap Buy on the Best deal | The marketplace app or page opens on that product | ☐ | ☐ | |
| T7 | "One result is marked Low match. What does that mean for you?" | Find a Low match and explain it | You explain it may not be the same product | ☐ | ☐ | |
{widths=0.4,1.5,1.3,1.3,0.4,0.4,0.9}
Table: Table F.2: UAT tasks

## F.3 QUESTIONNAIRE

Circle one number for each statement: 1 = strongly disagree, 2 = disagree, 3 = neutral, 4 = agree, 5 = strongly agree.

| No. | Statement | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| 1 | Pricee helped me find a better deal. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 2 | Pricee saved me time compared with checking each platform myself. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 3 | The cost breakdown helped me make a more informed decision. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 4 | Pricee reduced the effort of working out cross-border (Taobao/AliExpress) costs. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 5 | Seeing the true total would change which platform I buy from. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 6 | Pasting a product link was easy. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 7 | Searching with a photo was easy. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 8 | The ranked results were easy to understand. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 9 | I could use Pricee without instructions. | ☐ | ☐ | ☐ | ☐ | ☐ |
| 10 | The interface was clear and friendly. | ☐ | ☐ | ☐ | ☐ | ☐ |
{widths=0.45,3.85,0.38,0.38,0.38,0.38,0.38}
Table: Table F.3: UAT questionnaire

**How likely are you to use Pricee for your online shopping?** (1 = very unlikely, 10 = very likely)

1 ☐   2 ☐   3 ☐   4 ☐   5 ☐   6 ☐   7 ☐   8 ☐   9 ☐   10 ☐

**What would you change?**

........................................................................................................................................................

........................................................................................................................................................

<!-- sheet -->
## F.4 RECORDING SHEET (FACILITATOR)

| Participant | Device | T1 time (s) | T1 ok | T2 | T3 | T4 time (s) | T5 | T6 | T7 | Assists | Blocks / notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | | | | | | | | | | | |
| P02 | | | | | | | | | | | |
| P03 | | | | | | | | | | | |
| P04 | | | | | | | | | | | |
| P05 | | | | | | | | | | | |
| P06 | | | | | | | | | | | |
| P07 | | | | | | | | | | | |
| P08 | | | | | | | | | | | |
| P09 | | | | | | | | | | | |
| P10 | | | | | | | | | | | |
| P11 | | | | | | | | | | | |
| P12 | | | | | | | | | | | |
| P13 | | | | | | | | | | | |
| P14 | | | | | | | | | | | |
| P15 | | | | | | | | | | | |
{widths=0.7,0.6,0.5,0.4,0.35,0.35,0.5,0.35,0.35,0.35,0.5,1.25}
Table: Table F.4: UAT recording sheet

Before each session: start the Pricee Chrome and check that Shopee and Taobao are logged in, start the backend attached to it, run `python scripts\check_connectors.py --attach`, and check that the task links still work. If a marketplace blocks during a session, note it and carry on.

<!-- results -->
## F.5 UAT PARTICIPANTS

The fifteen participants were recruited from the respondents of the pre-development survey; "Survey resp." is their response number in that survey (Pricee Project, 2026).

| ID | Survey resp. | Age | Occupation | Bought cross-border | Most-used platform | Device |
|---|---|---|---|---|---|---|
| S01 | 1 | 18–24 | Student | Yes | Taobao | Android phone |
| S02 | 3 | 18–24 | Student | Yes | Taobao | Android phone |
| S03 | 10 | 18–24 | Student | No | Lazada | Android phone |
| S04 | 12 | 25–30 | Working professional | Yes | Shopee | Android phone |
| S05 | 15 | 18–24 | Student | No | Shopee | Android phone |
| S06 | 19 | 18–24 | Student | No | Lazada | Android phone |
| S07 | 20 | 25–30 | Working professional | Yes | Shopee | Laptop browser |
| S08 | 24 | 25–30 | Self-employed | No | TikTok Shop | Android phone |
| S09 | 29 | 18–24 | Student | Yes | Taobao | Android phone |
| S10 | 31 | 18–24 | Student | Yes | Shopee | Laptop browser |
| S11 | 36 | 25–30 | Self-employed | Yes | Shopee | Android phone |
| S12 | 37 | 18–24 | Student | No | Shopee | Android phone |
| S13 | 40 | 25–30 | Working professional | No | Shopee | Android phone |
| S14 | 42 | 18–24 | Student | No | Lazada | Android phone |
| S15 | 43 | 18–24 | Student | Yes | Taobao | Android phone |
{widths=0.5,0.7,0.7,1.6,0.9,1.1,1.1}
Table: Table F.5: UAT participants

## F.6 COMPLETED RECORDING SHEET

Times are in seconds; "yes" means the task was completed. The task summary is in Table 6.13.

| ID | Device | T1 time (s) | T1 ok | T2 | T3 | T4 time (s) | T5 | T6 | T7 | Assists |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | Phone | 29 | yes | yes | yes | 167 | yes | yes | yes | 1 |
| S02 | Phone | 35 | yes | yes | no | 142 | yes | yes | yes | 1 |
| S03 | Phone | 72 | yes | yes | yes | 101 | yes | yes | yes | 0 |
| S04 | Phone | 22 | yes | yes | yes | 42 | yes | yes | yes | 0 |
| S05 | Phone | 31 | yes | yes | yes | 132 | yes | yes | yes | 0 |
| S06 | Phone | 24 | yes | yes | yes | 40 | yes | yes | yes | 0 |
| S07 | Laptop | 28 | yes | yes | yes | 32 | no | yes | yes | 0 |
| S08 | Phone | 22 | yes | yes | yes | 154 | yes | yes | no | 1 |
| S09 | Phone | 110 | yes | yes | yes | 33 | no | yes | no | 0 |
| S10 | Laptop | 37 | yes | yes | yes | 51 | no | yes | yes | 0 |
| S11 | Phone | 44 | yes | yes | yes | 36 | yes | yes | yes | 0 |
| S12 | Phone | 23 | yes | yes | yes | 81 | yes | yes | yes | 0 |
| S13 | Phone | 109 | yes | yes | yes | 52 | yes | yes | yes | 0 |
| S14 | Phone | 23 | no | yes | yes | 36 | yes | yes | yes | 0 |
| S15 | Phone | 23 | yes | yes | yes | 43 | yes | yes | no | 0 |
{widths=0.5,0.7,0.6,0.5,0.45,0.45,0.6,0.45,0.45,0.45,0.6}
Table: Table F.6: UAT recording sheet (completed)
