"""Verify the observed IRD header layout before reading numeric cells."""
import re
def norm(x):
    return re.sub(r"\s+", " ", str(x)).strip().casefold()

def check_cell(raw,r,c,expected):
    if norm(raw.iat[r,c]) != norm(expected):
        raise ValueError(f"IRD antraštė pasikeitė: eilutė {r+1}, stulpelis {c+1}, tikėtasi {expected!r}")

def check_percent_header(raw,page,year,pairs,year_row):
    if not re.search(rf"\b{page}\.\s*$",norm(raw.iat[0,0])):
        raise ValueError("Netinkamas IRD puslapis")
    title=norm(raw.iat[2,2])
    expected={18:"sunkūs ir labai sunkūs nusikaltimai",98:"nuo fizinio ar seksualinio smurto nukentėjo vaikai",1:"elektroninėje erdvėje"}[page]
    if expected not in title:
        raise ValueError("Netinkamas IRD rodiklio pavadinimas")
    labels={"registered":"užregistruota","investigated":"ištirta","remaining":"iki ataskait.","value":"ištirtų"}
    for metric,(a,b) in pairs.items():
        check_cell(raw,4,a,labels[metric])
        check_cell(raw,year_row,a,year-1)
        check_cell(raw,year_row,b,year)
        check_cell(raw,year_row+2,a,a-1)
        check_cell(raw,year_row+2,b,b-1)
    check_cell(raw,6,pairs["value"][0],"%")

def check_duration_header(raw,year):
    for r,c,v in [(2,2,"vidutinė nusikalstamų veikų"),(3,2,"tyrimo trukmė (dienomis)"),(2,6,"nusikalstamų veikų"),(3,6,"skaičius"),(5,2,year-1),(5,3,year),(5,6,year-1),(5,7,year),(5,4,"kiekis")]:
        check_cell(raw,r,c,v)

def check_drug_header(raw,page,year):
    if not re.search(rf"\b{page}\.\s*$",norm(raw.iat[0,0])):
        raise ValueError("Netinkamas narkotikų ataskaitos puslapis")
    if "psichotropinėmis ir narkotinėmis medžiagomis" not in norm(raw.iat[2,2]):
        raise ValueError("Netinkama narkotikų ataskaita")
    check_cell(raw,4,2,"Užregist-" if page==12 else "Ištirta")
    for i,c in enumerate((6,8,10)):
        check_cell(raw,5,c,("260 str.","260 str.","261 str.")[i])
        check_cell(raw,6,c,"1 ž." if i==1 else "")
        for j in (0,1):
            check_cell(raw,8,c+j,year-1+j)
            check_cell(raw,10,c+j,(20 if page==12 else 46)+2*i+j)
