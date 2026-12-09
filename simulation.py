import math

import numpy as np
import simpy

# parametry
HORYZONT = 86400.0  # loty generujemy na 24 h

# odchylenie gotowości: średnia, sigma, minimum, maksimum
ODCH = (300.0, 1200.0, -600.0, 7200.0)
# czas procedury startowej: średnia, sigma, minimum, maksimum
PROC = (90.0, 20.0, 50.0, 150.0)

ODSTEPY = [300.0, 450.0, 600.0]  # siatka lotów: 5, 7.5, 10 min
SEPARATORY = [60.0, 120.0, 180.0]  # minimalny separator
PROGI = [600.0, 1020.0, 1800.0]  # próg krytyczny: 10, 17, 30 min
POJEMNOSCI = [5, 10, 15]  # pojemność drogi kołowania

LICZBA_REPLIKACJI = 100
ZIARNO_BAZOWE = 1000


# Losowanie
def losuj_uciety(rng, ile, parametry):
    srednia, sigma, minimum, maksimum = parametry
    wynik = []
    while len(wynik) < ile:
        proby = rng.normal(srednia, sigma, ile - len(wynik))
        for x in proby:
            if minimum <= x <= maksimum:
                wynik.append(x)
    return wynik


def generuj_loty(odstep, ziarno):
    rng = np.random.default_rng(ziarno)
    n = math.ceil(HORYZONT / odstep)
    odchylenie = losuj_uciety(rng, n, ODCH)
    procedura = losuj_uciety(rng, n, PROC)

    planowy = []
    gotowosc = []
    for i in range(n):
        planowy.append(i * odstep)
        gotowosc.append(max(i * odstep + odchylenie[i], 0.0))  # nie wcześniej niż t = 0
    return planowy, gotowosc, procedura


def wybierz_samolot(kolejka, teraz, strategia, prog, planowy, wejscie):
    # wybieramy najbardziej opozniony powyzej progu
    if strategia == "priorytet":
        najlepszy = None
        najlepsze_opoznienie = 0.0
        for i in kolejka:
            opoznienie = teraz - planowy[i]
            if opoznienie > prog:
                if (
                    najlepszy is None
                    or opoznienie > najlepsze_opoznienie
                    or (opoznienie == najlepsze_opoznienie and i < najlepszy)
                ):
                    najlepszy = i
                    najlepsze_opoznienie = opoznienie
        if najlepszy is not None:
            return najlepszy

    # jesli nie wariant priorytet -> FIFO
    najlepszy = kolejka[0]
    for i in kolejka:
        if wejscie[i] < wejscie[najlepszy] or (
            wejscie[i] == wejscie[najlepszy] and i < najlepszy
        ):
            najlepszy = i
    return najlepszy


def symulacja(separator, prog, pojemnosc, strategia, planowy, gotowosc, procedura):
    n = len(planowy)
    env = simpy.Environment()
    droga = simpy.Resource(env, capacity=pojemnosc)

    kolejka = []  # samoloty czekające przed pasem
    wejscie = [0.0] * n  # kiedy samolot wjechał na drogę kołowania
    start = [0.0] * n  # kiedy samolot wjechał na pas
    miejsca = [None] * n  # zajęte miejsca na drodze kołowania
    stan = {"wolny_od": 0.0, "budzik": env.event()}

    def samolot(i):
        yield env.timeout(gotowosc[i])
        miejsca[i] = droga.request()  # czeka jeśli droga kołowania jest pełna
        yield miejsca[i]
        wejscie[i] = env.now
        kolejka.append(i)
        if not stan["budzik"].triggered:
            stan["budzik"].succeed()

    def kontroler_pasa():
        while True:
            while len(kolejka) == 0:
                stan["budzik"] = env.event()
                yield stan["budzik"]
            if env.now < stan["wolny_od"]:  # czekamy do końca separatora
                yield env.timeout(stan["wolny_od"] - env.now)
            i = wybierz_samolot(kolejka, env.now, strategia, prog, planowy, wejscie)
            kolejka.remove(i)
            start[i] = env.now
            droga.release(miejsca[i])  # miejsce zwalnia się w chwili wjazdu na pas
            yield env.timeout(procedura[i])
            stan["wolny_od"] = env.now + separator

    for i in range(n):
        env.process(samolot(i))
    env.process(kontroler_pasa())
    env.run()

    max_opoznienie = max(start[i] - planowy[i] for i in range(n))
    max_czekanie = max(start[i] - wejscie[i] for i in range(n))
    return max_opoznienie, max_czekanie


def eksperyment():
    # kazdy wiersz to jedna replikacja
    wiersze = []
    nr = 0
    for odstep in ODSTEPY:
        for separator in SEPARATORY:
            for prog in PROGI:
                for pojemnosc in POJEMNOSCI:
                    for rep in range(LICZBA_REPLIKACJI):
                        ziarno = ZIARNO_BAZOWE + nr * LICZBA_REPLIKACJI + rep
                        planowy, gotowosc, procedura = generuj_loty(odstep, ziarno)

                        fifo = symulacja(
                            separator,
                            prog,
                            pojemnosc,
                            "fifo",
                            planowy,
                            gotowosc,
                            procedura,
                        )
                        prio = symulacja(
                            separator,
                            prog,
                            pojemnosc,
                            "priorytet",
                            planowy,
                            gotowosc,
                            procedura,
                        )

                        wiersze.append(
                            {
                                "odstep": odstep,
                                "separator": separator,
                                "fifo_opoznienie": fifo[0],
                                "fifo_czekanie": fifo[1],
                                "prio_opoznienie": prio[0],
                                "prio_czekanie": prio[1],
                            }
                        )
                    nr += 1
                    print(f"kombinacja {nr}/81 gotowa", end="\r")
    print()
    return wiersze


def srednia(liczby):
    return sum(liczby) / len(liczby)


def wypisz_wyniki(wiersze):
    n = len(wiersze)

    print(
        f"=== H1: maksymalne opóźnienie całkowite [min], średnia z {n} replikacji ==="
    )
    fifo = srednia([w["fifo_opoznienie"] for w in wiersze]) / 60
    prio = srednia([w["prio_opoznienie"] for w in wiersze]) / 60
    print(f"FIFO: {fifo:.2f}    Priorytet: {prio:.2f}")

    print(
        "\n=== H2: przewaga priorytetu w maks. opóźnieniu [min] (FIFO - priorytet) ==="
    )
    print("wiersze: odstęp [s], kolumny: separator [s]")
    print("odstep   " + "   ".join(f"{s:6.1f}" for s in SEPARATORY))
    for odstep in ODSTEPY:
        linia = f"{odstep:6.1f}   "
        for separator in SEPARATORY:
            roznice = [
                (w["fifo_opoznienie"] - w["prio_opoznienie"]) / 60
                for w in wiersze
                if w["odstep"] == odstep and w["separator"] == separator
            ]
            linia += f"{srednia(roznice):6.2f}   "
        print(linia)

    print(
        f"\n=== H3: maksymalny czas oczekiwania w kolejce [min], średnia z {n} replikacji ==="
    )
    fifo = srednia([w["fifo_czekanie"] for w in wiersze]) / 60
    prio = srednia([w["prio_czekanie"] for w in wiersze]) / 60
    print(f"FIFO: {fifo:.2f}    Priorytet: {prio:.2f}")
    print("wg odstępu między lotami [s]:")
    print("odstep     FIFO  Priorytet  Priorytet - FIFO")
    for odstep in ODSTEPY:
        fifo = (
            srednia([w["fifo_czekanie"] for w in wiersze if w["odstep"] == odstep]) / 60
        )
        prio = (
            srednia([w["prio_czekanie"] for w in wiersze if w["odstep"] == odstep]) / 60
        )
        print(f"{odstep:6.1f}  {fifo:7.2f}  {prio:9.2f}  {prio - fifo:16.2f}")


if __name__ == "__main__":
    wypisz_wyniki(eksperyment())
