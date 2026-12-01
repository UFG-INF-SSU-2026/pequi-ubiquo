import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import psycopg

from tower_persistence.store import Store

from .history import History
from .storage import Minutes, artifact_root


class LocalMinutesWindow:
    def __init__(self, window, repository):
        self.window = window
        self.repository = repository
        self.records = {}
        self.key = None
        window.title("Tower AI · Histórico de atas")
        window.geometry("780x420")
        window.minsize(650, 360)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Histórico de atas", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        self.table = ttk.Treeview(frame, columns=("date", "room", "version", "completeness"),
                                  show="headings", selectmode="browse", height=11)
        for key, label, width in (
            ("date", "Encerramento", 150), ("room", "Sala", 265),
            ("version", "Versão", 65), ("completeness", "Estado do PDF", 125),
        ):
            self.table.heading(key, text=label)
            self.table.column(key, width=width, minwidth=width - 20)
        self.table.pack(fill="both", expand=True, pady=12)
        self.table.bind("<<TreeviewSelect>>", lambda event: self.update_selection())
        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text="Abrir com chave…", command=self.open_history).pack(side="left")
        ttk.Button(actions, text="Fechar histórico", command=self.close_history).pack(side="left", padx=8)
        self.save_button = ttk.Button(actions, text="Salvar PDF…", command=self.choose_destination, state="disabled")
        self.save_button.pack(side="right")
        self.revise_button = ttk.Button(actions, text="Publicar correção…", command=self.publish, state="disabled")
        self.revise_button.pack(side="right", padx=8)
        self.detail = tk.StringVar()
        ttk.Label(frame, textvariable=self.detail, wraplength=730).pack(anchor="w", pady=(8, 0))
        self.notice = tk.StringVar()
        ttk.Label(frame, textvariable=self.notice).pack(anchor="w", pady=(8, 0))
        self.close_history()

    def update_selection(self):
        selected = self.table.selection()
        record = self.records.get(selected[0]) if selected else None
        available = record and not record["expired"]
        latest = available and record["version"] == max(row["version"] for row in self.records.values())
        self.save_button.configure(state="normal" if available else "disabled")
        self.revise_button.configure(state="normal" if latest else "disabled")
        self.detail.set(f"SHA-256 {record['sha256']}" if record else "")
        if record and record["parent_version"] is not None:
            self.detail.set(self.detail.get() + f"\nRevisão da versão {record['parent_version']} por {record['revised_by']}")

    def close_history(self):
        self.key = None
        self.table.delete(*self.table.get_children())
        self.records.clear()
        self.update_selection()
        self.notice.set("Abra o histórico com a chave privada da ata exibida no celular da coordenação.")

    def open_history(self):
        key = simpledialog.askstring("Abrir histórico", "Chave privada da ata", show="•", parent=self.window)
        if key is not None:
            self.close_history()
            self.key = key
            self.refresh()

    def refresh(self):
        try:
            records = self.repository.records(self.key)
        except ValueError as error:
            self.close_history()
            self.notice.set(str(error))
            return
        except psycopg.Error:
            self.close_history()
            self.notice.set("PostgreSQL indisponível. Confira a conexão e atualize a lista.")
            return
        self.table.delete(*self.table.get_children())
        self.records.clear()
        for row in records:
            index = f"{row['snapshot_id']}:{row['version']}"
            self.records[index] = row
            when = row["ended_at"].astimezone()
            self.table.insert("", "end", iid=index, values=(
                when.strftime("%d/%m/%Y %H:%M"), row["room_id"], row["version"],
                "Expirado" if row["expired"] else "Completo" if row["complete"] else "Parcial autorizado",
            ))
        self.update_selection()
        self.notice.set("" if records else "Nenhuma ata encerrada disponível para esta chave.")

    def publish(self):
        selected = self.table.selection()
        if not selected:
            return
        record = self.records[selected[0]]
        note = simpledialog.askstring(
            "Publicar correção", "Descreva o que deve ser corrigido e informe o texto correto.", parent=self.window,
        )
        if note is None:
            return
        try:
            version = self.repository.publish(self.key, record["snapshot_id"], record["version"], note)
        except ValueError as error:
            messagebox.showerror("Publicar correção", str(error), parent=self.window)
        except (OSError, psycopg.Error):
            messagebox.showerror("Publicar correção", "Confira o PDF local e o banco de dados.", parent=self.window)
        else:
            self.refresh()
            self.notice.set(f"Versão {version} publicada.")

    def choose_destination(self):
        selected = self.table.selection()
        if not selected:
            return
        record = self.records[selected[0]]
        destination = filedialog.asksaveasfilename(
            parent=self.window, defaultextension=".pdf", filetypes=[("Documento PDF", "*.pdf")],
            initialfile=f"ata-{record['room_id'][:8]}-v{record['version']}.pdf",
        )
        if not destination:
            return
        try:
            self.repository.save(self.key, record["snapshot_id"], record["version"], destination)
        except ValueError as error:
            messagebox.showerror("Salvar ata", str(error), parent=self.window)
        except (OSError, psycopg.Error):
            messagebox.showerror("Salvar ata", "Confira o PDF local e a pasta de destino.", parent=self.window)
        else:
            self.notice.set("PDF salvo e verificado.")


def main():
    directory = artifact_root()
    repository = History(Minutes(Store(os.environ["TOWER_DATABASE_URL"]), directory),
                         Path(os.environ["TOWER_INGRESS_SECRET"]).read_bytes())
    window = tk.Tk()
    LocalMinutesWindow(window, repository)
    window.mainloop()


if __name__ == "__main__":
    main()
