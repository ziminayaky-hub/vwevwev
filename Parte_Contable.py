import tkinter as tk
import Componentes


def mostrar(contenedor):
    """Muestra el apartado contable con aviso de próxima disponibilidad."""
    Componentes.limpiar_contenedor(contenedor)
    Componentes.crear_titulo(contenedor, "PARTE CONTABLE")

    centro = tk.Frame(contenedor, bg=Componentes.COLOR_FONDO)
    centro.pack(fill="both", expand=True, padx=20, pady=20)

    tarjeta = tk.Frame(
        centro,
        bg="#F8FAFC",
        highlightbackground="#CBD5E1",
        highlightthickness=1,
        padx=48,
        pady=36,
    )
    tarjeta.place(relx=0.5, rely=0.45, anchor="center")

    tk.Label(
        tarjeta,
        text="Próximamente",
        font=(Componentes.FUENTE, 24, "bold"),
        bg="#F8FAFC",
        fg=Componentes.COLOR_MENU,
    ).pack()
