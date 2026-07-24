"""Substituto de QComboBox que não usa popup flutuante.

Motivação: o popup de um QComboBox é uma janela "leve" (Qt::Popup) que, em
alguns ambientes (WSLg em particular), não fecha corretamente quando a
janela principal é movida ou minimizada — ela fica visualmente presa na
tela. Depois de várias tentativas de corrigir isso reagindo a eventos
específicos (todas com efeitos colaterais diferentes dependendo do
ambiente), a solução mais robusta é simplesmente não usar esse tipo de
popup: `SelectorButton` é um botão que, ao ser clicado, abre uma janela de
seleção de verdade (`QDialog` modal) — que é gerida pelo gerenciador de
janelas normalmente, sem nenhuma das particularidades de um popup.

`SelectorButton` implementa a mesma API que o código já usa em cima de
QComboBox (addItem, clear, currentData, currentText, findData, findText,
setCurrentIndex, setItemText, setItemData, currentIndexChanged), então
funciona como substituto direto sem precisar reescrever a lógica que já
existia em cima dos comboboxes.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)


class SelectorDialog(QDialog):
    """Janela de seleção usada pelo SelectorButton."""

    def __init__(self, titulo: str, itens: list[tuple[str, object]], indice_atual: int,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.resize(340, 380)
        self.resultado_index: int | None = None

        layout = QVBoxLayout(self)

        self.campo_filtro: QLineEdit | None = None
        if len(itens) > 8:
            self.campo_filtro = QLineEdit()
            self.campo_filtro.setPlaceholderText("Filtrar...")
            self.campo_filtro.textChanged.connect(self._filtrar)
            layout.addWidget(self.campo_filtro)

        self.lista = QListWidget()
        for i, (texto, _dado) in enumerate(itens):
            item = QListWidgetItem(texto)
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.lista.addItem(item)

        if 0 <= indice_atual < self.lista.count():
            self.lista.setCurrentRow(indice_atual)

        self.lista.itemClicked.connect(self._selecionar)
        self.lista.itemActivated.connect(self._selecionar)  # Enter / duplo clique
        layout.addWidget(self.lista)

        if self.campo_filtro is not None:
            self.campo_filtro.setFocus()
        else:
            self.lista.setFocus()

    def _filtrar(self, texto: str) -> None:
        texto = texto.strip().lower()
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            item.setHidden(bool(texto) and texto not in item.text().lower())

    def _selecionar(self, item: QListWidgetItem) -> None:
        self.resultado_index = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


class SelectorButton(QPushButton):
    """Substituto de QComboBox: clique abre uma janela de seleção (não um popup)."""

    currentIndexChanged = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._itens: list[tuple[str, object]] = []
        self._indice: int = -1
        self._titulo_selecao: str = "Selecionar"
        self.clicked.connect(self._abrir_selecao)
        self._atualizar_texto()

    # ---------- configuração ----------

    def set_titulo_selecao(self, titulo: str) -> None:
        self._titulo_selecao = titulo

    # ---------- API compatível com QComboBox ----------

    def addItem(self, texto: str, userData: object = None) -> None:
        self._itens.append((texto, userData))
        if self._indice == -1:
            self._indice = 0
            self._atualizar_texto()

    def clear(self) -> None:
        self._itens = []
        self._indice = -1
        self._atualizar_texto()

    def count(self) -> int:
        return len(self._itens)

    def itemText(self, indice: int) -> str:
        if 0 <= indice < len(self._itens):
            return self._itens[indice][0]
        return ""

    def itemData(self, indice: int) -> object:
        if 0 <= indice < len(self._itens):
            return self._itens[indice][1]
        return None

    def setItemText(self, indice: int, texto: str) -> None:
        if 0 <= indice < len(self._itens):
            _, dado = self._itens[indice]
            self._itens[indice] = (texto, dado)
            if indice == self._indice:
                self._atualizar_texto()

    def setItemData(self, indice: int, dado: object) -> None:
        if 0 <= indice < len(self._itens):
            texto, _ = self._itens[indice]
            self._itens[indice] = (texto, dado)

    def currentIndex(self) -> int:
        return self._indice

    def setCurrentIndex(self, indice: int) -> None:
        if indice == self._indice:
            return
        if not (0 <= indice < len(self._itens)) and indice != -1:
            return
        self._indice = indice
        self._atualizar_texto()
        self.currentIndexChanged.emit(self._indice)

    def currentText(self) -> str:
        return self.itemText(self._indice)

    def currentData(self) -> object:
        return self.itemData(self._indice)

    def findText(self, texto: str) -> int:
        for i, (t, _d) in enumerate(self._itens):
            if t == texto:
                return i
        return -1

    def findData(self, dado: object) -> int:
        for i, (_t, d) in enumerate(self._itens):
            if d == dado:
                return i
        return -1

    # ---------- comportamento próprio ----------

    def _atualizar_texto(self) -> None:
        texto = self.currentText() or "Selecionar"
        self.setText(f"{texto}  ▾")

    def _abrir_selecao(self) -> None:
        if not self._itens:
            return
        dialog = SelectorDialog(self._titulo_selecao, self._itens, self._indice, parent=self.window())
        if dialog.exec() and dialog.resultado_index is not None:
            self.setCurrentIndex(dialog.resultado_index)


def promover_combo_para_selector(combo_antigo, titulo_selecao: str) -> SelectorButton:
    """Substitui um QComboBox (já criado pelo setupUi) por um SelectorButton,
    preservando nome, itens, seleção atual e posição no layout.

    Uso típico, logo após `self.setupUi(self)`:
        self.comboOrigin = promover_combo_para_selector(self.comboOrigin, "Servidor de Origem")
    """
    novo = SelectorButton(combo_antigo.parentWidget())
    novo.setObjectName(combo_antigo.objectName())
    novo.set_titulo_selecao(titulo_selecao)
    novo.setSizePolicy(combo_antigo.sizePolicy())
    novo.setMinimumWidth(combo_antigo.minimumWidth())
    novo.setEnabled(combo_antigo.isEnabled())

    # Migra itens já existentes (combos pré-populados direto no .ui, ex.: comboRetryDelay)
    for i in range(combo_antigo.count()):
        novo.addItem(combo_antigo.itemText(i), combo_antigo.itemData(i))
    if combo_antigo.count() > 0:
        novo.setCurrentIndex(combo_antigo.currentIndex())

    layout = combo_antigo.parentWidget().layout()
    if layout is not None:
        layout.replaceWidget(combo_antigo, novo)

    combo_antigo.setParent(None)
    combo_antigo.deleteLater()

    return novo
