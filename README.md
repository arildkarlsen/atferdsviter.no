# atferdsviter.no — statisk prototype

Første prototype av nettsiden for Arild Karlsens atferdsanalytiske tekster,
klar for GitHub Pages. **Ingenting er publisert**, og ingenting skal publiseres
før Arild har godkjent innholdet.

## Struktur

- `index.html` — hele siden i én fil (forside, arkiv med søk/filter, «Om»-seksjon).
  Ingen eksterne avhengigheter; kan åpnes direkte i nettleseren.
  Arkivet har 261 oppføringer (133 kjerne, 128 grensetilfeller, 2010–2026) med
  tittel, dato, kort oppsummering og lenke til Facebook-originalen.
  Ingen fulle Facebook-tekster ligger i siden.
- `CNAME` — inneholder `atferdsviter.no`. Filen er bare klar; den virker først
  når siden publiseres og DNS er satt opp.
- `README.md` — denne filen.

## Publisering med GitHub Pages

Repositoryet `arildkarlsen/atferdsviter.no` finnes og er privat mens siden bygges.
Den samlede felles indeksen ligger i `data/indeks-samlet-felles.md` (2785 oppføringer).

1. Gjør repositoryet offentlig først ved lansering, etter Arilds godkjenning.
2. Legg filene i denne mappen (`index.html`, `CNAME`, `README.md`) i roten av
   repositoryet, på branch `main`.
3. I repositoryet: **Settings → Pages → Build and deployment**:
   velg «Deploy from a branch», branch `main`, mappe `/ (root)`.
4. Under **Settings → Pages → Custom domain**: skriv `atferdsviter.no` og lagre.
   (CNAME-filen gjør det samme; begge deler er greit.)
5. Når DNS er på plass og sertifikatet er klart: huk av for «Enforce HTTPS».

## DNS hos Dynadot (etter at KYC er godkjent og domenet er kjøpt)

I Dynadots DNS-innstillinger for atferdsviter.no:

- **A-records** for rot-domenet (`@` / tomt hostnavn) mot GitHub Pages:
  - `185.199.108.153`
  - `185.199.109.153`
  - `185.199.110.153`
  - `185.199.111.153`
- **CNAME** for `www` mot `<github-brukernavn>.github.io`
  (f.eks. `arildkarlsen.github.io` hvis repositoryet ligger hos Arild).
- Fjern eventuelle parkerings-/standardrecords som peker andre steder.
- DNS-endringer kan ta fra minutter til et døgn å slå inn.

## Viktig

- Domenet venter på KYC hos Dynadot; Norid ID er fikset av Arild.
- Ingen tekster publiseres i full lengde før Arild har godkjent den lett
  redigerte versjonen. Dato og lenke til Facebook-originalen beholdes.
- Passord, koder og Norid ID deles aldri og legges aldri i repositoryet.
