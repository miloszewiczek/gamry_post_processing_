# Gamry Processer

Program z interfejsem graficznym (PyQt5) do obróbki pomiarów z potencjostatu Gamry (pliki `.DTA`).
Wczytuje pomiary, przelicza je i eksportuje wyniki do Excela, HDF5, Origin i ZView.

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

Program ma polskie menu i okna. Opis ostatnich zmian, instrukcja każdej analizy i lista zmian, które mogły
wpłynąć na wyniki względem pierwotnej wersji programu: [ZMIANY.md](ZMIANY.md).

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
.venv\Scripts\python -m pip install -r requirements-win.txt
```

Bez internetu można zainstalować go z folderu [paczki_offline_windows/](paczki_offline_windows/).
Pakiety w tym folderze są przygotowane dla Pythona 3.13 na Windows (64-bit):

```bat
.venv\Scripts\python -m pip install --no-index --find-links paczki_offline_windows -r requirements-win.txt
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
- *Analizy → DearEIS (analiza EIS)…* (Alt+6) otwiera DearEIS z zaznaczonymi pomiarami EIS. Gdy żaden
  nie jest zaznaczony, otwiera pusty DearEIS.
- Prawy przycisk na pomiarach EIS → *EIS → Otwórz w programie DearEIS*.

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

Okno główne: po lewej drzewo pomiarów (według próbek), po prawej wykres. Pod wykresem jest dolny panel z kartami
„Krzywe na wykresie”, „Wyniki analiz” i „Szczegóły pomiaru”. Panel chowa i pokazuje skrót Ctrl+J
(*Widok → Dolny panel*).

Wygląd zmienia *Widok → Motyw*: **Jasny**, **Ciemny** albo **Zgodny z systemem** (domyślnie; program zmienia
się razem z ustawieniem macOS). Zmiana działa od razu, bez ponownego uruchomienia, i zostaje zapamiętana.
W ciemnym motywie wykresy na ekranie też są ciemne, ale zapisane obrazy (*Zapisz wykres…*) są zawsze jasne, takie
same jak w jasnym motywie. Mini Origin zostaje jasny, bo pokazuje wykres tak, jak trafi do Worda.

1. **Wczytanie plików:**
   - pliki: *Plik → Wczytaj pliki…* (Ctrl+O);
   - cały folder: *Plik → Wczytaj folder…* (Ctrl+Shift+O). Pole „Tylko pliki, których nazwa zawiera:” wczytuje
     tylko pliki .DTA z danym tekstem w nazwie, np. `HER` (wielkość liter bez znaczenia; puste pole: wszystkie pliki).

   Pomiary grupują się w drzewie według próbek. Pliki puste lub nieczytelne są pomijane, a program pokazuje ich listę.
2. **Parametry:** zaznacz próbki lub pomiary i otwórz *Parametry → Parametry pomiaru…* (Ctrl+Shift+P). Ustaw tam:
   - powierzchnię geometryczną elektrody [cm²]; można ją też obliczyć ze średnicy, przycisk *From diameter…*;
   - potencjał elektrody odniesienia i pH (przeliczenie na RHE); potencjał i przesunięcie (offset) mogą być ujemne;
   - opór nieskompensowany Ru (korekcja iR); można go wziąć z pomiaru EIS, przycisk *From EIS*.

   ECSA ustawia się przez *Parametry → Ustaw ECSA…* (Ctrl+Shift+C).
3. **Wykres:** zaznacz pomiary i kliknij *Dodaj zaznaczone do wykresu*. Program pilnuje podpisów osi i jednostek:
   - prąd jest w A, mA, µA albo nA, bez mnożnika;
   - bez potencjału odniesienia oś nazywa się „E vs odn.”;
   - krzywych z różnymi wielkościami (np. I i j_GEO) nie da się narysować razem i program to pokazuje
     na żółtym pasku.
4. **Analizy** (menu *Analizy*):

   | Analiza | Skrót |
   |---|---|
   | CDL i ECSA (Cdl i ECSA z CV) | Alt+1 |
   | Nadpotencjały | Alt+2 |
   | Analiza Tafela | Alt+3 |
   | Chronopunkty | Alt+4 |
   | Średnia krzywa | menu lub prawy przycisk |
   | Mini Origin | Alt+5, menu lub prawy przycisk |
   | DearEIS (analiza EIS) | Alt+6 |

   Wszystkie okna analiz mają ten sam układ:
   - po lewej wybór pomiarów („Dostępne pomiary” → „Do analizy”);
   - nad wykresem pasek z instrukcją i postępem;
   - na dole główny przycisk i „Zamknij”.

   Wspólny panel „Czcionki i wygląd” ustawia czcionki i siatkę we wszystkich oknach. Instrukcja każdej analizy,
   krok po kroku, jest w [ZMIANY.md](ZMIANY.md#2-jak-wykonać-każdą-analizę). Zapisane analizy są na karcie
   „Wyniki analiz”.
5. **Zapis i eksport:**

   | Co | Jak |
   |---|---|
   | Wszystkie próbki do Excela | *Eksport → Wszystkie próbki do Excela* (Ctrl+Shift+S): po jednym pliku na próbkę, w wybranym folderze |
   | Zaznaczone pomiary do Excela | prawy przycisk na pomiarach → *Zapisz do Excela…* |
   | Analizy do Excela | *Eksport → Analizy do Excela (LabPlot)…* (Alt+7); lista analiz: *Zapisz analizy…*; okno CDL i Mini Origin: własne przyciski eksportu |
   | HDF5 | *Eksport → Do HDF5…* |
   | Origin | *Eksport → Do Origin…* |
   | ZView (.z60) | *Eksport → Pliki EIS do ZView (.z60)…*: zaznaczone pomiary EIS albo, bez zaznaczenia, pliki EIS z wybranych folderów; zaczyna w folderze pomiarów |
   | Wykres (każde okno z wykresem) | dyskietka na pasku wykresu lub *Zapisz wykres…*: PNG, PDF, SVG, TIFF, EPS lub JPG; rozmiar z ekranu albo w cm; opcja „Przytnij białe marginesy” (w Mini Origin domyślnie włączona i rozmiar z panelu) |
   | Stan programu, do późniejszego wczytania | *Plik → Zapisz stan programu…* / *Otwórz zapisany stan…* |

   **Nagłówki w Excelu** (wybór w menu *Eksport*, zapamiętany) mówią, co jest w kolumnie:

   | Układ | Wygląd |
   |---|---|
   | dwa wiersze (domyślnie) | nad kolumnami pomiaru `Probka_A – HER_#1_#1` (scalone), pod nim `E vs RHE [V]`, `I [A]`, `J_GEO [A/cm²]` |
   | jeden wiersz (LabPlot) | `Probka_A – HER_#1_#1 – E vs RHE [V]`: od razu nazwy kolumn w LabPlot |
   | stary format | jak dawniej: ścieżka pliku, kilka wierszy nagłówka, pusty wiersz i numery wierszy |

   Pomiar to „próbka – nazwa pliku bez .DTA”; gdy próbka ma tag, zamiast próbki jest tag. Liczby są w każdym
   układzie takie same. Arkusze z wynikami analiz (jeden pomiar w wierszu) mają jeden wiersz nagłówka:
   `Measurement`, `Cycle`, np. `Tafel slope [V/dec]`.

   Zapis zawsze pyta o miejsce i przed nadpisaniem pliku. Zapis wykresów, okno CDL i Mini Origin zaczynają
   w ostatnio używanym folderze. Wszystkie wykresy (główny, okna analiz, Mini Origin, OCP, wybór punktu EIS) zapisuje to samo okno
   „Zapisz wykres”; po zapisie niebieski pasek na wykresie pokazuje, gdzie jest plik.
6. **Kopie sesji i awaria:**
   - program sam zapisuje stan (pomiary, parametry, zapisane analizy) w tle: po wczytaniu plików, po zmianie
     parametrów, po każdej zapisanej analizie i co 5 minut; trzyma 5 ostatnich kopii (spakowanych);
   - po awarii (zawieszenie, brak prądu, wymuszone zamknięcie) przy następnym starcie pyta
     „Przywrócić poprzednią sesję?”; po „Nie teraz” kopia zostaje odłożona i nie zostanie skasowana;
   - *Plik → Przywróć kopię automatyczną…* pokazuje listę kopii; *Plik → Automatyczne kopie sesji* je wyłącza;
   - w kopii nie ma: niezakończonych kolejek Tafela i chronopunktów, wierszy CDL niezapisanych przyciskiem
     „Zapisz analizę”, ustawień otwartego Mini Origin ani krzywych na wykresie głównym.

   Kopie są w folderze danych programu (patrz [Twoje dane programu](#twoje-dane-programu-poza-repozytorium)).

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

Testy sprawdzają obliczenia (m.in. Cdl, średnie krzywe, Tafel), poprawione wcześniej błędy, a także menu,
układ okien, osie i jednostki na wykresach, okna analiz, zapis wykresów, kopie sesji (także prawdziwą awarię
programu), plik elektrod odniesienia i motyw (zapisane wykresy są takie same w obu motywach).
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

Prawidłowy wynik kończy się linią typu `232 passed`.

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
                         pliki ZView .z60 z pomiarów EIS (zview.py),
                         symbole jednostek (unicode_mapping.py)
gui/                     okna i widżety programu
  experiment_panel.py    panel z drzewem pomiarów, menu, wczytywanie, zapis i eksport
  export_headers.py      nagłówki plików Excel (dwa wiersze, jeden wiersz, stary format) i ich zapis
  excel_export.py        eksport próbek, zaznaczonych pomiarów i listy analiz do Excela (pytania o miejsce i nadpisanie)
  session_backup.py      automatyczne kopie sesji i przywracanie po awarii
  theme.py               motyw (jasny, ciemny, zgodny z systemem): kolory, wygląd okien, ikony, kolory wykresów
  analyses/              okna analiz:
    double_layer.py      Cdl i ECSA
    overpotentials.py    nadpotencjały
    tafel.py             analiza Tafela
    chronopoints.py      chronopunkty
    mean_calculator.py   średnie krzywe
    mini_origin.py       Mini Origin
    analysis_frame.py    wspólny układ okien analiz (rozmiar, paski, przyciski)
    analysis_window.py   lista analiz („Wyniki analiz”)
  plots/                 wykresy:
    plotting_area.py     wykres główny i wykresy okien analiz (CDL, Tafel, chronopunkty, OCP)
    plot_style.py        wspólne ustawienia „Czcionki i wygląd” i paleta kolorów
    plot_units.py        podpisy osi i jednostki (A, mA, µA) na wykresach
    save_plot.py         wspólne „Zapisz wykres…” i pamiętanie folderu zapisu
    painting.py          kolory krzywych i ikonki linii na liście
  dialogs/               okna i panele o pomiarach:
    parameters_dialog.py okno Parametry pomiaru (powierzchnia, elektroda odniesienia, Ru)
    reference_manager.py menedżer elektrod odniesienia (kalibracje z pomiarów OCP)
    gamry_sequence.py    sekwencje Gamry (.GSequence): wybór wartości ze zmiennych sekwencji
    measurement_details.py  karta „Szczegóły pomiaru”
    area_warning.py      ostrzeżenie o braku powierzchni elektrody
  widgets/               wspólne elementy okien:
    small_widgets.py     listy wyboru pomiarów, pola liczb, okno wyboru punktu (np. Ru z EIS)
    pandas_viewer.py     tabele wyników i podgląd danych pomiaru
    gui_functions.py     wczytywanie plików, otwieranie folderów i plików w systemie, skróty klawiszowe
  integrations/          inne programy:
    deareis.py           uruchamianie DearEIS
    origin_export.py     eksport do Origin (tylko Windows)
    zview.py             eksport pomiarów EIS do ZView (pytania o folder i nadpisanie)
  configuration/         ustawienia domyślne i wzór pliku elektrod odniesienia
  resources/             ikony i plik zasobów Qt; icons/tabler/ i icons/custom/ to ikony liniowe (SVG) programu
tests/                   testy (pytest)
input/                   przykładowe pliki .DTA używane przez testy
lokalne/                 Twoje pliki robocze (wyniki, stare pliki stanu); tylko na dysku, poza repozytorium
requirements*.txt        listy pakietów
todo.txt                 lista planowanych zmian
ZMIANY.md                opis zmian, instrukcja analiz, co mogło zmienić wyniki
```

Klasy pomiarów są w `core/experiments/`, a pliki stanu programu (*Plik → Zapisz stan programu…*, format pickle) zapisują ścieżki do tych klas.
Dlatego przenoszenie tego folderu albo zmiana nazw klas w nim sprawi, że starych plików pickle nie da się wczytać.

### Twoje dane programu (poza repozytorium)

Program zapisuje je w folderze danych programu: na macOS
`~/Library/Application Support/MyChemistryLab/ElectrodeAnalyzer/`, na Windows
`%APPDATA%\MyChemistryLab\ElectrodeAnalyzer\`.

- `elektrody_odniesienia.json`: elektrody odniesienia i ich kalibracje z menedżera elektrod. Przy pierwszym
  uruchomieniu program kopiuje tu `gui/configuration/reference_potentials.json` z całą zawartością; ten plik
  w repozytorium jest tylko wzorem i program go nie zmienia. Poprzednia wersja zostaje jako
  `elektrody_odniesienia.json.bak` (program wczyta ją sam, jeśli główny plik będzie uszkodzony).
- `sesje/`: automatyczne kopie sesji (*Plik → Przywróć kopię automatyczną…*).

Testy zapisują te pliki tylko w folderze tymczasowym.

Ikony:
- [Tabler Icons](https://tabler.io/icons) (Paweł Kuna), licencja MIT, zobacz `gui/resources/icons/tabler/LICENSE.txt`;
  ikony w `gui/resources/icons/custom/` są narysowane w tym samym stylu dla tego programu;
- [Fugue Icons](https://p.yusukekamiyamane.com/) (Yusuke Kamiyamane), licencja CC BY 3.0, zobacz
  `gui/resources/Fugue_icons/fugue-icons-3.5.6/README.txt`; dawne ikony programu, zostają w zasobach.
