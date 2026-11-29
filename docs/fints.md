# Setting up bank sync (FinTS)

Groschen syncs German bank accounts over **FinTS** (also called HBCI PIN/TAN), the
standard German banks offer for banking software. The same guide is in the app: in the
setup's "Connect your bank" step, choose **How do I set up FinTS?**.

Outside Germany, or when a bank has no FinTS, import your bank's CSV export instead
(setup step 3, or Settings → Bank & import).

## What you need

1. **FinTS switched on at your bank.** Most banks have it on already. Some, often
   Sparkassen, want it switched on once in online banking: look for "FinTS", "HBCI" or
   "Banking-Software" in the settings.
2. **Your online banking login and PIN.** The same ones you use on your bank's website.
3. **Your bank's approval app.** The first time Groschen connects, and again about every
   90 days, your bank asks you to approve it in its app or with a TAN. Groschen only reads;
   it can't send money.
4. **A FinTS product ID.** Every FinTS program needs one, and it's free: register at
   hbci-zka.de (search for "FinTS Produktregistrierung"), choose private use and give
   "Groschen" as the product name. It arrives by email, usually within two to three weeks.

## Example: ING

1. Pick ING as your bank. Groschen fills in the Bankleitzahl and the FinTS address
   (`https://fints.ing.de/fints/`).
2. Enter your Zugangsnummer (the 10-digit number you log in with) and your online banking
   PIN. Nothing needs switching on at ING.
3. Enter your FinTS product ID and choose **Test connection**.
4. If the ING App asks, approve the request there. Groschen lists your accounts and you
   choose which ones to sync.
5. ING hands out about the last 90 days, so import older history as CSV. Log in to ING
   online banking or the app at least once every 90 days (PSD2); Groschen reminds you.

## Other German banks

| Bank | Login | Approval |
| --- | --- | --- |
| Sparkasse | Login name or Legitimations-ID | S-pushTAN |
| Volksbank / Raiffeisenbank | VR-NetKey or alias | VR SecureGo plus |
| DKB | Login name | DKB-App |
| comdirect | Zugangsnummer | comdirect photoTAN |
| Commerzbank | Teilnehmernummer | Commerzbank photoTAN |
| Deutsche Bank | Branch and account number (10 digits) | Deutsche Bank photoTAN |
| Postbank | Postbank ID | Postbank BestSign |

Each Sparkasse has its own FinTS address: Groschen finds it once the institute list is
imported (Settings → Bank & import), or you type it in. Any other German bank with FinTS
works too: type its Bankleitzahl or your IBAN. Only ING has been tested with a real
account so far.
