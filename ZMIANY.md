# Zmiany w programie Gamry Processer

Ten plik opisuje prace na gałęziach `restructure` i `nowe-gui`, połączone potem z `main`.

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
- Testy (pytest), uruchamiane jednym poleceniem; teraz 174 testy.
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
  - formaty: PNG z wybraną rozdzielczością (domyślnie 300 DPI), PDF albo SVG;
  - rozmiar „jak na ekranie” albo w cm.
- **Pamiętanie folderu:** każdy zapis pyta o miejsce i zaczyna w ostatnio używanym folderze.
  - Nazwa pliku zawiera próbkę.
  - Program zawsze pyta przed nadpisaniem pliku.
  - Eksporty danych do Excela korzystają z tego samego folderu, a ich format się nie zmienił.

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

1. Wybierz **numer krzywej** (cykl) i **potencjał**. Domyślnie jest ostatni cykl wspólny dla wszystkich plików i środek zakresu potencjału. Szara linia na wykresie CV pokazuje wybrany potencjał.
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
4. Po ostatnim pomiarze program pyta o nazwę analizy.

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

Służy do przygotowania wykresu do pracy lub publikacji.

- Możesz ustawić:
  - nazwy w legendzie, kolory, styl i grubość linii;
  - średnią z obszarem błędu (±SD, ±SE lub min–max);
  - zakresy osi i podpisy osi;
  - mnożnik 1× / 1000×;
  - czcionki i rozmiar w cm.
- **„Zapisz wykres w skali 1:1 dla Worda (300 DPI)”** zapisuje PNG, PDF lub SVG w podanym rozmiarze.
- **„Zapisz kolumny X i Y do Excela / CSV”** zapisuje dane do LabPlot.

### DearEIS (Alt+6)

Otwiera zaznaczone pomiary EIS w zewnętrznym programie DearEIS. Instalacja jest opisana w README.

---

## 3. Co sprawdzić

Po pobraniu tej wersji:

1. **Testy:** `.venv/bin/python -m pytest`. Wynik powinien kończyć się linią `174 passed`.
2. **Własne dane:** wczytaj jeden folder i ustaw powierzchnię, elektrodę odniesienia i Ru.
   - Na wykresie powinno być „E vs RHE” i prąd w mA/cm².
   - Bez ustawionych parametrów powinno być „E vs odn.” i „I”.
3. **Porównanie wyników:** wykonaj każdą analizę na danych, które masz już policzone starszą wersją, i porównaj liczby.
   - Szczególnie Cdl metodą całkową, średnie krzywe i chronopunkty z Ru (rozdział 4).
4. **Zapis wykresu:**
   - zapisz wykres z okna CDL w rozmiarze np. 16 × 8 cm i otwórz plik;
   - zapisz drugi raz: okno zapisu powinno zacząć w tym samym folderze;
   - zapisz pod istniejącą nazwą: program powinien zapytać przed nadpisaniem.
5. **Eksporty:** otwórz eksport do Excela (analizy, CDL i Mini Origin). Arkusze i kolumny powinny wyglądać tak jak dotąd.

---

## 4. Co mogło zmienić wyniki względem pierwotnej wersji

Te zmiany wprowadzono w pierwszych commitach z poprawkami: `f6e5815`, `60ccd93`, `7e06c23`, `d5776b4` i `3be6e7c`. Każda była sprawdzana na plikach z `input/`.

Wszystkie późniejsze zmiany okien (menu, osie, okna analiz, tłumaczenie, zapis) **nie zmieniły wyników**. Przed tymi zmianami i po nich porównano wyniki CDL, nadpotencjałów, Tafela, chronopunktów, średniej i eksportów Mini Origin dla plików z `input/`: są identyczne.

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
- nazwy kolumn i arkuszy w eksportach (nie zostały zmienione).

---

## 5. Co zostało w todo.txt

Najważniejsze otwarte sprawy:

- **Okno główne:**
  - wybór kolumn X i Y oraz cyklu do rysowania;
  - przycisk odświeżania;
  - podgląd pomiaru po jednym kliknięciu na liście.
- **Okno „Parametry pomiaru”:** jest częściowo po angielsku; potrzebne są jasne podpisy, jednostki i informacja, do których pomiarów trafiają wartości.
- **Jedno menu Eksport,** w którym każdy eksport pyta o miejsce, pamięta folder i pyta przed nadpisaniem.
- **Okno główne:** „Zapisz wykres” na pasku wykresu otwiera jeszcze okno zapisu z matplotlib. Trzeba go podłączyć do wspólnego zapisu z okien analiz.
- **Lista analiz („Wyniki analiz”) i tabele wyników** są jeszcze po angielsku. Okienka „Osie i krzywe” i „Marginesy wykresu” pochodzą z matplotlib i są po angielsku.
- **Nazwy kolumn w eksportach:** kolumna „E vs RHE [V]” jest używana także bez potencjału odniesienia, choć wtedy zawiera potencjał względem elektrody odniesienia. Zmiana nazw zmieni eksportowane pliki i stare pliki pickle, więc wymaga decyzji.
- **Okienka w `core/`:** pytanie o nazwę analizy i wybór pliku przy zapisie analiz powinny trafić do `gui/`.
- **Inne:**
  - brakująca ikona „+” w menedżerze elektrod odniesienia;
  - pH ustawiane globalnie;
  - podgląd danych na żywo;
  - automatyczna obróbka całych folderów;
  - raporty.
