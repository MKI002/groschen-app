# Banks

What Groschen can fetch by itself, what it imports from a file, and what your bank will ask of you.

## Outside Germany

Anywhere outside Germany, or at any bank without FinTS, export your transactions as CSV in your online
banking and import them in the wizard or under **Settings → Bank & import**. Groschen reads the
common layouts (Chase, Revolut and most others with a Date and an Amount column, in English,
French, Dutch, Spanish and more), with any decimal mark and date order. For a file it doesn't know,
it shows the first rows and asks once which column is the date and which the amount; the next file
from that bank goes through by itself.

## German banks

Groschen talks to German banks over **FinTS** (also called HBCI), read-only, and imports their
**CSV exports** for older history or for banks without FinTS. Pick your bank in the wizard or under
**Settings → Bank & import** by name, Bankleitzahl or IBAN.

| Bank | FinTS | Approve in | CSV import |
| --- | --- | --- | --- |
| ING | built in | ING App (rarely asked) | Umsatzanzeige |
| Sparkassen | Bankleitzahl plus the FinTS address, from the institute list or the Sparkasse's website | S-pushTAN | CSV-CAMT, CSV-MT940 |
| Volksbanken, Raiffeisenbanken, Sparda-, PSD-, GLS Bank | built in (Atruvia), by Bankleitzahl | VR SecureGo plus | yes |
| Deutsche Bank, norisbank | built in, by Bankleitzahl | photoTAN, BestSign | yes, with Soll and Haben columns |
| Postbank | built in, by Bankleitzahl | BestSign | yes |
| Commerzbank | built in, by Bankleitzahl | photoTAN | yes |
| comdirect | built in | photoTAN push | yes |
| DKB | built in | DKB App | old and new layout |
| Consorsbank | built in | SecurePlus | yes |
| HypoVereinsbank | built in | HVB app | generic |
| N26, Trade Republic, Revolut, C24 | no FinTS at these banks | | CSV only |

## Good to know

Only ING has been used with a real account so far. The others follow each bank's published FinTS
access and CSV layout; if one refuses, Settings shows what the bank said. Banks not in the table
work too: type the Bankleitzahl and the FinTS address from the bank's website.

- **FinTS product ID.** Every FinTS program needs a free product ID from the Deutsche
  Kreditwirtschaft. Search for "FinTS Produktregistrierung" (the form is on hbci-zka.de), choose
  private use and give "Groschen" as the product name. The ID arrives by email. Until then you can
  import CSV files. One ID works for every bank.
- **Institute list.** With the registration you can get the FinTS institute list, a CSV with every
  bank's FinTS address. Import it under Settings → Bank & import, and a Sparkasse is found by its
  Bankleitzahl alone. It stays on your server.
- **Approvals and TANs.** Groschen picks the bank's app approval (pushTAN, SecureGo plus, BestSign,
  photoTAN push) when the bank offers one, and waits up to three minutes for you to confirm. If a
  bank wants a typed TAN (chipTAN, smsTAN, photoTAN picture), Groschen asks for it on the page
  during a sync you start; a sync at night can't, and says so.
- **Login every 90 days.** Banks ask you to log in or confirm a request at least once every 90
  days (PSD2), otherwise FinTS access pauses. Groschen reminds you ahead of time. A sync you approve
  in the app counts by itself; after a plain login press "I logged in to my bank" in Settings.
- **History.** FinTS returns about 90 days. For older transactions, export CSV files in your online
  banking and import them in the wizard or in Settings. Duplicates are skipped. The file finds its
  account by itself (by the IBAN in the file or its name) and takes the balance from the file.
- **Depot.** Holdings and prices come over FinTS where the bank offers it. Banks only send today's
  prices, so Groschen records them at every sync. For older price history, import a file with one
  line per day: `date;ISIN;price`.
