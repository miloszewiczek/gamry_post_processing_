# Gamry Processer

Program z interfejsem graficznym (PyQt5) do obróbki pomiarów z potencjostatu Gamry (pliki `.DTA`).
Wczytuje pomiary, przelicza je i eksportuje wyniki do Excela, HDF5 i Origin.

Obsługiwane pomiary: woltamperometria cykliczna (CV, w tym CV do ECSA), woltamperometria liniowa (LSV, np. HER/OER),
chronoamperometria, OCP i EIS.

Co program liczy:
- przeliczenie potencjału na skalę RHE (elektroda odniesienia, pH) i korekcję iR (Ru),
- gęstość prądu względem powierzchni geometrycznej i ECSA,
- pojemność warstwy podwójnej (Cdl) i ECSA, metodą różnicową i całkową,
- nadpotencjały przy zadanych gęstościach prądu,
- nachylenia Tafela,
- chronopunkty (potencjał i prąd w wybranym momencie chronoamperometrii),
- średnie krzywe z kilku pomiarów, z odchyleniem standardowym.

## Wymagania

- **Python 3.12 lub nowszy** (sprawdzone na 3.15). Starsze wersje nie uruchomią programu.
- macOS lub Windows.
- Pakiety z [requirements.txt](requirements.txt). Instaluje się je poleceniem podanym niżej.
- Opcjonalnie:
  - **Origin** (tylko Windows) do eksportu do Origin (pakiet `originpro`, zobacz niżej);
  - **DearEIS** do analizy EIS w zewnętrznym programie.

## Instalacja i uruchamianie na macOS

Systemowy `python3` na macOS ma zwykle wersję 3.9, która jest za stara. Zainstaluj nowszy Python
z [python.org](https://www.python.org/downloads/) albo przez Homebrew (`brew install python`).
Sprawdź wersję: `python3 --version`.

W Terminalu, w folderze projektu:

```bash
python3 -m venv .venv                                # jednorazowo: środowisko w folderze .venv
.venv/bin/python -m pip install -r requirements.txt  # jednorazowo: instalacja pakietów
.venv/bin/python main_app.py                         # uruchomienie programu
```

## Instalacja i uruchamianie na Windows

Zainstaluj Python z [python.org](https://www.python.org/downloads/) i zaznacz w instalatorze „Add python.exe to PATH”.
Potem w wierszu polecenia (`cmd`) lub PowerShellu, w folderze projektu:

```bat
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main_app.py
```

Jeśli masz kilka wersji Pythona, wskaż właściwą, np. `py -3.13 -m venv .venv`.

### Eksport do Origin (tylko Windows)

Eksport do Origin wymaga zainstalowanego programu Origin i pakietu `originpro`:

```bat
.venv\Scripts\python -m pip install -r requirements_win.txt
```

Bez internetu można zainstalować go z folderu [paczki_offline_windows/](paczki_offline_windows/).
Pakiety w tym folderze są przygotowane dla Pythona 3.13 na Windows (64-bit):

```bat
.venv\Scripts\python -m pip install --no-index --find-links paczki_offline_windows -r requirements_win.txt
```

Ten folder zawiera tylko pakiety potrzebne do Origin. Resztę i tak trzeba zainstalować z `requirements.txt`.
Bez Origin program działa normalnie; po wybraniu eksportu do Origin pokazuje tylko komunikat, że Origin jest niedostępny.

### DearEIS (opcjonalnie)

[DearEIS](https://vyrjana.github.io/DearEIS/) to osobny, darmowy program do analizy widm impedancyjnych.
Gamry Processer może go uruchomić razem z wybranymi pomiarami EIS. Instalacja (jednorazowo), przez
[uv](https://docs.astral.sh/uv/) albo pipx:

```bash
uv tool install --python 3.12 deareis      # albo: pipx install deareis
```

Jak uruchomić:
- *Analysis → Analiza EIS (DearEIS)* (Alt+6) otwiera DearEIS z zaznaczonymi pomiarami EIS. Gdy żaden
  nie jest zaznaczony, otwiera pusty DearEIS.
- Prawy przycisk na pomiarach EIS → *EIS Options → Otwórz w programie DearEIS*.

DearEIS tworzy wtedy nowy projekt z tymi plikami.

Gdzie program szuka DearEIS:
1. program wskazany wcześniej;
2. polecenie `deareis` w systemie;
3. folder `.local/bin` w folderze domowym (tam instalują uv i pipx).

Jeśli go nie znajdzie, wyświetli listę sprawdzonych miejsc. Wtedy można:
- wskazać plik programu (zostanie zapamiętany);
- przeczytać instrukcję instalacji;
- uruchomić DearEIS przez uv, jeśli jest dostępne. Za pierwszym razem wymaga to internetu.

Jeśli plików z pomiarami nie ma już tam, skąd zostały wczytane (np. folder przeniesiono), program poprosi
o wskazanie folderu, w którym są teraz, i też go zapamięta.

Gdy DearEIS zamknie się z błędem zaraz po uruchomieniu, program pokaże ostatnie komunikaty i miejsce pełnego
zapisu błędów (`gamry_processer_deareis.log` w katalogu tymczasowym systemu).

DearEIS można też uruchomić bez Gamry Processera: `deareis` (pusty) albo `deareis -d plik1.DTA plik2.DTA`.

## Jak pracować z programem

1. **Wczytanie plików:**
   - pliki: *File → Load Files…* (Ctrl+O);
   - cały folder: *Load Folder…* (Ctrl+Shift+O).

   Pomiary grupują się w drzewie według próbek. Pliki puste lub nieczytelne są pomijane, a program pokazuje ich listę.
2. **Parametry:** zaznacz próbki lub pomiary i otwórz *Parameters* (Ctrl+W). Ustaw tam:
   - powierzchnię geometryczną elektrody [cm²]; można ją też obliczyć ze średnicy, przycisk *From diameter…*;
   - potencjał elektrody odniesienia i pH (przeliczenie na RHE);
   - opór nieskompensowany Ru (korekcja iR); można go wziąć z pomiaru EIS, przycisk *From EIS*.

   ECSA ustawia się przez *Set ECSA* (Ctrl+Q).
3. **Analizy** (menu *Analysis*):

   | Analiza | Skrót |
   |---|---|
   | Double Layer Capacitance (Cdl i ECSA z CV) | Alt+1 |
   | Overpotentials | Alt+2 |
   | Tafel analysis | Alt+3 |
   | Chronopoints | Alt+4 |
   | Mini Origin Plotter | Alt+5 |

   Średnią krzywą liczy się z menu pod prawym przyciskiem myszy (*Mean*) na zaznaczonych pomiarach.
4. **Zapis i eksport:**

   | Co | Jak |
   |---|---|
   | Wszystkie próbki do Excela | *Save All Samples* (Ctrl+Shift+S) |
   | Analizy do Excela | Alt+7 |
   | HDF5 | *Export to HD5* |
   | Origin | *Export to Origin* |
   | Stan programu, do późniejszego wczytania | *Save to Pickle* / *Load Pickle object* |

### Ważne założenia obliczeń

- **Cdl, metoda różnicowa.** Dla każdego pliku CV program liczy ΔI = Ia − Ic przy wybranym potencjale
  (prąd anodowy minus katodowy). Potem dopasowuje prostą ΔI w funkcji szybkości skanowania.
  Ponieważ ΔI = 2·Cdl·v, wynik to **Cdl = nachylenie / 2**. W tabeli jest kolumna „Slope” (nachylenie)
  i kolumna „Cdl [F]”.
- **Cdl, metoda całkowa.** Program liczy pole pętli CV podzielone przez zakres potencjału, a potem dopasowuje
  je do szybkości skanowania.
- **Cykl CV:** w oknie CDL domyślnie wybrany jest ostatni cykl, który mają wszystkie zaznaczone pliki.
  Można go zmienić w oknie.
- **Średnie krzywe.**
  - Krzywe są dzielone na gałęzie (np. w przód i wstecz), a każda gałąź jest uśredniana osobno.
  - Wartości są interpolowane liniowo na wspólną siatkę, tylko w zakresie wspólnym dla wszystkich krzywych,
    bez ekstrapolacji.
  - Przy jednej krzywej odchylenie standardowe jest puste, a nie 0.
  - Dla EIS uśrednianie jest zablokowane.
  - Przy CV brany jest pierwszy cykl.
- **Potencjały względem Eoc (flaga T w nagłówku).** Program pokazuje ostrzeżenie, ale niczego nie przelicza.
  Zmierzony potencjał (Vf) jest zawsze względem elektrody odniesienia. Natomiast wartości z nagłówka
  (np. granice skanu CV, potencjał stały EIS) są wtedy względem Eoc.

## Testy

Testy sprawdzają obliczenia (m.in. Cdl, średnie krzywe, Tafel) i poprawione wcześniej błędy w oknach programu.
Okna otwierają się w tle, nic nie wyskakuje na ekranie. Trwa to kilka sekund.

Jednorazowo zainstaluj pytest:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt        # macOS
.venv\Scripts\python -m pip install -r requirements-dev.txt    # Windows
```

Uruchamianie w folderze projektu:

```bash
.venv/bin/python -m pytest                       # macOS: wszystkie testy
.venv\Scripts\python -m pytest                   # Windows: wszystkie testy
.venv/bin/python -m pytest tests/test_cdl.py     # tylko jeden plik
.venv/bin/python -m pytest -v                    # z nazwą każdego testu
.venv/bin/python -m pytest -rs                   # z listą pominiętych testów i powodem
```

Prawidłowy wynik kończy się linią typu `84 passed`.

Testy korzystają z 37 plików pomiarowych w [input/](input/), które są w repozytorium. Pozostałe pliki
w `input/` są tylko lokalne (pomija je `.gitignore`), więc nowe pomiary nie trafią przypadkiem do repozytorium.
Pliki, które testy zapisują (HDF5, pickle, kopie plików `.DTA`), trafiają do katalogu tymczasowego i nie zmieniają projektu.

## Struktura projektu

Obliczenia (`core/`) są oddzielone od okien programu (`gui/`). `core/` nie korzysta z niczego w `gui/`.

```
main_app.py              uruchomienie programu (okno główne)
core/                    obliczenia
  experiments/           typy pomiarów: CV, LSV, ECSA, chronoamperometria, OCP, EIS, próbka, analizy
  managers/              wczytywanie plików, lista pomiarów, lista analiz
  functions/             wspólne obliczenia: dopasowania (functions.py), średnie krzywe (mean_curves.py),
                         symbole jednostek (unicode_mapping.py)
gui/                     okna i widżety programu
  experiment_panel.py    panel z drzewem pomiarów, menu, wczytywanie, zapis i eksport
  parameters_dialog.py   okno Parameters (powierzchnia, elektroda odniesienia, Ru)
  analysis_window.py     lista analiz
  double_layer.py        Cdl i ECSA
  overpotentials.py      nadpotencjały
  tafel.py               analiza Tafela
  chronopoints.py        chronopunkty
  mean_calculator.py     średnie krzywe
  mini_origin.py         Mini Origin Plotter
  deareis.py             uruchamianie DearEIS
  origin_export.py       eksport do Origin
  plotting_area.py, small_widgets.py, pandas_viewer.py, gui_functions.py, ...   wspólne elementy okien
  configuration/         ustawienia domyślne i elektrody odniesienia
  resources/             ikony i plik zasobów Qt
tests/                   testy (pytest)
input/                   przykładowe pliki .DTA używane przez testy
requirements*.txt        listy pakietów
todo.txt                 lista planowanych zmian
```

Klasy pomiarów są w `core/experiments/`, a pliki pickle (*Save to Pickle*) zapisują ścieżki do tych klas.
Dlatego przenoszenie tego folderu albo zmiana nazw klas w nim sprawi, że starych plików pickle nie da się wczytać.

Ikony: [Fugue Icons](https://p.yusukekamiyamane.com/) (Yusuke Kamiyamane), licencja CC BY 3.0, zobacz
`gui/resources/Fugue_icons/fugue-icons-3.5.6/README.txt`.
