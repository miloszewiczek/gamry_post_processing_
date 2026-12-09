"""Mini Origin, the table of curves: visible, colour, name in the legend, line; a mean has its curves under it."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QColorDialog

from conftest import load_experiments


@pytest.fixture
def mini(qapp, messages):
    """Three HER curves: two of Probka_A, one of Probka_B."""
    from core import ExperimentManager
    from gui.analyses.mini_origin import MiniOriginDialog
    manager = ExperimentManager()
    experiments = load_experiments('HER_#1_#[123].DTA')
    for e, sample in zip(experiments, ('Probka_A', 'Probka_A', 'Probka_B')):
        manager.add_experiment(e, sample)
    window = MiniOriginDialog(experiments, manager=manager)
    yield window
    window.close()


def top_rows(window):
    tree = window.drzewo_krzywych
    return [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]


def children(item):
    return [item.child(j) for j in range(item.childCount())]


def legend(window):
    window.odswiez_wykres()
    return [t.get_text() for t in window.ax.get_legend().get_texts()] if window.ax.get_legend() else []


def test_every_curve_is_a_row(mini):
    rows = top_rows(mini)
    assert [r.text(2) for r in rows] == [s['nazwa'] for s in mini.serie]
    assert all(r.checkState(0) == Qt.Checked for r in rows)
    assert [r.text(3) for r in rows] == ['1.8'] * 3                       # the width next to the line
    assert mini.drzewo_krzywych.currentItem() is rows[0]                   # the first curve selected


def test_a_mean_has_its_curves_under_it(mini):
    mini.serie[2]['widoczna'] = False
    mini._odswiez_liste_widget()
    mini.utworz_srednia_z_zaznaczonych()
    rows = top_rows(mini)
    assert [r.text(2) for r in rows] == [mini.serie[2]['nazwa'], mini.serie[3]['nazwa']]
    mean = rows[1]
    assert mean.font(2).bold() and mean.isExpanded()
    assert [c.text(2) for c in children(mean)] == [mini.serie[0]['nazwa'], mini.serie[1]['nazwa']]
    assert all(c.checkState(0) == Qt.Unchecked for c in children(mean))     # hidden, as before
    assert mini.drzewo_krzywych.currentItem() is mean                      # the new mean selected

    children(mean)[0].setCheckState(0, Qt.Checked)                         # show one curve of the mean again
    assert mini.serie[0]['widoczna'] and mini.serie[0]['nazwa'] in legend(mini)
    assert children(top_rows(mini)[1])[0].checkState(0) == Qt.Checked      # still under the mean


def test_removing_a_mean_brings_its_curves_back(mini):
    mini.utworz_srednia_z_zaznaczonych()                                   # all three
    assert len(top_rows(mini)) == 1
    mini.usun_wybrana_krzywa()                                             # the selected mean
    assert [r.text(2) for r in top_rows(mini)] == [s['nazwa'] for s in mini.serie] and len(mini.serie) == 3
    assert all(r.checkState(0) == Qt.Unchecked for r in top_rows(mini))


def test_mean_of_each_sample(mini):
    mini.utworz_srednie_wg_probek()
    rows = top_rows(mini)
    assert [len(children(r)) for r in rows] == [2, 1]
    assert [r.text(2) for r in rows] == ['Probka_A (Średnia n=2)', 'Probka_B (Średnia n=1)']


def test_name_typed_in_the_table_is_the_legend(mini):
    top_rows(mini)[1].setText(2, 'Katoda po teście')
    assert mini.serie[1]['nazwa'] == 'Katoda po teście'
    assert 'Katoda po teście' in legend(mini)
    top_rows(mini)[1].setText(2, '   ')                                    # an empty name is not taken
    assert mini.serie[1]['nazwa'] == 'Katoda po teście'


def test_line_and_colour_of_the_selected_curve(mini, monkeypatch):
    mini.drzewo_krzywych.setCurrentItem(top_rows(mini)[2])
    mini.cmb_line_style.setCurrentIndex(1)
    mini.spn_line_width.setValue(3.0)
    assert (mini.serie[2]['styl_linii'], mini.serie[2]['grubosc']) == ('--', 3.0)
    assert top_rows(mini)[2].text(3) == '3'
    line = [l for l in mini.ax.get_lines() if l.get_label() == mini.serie[2]['nazwa']][0]
    assert line.get_linestyle() == '--' and line.get_linewidth() == 3.0

    monkeypatch.setattr(QColorDialog, 'getColor', staticmethod(lambda *a, **k: QColor('#123456')))
    row = top_rows(mini)[0]
    mini.kliknieto_wiersz_krzywej(row, 1)                                  # the colour square
    assert mini.serie[0]['kolor'] == '#123456'
    assert mini.drzewo_krzywych.currentItem().text(2) == mini.serie[0]['nazwa']


def test_show_and_hide_all(mini):
    mini.ustaw_widocznosc_wszystkich(False)
    assert all(r.checkState(0) == Qt.Unchecked for r in top_rows(mini)) and legend(mini) == []
    mini.ustaw_widocznosc_wszystkich(True)
    assert len(legend(mini)) == 3


def test_a_collapsed_mean_stays_collapsed(mini):
    mini.utworz_srednia_z_zaznaczonych()
    top_rows(mini)[0].setExpanded(False)
    mini.ustaw_widocznosc_wszystkich(True)                                 # the table is built anew
    assert not top_rows(mini)[0].isExpanded()


def test_tree_arrows_are_drawn_in_selected_rows_too():
    from gui import theme
    assert 'QTreeView::branch:has-children:closed {{ image: url({branch_closed}); }}' in theme.APP_STYLE
    assert 'QTreeView::branch:has-children:open {{ image: url({branch_open}); }}' in theme.APP_STYLE


def test_mouse_click_on_the_tick_and_typing_the_name(mini):
    from PyQt5.QtCore import QPoint
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication
    mini.utworz_srednia_z_zaznaczonych()
    mini.resize(1200, 800)
    mini.show()
    QApplication.processEvents()
    tree = mini.drzewo_krzywych
    child = children(top_rows(mini)[0])[0]
    rect = tree.visualItemRect(child)
    for _ in range(2):                                      # tick it, then untick it
        before = mini.serie[0]['widoczna']
        x = tree.header().sectionPosition(0) + tree.header().sectionSize(0) // 2
        QTest.mouseClick(tree.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x, rect.center().y()))
        QApplication.processEvents()
        assert mini.serie[0]['widoczna'] is (not before)
        child = children(top_rows(mini)[0])[0]              # the same row object: not built anew
        assert child.checkState(0) == (Qt.Checked if not before else Qt.Unchecked)

    tree.editItem(child, 2)
    QApplication.processEvents()
    editor = QApplication.focusWidget()
    editor.selectAll()
    QTest.keyClicks(editor, 'Pomiar 1')
    QTest.keyClick(editor, Qt.Key_Return)
    QApplication.processEvents()
    assert mini.serie[0]['nazwa'] == 'Pomiar 1' and children(top_rows(mini)[0])[0].text(2) == 'Pomiar 1'


# ---- stage 2: the settings in tabs ----------------------------------------------------------------
def test_settings_are_in_four_tabs(mini):
    assert [mini.karty.tabText(i) for i in range(mini.karty.count())] == ['Osie', 'Legenda', 'Obszar błędu', 'Wygląd']
    assert mini.karty.widget(3) is mini.style_panel


def test_legend_on_off_and_position(mini):
    mini.cmb_legend_loc.setCurrentIndex(2)                                 # upper right
    assert mini.ax.get_legend() is not None and mini.ax.get_legend()._loc == 1
    mini.chk_legenda.setChecked(False)
    assert mini.ax.get_legend() is None and not mini.cmb_legend_loc.isEnabled()
    mini.chk_legenda.setChecked(True)
    assert mini.ax.get_legend()._loc == 1 and mini.cmb_legend_loc.isEnabled()


def test_unit_switch_works_as_the_former_scale(mini):
    import numpy as np
    first = mini.serie[0]
    line = lambda: [l for l in mini.ax.get_lines() if l.get_label() == first['nazwa']][0]
    assert np.allclose(line().get_ydata(), first['y'])
    mini.grp_y_mult.button(1).click()                                     # as the user clicks it
    assert mini.mnoznik_y() == 1000.0 and np.allclose(line().get_ydata(), first['y'] * 1000)
    assert '[m' in mini.inp_ylabel.text()                                 # A → mA in the axis title
    mini.grp_y_mult.button(0).click()
    assert mini.mnoznik_y() == 1.0 and np.allclose(line().get_ydata(), first['y'])
    assert '[m' not in mini.inp_ylabel.text()


def test_kind_of_the_band_keeps_its_meaning(mini):
    import numpy as np
    mini.utworz_srednia_z_zaznaczonych()
    mean = mini.serie[-1]
    expected = {0: (mean['y'] - mean['y_std'], mean['y'] + mean['y_std']), 1: (mean['y_min'], mean['y_max']),
                2: (mean['y'] - mean['y_sem'], mean['y'] + mean['y_sem'])}
    for kind, (low, high) in expected.items():
        mini.cmb_obszar_typ.setCurrentIndex(kind)
        got_low, got_high = mini._pobierz_granice_obszaru(mean, 1.0)
        assert np.allclose(got_low, low) and np.allclose(got_high, high)
        assert len(mini.ax.collections) == 1                              # the shaded band is drawn
    mini.cmb_obszar_typ.setCurrentIndex(3)                                # none
    assert mini._pobierz_granice_obszaru(mean, 1.0) == (None, None) and len(mini.ax.collections) == 0


# ---- stage 3: symbols next to each axis title, the row of buttons ----------------------------------
def test_symbol_goes_into_the_field_of_its_button(mini):
    menu_y = mini.btn_symbole_y.menu()
    assert [a.text() for a in menu_y.actions()] == ['x²', 'x⁻²', 'x⁻¹', 'm²', 'cm²', 'cm⁻²', 'mV s⁻¹']
    mini.inp_xlabel.setFocus()
    mini._ostatnie_pole_osi = mini.inp_xlabel                              # X was clicked last
    mini.inp_ylabel.setText('C')
    mini.inp_ylabel.setCursorPosition(1)
    [a for a in menu_y.actions() if a.text() == 'cm⁻²'][0].trigger()
    assert mini.inp_ylabel.text() == 'Ccm⁻²' and 'cm⁻²' not in mini.inp_xlabel.text()
    x_before = mini.inp_xlabel.text()
    mini.inp_xlabel.setCursorPosition(len(x_before))
    [a for a in mini.btn_symbole_x.menu().actions() if a.text() == 'x⁻¹'][0].trigger()
    assert mini.inp_xlabel.text() == x_before + '⁻¹'
    mini.wstaw_symbol_do_opisu('²')                                       # the former way: the field used last
    assert mini.inp_xlabel.text() == x_before + '⁻¹²'


def test_title_and_row_of_buttons(mini):
    assert mini.windowTitle() == 'Mini Origin'
    texts = [mini.buttons.itemAt(i).widget().text() for i in range(mini.buttons.count())
             if mini.buttons.itemAt(i).widget() is not None]
    assert texts == ['Zapisz wykres…', 'Eksportuj X i Y…', 'Zamknij']
    assert mini.btn_save_excel.text() == 'Eksportuj X i Y…' and mini.btn_save_img.text() == 'Zapisz wykres…'


# ---- the superscript minus (missing from Arial) ------------------------------------------------------
@pytest.mark.parametrize('typed, drawn', [
    ('C [F cm⁻²]', 'C [F cm$\\mathregular{^{-2}}$]'),
    ('C [F cm^-2]', 'C [F cm$\\mathregular{^{-2}}$]'),
    ('v [mV s⁻¹]', 'v [mV s$\\mathregular{^{-1}}$]'),
    ('j [A/cm²]', 'j [A/cm²]'),                                           # ² is in the font: as before
    ('j_{GEO} [A/cm^2]', 'j$\\mathregular{_{GEO}}$ [A/cm²]'),
])
def test_superscripts_missing_from_the_font_are_drawn_as_superscripts(typed, drawn):
    from gui.analyses.mini_origin import tekst_do_wykresu
    assert tekst_do_wykresu(typed) == drawn


def test_no_empty_box_for_the_minus_on_the_plot(mini, recwarn):
    mini.inp_ylabel.setText('C [F cm⁻²]')
    mini.inp_title.setText('v = 50 mV s⁻¹')
    mini.fig.canvas.draw()
    assert not [w for w in recwarn if 'missing from font' in str(w.message)]
    assert mini.inp_ylabel.text() == 'C [F cm⁻²]'                          # the field keeps what was typed
