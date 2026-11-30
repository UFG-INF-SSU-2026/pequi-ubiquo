from datetime import datetime
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import psycopg

from tower_persistence.store import Store

from .storage import Minutes, artifact_root


class LocalMinutesWindow:
    def __init__(self, window, repository):
        self.window = window
        self.repository = repository
        self.records = {}
        window.title("Tower AI · Atas da reunião")
        window.geometry("780x420")
        window.minsize(650, 360)
        frame = ttk.Frame(window, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Atas disponíveis neste computador", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        self.table = ttk.Treeview(frame, columns=("date", "room", "version", "completeness"),
                                  show="headings", selectmode="browse", height=11)
        for key, label, width in (
            ("date", "Encerramento", 150), ("room", "Sala", 265),
            ("version", "Versão", 65), ("completeness", "Completude", 125),
        ):
            self.table.heading(key, text=label)
            self.table.column(key, width=width, minwidth=width - 20)
        self.table.pack(fill="both", expand=True, pady=12)
        self.table.bind("<<TreeviewSelect>>", lambda event: self.update_save_button())
        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text="Atualizar", command=self.refresh).pack(side="left")
        self.save_button = ttk.Button(actions, text="Salvar PDF…", command=self.choose_destination, state="disabled")
        self.save_button.pack(side="right")
        self.notice = tk.StringVar()
        ttk.Label(frame, textvariable=self.notice).pack(anchor="w", pady=(8, 0))
        self.refresh()

    def update_save_button(self):
        self.save_button.configure(state="normal" if self.table.selection() else "disabled")

    def refresh(self):
        try:
            records = self.repository.available()
        except psycopg.Error:
            self.notice.set("PostgreSQL indisponível. Confira a conexão e atualize a lista.")
            return
        self.table.delete(*self.table.get_children())
        self.records.clear()
        for row in records:
            index = f"{row['snapshot_id']}:{row['version']}"
            self.records[index] = row
            when = datetime.fromisoformat(row["metadata"]["ended_at"]).astimezone()
            self.table.insert("", "end", iid=index, values=(
                when.strftime("%d/%m/%Y %H:%M"), row["room_id"], row["version"],
                "Completa" if row["complete"] else "Parcial autorizada",
            ))
        self.update_save_button()
        self.notice.set("" if records else "Nenhuma ata pronta para salvar.")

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
            self.repository.save(record["snapshot_id"], record["version"], destination)
        except ValueError as error:
            messagebox.showerror("Salvar ata", str(error), parent=self.window)
        except (OSError, psycopg.Error):
            messagebox.showerror("Salvar ata", "Confira o PDF local e a pasta de destino.", parent=self.window)
        else:
            self.notice.set("PDF salvo e verificado.")


def main():
    directory = Path(os.environ.get("TOWER_MINUTES_DIR", artifact_root()))
    repository = Minutes(Store(os.environ["TOWER_DATABASE_URL"]), directory)
    window = tk.Tk()
    LocalMinutesWindow(window, repository)
    window.mainloop()


if __name__ == "__main__":
    main()
