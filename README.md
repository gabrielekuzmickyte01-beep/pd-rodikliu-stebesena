# Policijos veiklos rodiklių stebėsena — prototipas

Puslapis naudoja kartu pateiktą `pd_rodikliai.csv` ir viešų IRD ataskaitų duomenis.

## Paleidimas kompiuteryje

1. Atidarykite terminalą šiame aplanke.
2. Įdiekite priklausomybes: `pip install -r requirements.txt`
3. Paleiskite: `streamlit run app.py`
4. Atidarykite terminale parodytą vietinį adresą (dažniausiai `http://localhost:8501`).

## Pastabos

- Ataskaitinių mėnesių skaičiai yra kaupiamieji nuo metų pradžios.
- `Visa Lietuva` reiškia bendrą policijos įstaigų eilutę, ne visų ikiteisminio tyrimo įstaigų sumą.
- Septyniems IRD rodikliams sukonfigūruotos keturios kasdienės atnaujinimo užduotys: `ird-update.yml`, `drugs-update.yml`, `drugs-3y-update.yml`, `assets-3y-update.yml`. Konfigūracija nėra patvirtinimas, kad visi būsimi šaltiniai bus nuskaityti teisingai.
- `ird-audit.yml` kasdien ir pasikeitus projekto failams vykdo tik skaitymui skirtą `audit_ird.py`: tikrina rodiklių klasifikavimą, atnaujinimo užduotis, teritorijas, mėnesių pilnumą ir trijų atskirų CSV formules. Aktualumo patikrai taikomas atidėjimas iki mėnesio 15 d. imtinai. Auditas netikrina originalių IRD ataskaitų turinio ir nekeičia duomenų.
- Kol kas nepatvirtinta visų šaltinių struktūros ir laikotarpių audito ataskaita; prototipas nėra oficialus PD rodiklių publikavimo kanalas.
