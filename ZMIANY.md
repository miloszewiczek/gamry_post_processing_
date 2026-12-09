# Zmiany w programie Gamry Processer

Ten plik opisuje prace na gałęziach `restructure`, `nowe-gui`, `ulepszenia-2` i `motyw`, połączone potem z `main`,
oraz dalsze prace na gałęzi `Claudzik` (także na GitHubie; tamtejszy `main` nie był zmieniany) i na gałęzi
`eksport-naglowki` (z `Claudzik`) i `mini-origin` (z `eksport-naglowki`), na razie tylko na dysku.

Punktem odniesienia jest **pierwotna wersja** programu, czyli `origin/main`, commit `a4f6fd8`.
Na końcu jest lista zmian, które **mogły zmienić wyniki** względem tej wersji.

Szczegóły techniczne są w historii gita (`git log`). Instalacja i uruchamianie są opisane w [README.md](README.md).

---

## 1. Co się zmieniło

### Obliczenia (poprawione błędy)

Wszystkie zmiany, które wpływają na liczby, są opisane w rozdziale 4.

Krótko:
- poprawiona metoda całkowa Cdl;
- jawne Ia − Ic w metodzie różnicowej, z wynikiem Cdl = nachylenie / 2;
- nowe średnie krzywe;
- Tafel działa także dla OER;
- poprawki w chronopunktach i nadpotencjałach;
- przeliczanie danych po zmianie parametrów pomiaru.

### Porządki w projekcie

- Kod okien przeniesiony do `gui/`, a obliczenia zostały w `core/`. `core/` nie korzysta z `gui/`.
- Usunięte nieużywane skrypty i resztki odtwarzacza muzyki. Można je odzyskać z historii gita.
- Usunięty kod, którego nie dało się uruchomić.
- Lista pakietów w `requirements.txt`, README po polsku.
- Testy (pytest), uruchamiane jednym poleceniem; teraz 232 testy.
- Pliki wyników i pliki doktoratu zostają na dysku, ale nie trafiają do repozytorium.

### Okno główne

- **Menu i pasek narzędzi po polsku:** Plik, Edycja, Parametry, Analizy, Eksport, Widok. Jeden pasek z podpisanymi przyciskami.
- **Skróty dopasowane do macOS.** Klawisz Delete usuwa zaznaczone pomiary z listy.
- **Układ okna:**
  - po lewej drzewo pomiarów, po prawej wykres;
  - pod wykresem dolny panel z kartami: „Krzywe na wykresie”, „Wyniki analiz” i „Szczegóły pomiaru”;
  - dolny panel chowa się skrótem Ctrl+J.
- **Wykres:**
  - polski pasek wykresu;
  - legenda z nazwami plików;
  - marginesy, które nie ucinają podpisów;
  - różne kolory krzywych.
- **Osie i jednostki:**
  - podpis osi bierze się z rysowanej kolumny;
  - prąd w A, mA, µA albo nA, bez ukrytego mnożnika „1e-6”;
  - „E vs odn.”, gdy nie ustawiono potencjału odniesienia;
  - żółty pasek, gdy na jednym wykresie mieszają się różne wielkości.
- **Odświeżanie:** wykres się odświeża po zmianie parametrów pomiaru.
- **Ostrzeżenia:**
  - o potencjałach względem Eoc (flaga T w nagłówku pliku); niczego nie przelicza;
  - o braku powierzchni elektrody w oknach nadpotencjałów, chronopunktów i Tafela.
- **Origin:** eksport do Origin jest dostępny tylko tam, gdzie Origin jest zainstalowany.
- **DearEIS** otwiera się z wybranymi pomiarami EIS.

### Okna analiz

Dotyczy okien: CDL i ECSA, Nadpotencjały, Tafel, Chronopunkty, Średnia krzywa i Mini Origin.

- **Wspólny układ:**
  - po lewej wybór pomiarów („Dostępne pomiary” → „Do analizy”);
  - nad wykresem pasek wykresu i niebieski pasek z instrukcją i postępem („Pomiar 2 z 5: …”);
  - na górze żółte ostrzeżenia;
  - na dole jeden rząd przycisków: główna akcja wyróżniona, „Zamknij” po prawej.
- **Rozmiar okien** mieści się na ekranie MacBooka Air.
- **Wspólny panel „Czcionki i wygląd”:** krój, styl, rozmiary w pt i siatka.
  - Ustawienia są te same we wszystkich oknach i zostają po ponownym uruchomieniu programu.
  - Na liście są tylko czcionki zainstalowane w systemie.
- **Jedna paleta kolorów** we wszystkich wykresach.
- **Osie z jednostkami** (µA, mA/cm², V/dec) zamiast mnożników 1e-6. Zmienia się tylko rysunek, dane zostają w A.
- **Okno CDL:**
  - wynik (nachylenie, C_dl, r²) w ramce w lewym górnym rogu wykresu dopasowania i w tabeli pod wykresami;
  - wykresy nie zmieniają rozmiaru po obliczeniu;
  - gdy jest mało miejsca, wykresy stoją jeden nad drugim;
  - przycisk „Schowaj panele boczne” daje więcej miejsca na wykresy.
- **Tafel:**
  - podpisy osi;
  - zakres osi pochodnej dobierany z danych, nie więcej niż ±1 V/dec (dawniej zawsze −1…1).
- **Nadpotencjały:** obok każdej gęstości prądu podpowiedź w czytelnej jednostce („= −10 mA/cm²”).
- **Mini Origin:**
  - domyślne podpisy osi jak w oknie głównym;
  - domyślny mnożnik 1×;
  - zapis obrazu 1:1 także do SVG.
- **Wszystkie teksty po polsku.** Skróty i nazwy naukowe zostały: CDL, ECSA, GEO, RHE, OER, C_dl, r².
- **„Zapisz wykres…”:**
  - jest w każdym oknie z wykresem (przycisk i dyskietka na pasku);
  - formaty: PNG z wybraną rozdzielczością (domyślnie 300 DPI), PDF albo SVG (od etapu „ulepszenia-2” także TIFF, EPS i JPG);
  - rozmiar „jak na ekranie” albo w cm.
- **Pamiętanie folderu:** każdy zapis pyta o miejsce i zaczyna w ostatnio używanym folderze.
  - Nazwa pliku zawiera próbkę.
  - Program zawsze pyta przed nadpisaniem pliku.
  - Eksporty danych do Excela korzystają z tego samego folderu, a ich format się nie zmienił.

### Etap „ulepszenia-2”

- **Kopie sesji i przywracanie po awarii:**
  - program sam zapisuje stan w tle: po wczytaniu plików, po zmianie parametrów, po każdej zapisanej analizie
    i co 5 minut (tylko gdy coś się zmieniło); trzyma 5 ostatnich kopii, spakowanych;
  - zapis jest bezpieczny: najpierw do pliku tymczasowego, potem podmiana; awaria w trakcie zapisu nie psuje
    poprzedniej kopii;
  - po awarii przy starcie pytanie „Przywrócić poprzednią sesję?”; po „Nie teraz” kopia zostaje odłożona
    (dopisek „_po_awarii”) i nowe kopie jej nie skasują;
  - *Plik → Przywróć kopię automatyczną…* (lista kopii) i *Plik → Automatyczne kopie sesji* (wyłączenie);
  - *Otwórz zapisany stan…* otwiera też kopie automatyczne; przywrócenie stanu nie podwaja już analiz;
  - ręczny *Zapisz stan programu…* też zapisuje przez plik tymczasowy, w tym samym formacie co dotąd.
- **Jedna metoda zapisu wykresów** we wszystkich oknach: wykres główny, okna analiz, Mini Origin, wykres OCP
  w menedżerze elektrod i okno wyboru punktu EIS.
  - Dyskietka na pasku i przyciski „Zapisz wykres…” otwierają to samo okno.
  - Nowa opcja „Przytnij białe marginesy”. W Mini Origin jest domyślnie włączona, a okno zaczyna z rozmiarem
    z panelu, więc pliki są takie same jak z dawnego przycisku „Zapisz wykres w skali 1:1 dla Worda (300 DPI)”.
  - Zamiast okienka „Zapisano wykres” niebieski pasek na wykresie pokazuje, gdzie jest plik.
- **Mini Origin:** bez osobnego przycisku na pasku. Otwiera się z menu Analizy (Alt+5) i spod prawego przycisku.
- **Elektrody odniesienia poza repozytorium:** w pliku `elektrody_odniesienia.json` w folderze danych programu
  (obok kopii sesji). Przy pierwszym uruchomieniu program kopiuje tam plik z repozytorium. Zapis przez plik
  tymczasowy, poprzednia wersja zostaje jako `.bak`. Przycisk „+” w menedżerze elektrod ma ikonę.
- **Analizy zapamiętują, jak powstały** (typ, data, ustawienia okna, pliki źródłowe). Tabele wyników i eksporty
  się nie zmieniły; to przygotowanie pod przyszłe zestawienie wyników w jednej tabeli.
- **Nowa struktura `gui/`:**

  | Folder | Co zawiera |
  |---|---|
  | `gui/analyses/` | okna analiz, ich wspólny układ i lista analiz |
  | `gui/plots/` | wykresy, styl, jednostki, zapis wykresu, kolory |
  | `gui/dialogs/` | Parametry pomiaru, menedżer elektrod, sekwencje Gamry, Szczegóły pomiaru, ostrzeżenie o powierzchni |
  | `gui/widgets/` | wspólne elementy okien (listy wyboru, tabele, funkcje pomocnicze) |
  | `gui/integrations/` | DearEIS i Origin |

  W `gui/` zostały `experiment_panel.py` i `session_backup.py`. `core/` się nie zmienił, więc stare pliki stanu
  (pickle) nadal się wczytują.
- **Porządki:**
  - usunięty nieużywany kod (m.in. `base_analysis_window.py`), wydruki diagnostyczne i nieużywane importy;
  - nowe nazwy: `requirements-win.txt`, `gui/dialogs/gamry_sequence.py`; `toolbar.py` w `main_app.py`;
  - pliki robocze w ignorowanym folderze `lokalne/`; stare środowisko `venv/` przeniesione poza projekt;
  - VS Code nie pokazuje w drzewie plików `__pycache__`, `.pytest_cache` i `.DS_Store`.

### Etap „motyw”

- ***Widok → Motyw*:** Jasny, Ciemny albo Zgodny z systemem (domyślnie). Zmiana działa od razu, bez ponownego
  uruchomienia; wybór zostaje zapamiętany. Przy „Zgodny z systemem” program zmienia się razem z macOS.
- **Nowy wygląd okien** w obu motywach: jasne, spokojne tło, białe pola, niebieskie wyróżnienia, zaokrąglone przyciski,
  wyraźne pola wyboru, cienkie paski przewijania. Wszystkie kolory są w jednym pliku, `gui/theme.py`.
- **Ikony liniowe** w stylu Tabler (licencja MIT) na pasku narzędzi, w menu, na liście pomiarów i na pasku wykresu.
  Ikony z `My_icons` (CDL, Tafel, chronopunkty, nadpotencjały, DearEIS, Origin, HDF5, ECSA, LabPlot) są przerysowane
  w tym samym stylu, oryginały zostały. Ikony zmieniają kolor razem z motywem. Ikony Fugue zostały w zasobach.
- **Wykresy:** w ciemnym motywie wykres na ekranie jest ciemny (tło, osie, podpisy), a krzywe zachowują swoje kolory.
  **Zapisane obrazy są zawsze jasne**, takie same jak dotąd. Mini Origin zostaje jasny.
- **Paski i kolory stanu** (niebieski pasek z instrukcją, żółte ostrzeżenia, kolory próbek na liście: przeliczone wszystkie pomiary,
  część pomiarów, żaden) mają wersje dla ciemnego motywu.
- Okna zapisu i wyboru plików oraz okno wyboru koloru są oknami macOS i zmieniają się razem z motywem.

### Gałąź „Claudzik”: zmiany z GitHuba i poprawki

Na GitHubie w `main` pojawiło się 8 commitów Miłosza Kożusznika (15 XI – 8 XII 2026). Nie zostały połączone
wprost, bo dotyczą starej struktury folderów (`gui_PtQt/`), a część miała błędy. To, co działa i jest potrzebne,
zostało przeniesione ręcznie do nowej struktury. Dwa ostatnie commity (8 XII: ujemne wartości w CDL w zakresie
od −20 do 20 V i poprawka błędu zapisu analizy Tafela) dotyczą rzeczy, które są tu już zrobione:

- **Wartości ujemne:**
  - CDL: pole „Potencjał [V]” przyjmuje wartości ujemne; dawniej ujemny środek zakresu CV zmieniał się w 0
    i analiza nie dawała wyniku;
  - Parametry pomiaru: potencjał elektrody odniesienia, przesunięcie (offset, np. z kalibracji) i potencjał względem
    RHE; Nadpotencjały: potencjał reakcji „Własny”. Dawniej wartość ujemna zmieniała się w 0 bez ostrzeżenia.
- **Wczytaj folder…: filtr nazw** (z GitHuba, „QuasiRegex”): pole „Tylko pliki, których nazwa zawiera:”. Tekst jest
  szukany w nazwie pliku (na GitHubie w całej ścieżce), wielkość liter bez znaczenia; pliki .GSequence zawsze się wczytują.
- **Przelicz: kolor próbki od razu** (z GitHuba): bez przebudowy drzewa, więc rozwinięte gałęzie i zaznaczenie zostają.
- **Eksport → Pliki EIS do ZView (.z60)…** (z GitHuba): pliki takie same co do bajtu jak z wersji z GitHuba.
  Poprawki: program pyta o folder i przed nadpisaniem (Tak / Nie: pomiń / Anuluj); plik, którego nie da się odczytać,
  jest pomijany (na GitHubie dostawał dane poprzedniego pliku); na koniec okienko z listą zapisanych i pominiętych.
- **Tafel: arkusz „Regression lines”** (z GitHuba, napisane od nowa, bo tam zapis analizy kończył się błędem): dwa
  punkty dopasowanej prostej każdego pomiaru (początek i koniec zakresu), z nazwami kolumn jak w „Raw Data”.

Nie przeniesiono: pliku danych `C225FT.h5` (50 MB), zmian w `.gitignore` (`*.pkl`, `*.csv`), osobnych menu
„Experiment” i „Utilities” (wszystko jest w polskich menu) ani zmian kolorów (zrobione w motywie).

### Gałąź „mini-origin”: nowy układ Mini Origin

Układ według szkicu zaakceptowanego 9 XII 2026, w trzech etapach. Wszystkie dotychczasowe funkcje zostały.

- **Tabela krzywych zamiast listy:** widoczność, kolor, nazwa w legendzie i podgląd linii w jednym wierszu; średnia
  pogrubiona, z krzywymi, z których powstała, pod nią (dawniej znikały z wykresu bez śladu, z dopiskiem
  „[ŚREDNIA + TŁO]” przy średniej). Przyciski średnich pod tabelą.
- **Karty zamiast przewijanej kolumny:** Osie, Legenda, Obszar błędu, Wygląd.
- **„Jednostka Y”** zamiast „Skala osi Y: 1x / 1000x”: działa tak samo (te same liczby na wykresie, w obszarze
  błędu i w eksporcie X i Y, ta sama zmiana `[A/` na `[mA/` w podpisie osi); napisy przycisków biorą się z jednostki
  krzywych (A/cm² / mA/cm², A / mA).
- **Symbole przy polach osi:** każde pole ma swój przycisk „x²”; dawniej znak trafiał do pola klikniętego ostatnio.
- **Pasek przycisków:** „Zapisz wykres…”, „Eksportuj X i Y…”, „Zamknij”; tytuł okna „Mini Origin”.
- **Poprawki:**
  - indeks górny z minusem (np. `cm⁻²`, `s⁻¹`): czcionka Arial nie ma tego znaku, więc na wykresie był pusty
    prostokąt; teraz rysuje się jako indeks górny w czcionce wykresu (w polu zostaje wpisany tekst);
  - motyw: strzałka rozwijania w drzewach (także w drzewie pomiarów) jest widoczna w zaznaczonym wierszu.

### Gałąź „eksport-naglowki”: czytelne nagłówki w Excelu

Kolumny w plikach Excel były podpisane ścieżką pliku i nazwą kolumny z programu, w kilku wierszach nagłówka,
z pustym wierszem i numerami wierszy. Teraz nagłówek mówi, czym są wartości. Zmienia się **tylko zapis plików**:
obliczenia, dane w programie i pliki stanu (pickle) są takie same.

- **Trzy układy nagłówków** (menu *Eksport*, wybór zapamiętany):
  - **dwa wiersze** (domyślnie): nad kolumnami pomiaru `Probka_A – HER_#1_#1` (scalone komórki), pod nim
    `E vs RHE [V]`, `I [A]`, `J_GEO [A/cm²]`; oba wiersze zostają na górze przy przewijaniu;
  - **jeden wiersz (LabPlot)**: `Probka_A – HER_#1_#1 – E vs RHE [V]`;
  - **stary format**: jak dawniej.
- **Podpis pomiaru:** „próbka – nazwa pliku bez .DTA”; gdy próbka ma tag, zamiast próbki jest tag. Dodatkowe
  poziomy, gdy są: `Curve 0` (tylko gdy krzywe się różnią), `E vs RHE = 0.000 V` (EIS), `Duration = 1200.0 s` (OCP).
- **Wielkości:** angielskie symbole z jednostką zawsze w nawiasie: `J_GEO [A/cm²]`, `Slope [F]`, `Intercept [A]`,
  `R² [-]`, nadpotencjał jako `η at J_GEO = -0.01 A/cm² [V]`. Liczby są w tych samych jednostkach co dawniej.
- **Wyniki analiz** (jeden pomiar w wierszu): kolumny `Measurement` (albo `Sample`), `Cycle` i wielkości, wartości
  w każdym wierszu (bez scalonych komórek); jeden wiersz nagłówka także w układzie dwóch wierszy.
- **Wszystkie eksporty do Excela:** *Analizy do Excela (LabPlot)*, *Wszystkie próbki do Excela*, *Zapisz do Excela…*
  (prawy przycisk), *Zapisz analizy…* (lista analiz), eksport z okna CDL i z Mini Origin (także CSV).
- **Pytanie o miejsce i o nadpisanie:**
  - *Wszystkie próbki do Excela* pyta o folder i zapisuje tam po jednym pliku na próbkę (dawniej bez pytania obok
    pomiarów); przy istniejących plikach: Tak (nadpisz) / Nie (pomiń) / Anuluj;
  - *Zapisz do Excela…* otwiera okno zapisu (dawniej tylko nazwa, plik w bieżącym folderze programu);
  - *Zapisz analizy…*: filtr plików Excel, bez podwójnego `.xlsx.xlsx`; zbyt długie nazwy arkuszy są skracane
    do 31 znaków (tyle przyjmuje Excel), powtórzone dostają `_2`.
- **Poprawki przy okazji:**
  - okno CDL: eksport bez kliknięcia „Dodaj” kończył się błędem „cannot unpack non-iterable NoneType”; teraz zapisuje
    bieżące obliczenie;
  - okno CDL: krzywe CV miały kolumnę „Y_Current” także przy gęstości prądu; teraz nagłówek podaje prawdziwą wielkość;
  - Mini Origin: przy skali 1000× nagłówek ma jednostkę `mA/cm²` (albo `mA`), zgodnie z liczbami w pliku;
  - *Wszystkie próbki do Excela*, *Zapisz do Excela…* i *Zapisz analizy…* zapisują najpierw plik tymczasowy obok,
    więc nieudany zapis (np. plik otwarty w Excelu) nie psuje starego pliku; program mówi, czego nie zapisał.

---

## 2. Jak wykonać każdą analizę

Zawsze zaczyna się tak samo:
1. Wczytaj pliki: *Plik → Wczytaj pliki…* (Ctrl+O) albo *Wczytaj folder…* (Ctrl+Shift+O).
2. Zaznacz pomiary i ustaw parametry: *Parametry → Parametry pomiaru…* (Ctrl+Shift+P).
   - powierzchnia elektrody [cm²];
   - potencjał elektrody odniesienia i pH (przeliczenie na RHE);
   - Ru (korekcja iR).

   ECSA ustawia się w *Parametry → Ustaw ECSA…* (Ctrl+Shift+C).
3. Zaznacz pomiary do analizy i wybierz analizę z menu *Analizy*.
4. W oknie analizy przenieś pomiary z listy „Dostępne pomiary” na „Do analizy” (przycisk `>>` przenosi wszystkie).
5. Po zapisaniu analiza pojawia się na karcie **„Wyniki analiz”** w dolnym panelu.
   - Dwuklik otwiera tabelę.
   - *Eksport → Analizy do Excela (LabPlot)…* (Alt+7) zapisuje analizy do pliku.

### CDL i ECSA (Alt+1)

Potrzebne są pliki CV wykonane przy różnych szybkościach skanowania. Okno można też otworzyć prawym przyciskiem na plikach CV → *ECSA*.

1. Wybierz **numer krzywej** (cykl) i **potencjał** (także ujemny). Domyślnie jest ostatni cykl wspólny dla wszystkich plików i środek zakresu potencjału. Szara linia na wykresie CV pokazuje wybrany potencjał.
2. Kliknij **„Oblicz CDL”**.
   - Po prawej pojawia się prosta ΔI = Ia − Ic w funkcji szybkości skanowania.
   - Wynik jest w ramce i w tabeli pod wykresami: nachylenie, C_dl = nachylenie / 2 i r².
3. **„Dodaj do tabeli”** zapamiętuje wynik. Możesz powtórzyć kroki 1–3 dla innych potencjałów lub cykli.
4. **„Zapisz analizę”** zapisuje wszystkie wiersze tabeli jako jedną analizę. Program pyta o nazwę.
5. Inne przyciski:
   - **„Eksportuj CDL + CV do Excela (LabPlot)”** zapisuje punkty, dopasowanie i krzywe CV;
   - **„Ustaw kolory próbek…”** zmienia kolory;
   - **„Zapisz wykres…”** zapisuje rysunek.

### Nadpotencjały (Alt+2)

Potrzebne są pliki LSV.

1. Wybierz **reakcję**: RHE (0 V), OER (1,23 V) albo „Własny” i wpisz potencjał.
2. Wpisz gęstości prądu, np. `-10 -20 -50`, wybierz jednostkę (domyślnie mA/cm²) i kliknij **„Dodaj”**.
   - Na liście wartość jest w A/cm², a obok w czytelnej jednostce.
   - Przy każdej wartości wybierz GEO (powierzchnia geometryczna) albo ECSA.
3. **„Oblicz nadpotencjały”**: dla każdego pliku program znajduje potencjał pierwszego punktu, w którym krzywa osiąga daną gęstość prądu, i odejmuje potencjał reakcji. Potem pyta o nazwę analizy.

Gdy brakuje powierzchni elektrody, na górze okna jest żółte ostrzeżenie.

### Analiza Tafela (Alt+3)

Potrzebne są pliki LSV, najlepiej z ustawioną powierzchnią.

1. Kliknij **„Rozpocznij analizę”**. Program pokazuje pomiary po kolei: „Pomiar 1 z N” w niebieskim pasku i w tytule okna.
   - Górny wykres: E w funkcji log₁₀|j_GEO|.
   - Dolny wykres: pochodna dE/dlog₁₀|j|. Płaski fragment pochodnej to zakres Tafela.
2. **Zaznacz myszą zakres** na górnym wykresie. Czerwona prosta i tytuł pokazują nachylenie w mV/dec.
3. **Enter** zatwierdza i przechodzi do następnego pomiaru, a **Esc** przerywa.
4. Po ostatnim pomiarze program pyta o nazwę analizy. Analiza ma arkusze „Tafel Slopes” (nachylenia), „Raw Data”
   (zaznaczone punkty) i „Regression lines” (dwa punkty dopasowanej prostej, do dorysowania np. w LabPlot).

### Chronopunkty (Alt+4)

Potrzebne są pliki chronoamperometrii.

1. **„Rozpocznij analizę”**, potem dla każdego pomiaru **kliknij punkt** na krzywej. Tytuł pokazuje czas i gęstość prądu.
2. **Enter** zatwierdza i przechodzi dalej, a **Esc** przerywa.
3. Wynik to tabela T, E vs RHE, E_iR vs RHE i J_GEO. E_iR jest puste, gdy Ru nie jest ustawione.

### Średnia krzywa (*Analizy → Średnia krzywa…*, także pod prawym przyciskiem)

1. Zaznacz w oknie pomiary do uśrednienia i kliknij **„Oblicz średnią”**.
2. Program uśrednia krzywą 0 każdego pomiaru:
   - gałąź po gałęzi;
   - na wspólnej siatce X;
   - tylko tam, gdzie wszystkie krzywe się pokrywają.

   Wynik to średnia, odchylenie standardowe i liczba krzywych w każdym punkcie.
3. Uśrednianie jest zablokowane w dwóch przypadkach, a program wyjaśnia dlaczego:
   - pomiary EIS;
   - pomiary z różnymi wielkościami, np. jeden z korekcją iR, a drugi bez.

### Mini Origin (Alt+5)

Służy do przygotowania wykresu do pracy lub publikacji. Po lewej tabela krzywych i karty ustawień, po prawej wykres
w rozmiarze, w jakim trafi do Worda.

- **Tabela krzywych:** pole widoczności, kolor (klik na kwadracie), nazwa w legendzie (dwuklik), linia (podgląd
  i grubość). Styl i grubość zaznaczonej krzywej zmienia wiersz „Zaznaczona” pod tabelą.
- **Średnia:** „Średnia z widocznych” (co najmniej 2 krzywe) albo „Średnia każdej próbki” (wg folderu lub tagu).
  Krzywe, z których powstała średnia, są ukryte i stoją w tabeli pod nią; zaznacz je, żeby znów były na wykresie.
- **Karty:**
  - *Osie*: podpisy osi (przycisk „x²” obok pola wstawia indeks górny lub jednostkę), zakresy „Od / Do / Co ile”,
    „Jednostka Y” (np. A/cm² albo mA/cm², dawniej skala 1× / 1000×), tytuł wykresu;
  - *Legenda*: włącz / wyłącz i położenie;
  - *Obszar błędu*: ±SD, min–max, ±SE albo brak, krycie obszaru;
  - *Wygląd*: czcionki, siatka i rozmiar w Wordzie (wspólne z innymi oknami).
- **„Zapisz wykres…”** (i dyskietka na pasku) zapisuje wykres w skali 1:1: domyślnie w rozmiarze z panelu, 300 DPI,
  z przyciętymi białymi marginesami (dawniej przycisk „Zapisz wykres w skali 1:1 dla Worda (300 DPI)”).
- **„Eksportuj X i Y…”** zapisuje dane do Excela albo CSV (np. dla LabPlot), w wybranej jednostce Y: nad kolumnami krzywej jej nazwa
  (np. `Probka_A – HER_#1_#1` albo `Probka_A (Średnia n=2)`), pod nią `E vs RHE [V]`, `J_GEO [A/cm²]`, a dla średniej
  `SD of J_GEO`, `J_GEO − SD` / `+ SD` (albo `min` / `max`, `− SEM` / `+ SEM`). Nazwa zmieniona na liście zostaje w pliku.

### DearEIS (Alt+6)

Otwiera zaznaczone pomiary EIS w zewnętrznym programie DearEIS. Instalacja jest opisana w README.

---

## 3. Co sprawdzić

Po pobraniu tej wersji:

1. **Testy:** `.venv/bin/python -m pytest`. Wynik powinien kończyć się linią `290 passed`.
2. **Własne dane:** wczytaj jeden folder i ustaw powierzchnię, elektrodę odniesienia i Ru.
   - Na wykresie powinno być „E vs RHE” i prąd w mA/cm².
   - Bez ustawionych parametrów powinno być „E vs odn.” i „I”.
3. **Porównanie wyników:** wykonaj każdą analizę na danych, które masz już policzone starszą wersją, i porównaj liczby.
   - Szczególnie Cdl metodą całkową, średnie krzywe i chronopunkty z Ru (rozdział 4).
4. **Zapis wykresu:**
   - zapisz wykres z okna CDL w rozmiarze np. 16 × 8 cm i otwórz plik;
   - zapisz drugi raz: okno zapisu powinno zacząć w tym samym folderze;
   - zapisz pod istniejącą nazwą: program powinien zapytać przed nadpisaniem.
5. **Eksporty:** otwórz eksport do Excela (analizy, CDL i Mini Origin). Nagłówki powinny mieć dwa wiersze
   (pomiar nad kolumnami, pod nim wielkość z jednostką); po wybraniu w menu *Eksport* starego formatu pliki
   powinny wyglądać jak dawniej.
6. **Kopie sesji:** wczytaj pliki, zapisz analizę i zamknij program siłą; przy następnym starcie program powinien
   zapytać o przywrócenie sesji.
7. **Elektrody odniesienia:** po pierwszym uruchomieniu w folderze danych programu powinien być plik
   `elektrody_odniesienia.json`; elektrodę dodawaj od razu z kalibracją (rozdział 5).

---

## 4. Co mogło zmienić wyniki względem pierwotnej wersji

Te zmiany wprowadzono w pierwszych commitach z poprawkami: `f6e5815`, `60ccd93`, `7e06c23`, `d5776b4` i `3be6e7c`. Każda była sprawdzana na plikach z `input/`.

Wszystkie późniejsze zmiany okien (menu, osie, okna analiz, tłumaczenie, zapis) **nie zmieniły wyników**. Przed tymi zmianami i po nich porównano wyniki CDL, nadpotencjałów, Tafela, chronopunktów, średniej i eksportów Mini Origin dla plików z `input/`: są identyczne.

Etap „ulepszenia-2” też **nie zmienił wyników**. Po każdym kroku porównano wyniki wszystkich analiz dla plików
z `input/` z wynikami sprzed etapu: są identyczne. Pliki z Mini Origin (PNG, PDF, SVG) zapisane nową metodą są
takie same jak dawniej: ten sam rozmiar w pikselach, PNG identyczny co do piksela, PDF i SVG z tą samą treścią.

Etap „motyw” też **nie zmienił wyników ani eksportów**. Po każdym kroku porównano wyniki wszystkich analiz dla plików
z `input/` z wynikami sprzed etapu: są identyczne. Wykresy z okna głównego, CDL, Tafela, chronopunktów, Mini Origin
i OCP zapisane w jasnym i w ciemnym motywie (jak na ekranie i 12 × 8 cm z przycięciem) są identyczne co do piksela
z zapisanymi przed etapem.

Gałąź „Claudzik” **nie zmieniła wyników**. Po każdym kroku porównano wyniki wszystkich analiz dla plików z `input/`
i zapisane wykresy (w obu motywach) z wersją sprzed zmian: są identyczne. Jedyna zmiana eksportu to **nowy arkusz**
„Regression lines” w analizie Tafela; istniejące arkusze i kolumny są takie same. Pola potencjałów przyjmują teraz
wartości ujemne, które dawniej zmieniały się w 0: wynik jest inny tylko wtedy, gdy taka wartość była potrzebna
(w obecnych plikach elektrod odniesienia nie ma wartości ujemnych).

Gałąź „eksport-naglowki” **nie zmieniła wyników ani liczb w eksportach**. Przed zmianami zapisano wszystkie eksporty
do Excela dla plików z `input/` (dwie próbki, jedna z tagiem); po każdym kroku liczby we wszystkich arkuszach są
identyczne, różnią się tylko nagłówki. W starym formacie pliki są takie same jak dawniej, komórka po komórce. Wyniki
wszystkich analiz są identyczne.

Gałąź „mini-origin” **nie zmieniła wyników ani zapisanych plików**. Przed zmianami zapisano z Mini Origin PNG, PDF,
SVG i eksport X i Y (xlsx, csv) w 8 stanach okna (m.in. średnia z obszarem SD, min–max i SE, skala 1000×, zmienione
nazwy, style i kolory); po każdym etapie wszystkie 40 plików jest identycznych. Inaczej wyglądają tylko wykresy,
których podpis ma indeks górny z minusem (np. `cm⁻²`): dawniej pusty prostokąt, teraz właściwy znak.

| Co | Dawniej | Teraz | Kiedy wynik jest inny |
|---|---|---|---|
| **Cdl, metoda całkowa** | całka z \|I\| (wartość bezwzględna), co dawało ok. 2× prąd tła, niezależnie od szybkości skanowania; dopasowanie „całkowe” w praktyce używało kolumny metody różnicowej | całka z prądu ze znakiem po całej pętli CV, podzielona przez zakres potencjału; dopasowanie używa kolumny „Integral [A]” | **zawsze**: stare wyniki metody całkowej są błędne |
| **Cdl, metoda różnicowa** | ΔI z dwóch punktów najbliższych potencjałowi, bez sprawdzania gałęzi; tabela miała tylko „Slope” | Ia z gałęzi anodowej, Ic z katodowej; w tabeli „Slope” i nowa kolumna „Cdl [F]” = Slope / 2 | na plikach z `input/` wyniki są identyczne (do 12 cyfr); mogą się różnić, gdy skan zaczyna się w środku zakresu. Uwaga: jeśli dawniej brano „Slope” jako Cdl, to ta wartość była 2× za duża |
| **Średnie krzywe** | średnia punktów o tym samym numerze wiersza | interpolacja na wspólną siatkę X, osobno dla każdej gałęzi, tylko we wspólnym zakresie; odchylenie standardowe z ddof=1; tabele „Mean” i „Interpolated” | gdy krzywe mają różną liczbę punktów albo inne wartości X; zmienił się też układ tabeli wyniku |
| **Tafel** | log₁₀ z J (dla prądów dodatnich, np. OER, wychodził błąd lub puste wartości); przy plikach z kilkoma krzywymi analizowana była ostatnia | log₁₀\|J\| dla dominującego znaku prądu; analizowana jest krzywa 0 | OER i pliki LSV z kilkoma krzywymi; HER z jedną krzywą bez zmian |
| **Chronopunkty** | potencjał z korekcją iR mógł przejść z poprzedniego pomiaru; tabela T, E_iR, J; okno przygotowywało dane LSV zamiast chronoamperometrii | E_iR liczone dla bieżącego pomiaru (puste bez Ru); tabela T, E, E_iR, J | pomiary z różnym Ru lub bez Ru; zmienił się też układ tabeli wyniku |
| **Nadpotencjały** | brak kolumn ECSA przy pomiarach bez ECSA (rozjechane wiersze lub błąd); gęstość 0 i płaskie krzywe dawały przypadkowy wynik | kolumny ECSA zawsze obecne (puste bez ECSA); dla 0 i płaskich krzywych wynik pusty | mieszanie pomiarów z ECSA i bez ECSA; gęstość 0 |
| **Zmiana parametrów po przeliczeniu** | zmiana powierzchni, potencjału odniesienia, Ru lub ECSA po pierwszym przeliczeniu mogła nie przeliczyć danych, więc analizy liczyły się ze starych wartości | dane są przeliczane od razu | gdy parametry zmieniano po wczytaniu i przeliczeniu pomiaru |

Bez wpływu na liczby:
- ostrzeżenie o potencjałach względem Eoc (flaga T) tylko informuje;
- podpisy osi w µA czy mA zmieniają tylko rysunek;
- podpowiedź w mA/cm² w oknie nadpotencjałów;
- nagłówki w eksportach do Excela (gałąź „eksport-naglowki”): inne podpisy kolumn, te same liczby; stary układ
  do wyboru w menu *Eksport*;
- metadane analiz (typ, data, ustawienia, pliki źródłowe) są zapisane obok tabel i ich nie zmieniają;
- obrazy z dyskietki w oknie głównym: dawniej okno zapisu z matplotlib (PNG w rozdzielczości ekranu), teraz wspólne
  okno zapisu (domyślnie PNG 300 DPI, białe tło), więc pliki obrazów mogą wyglądać nieco inaczej; dane na wykresie
  są te same.

---

## 5. Co zostało w todo.txt

Najważniejsze otwarte sprawy:

- **Okno główne:**
  - wybór kolumn X i Y oraz cyklu do rysowania;
  - przycisk odświeżania;
  - podgląd pomiaru po jednym kliknięciu na liście.
- **Okno „Parametry pomiaru”:** jest częściowo po angielsku; potrzebne są jasne podpisy, jednostki i informacja, do których pomiarów trafiają wartości.
- **Jedno menu Eksport:** każdy eksport do Excela pyta już o miejsce i przed nadpisaniem; ostatni folder pamiętają na
  razie tylko zapis wykresu, okno CDL i Mini Origin.
- **CDL: numer krzywej w danych analizy.** Dwa obliczenia tego samego pomiaru dla różnych krzywych mają w eksporcie
  te same podpisy (drugie z dopiskiem „(2)”). Dodanie numeru krzywej zmieni tabele analizy i pliki stanu, więc wymaga decyzji.
- **Mini Origin: „Dodaj krzywe…”** (dobieranie pomiarów bez zamykania okna): odłożone.
- **Lista analiz („Wyniki analiz”) i tabele wyników** są jeszcze po angielsku. Okienka „Osie i krzywe” i „Marginesy wykresu” pochodzą z matplotlib i są po angielsku.
- **Nazwy kolumn w eksportach:** kolumna „E vs RHE [V]” jest używana także bez potencjału odniesienia, choć wtedy zawiera potencjał względem elektrody odniesienia. Zmiana nazw zmieni eksportowane pliki i stare pliki pickle, więc wymaga decyzji.
- **Okienka w `core/`:** pytanie o nazwę analizy i wybór pliku przy zapisie analiz powinny trafić do `gui/`.
- **Zestawienie wyników w jednej tabeli** (odłożone): analizy mają już metadane, z których da się je zbudować.
- **Menedżer elektrod odniesienia:** jest po angielsku i ma ciasny układ. Elektroda zapisana bez żadnej kalibracji
  znika po ponownym uruchomieniu (tak było i wcześniej), więc dodawaj elektrodę od razu z kalibracją.
- **Drobne:** ostrzeżenie Qt o układzie przy otwieraniu okienka powierzchni (`AreaDialogBox`); nieużywane okno
  podglądu sekwencji Gamry (`SequenceViewer`); podział `gui/plots/plotting_area.py` na mniejsze pliki;
  wykres Tafela zapisany drugi raz z tego samego okna różni się od pierwszego zapisu o kilkanaście pikseli
  (tak było już przed etapem „motyw”).
- **Inne:**
  - pH ustawiane globalnie;
  - podgląd danych na żywo;
  - automatyczna obróbka całych folderów;
  - raporty.
