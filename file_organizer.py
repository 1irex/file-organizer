import os
from pathlib import Path
import stat
import sys
from collections import Counter
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


CATEGORY_EXTENSIONS = {
    "Microsoft 365": "DOC DOCX DOCM DOT DOTX DOTM XLS XLSX XLSM XLSB XLT XLTX XLTM "
                     "PPT PPTX PPTM PPS PPSX PPSM POT POTX POTM ACCDB MDB PUB ONE ONEPKG",
    "Images": "PNG JPG JPEG JFIF GIF WEBP SVG BMP TIFF TIF HEIC HEIF AVIF ICO RAW DNG PSD AI",
    "Documents": "PDF TXT RTF ODT ODS ODP EPUB MD CSV TSV",
    "Archives": "ZIP RAR 7Z TAR GZ BZ2 XZ TGZ",
    "Media": "MP4 MKV MOV AVI WEBM WMV M4V MPEG MPG MP3 WAV FLAC AAC OGG M4A OPUS WMA",
    "Code and Data": "PY JS TS JSX TSX HTML HTM CSS SCSS JSON JSONL XML YAML YML SQL "
                     "SQLITE SQLITE3 DB LUA PHP JAVA CS C CPP H HPP GO RS RB CFG INI "
                     "TOML BAT CMD PS1 SH LOG DRAWIO",
    "Installers": "EXE MSI MSIX APPX APK ISO",
}
CATEGORY_BY_EXTENSION = {
    extension: category
    for category, extensions in CATEGORY_EXTENSIONS.items()
    for extension in extensions.split()
}


def is_link(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def scan(folder, images_only=False):
    program = Path(sys.argv[0]).resolve()
    for entry in sorted(folder.iterdir(), key=lambda path: path.name.casefold()):
        if is_link(entry):
            continue

        if entry.is_file() and entry != program:
            category = CATEGORY_BY_EXTENSION.get(entry.suffix[1:].upper(), "Other")
            if not images_only or category == "Images":
                yield entry, category

        old_extension = entry.name.upper()
        category = CATEGORY_BY_EXTENSION.get(old_extension)
        if not category or (images_only and category != "Images") or not entry.is_dir():
            continue

        for file in sorted(entry.iterdir(), key=lambda path: path.name.casefold()):
            if file.suffix[1:].upper() == old_extension and not is_link(file) and file.is_file():
                if file != program:
                    yield file, category


def move_file(source, directory):
    if is_link(source.parent) or is_link(source):
        raise OSError("The source is a link")
    directory.mkdir(exist_ok=True)
    if is_link(directory):
        raise OSError("The destination is a link")

    destination = directory / source.name
    number = 1
    while True:
        try:
            if os.name == "nt":
                source.rename(destination)
            else:
                # A hard link reserves the new name without replacing a file.
                os.link(source, destination, follow_symlinks=False)
                try:
                    source.unlink()
                except OSError:
                    destination.unlink()
                    raise
            return destination
        except FileExistsError:
            destination = directory / f"{source.stem} ({number}){source.suffix}"
            number += 1


def main():
    root = tk.Tk()
    root.title("File Organizer")
    root.geometry("1040x680")
    root.minsize(780, 500)
    root.configure(background="#EDF2F7")

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), foreground="#142638")
    style.configure("TFrame", background="#EDF2F7")
    style.configure("TLabel", background="#EDF2F7")
    style.configure("Muted.TLabel", foreground="#4B6174")
    style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
    style.configure("Section.TLabel", font=("Segoe UI", 12, "bold"))
    style.configure("TButton", padding=(14, 8))
    style.configure("TCheckbutton", background="#EDF2F7")
    style.configure("Accent.TButton", background="#0B625B", foreground="white",
                    borderwidth=0, font=("Segoe UI", 10, "bold"))
    style.map("Accent.TButton", background=[("disabled", "#D3E0E5"), ("active", "#087970")],
              foreground=[("disabled", "#4B6174")])
    style.configure("Treeview", background="white", fieldbackground="white", rowheight=31,
                    borderwidth=0)
    style.configure("Treeview.Heading", background="#DBE5EE", padding=(10, 8),
                    font=("Segoe UI", 10, "bold"))
    style.map("Treeview", background=[("selected", "#CBE9E5")],
              foreground=[("selected", "#143A36")])

    panel = ttk.Frame(root, padding=24)
    panel.pack(fill="both", expand=True)
    chosen_path = tk.StringVar(value="No location selected")
    status = tk.StringVar(value="Select a drive or folder to preview its files.")
    summary = tk.StringVar(value="0 files")
    images_only = tk.BooleanVar()
    folder = None
    files = []

    def set_location(selected):
        nonlocal folder
        if selected:
            folder = Path(selected).resolve()
            chosen_path.set(str(folder))
            preview()

    def browse():
        set_location(filedialog.askdirectory(parent=root, title="Choose a folder or drive"))

    def add_row(row_number, *values):
        color = "even" if row_number % 2 == 0 else "odd"
        table.insert("", "end", values=values, tags=(color,))

    def preview():
        if folder is None:
            return
        files.clear()
        table.delete(*table.get_children())
        try:
            files.extend(list(scan(folder, images_only=images_only.get())))
        except OSError as error:
            status.set("Unable to read this location.")
            messagebox.showerror("Couldn't read location", str(error), parent=root)
        else:
            for row_number, (file, category) in enumerate(files):
                add_row(row_number, str(file.relative_to(folder)), category)
            status.set("Review the destinations, then choose Organize files." if files else
                       "No files to organize at this location.")

        categories = Counter(category for _, category in files)
        summary.set(f"{len(files):,} files  ·  {len(categories)} categories")
        organize_button.configure(state="normal" if files else "disabled")

    def organize():
        if not files or not messagebox.askyesno(
            "Organize files",
            f"Move {len(files):,} files to their previewed categories?\n\n"
            "Old extension folders are removed if they become empty.",
            parent=root,
        ):
            return

        moved = 0
        old_folders = set()
        failed = []
        table.delete(*table.get_children())
        for row_number, (file, category) in enumerate(files):
            relative_source = str(file.relative_to(folder))
            try:
                destination = move_file(file, folder / category)
            except OSError as error:
                failed.append((file, category))
                add_row(row_number, relative_source, f"Couldn't move: {error}")
            else:
                moved += 1
                if file.parent != folder:
                    old_folders.add(file.parent)
                add_row(row_number, relative_source, str(destination.relative_to(folder)))

        for directory in old_folders:
            try:
                if not is_link(directory):
                    directory.rmdir()
            except OSError:
                pass

        files[:] = failed
        summary.set(f"{moved:,} moved  ·  {len(failed):,} failed")
        status.set("Review the failed rows and retry if needed." if failed else "Organization complete.")
        organize_button.configure(state="normal" if failed else "disabled")

    ttk.Label(panel, text="File Organizer", style="Title.TLabel").pack(anchor="w")
    location_bar = ttk.Frame(panel)
    location_bar.pack(fill="x", pady=(18, 8))
    drives = getattr(os, "listdrives", None)
    if drives is not None:
        drive_picker = ttk.Combobox(location_bar, values=drives(), state="readonly", width=15)
        drive_picker.set("Select a drive")
        drive_picker.bind("<<ComboboxSelected>>", lambda event: set_location(drive_picker.get()))
        drive_picker.pack(side="left", padx=(0, 8))
    ttk.Button(location_bar, text="Browse folders", command=browse).pack(side="left", padx=(0, 12))
    ttk.Entry(location_bar, textvariable=chosen_path, state="readonly").pack(
        side="left", fill="x", expand=True, ipady=6
    )

    preview_bar = ttk.Frame(panel)
    preview_bar.pack(fill="x", pady=(18, 8))
    ttk.Label(preview_bar, text="Move preview", style="Section.TLabel").pack(side="left")
    ttk.Label(preview_bar, textvariable=summary, style="Muted.TLabel").pack(side="left", padx=12)
    ttk.Checkbutton(preview_bar, text="Images only", variable=images_only, command=preview).pack(
        side="right"
    )

    listing = ttk.Frame(panel)
    listing.pack(fill="both", expand=True)
    table = ttk.Treeview(listing, columns=("source", "destination"), show="headings")
    table.heading("source", text="Current file")
    table.heading("destination", text="Destination")
    table.column("source", width=515, minwidth=260)
    table.column("destination", width=360, minwidth=180)
    table.tag_configure("even", background="#FFFFFF")
    table.tag_configure("odd", background="#F2F7FA")
    scrollbar = ttk.Scrollbar(listing, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)

    footer = ttk.Frame(panel)
    footer.pack(fill="x", pady=(16, 0))
    organize_button = ttk.Button(footer, text="Organize files", command=organize,
                                  state="disabled", style="Accent.TButton")
    organize_button.pack(side="right")
    ttk.Label(footer, textvariable=status, style="Muted.TLabel").pack(side="left")
    root.mainloop()


if __name__ == "__main__":
    main()
